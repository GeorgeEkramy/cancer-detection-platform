// @vitest-environment node
import dicomParser from "dicom-parser";
import { describe, expect, it } from "vitest";
import { group, looksDicom, openPicture, preview, readScan, type Scan, sortedPaths, withoutDetails, zip } from "../lib/dicom";
import { ascii, dicom, element, jpegDicom, losslessDicom, region } from "./dicom-file";
import { exampleScans } from "../lib/example-scans";

const bytes = async (blob: Blob) => new Uint8Array(await blob.arrayBuffer());

describe("DICOM folders", () => {
  it("reads what a scan is, and says which files are not scans", async () => {
    expect(await readScan(dicom())).toMatchObject({ date: "2026-01-05", modality: "MR", region: "HEAD", description: "T1 axial", centre: "North Centre" });
    expect(await readScan(new File(["\x89PNG a screenshot"], "shot.png"))).toMatchObject({ why: "not_dicom" });
    const broken = new File([new Uint8Array([...new Array(128).fill(0), ...ascii("DICM"), 1, 2, 3])], "cut.dcm");
    expect(await readScan(broken)).toMatchObject({ why: "unreadable" });
  });

  it("has made-up scans to try the page with, whose made-up name can be removed", async () => {
    const files = exampleScans(() => (x, y) => y === 10 && x < 100); // a line stands in for the written name
    const rows = group((await Promise.all(files.map(readScan))) as Scan[]);
    expect(rows.map((row) => [row.date, row.modality, row.files.length, row.burned])).toEqual([
      ["2026-01-12", "CT", 3, false],
      ["2026-04-20", "CT", 3, false],
      ["2026-04-22", "US", 1, true],
    ]);

    const ultrasound = files.at(-1)!;
    const { copy, covered } = await withoutDetails(ultrasound, 0.1);
    expect(covered).toBe(true);
    const text = new TextDecoder("latin1").decode(await bytes(copy));
    for (const made of ["Example^Patient", "EXAMPLE-1", "19700101", "Example centre"]) expect(text).not.toContain(made);
    const line = 10 * 256 * 4; // where the name was
    expect((await openPicture(ultrasound))?.rgba[line]).toBeGreaterThan(200);
    expect((await openPicture(copy))?.rgba[line]).toBe(0);
  });

  it("marks series that may show a name in the picture itself", async () => {
    const burned = async (modality: string, says = "") => ((await readScan(dicom("a.dcm", "20260105", modality, says))) as Scan).burned;
    expect(await burned("US")).toBe(true); // ultrasound machines stamp the name, unless the file says otherwise
    expect(await burned("US", "NO")).toBe(false);
    expect(await burned("MR")).toBe(false);
    expect(await burned("MR", "YES")).toBe(true);
    // one stamped picture marks its series
    const series = await Promise.all([dicom(), dicom("b.dcm", "20260105", "MR", "YES")].map(readScan));
    expect(group(series as Scan[]).map((row) => [row.files.length, row.burned])).toEqual([[2, true]]);
  });

  it("blacks out the top of the picture, and says when it cannot", async () => {
    const half = await withoutDetails(dicom(), 0.5);
    expect(half.covered).toBe(true);
    expect([...(await bytes(half.copy)).slice(-4)]).toEqual([0, 0, 3, 4]); // the top row of the 2 by 2
    const packed = dicom("c.dcm", "20260105", "US", "", true);
    const kept = await withoutDetails(packed, 0.5);
    expect(kept.covered).toBe(false);
    expect(await bytes(kept.copy)).toHaveLength(packed.size);
    expect((await preview(dicom(), 0.5))?.rgba.slice(0, 12)).toEqual(new Uint8ClampedArray([0, 0, 0, 255, 0, 0, 0, 255, 191, 191, 191, 255]));
    expect(await preview(packed, 0.5)).toBeNull();
  });

  it("writes over the patient's details, also private and nested ones, and nothing else", async () => {
    const original = dicom();
    const before = await bytes(original);
    const after = await bytes((await withoutDetails(original)).copy);

    expect(after).toHaveLength(before.length);
    const text = new TextDecoder("latin1").decode(after);
    for (const secret of ["Doe", "Jane", "Nested", "SECRET", "19700101", "North Centre"]) expect(text).not.toContain(secret);
    const data = dicomParser.parseDicom(after);
    expect([data.string("x00080020"), data.string("x00080060"), data.string("x0020000e")]).toEqual(["20260105", "MR", "1.2.3"]);
    expect([...after.slice(-4)]).toEqual([1, 2, 3, 4]);
    expect(await bytes(original)).toEqual(before); // the file chosen is not changed
  });

  it("sorts series by date and names the copies without the old file names", async () => {
    const files = [dicom("Jane_Doe_2.dcm", "20260301"), dicom("Jane_Doe_1.dcm"), dicom("Jane_Doe_3.dcm")];
    const groups = group((await Promise.all(files.map(readScan))) as Scan[]);

    expect(groups.map((g) => [g.date, g.files.length])).toEqual([["2026-01-05", 2], ["2026-03-01", 1]]);
    expect(sortedPaths(groups).map((p) => p.path)).toEqual([
      "2026-01-05/MR/HEAD/series-1/0001.dcm",
      "2026-01-05/MR/HEAD/series-1/0002.dcm",
      "2026-03-01/MR/HEAD/series-2/0001.dcm",
    ]);
  });

  it("packs a zip whose checksums are right", async () => {
    const packed = await bytes(await zip([{ path: "a/1.dcm", data: new Blob(["first"]) }, { path: "a/2.dcm", data: new Blob(["second"]) }]));
    const view = new DataView(packed.buffer);

    expect(view.getUint32(0, true)).toBe(0x04034b50);
    expect(view.getUint32(14, true)).toBe(0x9271ee57); // CRC-32 of "first", as zlib gives it
    expect(view.getUint16(packed.length - 22 + 10, true)).toBe(2); // files in the index
    expect(view.getUint32(view.getUint32(packed.length - 6, true), true)).toBe(0x02014b50); // the index is where the end says
  });
});

it("blacks out a picture stored as colour JPEG, and keeps what stands after the pictures", async () => {
  const seen: number[][] = [];
  const paint = async (jpeg: Uint8Array, share: number) => {
    seen.push([...jpeg, share]);
    return { jpeg: new Uint8Array([7, 7, 7]), rgba: new Uint8ClampedArray(4), width: 1, height: 1 };
  };
  const done = await withoutDetails(jpegDicom(), 0.2, paint);
  expect(done.covered).toBe(true);
  expect(seen).toEqual([[1, 2, 3, 4, 0.2]]);
  const after = dicomParser.parseDicom(await bytes(done.copy));
  const [frame] = after.elements.x7fe00010!.fragments!;
  expect([...after.byteArray.subarray(frame!.position, frame!.position + frame!.length)]).toEqual([7, 7, 7, 0]); // padded even
  expect(after.elements.xfffcfffc).toBeDefined();
  expect(after.string("x00100010")?.trim()).toBe("");
  expect((await preview(jpegDicom(), 0.2, paint))?.width).toBe(1);
  const failing = () => Promise.reject(new Error("not a JPEG"));
  expect((await withoutDetails(jpegDicom(), 0.2, failing)).covered).toBe(false);
});

it("opens a file's picture for checking, with its scale where the file gives one", async () => {
  expect(await looksDicom(dicom("IM0001"))).toBe(true);
  expect(await looksDicom(new File(["\x89PNG"], "a.png"))).toBe(false);
  const plain = (await openPicture(dicom()))!;
  expect([plain.width, plain.height, plain.mm]).toEqual([2, 2, null]);
  expect([...plain.rgba.filter((_, i) => i % 4 === 0)]).toEqual([0, 85, 170, 255]); // darkest to brightest
  const windowed = [...element("00281050", "DS", "2"), ...element("00281051", "DS", "2"), ...element("00280030", "DS", "0.5\\0.5")];
  const shot = (await openPicture(dicom("m.dcm", "20260105", "MR", "", false, windowed)))!;
  expect([shot.mm, ...shot.rgba.filter((_, i) => i % 4 === 0)]).toEqual([0.5, 0, 128, 255, 255]);
  expect((await openPicture(dicom("u.dcm", "20260105", "US", "", false, region(0.02))))!.mm).toBeCloseTo(0.2);
  expect(await openPicture(dicom("c.dcm", "20260105", "US", "", true))).toBeNull(); // compressed some other way
});



it("opens a lossless JPEG picture, signed values read from the bits the file uses", async () => {
  // 2 by 2 frames encoded by GDCM from [0, 1000, 2000, 4095], [-1024, 0, 1000, 3000] and [-1000, 0, 500, 1000]
  const u12 = [255, 216, 255, 195, 0, 11, 16, 0, 2, 0, 2, 1, 1, 17, 0, 255, 196, 0, 23, 0, 0, 3, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 10, 11, 12, 16, 255, 218, 0, 8, 1, 1, 0, 1, 0, 0, 199, 208, 253, 10, 11, 255, 0, 255, 217, 0];
  const s16 = [255, 216, 255, 195, 0, 11, 16, 0, 2, 0, 2, 1, 1, 17, 0, 255, 196, 0, 21, 0, 1, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 11, 15, 255, 218, 0, 8, 1, 1, 0, 1, 0, 0, 190, 0, 32, 3, 244, 62, 135, 255, 217, 0];
  const s12 = [255, 216, 255, 195, 0, 11, 16, 0, 2, 0, 2, 1, 1, 17, 0, 255, 196, 0, 23, 0, 0, 3, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 9, 10, 11, 15, 255, 218, 0, 8, 1, 1, 0, 1, 0, 0, 223, 6, 31, 162, 187, 135, 211, 255, 217, 0];
  const greys = async (frame: number[], stored: number, signed: boolean) => (await openPicture(losslessDicom(frame, stored, signed)))!.rgba.filter((_, i) => i % 4 === 0);
  expect([...(await greys(u12, 12, false))]).toEqual([0, 62, 125, 255]);
  expect([...(await greys(s16, 16, true))]).toEqual([0, 65, 128, 255]);
  expect([...(await greys(s12, 12, true))]).toEqual([0, 128, 191, 255]);
});

