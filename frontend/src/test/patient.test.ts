import { describe, expect, it } from "vitest";
import { findMeasurements } from "../lib/patient/measurements";
import { readPathology } from "../lib/patient/pathology";
import { assess, problems, type Visit } from "../lib/patient/recist";
import { trialsSearch, tumoursIn } from "../lib/patient/tumours";

const visit = (date: string, sizes: number[], extra: Partial<Visit> = {}): Visit => ({
  date,
  lesions: sizes.map((mm, i) => ({ id: String(i), node: false, mm })),
  ...extra,
});
const responses = (visits: Visit[]) => assess(visits).map((a) => a.response);

describe("RECIST 1.1", () => {
  it("calls a 30% fall a partial response and less than that stable", () => {
    expect(responses([visit("2026-01", [40, 60]), visit("2026-03", [40, 40]), visit("2026-05", [30, 40])])).toEqual(["baseline", "stable", "partial"]);
  });

  it("measures progression from the smallest sum, needing both 20% and 5 mm", () => {
    const sizes = [[100], [40], [44], [48]];
    expect(responses(sizes.map((s, i) => visit(`2026-0${i + 1}`, s)))).toEqual(["baseline", "partial", "partial", "progression"]);
    expect(responses([visit("2026-01", [15]), visit("2026-02", [19])])).toEqual(["baseline", "stable"]); // 27% but 4 mm
  });

  it("lets a new lesion outweigh any shrinking", () => {
    expect(responses([visit("2026-01", [50]), visit("2026-02", [10], { newLesions: true })])).toEqual(["baseline", "progression"]);
  });

  it("calls it complete only when nodes are under 10 mm and nothing else is left", () => {
    const first: Visit = { date: "2026-01", lesions: [{ id: "liver", node: false, mm: 30 }, { id: "node", node: true, mm: 20 }] };
    const after = (others?: Visit["others"]): Visit => ({
      date: "2026-04",
      lesions: [{ id: "liver", node: false, mm: 0 }, { id: "node", node: true, mm: 8 }],
      ...(others && { others }),
    });
    expect(assess([first, after()])[1]!.response).toBe("complete");
    expect(assess([first, after("present")])[1]!.response).toBe("partial");
  });

  it("sorts visits by date and flags lesions too small to follow", () => {
    expect(assess([visit("2026-03", [10]), visit("2026-01", [30])]).map((a) => a.sum)).toEqual([30, 10]);
    expect(problems(visit("2026-01", [8, 12]))).toEqual([{ kind: "too-small", id: "0" }]);
  });

  it("allows two target lesions from one organ and flags a third, ignoring case and spacing", () => {
    const at = (id: string, mm: number, organ?: string): Visit["lesions"][number] => ({ id, node: false, mm, ...(organ === undefined ? {} : { organ }) });
    const two = visit("2026-01", [20, 18, 14], { lesions: [at("1", 20, "Liver"), at("2", 18, " liver "), at("3", 14, "Lung")] });
    expect(problems(two)).toEqual([]);
    const three = visit("2026-01", [20, 18, 16, 14, 12], {
      lesions: [at("1", 20, "Liver"), at("2", 18, " liver "), at("3", 16, "LIVER"), at("4", 14, "Lung"), at("5", 12)],
    });
    // No organ was given for the last one, so only the liver is counted.
    expect(problems(three)).toEqual([{ kind: "two-per-organ", organ: "Liver", count: 3 }]);
  });
});

describe("sizes in a report", () => {
  const sizes = (text: string) => findMeasurements(text).map((m) => m.sides);

  it("reads one, two and three sides, in mm or cm", () => {
    expect(sizes("Nodule of 8 mm. Mass 2.3 x 1.8 cm in the liver. Node 14 x 9 x 7mm.")).toEqual([[8], [23, 18], [14, 9, 7]]);
    expect(sizes("Lesion 1,5 cm × 12 mm.")).toEqual([[15, 12]]);
  });

  it("keeps the sentence that says what was measured", () => {
    const [found] = findMeasurements("No effusion. A 2.3 cm mass in the upper left lobe. Heart normal.");
    expect(found!.sentence).toBe("A 2.3 cm mass in the upper left lobe.");
  });

  it("reads Arabic reports and their digits", () => {
    expect(sizes("توجد كتلة في الكبد مقاسها ٢٫٥ سم.")).toEqual([[25]]);
  });

  it("leaves out scan settings, areas and bare numbers", () => {
    expect(sizes("Slice thickness 5 mm. Area 3 cm². Series 12, image 40.")).toEqual([]);
  });
});

it("quotes whole words of the report", () => {
  const report = "Core needle biopsy on 2026-03-09: invasive adenocarcinoma, moderately differentiated, pT2a N2 M0, stage IIIA.";
  const { histology, grade, stage } = readPathology(report);
  for (const { from } of [histology!, grade!, stage!]) {
    const at = report.indexOf(from);
    expect([report[at - 1] ?? " ", report[at + from.length] ?? " "]).toEqual([" ", " "]);
  }
});

describe("looking for trials", () => {
  const search = (report: string) => tumoursIn([report]).map(trialsSearch);

  it("asks the registry about the kind of tumour and the marker that limits trials most", () => {
    expect(search("Invasive ductal carcinoma of the breast. ER positive. HER2 (3+).")).toEqual([
      "https://clinicaltrials.gov/search?cond=Breast+cancer&term=HER2&aggFilters=status%3Arec",
    ]);
    expect(search("Adenocarcinoma of the sigmoid colon, pT3. KRAS wild type.")).toEqual([
      "https://clinicaltrials.gov/search?cond=Colorectal+cancer&aggFilters=status%3Arec",
    ]);
  });

  it("offers nothing when no tumour can be named", () => {
    expect(search("Invasive adenocarcinoma, grade 2.")).toEqual([null]);
  });
});
