import { describe, expect, it } from "vitest";
import { dateIn, readEvents } from "../lib/patient/events";
import { readPathology } from "../lib/patient/pathology";

const values = (report: string) => {
  const { markers, ...rest } = readPathology(report);
  return {
    ...Object.fromEntries(Object.entries(rest).flatMap(([key, finding]) => (finding ? [[key, finding.value]] : []))),
    ...Object.fromEntries(markers.map((m) => [m.name, m.value])),
  };
};

describe("reading a pathology report", () => {
  it("takes type, grade, stage, nodes, margins and markers from their words", () => {
    expect(
      values("Invasive ductal carcinoma, Nottingham grade 3. pT2 pN1a M0, AJCC stage IIB. Metastatic carcinoma in 2 of 14 lymph nodes. Surgical margins are negative. ER: positive (90%), PR negative, HER2 (3+), Ki-67 index 35%."),
    ).toEqual({ histology: "Invasive ductal carcinoma", grade: "G3", t: "T2", n: "N1a", m: "M0", stage: "IIB", nodes: "2/14", margins: "clear", ER: "positive", PR: "negative", HER2: "3+", "Ki-67": "35%" });
  });

  it("survives what scanning does to letters", () => {
    expect(values("Adenocarcinoma of the stomach (G3, pT3, pNO).")).toMatchObject({ grade: "G3", t: "T3", n: "N0" });
    expect(values("PRIMARY TUMOR (pT): pTlc. Regional lymph nodes (pN): pNla")).toMatchObject({ t: "T1c", n: "N1a" });
    expect(values("Pathological staging (pTNM): T 2c N0 Mx")).toMatchObject({ t: "T2c", n: "N0", m: "Mx" });
  });

  it("reads clinical categories when pathology gave none, and says they are clinical", () => {
    expect(values("Clinical stage: cT3 cN1 M0 before treatment.")).toMatchObject({ t: "cT3", n: "cN1", m: "M0" });
    expect(values("Staged as cT2aN0M0.")).toMatchObject({ t: "cT2a", n: "cN0" });
    expect(values("cT3 N1 at diagnosis; resection: ypT1 ypN0.")).toMatchObject({ t: "T1", n: "N0" });
    expect(values("Compared with the CT 2 months ago, CT N3 series.")).toEqual({});
  });

  it("does not take look-alikes for findings", () => {
    expect(values("Sections in cassette G1: one lymph node. The mutation is present in 3 of 15 slides.")).toEqual({});
    expect(values("Chronic hepatitis, grade 1, stage 3 fibrosis. No evidence of lymphoma. Pathology stage is only a component.")).toEqual({});
  });

  it("says where each value was read", () => {
    expect(readPathology("Microscopy: poorly differentiated squamous cell carcinoma.").grade!.from).toContain("poorly differentiated");
  });
});

describe("the timeline", () => {
  it("reads dates in the usual forms", () => {
    expect(["2026-03-09", "09/03/2026", "3/25/2026", "9 March 2026", "March 9th, 2026", "31/02/2026", "4.2 x 3.1 cm"].map(dateIn)).toEqual([
      "2026-03-09", "2026-03-09", "2026-03-25", "2026-03-09", "2026-03-09", null, null,
    ]);
  });

  it("orders events by their own date, or the visit's", () => {
    const events = readEvents([{ date: "2026-06-08", text: "CT chest and abdomen.\nCycle 4 given on 2026-05-25. Paclitaxel dose reduced by 20%.\nRight lobectomy on 2026-04-02." }]);
    expect(events.map((e) => [e.date, e.kind])).toEqual([["2026-04-02", "surgery"], ["2026-05-25", "drug"], ["2026-05-25", "dose"], ["2026-06-08", "scan"]]);
  });
});
