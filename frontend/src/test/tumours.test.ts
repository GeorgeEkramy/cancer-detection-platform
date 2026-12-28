import { describe, expect, it } from "vitest";
import { factsOf, tumoursIn } from "../lib/patient/tumours";

const breast = "Core biopsy of the left breast: invasive ductal carcinoma, grade 2. ER positive, HER2 negative.";
const colon = "Sigmoid colon biopsy: moderately differentiated adenocarcinoma, pT3 N1.";
const liver = "Liver biopsy: metastatic adenocarcinoma, consistent with a bowel primary.";
const sites = (texts: string[]) => tumoursIn(texts).map((t) => t.site);

describe("several tumours", () => {
  it("keeps two cancers apart, each with its own facts", () => {
    const [first, second] = tumoursIn([breast, colon]);
    expect([first!.site, second!.site]).toEqual(["Breast", "Colon or rectum"]);
    expect(first!.reports.map((r) => r.grade?.value)).toEqual(["G2"]);
    expect(second!.reports.map((r) => r.t?.value)).toEqual(["T3"]);
    expect(first!.reports.some((r) => r.t)).toBe(false); // the colon's T never lands on the breast tumour
  });

  it("does not count spread as a new cancer, and does not guess where it belongs", () => {
    expect(sites([colon, liver])).toEqual(["Colon or rectum"]);
    expect(sites([breast, colon, liver])).toEqual(["Breast", "Colon or rectum", null]);
  });

  it("is one tumour when follow-up papers name no organ or the same one", () => {
    expect(sites([breast, "Follow-up: invasive ductal carcinoma, grade 2, margins clear."])).toEqual(["Breast"]);
    expect(sites([colon, "Resection specimen: adenocarcinoma, no lymph node metastasis."])).toEqual(["Colon or rectum"]);
    expect(sites(["Blood results only."])).toEqual([]);
  });

  it("reads the organ from the sentence, not only from the kind of tumour", () => {
    expect(sites(["Pancreas, resection: infiltrating ductal adenocarcinoma."])).toEqual(["Pancreas"]);
    expect(sites(["Invasive lobular carcinoma, grade 1."])).toEqual(["Breast"]);
    // Where it is, not what it has reached.
    expect(sites(["Adenocarcinoma of the pancreas invading the stomach."])).toEqual(["Pancreas"]);
    expect(sites(["Left breast: invasive ductal carcinoma with skin involvement."])).toEqual(["Breast"]);
  });
});

describe("what the papers agree on", () => {
  const facts = (texts: string[]) => Object.fromEntries(factsOf(tumoursIn(texts)[0]!.reports).map((f) => [f.label, f.values.map((v) => v.value)]));

  it("keeps every answer when reports differ, newest first", () => {
    const read = facts([breast, "Lumpectomy of the breast: invasive ductal carcinoma, grade 3, pT2 N0. ER positive, HER2 positive."]);
    expect(read.Grade).toEqual(["G3", "G2"]);
    expect(read.HER2).toEqual(["positive", "negative"]);
    expect(read.ER).toEqual(["positive"]); // said twice, listed once
  });

  it("lists the basics that no paper states", () => {
    const read = facts([breast]);
    expect(read.TNM).toEqual([]);
    expect(read.Stage).toEqual([]);
  });

  it("does not call a clinical and a pathological category, or a general and an exact type, a difference", () => {
    const read = facts(["Colon biopsy: adenocarcinoma, cT3 N1.", "Sigmoid colon resection: mucinous adenocarcinoma, pT2 N0."]);
    expect(read.TNM).toEqual(["T2 N0"]);
    expect(read["Tumour type"]).toEqual(["Mucinous adenocarcinoma"]);
  });
});
