/**
 * DICOM files from several discs: read what each one is, group them, and make copies without the patient's
 * details. Everything happens on this device; the files chosen are never changed.
 */
import dicomParser from "dicom-parser";

export interface Scan {
  file: File;
  date: string; // YYYY-MM-DD, or "" when the file does not say
  modality: string;
  region: string;
  description: string;
  centre: string;
  series: string;
  /** The picture itself may show who the patient is: copies keep the pixels as they are. */
  burned: boolean;
}
export type Skipped = { file: File; why: "not_dicom" | "unreadable" };

const HEAD = 512 * 1024; // enough for almost any header; the whole file is read when it is not
const PIXELS = "x7fe00010";

// The text identifiers of the DICOM de-identification profile (PS3.15, E.1). Scan dates stay, for the timeline.
const IDENTIFIERS = new Set(
  `00080050 00080080 00080081 00080090 00080092 00080094 00081010 00081040 00081048 00081050 00081060 00081070
   00100010 00100020 00100021 00100030 00100032 00101000 00101001 00101005 00101040 00101060 00102154 00102160
   00102180 001021b0 00104000 00181000 00200010 00321032 00380010 00400006 0040a123`
    .split(/\s+/)
    .map((tag) => `x${tag}`),
);
const BINARY = /^(UI|US|SS|UL|SL|UV|SV|FL|FD|OB|OW|OF|OD|OL|OV|AT|UN)$/; // padded with zero bytes, not spaces

const bytesOf = async (blob: Blob) => new Uint8Array(await blob.arrayBuffer());
const isDicom = (bytes: Uint8Array) => String.fromCharCode(...bytes.subarray(128, 132)) === "DICM";

async function header(file: Blob) {
  const start = await bytesOf(file.slice(0, HEAD));
  if (!isDicom(start)) return null;
  try {
    return dicomParser.parseDicom(start, { untilTag: PIXELS });
  } catch (error) {
    if (file.size <= HEAD) throw error;
    return dicomParser.parseDicom(await bytesOf(file), { untilTag: PIXELS });
  }
}

// Kinds of picture that machines commonly stamp the patient's name into, when the file does not say either way.
const STAMPED = /^(US|SC|ES|XC|OT)$/;
const SECONDARY_CAPTURE = "1.2.840.10008.5.1.4.1.1.7"; // a screen or film saved as a picture

/** The file's own answer (Burned In Annotation) where it gives one, else what kind of picture it is. */
function stamped(data: dicomParser.DataSet, modality: string) {
  const says = data.string("x00280301")?.trim().toUpperCase();
  if (says === "YES" || says === "NO") return says === "YES";
  return STAMPED.test(modality) || (data.string("x00080016") ?? "").startsWith(SECONDARY_CAPTURE);
}

export async function readScan(file: File): Promise<Scan | Skipped> {
  try {
    const data = await header(file);
    if (!data) return { file, why: "not_dicom" };
    const text = (tag: string) => data.string(tag)?.trim() ?? "";
    const day = text("x00080020") || text("x00080021") || text("x00080022");
    return {
      file,
      date: /^\d{8}$/.test(day) ? `${day.slice(0, 4)}-${day.slice(4, 6)}-${day.slice(6)}` : "",
      modality: text("x00080060").toUpperCase(),
      region: text("x00180015").toUpperCase(),
      description: text("x0008103e") || text("x00081030"),
      centre: text("x00080080"),
      series: text("x0020000e"),
      burned: stamped(data, text("x00080060").toUpperCase()),
    };
  } catch {
    return { file, why: "unreadable" };
  }
}

export interface Group extends Omit<Scan, "file" | "series"> {
  files: File[];
}

/** One row for each series, the oldest scan first. */
export function group(scans: Scan[]): Group[] {
  const rows = new Map<string, Group>();
  for (const { file, series, ...what } of scans) {
    const key = [what.date, what.modality, what.region, series || what.description].join("|");
    const row = rows.get(key);
    if (!row) rows.set(key, { ...what, files: [file] });
    else {
      row.files.push(file);
      row.burned ||= what.burned;
    }
  }
  return [...rows.values()].sort((a, b) => [a.date, a.modality, a.region].join("|").localeCompare([b.date, b.modality, b.region].join("|")));
}

function blank(data: dicomParser.DataSet, everything: boolean) {
  for (const element of Object.values(data.elements)) {
    // Makers' private fields have odd group numbers, and anything can be in them.
    const hide = everything || IDENTIFIERS.has(element.tag) || Number.parseInt(element.tag.slice(1, 5), 16) % 2 === 1;
    if (element.items) element.items.forEach((item) => item.dataSet && blank(item.dataSet, hide));
    else if (hide && !element.fragments) data.byteArray.fill(BINARY.test(element.vr ?? "") ? 0 : 0x20, element.dataOffset, element.dataOffset + element.length);
  }
}

/** A copy with the identifying fields written over, each at its own length so that nothing else moves. */
export async function withoutDetails(file: Blob): Promise<Blob> {
  const data = dicomParser.parseDicom(await bytesOf(file));
  blank(data, false);
  return new Blob([data.byteArray as Uint8Array<ArrayBuffer>], { type: "application/dicom" });
}

const CRC = Uint32Array.from({ length: 256 }, (_, i) => {
  let c = i;
  for (let bit = 0; bit < 8; bit++) c = c & 1 ? 0xedb88320 ^ (c >>> 1) : c >>> 1;
  return c >>> 0;
});

const crc32 = (bytes: Uint8Array) => (bytes.reduce((c, byte) => CRC[(c ^ byte) & 255]! ^ (c >>> 8), 0xffffffff) ^ 0xffffffff) >>> 0;

const record = (...fields: [2 | 4, number][]) => {
  const view = new DataView(new ArrayBuffer(fields.reduce((sum, [size]) => sum + size, 0)));
  let at = 0;
  for (const [size, value] of fields) {
    if (size === 2) view.setUint16(at, value, true);
    else view.setUint32(at, value, true);
    at += size;
  }
  return view.buffer;
};

/** A zip that stores the files as they are (scans hardly compress). One file is in memory at a time. */
export async function zip(files: { path: string; data: Blob }[]): Promise<Blob> {
  const body: BlobPart[] = [];
  const index: BlobPart[] = [];
  let offset = 0;
  let indexSize = 0;
  for (const { path, data } of files) {
    const name = new TextEncoder().encode(path);
    const crc = crc32(await bytesOf(data));
    // Version 2.0, names in UTF-8, stored; no time of day.
    const shared: [2 | 4, number][] = [[2, 20], [2, 0x800], [2, 0], [2, 0], [2, 0x21], [4, crc], [4, data.size], [4, data.size], [2, name.length], [2, 0]];
    body.push(record([4, 0x04034b50], ...shared), name, data);
    index.push(record([4, 0x02014b50], [2, 20], ...shared, [2, 0], [2, 0], [2, 0], [4, 0], [4, offset]), name);
    offset += 30 + name.length + data.size;
    indexSize += 46 + name.length;
  }
  const end = record([4, 0x06054b50], [2, 0], [2, 0], [2, files.length], [2, files.length], [4, indexSize], [4, offset], [2, 0]);
  return new Blob([...body, ...index, end], { type: "application/zip" });
}

const safe = (part: string) => part.replace(/[^\p{L}\p{N}-]+/gu, "_").slice(0, 40) || "unknown";

/** Date / type / body part / series / numbered files: the old names may hold the patient's name. */
export const sortedPaths = (groups: Group[]) =>
  groups.flatMap((row, series) =>
    row.files.map((file, i) => ({
      file,
      path: `${row.date || "no-date"}/${safe(row.modality)}/${safe(row.region)}/series-${series + 1}/${String(i + 1).padStart(4, "0")}.dcm`,
    })),
  );
