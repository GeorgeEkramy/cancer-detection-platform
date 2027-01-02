/**
 * Made-up patients for trying the patient file: written for this page, about nobody. Each already has its lesions
 * matched across visits, so that the response is there to see; `targets` gives a lesion number for each size found in
 * a visit's report, in the order the sizes are written ("" is not a target).
 */
import { msg } from "../../i18n";

export interface DemoCase {
  id: string;
  title: string;
  about: string;
  visits: { date: string; text: string; targets?: string[]; newLesions?: boolean }[];
  /** Target lesions that are lymph nodes, judged on their short side. */
  nodes?: string[];
  /** Where each target lesion is, by lesion number. */
  organs?: Record<string, string>;
}

export const CASES: DemoCase[] = [
  {
    id: "lung",
    title: msg("Lung cancer on chemotherapy"),
    about: msg("Shrinking on treatment: response, a tumour marker and a dose change."),
    nodes: ["2"],
    organs: { "1": msg("Lung"), "2": msg("Lymph node"), "3": msg("Liver") },
    visits: [
      {
        date: "2026-03-02",
        targets: ["1", "2", "3"],
        text: "CT chest and abdomen.\nMass in the right lower lobe measuring 4.2 x 3.1 cm.\nEnlarged subcarinal lymph node, short axis 2.1 cm.\nLiver lesion 18 mm.\nSlice thickness 1 mm.\nCore needle biopsy of the right lower lobe on 2026-03-09: invasive adenocarcinoma, moderately differentiated, pT2a N2 M0, stage IIIA. EGFR negative, ALK negative, PD-L1 positive.\nCarboplatin and paclitaxel, cycle 1 on 2026-03-23.\n\nLab results\nCEA 24.6 ng/mL (0 - 5)\nHaemoglobin 11.2 g/dL (12 - 16)\nWBC 6.8 10^9/L (4 - 11)\nPlatelets 310 10^9/L (150 - 450)\nCreatinine 0.9 mg/dL (0.6 - 1.3)",
      },
      {
        date: "2026-06-08",
        targets: ["1", "2", "3"],
        text: "CT chest and abdomen.\nRight lower lobe mass now 2.6 x 2.0 cm.\nSubcarinal node short axis 1.2 cm.\nLiver lesion 9 mm.\nCycle 4 given on 2026-05-25. Paclitaxel dose reduced by 20% for neuropathy.\n\nLab results\nCEA 8.1 ng/mL (0 - 5)\nHaemoglobin 11.9 g/dL (12 - 16)\nWBC 3.6 10^9/L (4 - 11)\nPlatelets 221 10^9/L (150 - 450)\nCreatinine 1.0 mg/dL (0.6 - 1.3)",
      },
    ],
  },
  {
    id: "breast",
    title: msg("Breast cancer treated before surgery"),
    about: msg("Receptor markers, a tumour that shrinks, falling white cells."),
    organs: { "1": msg("Breast") },
    visits: [
      {
        date: "2026-01-12",
        targets: ["1", ""],
        text: "Ultrasound of the left breast.\nIrregular hypoechoic mass at 2 o'clock measuring 28 x 21 mm.\nLeft axillary lymph node, short axis 12 mm.\nCore needle biopsy of the left breast on 2026-01-15: invasive ductal carcinoma, grade 3. ER negative, PR negative, HER2 positive, Ki-67 40%. cT2 N1 M0, stage IIB.\nDocetaxel, trastuzumab and pertuzumab, cycle 1 on 2026-01-28.\n\nLab results\nCA 15-3 48 U/mL (0 - 30)\nHaemoglobin 12.6 g/dL (12 - 16)\nWBC 6.1 10^9/L (4 - 11)\nNeutrophils 3.9 10^9/L (1.5 - 7.5)\nPlatelets 265 10^9/L (150 - 450)",
      },
      {
        date: "2026-05-18",
        targets: ["1", ""],
        text: "Ultrasound of the left breast.\nMass now 9 x 7 mm.\nAxillary node short axis 6 mm.\nCycle 6 given on 2026-05-12.\n\nLab results\nCA 15-3 27 U/mL (0 - 30)\nHaemoglobin 10.9 g/dL (12 - 16)\nWBC 3.2 10^9/L (4 - 11)\nNeutrophils 1.2 10^9/L (1.5 - 7.5)\nPlatelets 198 10^9/L (150 - 450)",
      },
      {
        date: "2026-06-22",
        text: "Left breast lumpectomy and sentinel lymph node biopsy on 2026-06-22.\nPathology of the left breast: no residual invasive carcinoma. 0 of 3 lymph nodes involved. Margins clear. ypT0 ypN0.\nRadiotherapy 40 Gy in 15 fractions from 2026-07-20.",
      },
    ],
  },
  {
    id: "colon",
    title: msg("Colon cancer that has spread to the liver"),
    about: msg("A response, then progression with a new lesion and a rising marker."),
    organs: { "1": msg("Liver"), "2": msg("Liver") },
    visits: [
      {
        date: "2026-02-03",
        targets: ["1", "2"],
        text: "CT chest, abdomen and pelvis.\nLiver lesion in segment 6 measuring 34 mm.\nLiver lesion in segment 4 measuring 22 mm.\nSigmoid colon biopsy on 2026-02-10: moderately differentiated adenocarcinoma, KRAS positive, MSI stable. cT3 N1 M1a, stage IVA.\nFOLFOX, cycle 1 on 2026-02-24.\n\nLab results\nCEA 86 ng/mL (0 - 5)\nCA 19-9 74 U/mL (0 - 37)\nHaemoglobin 10.4 g/dL (12 - 16)\nWBC 8.2 10^9/L (4 - 11)\nPlatelets 402 10^9/L (150 - 450)\nAlkaline phosphatase 188 U/L (44 - 147)",
      },
      {
        date: "2026-05-11",
        targets: ["1", "2"],
        text: "CT chest, abdomen and pelvis.\nSegment 6 liver lesion now 21 mm.\nSegment 4 liver lesion now 13 mm.\nCycle 6 given on 2026-05-05. Oxaliplatin dose reduced for neuropathy.\n\nLab results\nCEA 31 ng/mL (0 - 5)\nCA 19-9 40 U/mL (0 - 37)\nHaemoglobin 11.3 g/dL (12 - 16)\nWBC 4.4 10^9/L (4 - 11)\nPlatelets 207 10^9/L (150 - 450)",
      },
      {
        date: "2026-08-17",
        targets: ["1", "2", ""],
        newLesions: true,
        text: "CT chest, abdomen and pelvis.\nSegment 6 liver lesion 33 mm.\nSegment 4 liver lesion 19 mm.\nNew nodule in the right lung measuring 12 mm.\nBevacizumab and FOLFIRI, cycle 1 on 2026-08-31.\n\nLab results\nCEA 102 ng/mL (0 - 5)\nCA 19-9 88 U/mL (0 - 37)\nHaemoglobin 10.8 g/dL (12 - 16)\nWBC 5.6 10^9/L (4 - 11)\nPlatelets 268 10^9/L (150 - 450)",
      },
    ],
  },
  {
    id: "two",
    title: msg("Two separate cancers"),
    about: msg("A breast cancer, and a year later a colon cancer, in one patient."),
    visits: [
      {
        date: "2025-09-08",
        text: "Mammography and ultrasound of the right breast.\nMass measuring 16 x 12 mm.\nCore biopsy of the right breast on 2025-09-12: invasive lobular carcinoma, grade 2. ER positive, PR positive, HER2 negative.\nRight breast lumpectomy on 2025-10-06: pT1c pN0, margins clear.\nLetrozole from 2025-11-03.",
      },
      {
        date: "2026-10-05",
        text: "Colonoscopy.\nBiopsy on 2026-10-05: adenocarcinoma of the ascending colon, moderately differentiated, MSI high.\nRight hemicolectomy on 2026-10-28: pT3 pN0, 0 of 18 lymph nodes involved, margins clear.\n\nLab results\nCEA 7.9 ng/mL (0 - 5)\nCA 15-3 22 U/mL (0 - 30)\nHaemoglobin 9.6 g/dL (12 - 16)",
      },
    ],
  },
];

/** The matching a case starts with, keyed as the response table keys it: visit number, then place in the report. */
export const matched = ({ visits, nodes = [], organs = {} }: DemoCase) => ({
  chosen: Object.fromEntries(visits.flatMap((v, i) => (v.targets ?? []).flatMap((lesion, j) => (lesion ? [[`${i + 1}:${j}`, lesion]] : [])))),
  nodes: Object.fromEntries(nodes.map((id) => [id, true])),
  fresh: Object.fromEntries(visits.flatMap((v, i) => (v.newLesions ? [[i + 1, true]] : []))),
  organs: { ...organs },
});
