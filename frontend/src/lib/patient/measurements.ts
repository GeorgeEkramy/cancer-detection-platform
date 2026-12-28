/** Find the sizes written in a radiology report, so they can be set side by side across visits. */

export interface Measurement {
  /** Every side given, in mm, largest first. */
  sides: number[];
  /** Where it stands in the report. */
  start: number;
  end: number;
  /** The sentence it was found in, which says what was measured. */
  sentence: string;
}

const NUMBER = String.raw`\d+(?:[.,]\d+)?`;
const UNIT = String.raw`(?:mm|cm|مم|ملم|سم)`;
const BY = String.raw`\s*(?:x|×|\*|by|في)\s*`;
// "2.3 x 1.8 cm", "23 mm x 18 mm", "12mm". A unit is required: a bare number is not a size.
const SIZE = new RegExp(String.raw`(?<![\d.,])${NUMBER}(?:\s*${UNIT})?(?:${BY}${NUMBER}(?:\s*${UNIT})?){0,2}(?<=${UNIT})(?![\p{L}\d²³])`, "gu");
// Lengths that describe how the scan was made, not something in the patient.
const TECHNICAL = /slice|thickness|interval|gap|collimation|سمك الشريحة/i;

/** Arabic-Indic digits and decimal mark to Western ones, one character for one, so positions still match. */
const western = (text: string) => text.replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x660)).replace(/٫/g, ".");

function sentenceAround(text: string, start: number, end: number): [number, number] {
  // A full stop ends a sentence only when space or the end follows, so that "2.3" stays whole.
  const breaks = [...text.matchAll(/[.!?؟](?=\s|$)|\n/g)].map((m) => m.index);
  const from = breaks.filter((b) => b < start).at(-1);
  const to = breaks.find((b) => b >= end);
  return [from === undefined ? 0 : from + 1, to === undefined ? text.length : to + 1];
}

export function findMeasurements(report: string): Measurement[] {
  const text = western(report);
  return [...text.matchAll(SIZE)].flatMap((match) => {
    const start = match.index;
    const end = start + match[0].length;
    const [from, to] = sentenceAround(text, start, end);
    if (TECHNICAL.test(text.slice(Math.max(from, start - 30), Math.min(to, end + 20)))) return [];
    // A side without its own unit takes the next one: "2.3 x 1.8 cm".
    const parts = [...match[0].matchAll(new RegExp(`(${NUMBER})\\s*(${UNIT})?`, "g"))];
    let unit = "mm";
    const sides = parts
      .reverse()
      .map((part) => {
        unit = part[2] ?? unit;
        const scale = unit === "cm" || unit === "سم" ? 10 : 1;
        return Math.round(Number(part[1]!.replace(",", ".")) * scale * 10) / 10;
      })
      .sort((a, b) => b - a);
    return [{ sides, start, end, sentence: report.slice(from, to).trim() }];
  });
}
