/** The words for what each check can answer. The lists themselves are the ones the models are trained with. */
import tasks from "../../../ml/earlylight_ml/tasks.json";
import { msg } from "../i18n";

export type Task = keyof typeof tasks;
export const TASKS = Object.keys(tasks) as Task[];

/** The answers of a check, the harmless one first. */
export const classesOf = (task: string): string[] => tasks[task as Task]?.classes ?? [];

/**
 * Everything that has to be said about a check: its name, what a good picture is, what the probability is of, what a
 * harmless answer does not rule out, and why a picture is refused. A new check is one entry; a test fails until it has one.
 */
export const CHECK_WORDS: Record<string, Record<"name" | "picture" | "of" | "limit" | "wrong", string>> = {
  breast: {
    name: msg("Breast ultrasound"),
    picture: msg("Ultrasound: the grey-scale picture of one lesion."),
    of: msg("Probability of malignancy: {chance}"),
    limit: msg("A benign answer is no reason to skip follow-up or a biopsy that is otherwise indicated. Among lesions rated BI-RADS 3, it called 2 of 7 cancers benign."),
    wrong: msg("This does not look like a breast ultrasound picture, so no answer is given."),
  },
  thyroid: {
    name: msg("Thyroid ultrasound"),
    picture: msg("Ultrasound: the grey-scale picture of one thyroid nodule."),
    of: msg("Probability of malignancy: {chance}"),
    limit: msg("A benign answer is no reason to skip a biopsy that the nodule's size or features call for."),
    wrong: msg("This does not look like a thyroid ultrasound picture, so no answer is given."),
  },
  mammogram: {
    name: msg("Mammogram"),
    picture: msg("Mammogram: one view of one breast, CC or MLO."),
    of: msg("Probability of malignancy: {chance}"),
    limit: msg("A benign answer does not rule out cancer: dense breasts hide tumours, and a screening reading needs both views of both breasts."),
    wrong: msg("This does not look like a mammogram, so no answer is given."),
  },
  brain: {
    name: msg("Brain MRI"),
    picture: msg("MRI: one slice."),
    of: msg("Probability of a tumour: {chance}"),
    limit: msg("One slice without a tumour does not rule one out elsewhere in the brain. The model only knows glioma, meningioma and pituitary tumours."),
    wrong: msg("This does not look like a brain MRI slice, so no answer is given."),
  },
  skin: {
    name: msg("Skin spot photo"),
    picture: msg("Skin: one spot, close up, sharp and in good light. Dermoscope pictures are not read."),
    of: msg("Probability of cancer or precancer: {chance}"),
    limit: msg("A benign answer does not rule out cancer. A spot that grows, bleeds, changes or does not heal needs a doctor to look at it."),
    wrong: msg("This does not look like a photograph of a skin spot, so no answer is given."),
  },
  dermoscopy: {
    name: msg("Dermoscope picture"),
    picture: msg("Dermoscope: one spot seen through a dermoscope, not a phone photo."),
    of: msg("Probability of cancer or precancer: {chance}"),
    limit: msg("A benign answer does not rule out cancer. A spot that grows, bleeds, changes or does not heal needs a doctor to look at it."),
    wrong: msg("This does not look like a dermoscope picture, so no answer is given."),
  },
  colon: {
    name: msg("Colon tissue slide"),
    picture: msg("Tissue: one stained (H&E) tile about 0.07 mm across (150 pixels at 20× magnification)."),
    of: msg("Probability of tumour tissue: {chance}"),
    limit: msg("A tile without tumour says nothing about the rest of the slide."),
    wrong: msg("This does not look like a stained tissue tile, so no answer is given."),
  },
  lymph: {
    name: msg("Lymph node tissue"),
    picture: msg("Lymph node: one stained (H&E) tile about 0.09 mm across (96 pixels at 10× magnification)."),
    of: msg("Probability of tumour tissue: {chance}"),
    limit: msg("A tile without tumour says nothing about the rest of the node. A small deposit elsewhere on the slide is easily missed."),
    wrong: msg("This does not look like a stained tissue tile, so no answer is given."),
  },
  cervix: {
    name: msg("Cervix smear"),
    picture: msg("Smear: one field of a liquid-based cytology slide."),
    of: msg("Probability of cancer or precancer: {chance}"),
    limit: msg("A normal answer does not replace reading the whole slide."),
    wrong: msg("This does not look like a cervix smear, so no answer is given."),
  },
  mouth: {
    name: msg("Mouth tissue slide"),
    picture: msg("Mouth tissue: one stained (H&E) field from a microscope slide, not a photograph of the mouth."),
    of: msg("Probability of carcinoma: {chance}"),
    limit: msg("No carcinoma does not mean healthy: a warning sign such as dysplasia counts as no carcinoma here."),
    wrong: msg("This does not look like a stained tissue tile, so no answer is given."),
  },
};
export const CHECKS: Record<string, string> = Object.fromEntries(Object.entries(CHECK_WORDS).map(([task, words]) => [task, words.name]));

/** Checks taken out of the app, and why: the About page says so, and saved answers are marked. */
export const WITHDRAWN: Record<string, string> = {
  brain: msg("Withdrawn on 1 January 2027. On scans from hospitals it had never seen, it gave no answer for 34 of 44 gliomas and 65 of 68 pituitary tumours. It returns only when a version passes on patients it never learnt from."),
};

export const ANSWERS: Record<string, string> = {
  benign: msg("Benign"),
  normal: msg("Normal"),
  tumor: msg("Tumour seen"),
  malignant: msg("Malignant"),
  precancer: msg("Precancer"),
  melanoma: msg("Melanoma"),
  basal_cell: msg("Basal cell carcinoma"),
  squamous_cell: msg("Squamous cell carcinoma"),
  abnormal: msg("Abnormal cells seen"),
  no_tumor: msg("No tumour seen"),
  glioma: msg("Glioma"),
  meningioma: msg("Meningioma"),
  pituitary: msg("Pituitary tumour"),
  carcinoma: msg("Carcinoma"),
  no_carcinoma: msg("No carcinoma seen"),
  unsure: msg("Not sure"),
};

export const toneOf = (task: string, answer: string) =>
  answer === classesOf(task)[0] ? "ok" : answer === "unsure" || answer === "other_kind" ? "warn" : "danger";

/** Where a skin spot is, and what the patient has noticed about it: the questions the skin model was taught. */
export const REGIONS: Record<string, string> = {
  ABDOMEN: msg("Abdomen"),
  ARM: msg("Upper arm"),
  BACK: msg("Back"),
  CHEST: msg("Chest"),
  EAR: msg("Ear"),
  FACE: msg("Face"),
  FOOT: msg("Foot"),
  FOREARM: msg("Forearm"),
  HAND: msg("Hand"),
  LIP: msg("Lip"),
  NECK: msg("Neck"),
  NOSE: msg("Nose"),
  SCALP: msg("Scalp"),
  THIGH: msg("Thigh"),
};
export const SYMPTOMS: Record<string, string> = {
  itch: msg("It itches"),
  grew: msg("It has grown"),
  hurt: msg("It hurts"),
  changed: msg("Its look has changed"),
  bleed: msg("It bleeds"),
  elevation: msg("It is raised"),
};

/** The cancers the survival records cover, by their TCGA codes. */
export const CANCER_TYPES: Record<string, string> = {
  ACC: msg("Adrenocortical carcinoma"),
  BLCA: msg("Bladder cancer (urothelial)"),
  BRCA: msg("Breast cancer (invasive)"),
  CESC: msg("Cervical cancer"),
  CHOL: msg("Bile duct cancer (cholangiocarcinoma)"),
  COAD: msg("Colon cancer (adenocarcinoma)"),
  DLBC: msg("Diffuse large B-cell lymphoma"),
  ESCA: msg("Oesophageal cancer"),
  GBM: msg("Glioblastoma"),
  HNSC: msg("Head and neck cancer (squamous cell)"),
  KICH: msg("Kidney cancer (chromophobe)"),
  KIRC: msg("Kidney cancer (clear cell)"),
  KIRP: msg("Kidney cancer (papillary)"),
  LAML: msg("Acute myeloid leukaemia"),
  LGG: msg("Lower-grade glioma"),
  LIHC: msg("Liver cancer (hepatocellular)"),
  LUAD: msg("Lung adenocarcinoma"),
  LUSC: msg("Lung cancer (squamous cell)"),
  MESO: msg("Mesothelioma"),
  OV: msg("Ovarian cancer (serous)"),
  PAAD: msg("Pancreatic cancer"),
  PCPG: msg("Pheochromocytoma and paraganglioma"),
  PRAD: msg("Prostate cancer"),
  READ: msg("Rectal cancer"),
  SARC: msg("Sarcoma"),
  SKCM: msg("Melanoma of the skin"),
  STAD: msg("Stomach cancer"),
  TGCT: msg("Testicular germ cell cancer"),
  THCA: msg("Thyroid cancer"),
  THYM: msg("Thymoma"),
  UCEC: msg("Endometrial (womb lining) cancer"),
  UCS: msg("Uterine carcinosarcoma"),
  UVM: msg("Melanoma of the eye"),
};
