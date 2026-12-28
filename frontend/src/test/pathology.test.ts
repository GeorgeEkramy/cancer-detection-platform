import { describe, expect, it } from "vitest";
import { readPathology } from "../lib/patient/pathology";

const values = (report: string) => {
  const said = readPathology(report);
  const { markers, ...rest } = said;
  return {
    ...Object.fromEntries(Object.entries(rest).flatMap(([field, finding]) => (finding ? [[field, finding.value]] : []))),
    ...Object.fromEntries(markers.map((m) => [m.name, m.value])),
  };
};

describe("a report in Arabic", () => {
  it("is read for type, grade, stage, nodes, margins and receptors", () => {
    const report =
      "التشخيص: سرطانة الأقنية الغازية في الثدي الأيسر، الدرجة ٢. pT2 N1 M0. المرحلة IIB. " +
      "العقد اللمفاوية: ٢ من ١٤. الحواف سليمة. مستقبلات الإستروجين إيجابية، مستقبلات البروجسترون سلبية.";
    expect(values(report)).toEqual({
      histology: "Invasive ductal carcinoma", grade: "G2", t: "T2", n: "N1", m: "M0", stage: "IIB",
      nodes: "2/14", margins: "clear", ER: "positive", PR: "negative",
    });
    expect(readPathology(report).histology!.from).toContain("سرطانة الأقنية الغازية");
  });

  it("reads words for differentiation and involved margins", () => {
    expect(values("سرطان غدي متوسط التمايز. حواف الاستئصال مصابة. المرحلة الثالثة.")).toEqual({
      histology: "Adenocarcinoma", grade: "G2", margins: "involved", stage: "III",
    });
  });

  it("does not take what was ruled out for a diagnosis", () => {
    expect(values("لا يوجد دليل على سرطان غدي.")).toEqual({});
    expect(values("الحواف غير مصابة.")).toEqual({ margins: "clear" });
  });
});

describe("a report in Spanish", () => {
  it("is read for type, grade, stage, nodes, margins and receptors", () => {
    const report =
      "Diagnóstico: carcinoma ductal infiltrante, grado histológico 3. pT1c N0. Estadio IA. " +
      "Ganglios linfáticos: 0 de 3. Márgenes libres. Receptores de estrógeno negativos, receptores de progesterona positivos.";
    expect(values(report)).toEqual({
      histology: "Invasive ductal carcinoma", grade: "G3", t: "T1c", n: "N0", stage: "IA",
      nodes: "0/3", margins: "clear", ER: "negative", PR: "positive",
    });
  });

  it("reads words for differentiation and keeps a denial a denial", () => {
    expect(values("Carcinoma escamoso bien diferenciado. Márgenes comprometidos.")).toEqual({
      histology: "Squamous cell carcinoma", grade: "G1", margins: "involved",
    });
    expect(values("No se observa linfoma. Negativo para adenocarcinoma.")).toEqual({});
    // "ganglio" inside "paraganglioma" is not a lymph node
    expect(values("Extra-adrenal paraganglioma: ganglia, 1 of 3.").nodes).toBeUndefined();
  });
});
