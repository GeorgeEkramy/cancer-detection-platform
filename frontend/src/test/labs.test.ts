import { expect, it } from "vitest";
import { flag, readLabs } from "../lib/patient/labs";

const one = (line: string) => readLabs(line)[0]!;

it("brings different laboratories' units to one", () => {
  expect(one("Haemoglobin 115 g/L").value).toBe(11.5);
  expect(one("Creatinine 106 umol/L").value).toBe(1.199);
  expect(one("WBC 6,500 /uL").value).toBe(6.5);
  expect(one("Platelets 250 x10^3/uL").value).toBe(250);
  expect(one("AFP 10 IU/mL").value).toBe(12.1);
});

it("prefers the range the slip prints, converted with the value", () => {
  const hgb = one("Hemoglobin: 115 g/L (120 - 160)");
  expect([hgb.value, hgb.range, hgb.printed]).toEqual([11.5, [12, 16], true]);
  expect(flag(hgb)).toBe("low");
  const marker = one("CA 125   88 U/mL   < 35");
  expect([marker.value, marker.range, flag(marker)]).toEqual([88, [null, 35], "high"]);
});

it("reads the test name's own digits as part of the name", () => {
  expect(one("CA 19-9 : 12 U/mL")).toMatchObject({ key: "ca199", value: 12, printed: false, unsure: false });
});

it("reads Arabic lines and marks a value whose unit is missing", () => {
  expect(one("الهيموجلوبين ١٠٫٥ g/dL")).toMatchObject({ key: "hgb", value: 10.5 });
  expect(one("CEA 7.2")).toMatchObject({ value: 7.2, unsure: true });
});

it("skips lines it should not guess at", () => {
  expect(readLabs("Urine creatinine 90 mg/dL\nPatient age 54\nCalcium ionized 1.2 mmol/L\nCEA pending")).toEqual([]);
});
