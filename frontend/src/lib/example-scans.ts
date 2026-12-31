/**
 * Made-up scans to try the scan folders page with. Nothing in them is about a real person, and they are made
 * here, on this device.
 */
export const ascii = (text: string) => [...new TextEncoder().encode(text)];
export const u16 = (n: number) => [n & 255, (n >> 8) & 255];
export const u32 = (n: number) => [...u16(n & 0xffff), ...u16(n >>> 16)];

/** One element in explicit little endian, padded to an even length as the standard asks. */
export function element(tag: string, vr: string, value: string | number[]) {
  const bytes = typeof value === "string" ? ascii(value) : [...value];
  if (bytes.length % 2) bytes.push(vr === "UI" ? 0 : 32);
  const long = ["OB", "OW", "SQ", "UN"].includes(vr);
  return [...u16(Number.parseInt(tag.slice(0, 4), 16)), ...u16(Number.parseInt(tag.slice(4), 16)), ...ascii(vr), ...(long ? [0, 0, ...u32(bytes.length)] : u16(bytes.length)), ...bytes];
}

/** A whole file: the preamble, the header that says how the rest is written, and the rest. */
export function dicomFile(name: string, syntax: string, body: number[]) {
  const meta = element("00020010", "UI", syntax);
  return new File([new Uint8Array([...new Array(128).fill(0), ...ascii("DICM"), ...element("00020000", "UL", u32(meta.length)), ...meta, ...body])], name);
}

const SIZE = 256;

/** Which pixels a line of text along the top covers. */
function written(text: string) {
  const draw = new OffscreenCanvas(SIZE, SIZE).getContext("2d")!;
  draw.font = "bold 14px monospace";
  draw.fillText(text, 8, 18);
  const { data } = draw.getImageData(0, 0, SIZE, SIZE);
  return (x: number, y: number) => data[(y * SIZE + x) * 4 + 3]! > 128;
}

const shades = (at: (x: number, y: number) => number) => Array.from({ length: SIZE * SIZE }, (_, i) => at(i % SIZE, Math.floor(i / SIZE)));
const inside = (x: number, y: number, cx: number, cy: number, rx: number, ry: number) => ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2 <= 1;

/** A slice of a chest: two dark lungs, with a bright spot of radius `spot` in one. */
const chest = (spot: number) =>
  shades((x, y) => {
    if (inside(x, y, 90, 118, spot, spot)) return 215;
    if (inside(x, y, 86, 128, 38, 54) || inside(x, y, 170, 128, 38, 54)) return 30;
    return inside(x, y, 128, 128, 110, 88) ? 110 : 0;
  });

/** A grainy ultrasound with a dark lesion, and the name the machine would stamp on it. */
function ultrasound(name: (x: number, y: number) => boolean) {
  let seed = 7;
  const grain = () => (seed = (seed * 48271) % 2147483647) / 2147483647;
  return shades((x, y) => {
    const speck = grain();
    if (name(x, y)) return 235;
    if (Math.hypot(x - 128, y - 6) > 240 || Math.abs(x - 128) > (y - 6) * 0.75 + 10) return 0; // outside the fan
    return inside(x, y, 128, 150, 44, 30) ? 5 + speck * 25 : 25 + speck * 90;
  });
}

function scan(name: string, date: string, modality: string, region: string, series: string, pixels: number[]) {
  const two = (tag: string, value: number) => element(tag, "US", u16(value));
  return dicomFile(name, "1.2.840.10008.1.2.1", [
    ...element("00080020", "DA", date),
    ...element("00080060", "CS", modality),
    ...element("00080080", "LO", "Example centre"),
    ...element("0008103e", "LO", "Made-up example"),
    ...element("00100010", "PN", "Example^Patient"),
    ...element("00100020", "LO", "EXAMPLE-1"),
    ...element("00100030", "DA", "19700101"),
    ...element("00180015", "CS", region),
    ...element("0020000e", "UI", series),
    ...two("00280002", 1),
    ...element("00280004", "CS", "MONOCHROME2"),
    ...two("00280010", SIZE),
    ...two("00280011", SIZE),
    ...two("00280100", 8),
    ...two("00280101", 8),
    ...element("00281050", "DS", "128"), // shown as stored, not stretched to the brightest pixel
    ...element("00281051", "DS", "256"),
    ...element("7fe00010", "OW", pixels),
  ]);
}

/** Two chest CT visits three months apart, and a breast ultrasound with a made-up name written into it. */
export function exampleScans(write = written): File[] {
  const visit = (date: string, series: string, spot: number) =>
    [spot - 4, spot, spot - 4].map((radius, i) => scan(`ct-${date}-${i + 1}.dcm`, date, "CT", "CHEST", series, chest(radius)));
  return [
    ...visit("20260112", "2.25.1", 9),
    ...visit("20260420", "2.25.2", 15),
    scan("us.dcm", "20260422", "US", "BREAST", "2.25.3", ultrasound(write("EXAMPLE PATIENT"))),
  ];
}
