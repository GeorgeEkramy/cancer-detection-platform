import { expect, it } from "vitest";
import { CASES, matched } from "../lib/patient/cases";
import { findMeasurements } from "../lib/patient/measurements";
import { assess, problems, type Visit } from "../lib/patient/recist";
import { tumoursIn } from "../lib/patient/tumours";

/** The visits as the response table would judge them for a case. */
function judged(id: string) {
  const demo = CASES.find((c) => c.id === id)!;
  const { chosen, nodes, fresh, organs } = matched(demo);
  return demo.visits.flatMap(({ date, text }, i): Visit[] => {
    const sizes = findMeasurements(text);
    if (demo.visits[i]!.targets) expect(sizes.length, `${id} visit ${i + 1}`).toBe(demo.visits[i]!.targets!.length);
    const lesions = sizes.flatMap(({ sides }, j) => {
      const lesion = chosen[`${i + 1}:${j}`];
      return lesion
        ? [{ id: lesion, node: !!nodes[lesion], mm: nodes[lesion] ? sides.at(-1)! : sides[0]!, ...(organs[lesion] ? { organ: organs[lesion] } : {}) }]
        : [];
    });
    return sizes.length ? [{ date, lesions, newLesions: fresh[i + 1] }] : [];
  });
}

it.each([
  ["lung", ["baseline", "partial"]],
  ["breast", ["baseline", "partial"]],
  ["colon", ["baseline", "partial", "progression"]],
])("the made-up %s patient shows what it says it shows", (id, responses) => {
  const visits = judged(id);
  expect(assess(visits).map((a) => a.response)).toEqual(responses);
  expect(problems(visits[0]!)).toEqual([]);
});

it("has one tumour in each case but the one about two", () => {
  const tumours = (id: string) => tumoursIn(CASES.find((c) => c.id === id)!.visits.map((v) => v.text)).map((t) => t.site);
  expect(tumours("two")).toEqual(["Breast", "Colon or rectum"]);
  for (const id of ["lung", "breast", "colon"]) expect(tumours(id), id).toHaveLength(1);
});
