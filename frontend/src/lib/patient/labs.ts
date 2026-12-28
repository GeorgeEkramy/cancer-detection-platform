/**
 * Read lab lines from any laboratory into one table: one unit per test, so values can share a chart, and the range
 * the slip itself prints, because ranges differ between laboratories. Runs on the device.
 */
export interface Test {
  key: string;
  unit: string;
  /** A usual adult range, used only when the slip prints none. */
  usual: [number | null, number | null];
  names: RegExp;
  /** Multiply a value in another unit by this to get `unit`. */
  convert: Record<string, number>;
}

const counts = { "10^9/l": 1, "10^3/µl": 1, "x10^3/µl": 1, "k/µl": 1, "/µl": 0.001, "/mm3": 0.001, "cells/µl": 0.001 };
const same = (...units: string[]) => Object.fromEntries(units.map((u) => [u, 1]));

export const TESTS: Test[] = [
  { key: "cea", unit: "ng/mL", usual: [null, 5], names: /\bcea\b|carcinoembryonic/, convert: same("ng/ml", "µg/l") },
  { key: "ca125", unit: "U/mL", usual: [null, 35], names: /\bca[ -]?125\b/, convert: same("u/ml", "ku/l", "iu/ml") },
  { key: "ca199", unit: "U/mL", usual: [null, 37], names: /\bca[ -]?19[ .-]?9\b/, convert: same("u/ml", "ku/l", "iu/ml") },
  { key: "ca153", unit: "U/mL", usual: [null, 30], names: /\bca[ -]?15[ .-]?3\b/, convert: same("u/ml", "ku/l", "iu/ml") },
  { key: "afp", unit: "ng/mL", usual: [null, 10], names: /\bafp\b|alpha[- ]?f(o)?etoprotein/, convert: { "ng/ml": 1, "µg/l": 1, "iu/ml": 1.21 } },
  { key: "psa", unit: "ng/mL", usual: [null, 4], names: /\b(total )?psa\b|prostate specific antigen/, convert: same("ng/ml", "µg/l") },
  { key: "bhcg", unit: "mIU/mL", usual: [null, 5], names: /\bb(eta)?[- ]?hcg\b|β[- ]?hcg/, convert: same("miu/ml", "iu/l") },
  { key: "ldh", unit: "U/L", usual: [140, 280], names: /\bldh\b|lactate dehydrogenase/, convert: same("u/l", "iu/l") },
  { key: "hgb", unit: "g/dL", usual: [12, 17.5], names: /ha?emoglobin\b|\bhgb\b|\bhb\b|هيموجلوبين|خضاب/, convert: { "g/dl": 1, "gm/dl": 1, "g/l": 0.1, "mmol/l": 1.611 } },
  { key: "wbc", unit: "10^9/L", usual: [4, 11], names: /\bwbcs?\b|white (blood )?cells?|leu[ck]ocytes?|\btlc\b|كرات الدم البيضاء/, convert: counts },
  { key: "neutrophils", unit: "10^9/L", usual: [1.5, 7.5], names: /neutrophils?|\banc\b/, convert: counts },
  { key: "platelets", unit: "10^9/L", usual: [150, 450], names: /platelets?|\bplt\b|الصفائح/, convert: counts },
  { key: "creatinine", unit: "mg/dL", usual: [0.6, 1.3], names: /creatinine|الكرياتينين/, convert: { "mg/dl": 1, "µmol/l": 1 / 88.4 } },
  { key: "alt", unit: "U/L", usual: [7, 56], names: /\balt\b|\bsgpt\b|alanine/, convert: same("u/l", "iu/l") },
  { key: "ast", unit: "U/L", usual: [10, 40], names: /\bast\b|\bsgot\b|aspartate/, convert: same("u/l", "iu/l") },
  { key: "alp", unit: "U/L", usual: [44, 147], names: /\balp\b|alkaline phosphatase/, convert: same("u/l", "iu/l") },
  { key: "bilirubin", unit: "mg/dL", usual: [0.1, 1.2], names: /bilirubin/, convert: { "mg/dl": 1, "µmol/l": 1 / 17.1 } },
  { key: "calcium", unit: "mg/dL", usual: [8.6, 10.3], names: /calcium|الكالسيوم/, convert: { "mg/dl": 1, "mmol/l": 4.008 } },
];

// Lines that share a word with a test they are not.
const NOT_THESE = /urine|free psa|ratio|ionized|direct|indirect|hba1c|glycated|binding/;

export interface Result {
  key: string;
  value: number;
  unit: string;
  range: [number | null, number | null];
  /** The range came from the slip, not from the usual one. */
  printed: boolean;
  /** The value's unit was missing or unknown, so the number is taken as it stands: check it. */
  unsure: boolean;
  line: string;
}

const tidy = (line: string) =>
  line
    .replace(/[٠-٩]/g, (d) => String(d.charCodeAt(0) - 0x660))
    .replace(/٫/g, ".")
    .replace(/[μu](?=mol|g\/l\b|l\b)/gi, "µ")
    .replace(/(\d),(?=\d{3}\b)/g, "$1")
    .replace(/(\d),(?=\d)/g, "$1.")
    .replace(/[×x]\s*10\s*[\^*]?\s*([39³⁹])/gi, (_, p) => `10^${p === "³" ? 3 : p === "⁹" ? 9 : p}`)
    .toLowerCase();

const round = (value: number) => Number(value.toPrecision(4));

function readLine(line: string): Result | null {
  const text = tidy(line);
  if (NOT_THESE.test(text)) return null;
  const test = TESTS.find((t) => t.names.test(text));
  if (!test) return null;
  const rest = text.slice(text.search(test.names) + text.match(test.names)![0].length);
  const unit = Object.keys(test.convert)
    .sort((a, b) => b.length - a.length)
    .find((u) => rest.includes(u));
  // The unit holds digits of its own (10^9/L), so it is taken out before the numbers are read.
  const bare = (unit ? rest.split(unit).join(" ") : rest).replace(/10\^\d\/[µa-z]+/g, " ");
  const spread = bare.match(/(\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(\d+(?:\.\d+)?)/);
  const bound = bare.match(/(<|>|≤|≥|up to)\s*(\d+(?:\.\d+)?)/);
  const value = bare.replace(spread?.[0] ?? "", " ").replace(bound?.[0] ?? "", " ").match(/\d+(?:\.\d+)?/) ?? bound?.[2]!.match(/.+/);
  if (!value) return null;
  const factor = unit ? test.convert[unit]! : 1;
  const scaled = (n: string) => round(Number(n) * factor);
  const printed: Result["range"] | null = spread
    ? [scaled(spread[1]!), scaled(spread[2]!)]
    : bound && bound[2] !== value[0]
      ? bound[1] === ">" || bound[1] === "≥"
        ? [scaled(bound[2]!), null]
        : [null, scaled(bound[2]!)]
      : null;
  return { key: test.key, value: scaled(value[0]), unit: test.unit, range: printed ?? test.usual, printed: !!printed, unsure: !unit, line: line.trim() };
}

export const readLabs = (report: string): Result[] => report.split("\n").flatMap((line) => readLine(line) ?? []);

export const flag = ({ value, range: [low, high] }: Result) => (low !== null && value < low ? "low" : high !== null && value > high ? "high" : "normal");
