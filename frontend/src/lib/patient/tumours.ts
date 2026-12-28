/**
 * Which tumour each report is about. A patient can have more than one cancer, and a brief that takes the newest
 * value of every field would then mix them: one tumour's grade beside another's type. Reports are grouped by the
 * organ the tumour is in, read from the report by fixed rules.
 */
import { msg } from "../../i18n";
import { type Finding, type Pathology, readPathology } from "./pathology";

// The organ a report names. Lymph nodes are left out: tumours spread there, they are not where these start.
const ORGANS: [string, RegExp][] = [
  [msg("Breast"), /\b(?:breasts?|mammary)\b/i],
  [msg("Lung"), /\b(?:lungs?|pulmonary|bronch\w+|(?:upper|middle|lower) lobe)\b/i],
  [msg("Colon or rectum"), /\b(?:colon\w*|colorectal|sigmoid|ca?ecum|rect(?:um|al))\b/i],
  [msg("Stomach"), /\b(?:stomach|gastric)\b/i],
  [msg("Oesophagus"), /\bo?esophag\w+/i],
  [msg("Pancreas"), /\bpancrea\w+/i],
  [msg("Liver"), /\b(?:liver|hepatic)\b/i],
  [msg("Bile ducts"), /\bbile ducts?\b|\bbiliary\b/i],
  [msg("Gallbladder"), /\bgall ?bladder\b/i],
  [msg("Kidney"), /\b(?:kidneys?|renal)\b/i],
  [msg("Urinary bladder"), /\b(?:urinary bladder|(?<!gall ?)bladder)\b/i],
  [msg("Prostate"), /\bprostat\w+/i],
  [msg("Testis"), /\btest(?:is|es|icular)\b/i],
  [msg("Ovary"), /\bovar\w+/i],
  [msg("Womb"), /\b(?:uter\w+|endometri(?:um|al)\b)/i],
  [msg("Cervix"), /\b(?:cervix|cervical (?:canal|biopsy|cone)|ectocervi\w+|endocervi\w+)\b/i],
  [msg("Thyroid"), /\bthyroid\b/i],
  [msg("Adrenal gland"), /\badrenal\b/i],
  [msg("Brain"), /\b(?:brain|cerebr\w+|frontal lobe|temporal lobe|parietal lobe|occipital lobe)\b/i],
  [msg("Eye"), /\b(?:eye|uvea\w*|choroid\w*)\b/i],
  [msg("Skin"), /\b(?:skin|cutaneous)\b/i],
  [msg("Head and neck"), /\b(?:tongue|laryn\w+|pharyn\w+|tonsil\w*|oral cavity)\b/i],
  [msg("Thymus"), /\bthym(?:us|ic)\b/i],
  [msg("Lung lining (pleura)"), /\bpleura\w*/i],
  [msg("Bone"), /\b(?:bone(?! marrow)|femur|tibia|humerus)\b/i],
  [msg("Soft tissue"), /\bsoft tissue\b/i],
];

// The organ a kind of tumour is from when its sentence names none.
const FROM_KIND: Record<string, string> = {
  "Invasive ductal carcinoma": "Breast",
  "Invasive lobular carcinoma": "Breast",
  "Ductal carcinoma in situ": "Breast",
  "Clear cell renal cell carcinoma": "Kidney",
  "Papillary renal cell carcinoma": "Kidney",
  "Chromophobe renal cell carcinoma": "Kidney",
  "Renal cell carcinoma": "Kidney",
  "Papillary thyroid carcinoma": "Thyroid",
  "Hepatocellular carcinoma": "Liver",
  Cholangiocarcinoma: "Bile ducts",
  "Urothelial carcinoma": "Urinary bladder",
  Glioblastoma: "Brain",
  Oligodendroglioma: "Brain",
  Astrocytoma: "Brain",
  Mesothelioma: "Lung lining (pleura)",
  Thymoma: "Thymus",
  Seminoma: "Testis",
  "Acinar adenocarcinoma of the prostate": "Prostate",
  "Adrenocortical carcinoma": "Adrenal gland",
  Melanoma: "Skin",
};

/** The tumour found here came from somewhere else: it is not a new cancer of this organ. */
const SPREAD = /\bmetastatic\b|\bmetasta(?:sis|ses) (?:of|from)\b|\bsecondary (?:deposit|tumou?r|carcinoma)|\bconsistent with (?:a )?metasta/i;
const NOT_SPREAD = /\b(?:no|not|without|negative for|free of)\b[^.;]{0,30}metasta/i;

/** The sentence around a place in the report, and where the place is within it. */
function sentence(text: string, at: number): [string, number] {
  const ends = [...text.matchAll(/[.!?;](?=\s|$)/g)].map((m) => m.index);
  const start = (ends.findLast((end) => end < at) ?? -1) + 1;
  return [text.slice(start, ends.find((end) => end >= at) ?? text.length), at - start];
}

/** The organ the sentence gives the tumour: "of the pancreas" after its name, or else the last one named before it. */
function organIn(near: string, at: number): string | undefined {
  const named = ORGANS.flatMap(([organ, pattern]) => [...near.matchAll(new RegExp(pattern, "gi"))].map((m) => ({ organ, at: m.index }))).sort((a, b) => a.at - b.at);
  const after = named.filter((m) => m.at >= at);
  const of = after.find((m) => /\b(?:of|in) (?:the )?(?:[\w-]+ ){0,2}$/i.test(near.slice(at, m.at)));
  return (of ?? named.findLast((m) => m.at < at) ?? after[0])?.organ;
}

function placed(report: string, said: Pathology): { site: string | null; spread: boolean } {
  if (!said.histology) return { site: null, spread: false };
  const text = report.replace(/\s+/g, " ");
  const [near, at] = sentence(text, said.histology.at);
  const spread = SPREAD.test(near) && !NOT_SPREAD.test(near);
  const named = organIn(near, at) ?? FROM_KIND[said.histology.value];
  if (named) return { site: named, spread };
  const anywhere = ORGANS.filter(([, pattern]) => pattern.test(text));
  return { site: anywhere.length === 1 ? anywhere[0]![0] : null, spread };
}

export interface Tumour {
  site: string | null; // an organ's English name, shown translated
  reports: Pathology[]; // oldest first
}

const says = (p: Pathology) => Boolean(p.histology || p.grade || p.t || p.n || p.m || p.stage || p.nodes || p.margins || p.markers.length);

/**
 * The reports, oldest first, grouped by tumour. With one organ or none named there is one group, as before.
 * With several, a report joins the organ it names; one that names none, or says the tumour is metastatic, is
 * listed apart rather than guessed at.
 */
export function tumoursIn(texts: string[]): Tumour[] {
  const read = texts.map((text) => {
    const said = readPathology(text);
    return { said, ...placed(text, said) };
  });
  const useful = read.filter((r) => says(r.said));
  if (!useful.length) return [];
  const sites = [...new Set(useful.flatMap((r) => (r.site && !r.spread ? [r.site] : [])))];
  if (sites.length <= 1) return [{ site: sites[0] ?? null, reports: useful.map((r) => r.said) }];
  const groups: Tumour[] = sites.map((site) => ({ site, reports: [] }));
  const apart: Pathology[] = [];
  for (const { said, site, spread } of useful) {
    const group = spread ? undefined : groups.find((g) => g.site === site);
    (group?.reports ?? apart).push(said);
  }
  return apart.length ? [...groups, { site: null, reports: apart }] : groups;
}

// What the registry calls a tumour of an organ, where "<organ> cancer" would not say it.
const CONDITIONS: Record<string, string> = {
  "Colon or rectum": "Colorectal cancer",
  Womb: "Uterine cancer",
  "Bile ducts": "Bile duct cancer",
  "Urinary bladder": "Bladder cancer",
  "Lung lining (pleura)": "Mesothelioma",
  "Soft tissue": "Soft tissue sarcoma",
  Brain: "Brain tumor",
};
// Markers trials are often limited to, the most limiting first.
const SEARCHED = ["HER2", "EGFR", "ALK", "KRAS", "BRAF", "IDH1", "PD-L1", "ER", "PR"];

/**
 * A ClinicalTrials.gov search for recruiting studies, for the person to open. Only the tumour's organ and one
 * marker that was found go in the address: nothing that could point to the patient.
 */
export function trialsSearch({ site, reports }: Tumour): string | null {
  if (!site) return null; // "adenocarcinoma" alone would list trials for half the organs there are
  const condition = CONDITIONS[site] ?? `${site} cancer`;
  const latest = new Map(reports.flatMap((r) => r.markers).map((m) => [m.name, m.value]));
  const marker = SEARCHED.find((name) => /^(positive|amplified|mutated|mutation|detected|3\+)$/.test(latest.get(name) ?? ""));
  const query = new URLSearchParams({ cond: condition, ...(marker && { term: marker }), aggFilters: "status:rec" });
  return `https://clinicaltrials.gov/search?${query}`;
}

export interface Fact {
  label: string; // English: shown translated
  /** Each thing the papers say, newest first: the first is shown, any other means they differ. None: not found. */
  values: Finding[];
}

// "Adenocarcinoma" beside "endometrioid adenocarcinoma" is less exact, not a different answer.
const GENERAL = new Set(["Adenocarcinoma", "Renal cell carcinoma", "Sarcoma"]);

/** Each value once, newest first: later papers correct earlier ones. */
function said(findings: (Finding | null | undefined)[]): Finding[] {
  const newestFirst = findings.flatMap((f) => f ?? []).reverse();
  return newestFirst.filter((f, i) => newestFirst.findIndex((g) => g.value === f.value) === i);
}

/** A clinical category ("cT3") and a pathological one are expected to differ, so only one kind is compared. */
const oneKind = (values: Finding[]) => values.filter((f) => f.value.startsWith("c") === values[0]!.value.startsWith("c"));

/** What one tumour's papers say. The four that every tumour is described by are listed even when missing. */
export function factsOf(reports: Pathology[]): Fact[] {
  const field = (key: keyof Omit<Pathology, "markers">) => said(reports.map((p) => p[key]));
  const types = field("histology");
  const exact = types.filter((f) => !GENERAL.has(f.value));
  const letters = (["t", "n", "m"] as const).map((key) => oneKind(field(key)));
  const shown = letters.flatMap((values) => values[0] ?? []);
  const tnm = shown.length ? [{ ...shown[0]!, value: shown.map((f) => f.value).join(" ") }, ...letters.flatMap((values) => values.slice(1))] : [];
  const markers = new Set(reports.flatMap((p) => p.markers.map((m) => m.name)));
  const rest: Fact[] = [
    { label: msg("Lymph nodes with cancer"), values: field("nodes") },
    { label: msg("Margins"), values: field("margins") },
    ...[...markers].map((name) => ({ label: name, values: said(reports.map((p) => p.markers.find((m) => m.name === name))) })),
  ];
  return [
    { label: msg("Tumour type"), values: exact.length ? exact : types },
    { label: msg("Grade"), values: field("grade") },
    { label: "TNM", values: tnm },
    { label: msg("Stage"), values: field("stage") },
    ...rest.filter((fact) => fact.values.length),
  ];
}
