/** A small DICOM file made by hand, with identifying fields in the usual places and in awkward ones. */
export const ascii = (text: string) => [...new TextEncoder().encode(text)];
const u16 = (n: number) => [n & 255, (n >> 8) & 255];
const u32 = (n: number) => [...u16(n & 0xffff), ...u16(n >>> 16)];

/** One element in explicit little endian, padded to an even length as the standard asks. */
function element(tag: string, vr: string, value: string | number[]) {
  const bytes = typeof value === "string" ? ascii(value) : [...value];
  if (bytes.length % 2) bytes.push(vr === "UI" ? 0 : 32);
  const long = ["OB", "OW", "SQ", "UN"].includes(vr);
  return [...u16(Number.parseInt(tag.slice(0, 4), 16)), ...u16(Number.parseInt(tag.slice(4), 16)), ...ascii(vr), ...(long ? [0, 0, ...u32(bytes.length)] : u16(bytes.length)), ...bytes];
}

export function dicom(name = "scan.dcm", date = "20260105", modality = "MR", burned = "") {
  const item = element("00400006", "PN", "Nested^Name");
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
    ...(burned ? element("00280301", "CS", burned) : []),
    ...element("00400275", "SQ", [0xfe, 0xff, 0x00, 0xe0, ...u32(item.length), ...item]),
    ...element("7fe00010", "OW", [1, 2, 3, 4]),
  ];
  const meta = element("00020010", "UI", "1.2.840.10008.1.2.1");
  return new File([new Uint8Array([...new Array(128).fill(0), ...ascii("DICM"), ...element("00020000", "UL", u32(meta.length)), ...meta, ...body])], name);
}
