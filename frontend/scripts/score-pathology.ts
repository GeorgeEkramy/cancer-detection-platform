/**
 * Score the report reader against TCGA's registry. Node runs this file as it is:
 *
 *   python -m earlylight_ml.pathology_set --data DIR --out cases.jsonl
 *   node scripts/score-pathology.ts cases.jsonl held          (add a field name, such as "grade", to see misses)
 */
import { createReadStream } from "node:fs";
import { createInterface } from "node:readline";
import { readPathology } from "../src/lib/patient/pathology.ts";

const [file, side = "held", show] = process.argv.slice(2);
const FIELDS = ["t", "n", "stage", "grade"] as const;
/** The registry's grain: the main T or N number, the main stage numeral, the grade. */
const main = { t: (v: string) => v.replace(/^c/, "")[1]!, n: (v: string) => v.replace(/^c/, "")[1]!, stage: (v: string) => v.replace(/[ABC]\d?$/, ""), grade: (v: string) => v };

const tally = Object.fromEntries(FIELDS.map((f) => [f, { known: 0, read: 0, right: 0, close: 0 }]));
let reports = 0;
let shown = 0;
for await (const line of createInterface({ input: createReadStream(file!, "utf-8") })) {
  const one = JSON.parse(line) as { side: string; text: string; truth: Record<string, string> };
  if (one.side !== side) continue;
  reports += 1;
  const said = readPathology(one.text);
  for (const field of FIELDS) {
    const truth = one.truth[field];
    if (!truth) continue;
    const count = tally[field]!;
    count.known += 1;
    const finding = said[field];
    if (!finding) continue;
    const value = main[field](finding.value);
    if (!/^([0-4]|G[1-4]|I{1,3}|IV)$/.test(value)) continue; // "TX" and the like: no claim made
    count.read += 1;
    if (value === truth) count.right += 1;
    else if (show === field && shown < 25) {
      shown += 1;
      console.log(`registry ${truth}, read ${value}: …${finding.from}…`);
    }
  }
}

console.log(`${reports} reports (${side})`);
for (const field of FIELDS) {
  const { known, read, right } = tally[field]!;
  console.log(`${field.padEnd(6)} found in ${((read / known) * 100).toFixed(1)}% of the ${known} the registry records, and then agrees ${((right / read) * 100).toFixed(1)}%`);
}
