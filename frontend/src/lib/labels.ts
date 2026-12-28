/** The words for what each check can answer. The lists themselves are the ones the models are trained with. */
import tasks from "../../../ml/earlylight_ml/tasks.json";
import { msg } from "../i18n";

export type Task = keyof typeof tasks;
export const TASKS = Object.keys(tasks) as Task[];

/** The answers of a check, the harmless one first. */
export const classesOf = (task: string): string[] => tasks[task as Task]?.classes ?? [];

export const CHECKS: Record<string, string> = { breast: msg("Breast ultrasound"), brain: msg("Brain MRI"), skin: msg("Skin spot photo") };

export const ANSWERS: Record<string, string> = {
  benign: msg("Benign"),
  malignant: msg("Malignant"),
  precancer: msg("Precancer"),
  no_tumor: msg("No tumour seen"),
  glioma: msg("Glioma"),
  meningioma: msg("Meningioma"),
  pituitary: msg("Pituitary tumour"),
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
