/** The shapes the server answers with. */
export type Role = "admin" | "member";

export interface Session {
  access_token: string;
  username: string;
  role: Role;
  /** Sent once, when an account is made or its password reset. */
  recovery_code?: string | null;
}

export interface UserAccount {
  id: number;
  username: string;
  role: Role;
  active: boolean;
}

export interface AuditEvent {
  at: string;
  actor: string;
  action: string;
  detail: string;
  ip: string;
}

export interface Lesion {
  /** Longest diameter and the longest one across it, in the picture's own pixels. */
  long: number;
  short: number;
  ends: [number, number][];
  /** Taller than it is wide, as the picture was taken. */
  tall?: boolean;
}

export interface Analysis {
  /** Why a picture was refused, when it is not its kind. */
  reason?: "blurred" | null;
  /** One of the check's answers, "unsure", or "other_kind" for the wrong sort of picture. */
  answer: string;
  /** Of anything but the harmless answer. */
  probability: number | null;
  probabilities: Record<string, number> | null;
  lesion: Lesion | null;
  outline: string | null;
  heat: string | null;
  width: number;
  height: number;
  /** This result, signed by the server: what is sent to keep it. Absent for a refused picture. */
  receipt?: string;
  /** For a refused picture: the check that does recognise it. */
  looks_like?: string | null;
}

export interface Outlook {
  years: number[];
  /** One per year, with the range 95% of refits fell in. */
  survival: number[];
  low: number[];
  high: number[];
  /** Month by month from diagnosis. */
  curve: number[];
  /** Each answer's effect: a hazard ratio against the average patient with this cancer. */
  inputs: Record<string, number>;
  patients: number;
  events: number;
  concordance: number | null;
}
export type Outlooks = { OS: Outlook | null; PFI: Outlook | null };
export interface OutlookAbout {
  types: Record<string, string>;
  trained: string;
  results: Record<string, { patients: { train: number; test: number }; models: Record<string, { test: number }>; outside?: { patients: number; concordance: number } }>;
}

export interface Case {
  id: number;
  task: string;
  title: string;
  answer: string;
  probability: number;
  reading: string | null;
  outcome: string | null;
  created_at: string;
}
export interface CasePage {
  items: Case[];
  total: number;
}

export interface Tally {
  cases: number;
  right: number;
  unsure: number;
  missed: number;
  to_find: number;
}
export interface Agreement {
  with_outcome: number;
  model: Tally;
  reader: Tally;
}

export interface Cancer {
  name: string;
  group: string;
  note: string;
}

/** One study in the hospital's DICOMweb archive. */
export interface ArchiveStudy {
  study: string;
  patient_name: string;
  patient_id: string;
  /** As the archive writes it: YYYYMMDD, or empty. */
  study_date: string;
  description: string;
  modalities: string[];
  series_count: number | null;
  instances_count: number | null;
}
export interface ArchiveSeries {
  series: string;
  description: string;
  modality: string;
  number: number | null;
  instances_count: number | null;
}
export interface ArchiveInstance {
  instance: string;
  number: number | null;
}

export interface Measures {
  cases: number;
  malignant: number;
  auc: number;
  sensitivity_at_95_specificity: number;
  unsure: number;
  cancers_called_benign: number;
  accuracy_when_decided: number;
  dice: number | null;
  /** Only where there are more than two answers. */
  accuracy?: number;
  per_class?: Record<string, { cases: number; found: number }>;
}

/** A model as the server describes it: what it answers and how well it did. */
export interface ModelInfo {
  task: string;
  trained: string;
  classes: string[];
  /** Questions asked about the patient, for checks that use them. */
  answers?: { regions: string[]; symptoms: string[] };
  results: { test?: Measures; outside?: Measures };
}
export type Models = Record<string, ModelInfo>;
