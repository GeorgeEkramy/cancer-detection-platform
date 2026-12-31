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

/** A JPEG with the top `share` blacked out, as a JPEG again, and its pixels to look at. */
export type Repaint = (jpeg: Uint8Array, share: number) => Promise<{ jpeg: Uint8Array; rgba: Uint8ClampedArray<ArrayBuffer>; width: number; height: number }>;

const repaint: Repaint = async (jpeg, share) => {
  const bitmap = await createImageBitmap(new Blob([jpeg as Uint8Array<ArrayBuffer>], { type: "image/jpeg" }));
  const draw = new OffscreenCanvas(bitmap.width, bitmap.height).getContext("2d")!;
  draw.drawImage(bitmap, 0, 0);
  draw.fillRect(0, 0, bitmap.width, Math.ceil(bitmap.height * share));
  const blob = await draw.canvas.convertToBlob({ type: "image/jpeg", quality: 0.95 });
  const { data } = draw.getImageData(0, 0, bitmap.width, bitmap.height);
  return { jpeg: await bytesOf(blob), rgba: data, width: bitmap.width, height: bitmap.height };
};

const BASELINE_JPEG = ["1.2.840.10008.1.2.4.50"]; // a browser reads this itself
const LOSSLESS_JPEG = ["1.2.840.10008.1.2.4.57", "1.2.840.10008.1.2.4.70"]; // common in hospital archives

/** The frames of a picture stored as one of these kinds of JPEG. Null otherwise. */
function jpegFrames(data: dicomParser.DataSet, kinds = BASELINE_JPEG): Uint8Array[] | null {
  const pieces = data.elements[PIXELS]?.fragments;
  if (!kinds.includes(data.string("x00020010")?.replace(/\0/g, "").trim() ?? "") || !pieces?.length) return null;
  const parts = pieces.map(({ position, length }) => data.byteArray.subarray(position, position + length));
  const count = Number(data.string("x00280008") || 1);
  if (parts.length === count) return parts;
  if (count !== 1) return null; // several pieces to a frame: which belongs to which is not certain
  const whole = new Uint8Array(parts.reduce((sum, part) => sum + part.length, 0));
  parts.reduce((at, part) => (whole.set(part, at), at + part.length), 0);
  return [whole];
}

/** Those of them a browser can also write back: three colours, the usual form for ultrasound. */
function colourJpeg(data: dicomParser.DataSet): Uint8Array[] | null {
  // ponytail: grey or other codecs need a writer shipped with the page
  const colour = data.uint16("x00280002") === 3 && data.string("x00280004")?.startsWith("YBR_FULL");
  return colour ? jpegFrames(data) : null;
}

const item = (tag: number, length: number) => {
  const view = new DataView(new ArrayBuffer(8));
  view.setUint16(0, 0xfffe, true);
  view.setUint16(2, tag, true);
  view.setUint32(4, length, true);
  return new Uint8Array(view.buffer);
};

/** The file again with these frames in place of its own. Everything before and after the pixels is kept. */
function withFrames(data: dicomParser.DataSet, frames: Uint8Array[]): BlobPart[] {
  const { dataOffset, length } = data.elements[PIXELS]!;
  const items = frames.flatMap((frame) => {
    const even = frame.length % 2 ? [frame, new Uint8Array(1)] : [frame]; // items have even lengths
    return [item(0xe000, frame.length + (frame.length % 2)), ...even];
  });
  const whole = data.byteArray as Uint8Array<ArrayBuffer>;
  // an empty offset table first, and a delimiter after the last frame
  return [whole.subarray(0, dataOffset), item(0xe000, 0), ...(items as Uint8Array<ArrayBuffer>[]), item(0xe0dd, 0), whole.subarray(dataOffset + length)];
}

/** The shape of one frame once it is unpacked. Null when it is not a picture this can read. */
function layout(data: dicomParser.DataSet) {
  const rows = data.uint16("x00280010");
  const columns = data.uint16("x00280011");
  const bits = data.uint16("x00280100");
  const samples = data.uint16("x00280002") ?? 1;
  if (!rows || !columns || (bits !== 8 && bits !== 16)) return null;
  // Colour may be stored one plane after another: a plane, not a whole frame, is then what repeats.
  const planar = samples > 1 && data.uint16("x00280006") === 1;
  const row = columns * (bits / 8) * (planar ? 1 : samples);
  return { rows, columns, bits, samples, planar, row, plane: rows * row };
}

/** How the pixels lie in the file. Null when they are compressed, or are not a picture this can rewrite. */
function frames(data: dicomParser.DataSet) {
  const pixels = data.elements[PIXELS];
  const shape = layout(data);
  return pixels && !pixels.encapsulatedPixelData && shape ? { pixels, ...shape } : null;
}

/** The first frame of a grey lossless-JPEG picture, unpacked by a decoder fetched only when one is met. */
async function unpacked(data: dicomParser.DataSet) {
  const shape = layout(data);
  const frame = jpegFrames(data, LOSSLESS_JPEG)?.[0];
  if (!frame || shape?.samples !== 1) return null;
  const { Decoder } = await import("jpeg-lossless-decoder-js");
  const out = new Decoder().decompress(frame.buffer as ArrayBuffer, frame.byteOffset, frame.byteLength);
  return out.byteLength === shape.plane ? new DataView(out) : null; // 16-bit values in this machine's order
}

/** Blacks out the top `share` of every frame, where burnt-in names usually sit. False when it cannot. */
function coverTop(data: dicomParser.DataSet, share: number): boolean {
  const lies = frames(data);
  if (!lies) return false;
  const { pixels, rows, row, plane } = lies;
  const covered = Math.ceil(rows * share) * row;
  for (let at = 0; at + plane <= pixels.length; at += plane) data.byteArray.fill(0, pixels.dataOffset + at, pixels.dataOffset + at + covered);
  return true;
}

/**
 * A copy with the identifying fields written over, each at its own length so that nothing else moves. With
 * `cover`, that share of the top of the picture is blacked out too; `covered` is false when it could not be.
 */
export async function withoutDetails(file: Blob, cover = 0, paint = repaint): Promise<{ copy: Blob; covered: boolean }> {
  const data = dicomParser.parseDicom(await bytesOf(file));
  blank(data, false);
  let parts: BlobPart[] = [data.byteArray as Uint8Array<ArrayBuffer>];
  let covered = cover === 0 || coverTop(data, cover);
  const packed = covered ? null : colourJpeg(data);
  if (packed) {
    try {
      const painted = [];
      for (const frame of packed) painted.push((await paint(frame, cover)).jpeg); // one at a time: clips are long
      parts = withFrames(data, painted);
      covered = true;
    } catch {
      // a frame the browser cannot read: the copy keeps its pictures and says so
    }
  }
  return { copy: new Blob(parts, { type: "application/dicom" }), covered };
}

/** The first frame as a screen shows it, as RGBA: the file's own pixels, or those unpacked from it. */
function shown(data: dicomParser.DataSet, unpackedPixels?: DataView) {
  const { rows, columns, bits, samples, planar } = layout(data)!;
  const stored = data.elements[PIXELS]!;
  const view = unpackedPixels ?? new DataView(data.byteArray.buffer, data.byteArray.byteOffset + stored.dataOffset, stored.length);
  const signed = data.uint16("x00280103") === 1;
  // A signed value's sign sits at the top of the bits the file uses (Bits Stored), not of the 16 it takes.
  const unused = 32 - (data.uint16("x00280101") || bits);
  const value = (i: number, s: number) => {
    const at = planar ? s * rows * columns + i : i * samples + s;
    const raw = bits === 8 ? view.getUint8(at) : view.getUint16(at * 2, true);
    return signed ? (raw << unused) >> unused : raw;
  };
  // Grey pictures are shown over the window the file asks for, else from their darkest to their brightest.
  let [low, high] = [0, bits === 8 ? 255 : 65535];
  if (samples === 1) {
    const centre = data.floatString("x00281050");
    const width = data.floatString("x00281051");
    const slope = data.floatString("x00281053") || 1;
    const shift = data.floatString("x00281052") || 0;
    if (centre !== undefined && width) [low, high] = [(centre - width / 2 - shift) / slope, (centre + width / 2 - shift) / slope];
    else {
      [low, high] = [Infinity, -Infinity];
      for (let i = 0; i < rows * columns; i++) [low, high] = [Math.min(low, value(i, 0)), Math.max(high, value(i, 0))];
    }
  }
  const inverted = data.string("x00280004")?.startsWith("MONOCHROME1");
  const rgba = new Uint8ClampedArray(rows * columns * 4).fill(255);
  for (let i = 0; i < rows * columns; i++)
    for (let c = 0; c < 3; c++) {
      const shade = ((value(i, Math.min(c, samples - 1)) - low) * 255) / (high - low || 1);
      rgba[i * 4 + c] = inverted ? 255 - shade : shade;
    }
  return { rgba, width: columns, height: rows };
}

/** The first frame as it would be copied, to see what a cover hides. Null when it cannot be read. */
export async function preview(file: Blob, cover: number, paint = repaint) {
  const data = dicomParser.parseDicom(await bytesOf(file));
  const first = colourJpeg(data)?.[0];
  if (first) return paint(first, cover);
  return coverTop(data, cover) ? shown(data) : null;
}

/** Millimetres to a pixel, where the file says: ultrasound by region in centimetres, others directly. */
function millimetres(data: dicomParser.DataSet): number | null {
  const region = data.elements.x00186011?.items?.[0]?.dataSet;
  if (region?.uint16("x00186024") === 3) return Math.abs(region.double("x0018602c") ?? 0) * 10 || null;
  return data.floatString("x00280030") || null;
}

/** The first picture of a file, to be checked, and its scale. Null when its form cannot be opened here. */
export async function openPicture(file: Blob, paint = repaint) {
  const data = dicomParser.parseDicom(await bytesOf(file));
  const jpeg = jpegFrames(data)?.[0];
  const lossless = jpeg || frames(data) ? null : await unpacked(data);
  const shot = jpeg ? await paint(jpeg, 0) : frames(data) ? shown(data) : lossless && shown(data, lossless);
  return shot && { rgba: shot.rgba, width: shot.width, height: shot.height, mm: millimetres(data) };
}

export async function asPng({ rgba, width, height }: { rgba: Uint8ClampedArray<ArrayBuffer>; width: number; height: number }): Promise<Blob> {
  const canvas = new OffscreenCanvas(width, height);
  canvas.getContext("2d")!.putImageData(new ImageData(rgba, width, height), 0, 0);
  return canvas.convertToBlob({ type: "image/png" });
}

export const looksDicom = async (file: Blob) => isDicom(await bytesOf(file.slice(0, 132)));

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
      burned: row.burned,
      path: `${row.date || "no-date"}/${safe(row.modality)}/${safe(row.region)}/series-${series + 1}/${String(i + 1).padStart(4, "0")}.dcm`,
    })),
  );
