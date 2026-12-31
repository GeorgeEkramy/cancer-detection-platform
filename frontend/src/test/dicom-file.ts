/** A small DICOM file made by hand, with identifying fields in the usual places and in awkward ones. */
export const ascii = (text: string) => [...new TextEncoder().encode(text)];
const u16 = (n: number) => [n & 255, (n >> 8) & 255];
const u32 = (n: number) => [...u16(n & 0xffff), ...u16(n >>> 16)];

/** One element in explicit little endian, padded to an even length as the standard asks. */
export function element(tag: string, vr: string, value: string | number[]) {
  const bytes = typeof value === "string" ? ascii(value) : [...value];
  if (bytes.length % 2) bytes.push(vr === "UI" ? 0 : 32);
  const long = ["OB", "OW", "SQ", "UN"].includes(vr);
  return [...u16(Number.parseInt(tag.slice(0, 4), 16)), ...u16(Number.parseInt(tag.slice(4), 16)), ...ascii(vr), ...(long ? [0, 0, ...u32(bytes.length)] : u16(bytes.length)), ...bytes];
}

// Pixel data as a compressed file holds it: of unstated length, in items, closed by a delimiter.
const item = (bytes: number[]) => [...u16(0xfffe), ...u16(0xe000), ...u32(bytes.length), ...bytes];
const COMPRESSED = [...u16(0x7fe0), ...u16(0x0010), ...ascii("OB"), 0, 0, ...u32(0xffffffff), ...item([]), ...item([1, 2, 3, 4]), ...u16(0xfffe), ...u16(0xe0dd), ...u32(0)];

/** A 2 by 2 grey picture of 8 bits, stored as it is unless `compressed`. */
export function dicom(name = "scan.dcm", date = "20260105", modality = "MR", burned = "", compressed = false, extra: number[] = []) {
  return build(name, date, modality, burned, compressed ? COMPRESSED : element("7fe00010", "OW", [1, 2, 3, 4]), "1.2.840.10008.1.2.1", [...element("00280002", "US", u16(1)), ...extra]);
}

/** An ultrasound's own scale: each pixel `centimetres` wide, in the file's list of picture regions. */
export function region(centimetres: number) {
  const width = [...new Uint8Array(new Float64Array([centimetres]).buffer)];
  return element("00186011", "SQ", item([...element("00186024", "US", u16(3)), ...element("0018602c", "FD", width)]));
}

/** The same file holding a colour picture in ordinary JPEG (the bytes stand in for one), with a field after it. */
export function jpegDicom() {
  const colour = [...element("00280002", "US", u16(3)), ...element("00280004", "CS", "YBR_FULL_422")];
  return build("us.dcm", "20260105", "US", "", [...COMPRESSED, ...element("fffcfffc", "OB", [9, 9])], "1.2.840.10008.1.2.4.50", colour);
}

/** A 2 by 2 grey picture of 16 bits as hospital archives often store it: lossless JPEG (from GDCM). */
export function losslessDicom(frame: number[], stored: number, signed: boolean) {
  const pixels = [...u16(0x7fe0), ...u16(0x0010), ...ascii("OB"), 0, 0, ...u32(0xffffffff), ...item([]), ...item(frame), ...u16(0xfffe), ...u16(0xe0dd), ...u32(0)];
  const grey = [...element("00280002", "US", u16(1)), ...element("00280101", "US", u16(stored)), ...element("00280103", "US", u16(signed ? 1 : 0))];
  return build("ct.dcm", "20260105", "CT", "", pixels, "1.2.840.10008.1.2.4.70", grey, 16);
}

function build(name: string, date: string, modality: string, burned: string, pixels: number[], syntax: string, colour: number[], bits = 8) {
  const nested = element("00400006", "PN", "Nested^Name");
  const body = [
    ...element("00080020", "DA", date),
    ...element("00080060", "CS", modality),
    ...element("00080080", "LO", "North Centre"),
    ...element("0008103e", "LO", "T1 axial"),
    ...element("00090010", "LO", "SECRET"),
    ...element("00091001", "LO", "Jane Doe"),
    ...element("00100010", "PN", "Doe^Jane"),
    ...element("00100030", "DA", "19700101"),
    ...element("00180015", "CS", "HEAD"),
    ...element("0020000e", "UI", "1.2.3"),
    ...colour,
    ...element("00280010", "US", u16(2)),
    ...element("00280011", "US", u16(2)),
    ...element("00280100", "US", u16(bits)),
    ...(burned ? element("00280301", "CS", burned) : []),
    ...element("00400275", "SQ", item(nested)),
    ...pixels,
  ];
  const meta = element("00020010", "UI", syntax);
  return new File([new Uint8Array([...new Array(128).fill(0), ...ascii("DICM"), ...element("00020000", "UL", u32(meta.length)), ...meta, ...body])], name);
}
