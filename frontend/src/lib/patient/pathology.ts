/**
 * What a pathology report says about a tumour: type, grade, TNM, stage, lymph nodes, margins and markers.
 * Rules, not a model: every value can be traced to the words it came from, and a missing one stays missing.
 * English is measured on TCGA's scanned reports by scripts/score-pathology.ts. The Arabic and Spanish wording is
 * not measured: no labelled set of such reports is at hand.
 */

export interface Finding {
  value: string;
  /** The words of the report it was read from. */
  from: string;
  /** Where in the report (spaces collapsed) the words begin. */
  at: number;
}

export interface Pathology {
  histology: Finding | null;
  grade: Finding | null; // G1 to G4
  t: Finding | null; // "T3", "T2a"
  n: Finding | null;
  m: Finding | null;
  stage: Finding | null; // "IIIA"
  nodes: Finding | null; // "2 of 9"
  margins: Finding | null; // "clear" or "involved"
  markers: (Finding & { name: string })[];
}

/** The words around a match, for comparing with the paper: whole words, without going far for scripts with no spaces. */
const found = (text: string, match: RegExpMatchArray, value: string): Finding => {
  const start = match.index ?? 0;
  const end = start + match[0].length;
  let from = Math.max(0, start - 30);
  let to = Math.min(text.length, end + 20);
  while (from > 0 && start - from < 50 && /\S/.test(text[from - 1]!)) from -= 1;
  while (to < text.length && to - end < 40 && /\S/.test(text[to]!)) to += 1;
  return { value, from: text.slice(from, to).replace(/\s+/g, " ").trim(), at: start };
};

const ROMAN: Record<string, string> = { "1": "I", "2": "II", "3": "III", "4": "IV", الأولى: "I", الثانية: "II", الثالثة: "III", الرابعة: "IV" };
const rank = (value: string) => ["0", "I", "II", "III", "IV"].indexOf(value.replace(/[ABC]\d?$/, ""));
/** Scanners often read the zero in "pN0" as the letter O, and the one in "pT1" as an L or an I. */
const digit = (text: string) => text.replace(/^o$/i, "0").replace(/^[li]$/i, "1").toLowerCase();

const GAP = "[\\s.,;]{0,3}"; // between the letters of "T2, N0" or "T 2c. N X"
// How each letter is introduced in reports: "pT3", a run such as "T2N0M0", or a form's own label.
const BEFORE = {
  T: [
    "\\b[ycr]{0,2}p ?T",
    `\\bT ?(?=[0-4l][a-d]?${GAP}p?N[\\s-]{0,2}[0-3OoXxl])`,
    "(?:primary tumou?r|pathologic(?:al)? T|\\bT[\\s-]*(?:stage|category)|extent of invasion)\\s*(?:\\(p?T\\))?\\s*[:.,]?\\s*\\b[po]?T ?",
    "\\(T(?=[0-4][a-d]?\\))",
  ],
  N: [
    "\\b[ycr]{0,2}p ?N",
    `(?<=\\b(?:[ycr]{0,2}p)?T ?[0-4l][a-d]?${GAP}p?)N[\\s-]{0,2}`,
    "(?:pathologic(?:al)? N|\\bN[\\s-]*(?:stage|category)|regional lymph nodes?)\\s*(?:\\(p?N\\))?\\s*[:.,]?\\s*\\b[po]?N(?= ?[0-3x]) ?",
  ],
  M: ["\\b[ycr]{0,2}[pc] ?M", `(?<=(?:\\b|[0-4][a-d]?)[pc]?N ?[0-3OoXxl][a-c]?${GAP}p?)M`, "(?:clinical|pathologic(?:al)?) M\\.?\\s*[:.]?\\s*[po]?M"],
};
const RANGE = { T: "([0-4]|is|x|l)", N: "([0-3Ool]|x)", M: "([01Oo]|x)" };

// Clinical categories, "cT3N1". The small c is required, so that "CT 2 months ago" is not one.
const CLINICAL = {
  T: /(?<![A-Za-z])cT([0-4]|is|x)([a-d])?(?![0-9a-z])/g,
  N: /(?<=(?<![A-Za-z])c|(?<![A-Za-z])cT[0-4][a-d]? ?)N([0-3]|x)([a-c])?(?![0-9a-z])/g,
};

/** The highest category written, which is the one that counts when a report names several. */
function category(text: string, letter: "T" | "N" | "M"): Finding | null {
  const pattern = new RegExp(`(?:${BEFORE[letter].join("|")}) ?${RANGE[letter]}([a-d](?=[^a-z]|$|p?N[0-3x]|p?M[01x]))?(?![0-9a-z]*[0-9]?-)(?![0-9])`, "gi");
  // What pathology found wins; a clinical category is read only when there is none, and keeps its "c".
  return highest(text, pattern, letter) ?? (letter === "M" ? null : highest(text, CLINICAL[letter], `c${letter}`));
}

function highest(text: string, pattern: RegExp, prefix: string): Finding | null {
  let best: Finding | null = null;
  let height = -1;
  for (const match of text.matchAll(pattern)) {
    const number = digit(match[1]!);
    const value = `${prefix}${number}${(match[2] ?? "").toLowerCase()}`;
    const level = number === "x" ? 0 : number === "is" ? 0.5 : Number(number) + 1;
    if (level > height) [best, height] = [found(text, match, value), level];
  }
  return best;
}

/** Livers are staged and graded too, for scarring and inflammation: none of that is about a tumour. */
const NOT_A_TUMOUR = /(?:\b(?:fibrosis|fibrotic|hepatitis|steato\w*|cirrhosis|trichrome|dysplasia|intraepithelial|cirrosis|esteatosis|displasia)\b|تليف|التهاب الكبد)[^.:]{0,40}$/i;

function stage(text: string): Finding | null {
  const pattern = /(?:\bstage(?: group(?:ing)?)?|\bestadio|المرحلة|مرحلة)\s*(?:is\b|of\b)?\s*[:-]?\s*(IV|III|II|I|[1-4]|الأولى|الثانية|الثالثة|الرابعة)\s?([ABC])?([12])?(?![A-Za-z0-9.]\d|[A-Za-z0-9])/gi;
  let best: Finding | null = null;
  for (const match of text.matchAll(pattern)) {
    const before = text.slice(Math.max(0, match.index - 60), match.index);
    const after = text.slice(match.index + match[0].length, match.index + match[0].length + 12);
    // "stage 2 of 4", "stage 2-3", a form's "STAGE IV STATUS" and "no stage IV disease" state no stage.
    if (NOT_A_TUMOUR.test(before) || /\bno\s*$/i.test(before) || /^\s*(?:[-/]\s*\d|of \d|status)/i.test(after)) continue;
    const roman = ROMAN[match[1]!] ?? match[1]!.toUpperCase();
    const value = `${roman}${(match[2] ?? "").toUpperCase()}${match[3] ?? ""}`;
    if (!best || rank(value) > rank(best.value)) best = found(text, match, value);
  }
  return best;
}

const DIFFERENTIATED: [RegExp, string][] = [
  [/\bun ?differentiated\b|\bindiferenciado\b|غير متمايز/i, "G4"],
  [/\bpoorly[\s-]*differentiated\b|\bpoor differentiation\b|\bmoderately?[\s-]*(?:to|and|-|\/)[\s-]*poorly\b|\b(?:pobremente|poco) diferenciado\b|ضعيف(?:ة)? التمايز/i, "G3"],
  [/\bmoderately?[\s-]*differentiated\b|\bmoderate differentiation\b|\bwell[\s-]*(?:to|and|-|\/)[\s-]*moderately\b|\bmoderadamente diferenciado\b|متوسط(?:ة)? التمايز/i, "G2"],
  [/\bwell[\s-]*differentiated\b|\bbien diferenciado\b|(?:جيد|حسن)(?:ة)? التمايز/i, "G1"],
];
const NUMBER: Record<string, string> = { "1": "G1", "2": "G2", "3": "G3", "4": "G4", i: "G1", ii: "G2", iii: "G3", iv: "G4" };

/** Most exact wording first: a named grading system, then "G3" beside a diagnosis, then "grade 2", then words. */
function grade(text: string): Finding | null {
  const numbered = [
    /\b(?:histologic(?:al)?|nottingham|fuhrman|overall|combined|tumou?r|FIGO)[\s-]*(?:histologic(?:al)? )?grade\s*(?:is\b|of\b)?\s*[:-]?\s*(?:G\s?)?([1-4]|IV|III|II|I)\b/gi,
    // "G3" alone is also how tissue blocks are labelled, so it counts only next to a diagnosis or a TNM.
    /\([^()]{0,30}?\bG([1-4])\b[^()]{0,40}\)/g,
    /\bG([1-4])\b(?=\s*[,;.]?\s*[ycr]{0,2}p ?[TN])/g,
    /(?:p ?[TNM] ?[0-4OX][a-d]?|carcinoma\w*|differentiated)\s*[,;.:]?\s*\bG([1-4])\b(?!\s*[-:,]?\s*\d)/gi,
    /(?<!nuclear )\bgrade\s*(?:is\b|of\b)?\s*[:-]?\s*([1-4]|IV|III|II|I)\b/gi,
    /(?:\bgrado(?: histol[oó]gico)?|الدرجة(?: النسيجية)?|درجة الورم)\s*[:-]?\s*([1-4]|IV|III|II|I)\b/gi,
  ];
  for (const pattern of numbered) {
    for (const match of text.matchAll(pattern)) {
      if (!NOT_A_TUMOUR.test(text.slice(Math.max(0, match.index - 60), match.index))) return found(text, match, NUMBER[match[1]!.toLowerCase()]!);
    }
  }
  for (const [pattern, value] of DIFFERENTIATED) {
    const match = text.match(pattern);
    if (match) return found(text, match, value);
  }
  const level = text.match(/\b(high|low)[\s-]*grade\b(?!\s*(?:dysplasia|intraepithelial|squamous))/i);
  if (!level) return null;
  // A "low-grade" glioma is grade 2: there is no grade 1 among the diffuse ones.
  const low = /glioma|astrocytoma/i.test(text) ? "G2" : "G1";
  return found(text, level, level[1]!.toLowerCase() === "high" ? "G3" : low);
}

// Exact types first. A general one is used only when no exact type is named.
const HISTOLOGY: [string, RegExp, general?: boolean][] = [
  ["Invasive ductal carcinoma", /(?:invasive|infiltrating) duct(?:al)? (?:and lobular )?(?:adeno)?carcinoma|carcinoma ductale invasivum|carcinoma ductal (?:infiltrante|invasivo|invasor)|(?:سرطانة|سرطان|كارسينوما) (?:الأقنية|القنوات|قنوية|قنوي) (?:ال)?(?:غازية|غازي|مرتشحة|مرتشح|ارتشاحية|ارتشاحي)/gi],
  ["Invasive lobular carcinoma", /(?:invasive|infiltrating) lobular carcinoma|carcinoma lobulare invasivum|carcinoma lobulillar (?:infiltrante|invasivo|invasor)|(?:سرطانة|سرطان|كارسينوما) (?:الفصيصات|فصيصية|فصيصي) (?:ال)?(?:غازية|غازي|مرتشحة|مرتشح)/gi],
  ["Ductal carcinoma in situ", /ductal carcinoma in[\s-]situ|\bDCIS\b|[Cc]arcinoma [Dd]uctal in[\s-]situ|\bCDIS\b|(?:سرطانة|سرطان|كارسينوما) (?:الأقنية|القنوات|قنوية|قنوي) (?:ال)?موضعي(?:ة)?/g],
  ["Endometrioid adenocarcinoma", /endometrioid (?:type )?(?:adeno)?carcinoma/gi],
  ["Serous carcinoma", /serous (?:papillary )?(?:cyst)?(?:adeno)?carcinoma|papillary serous (?:adeno)?carcinoma/gi],
  ["Clear cell renal cell carcinoma", /clear[\s-]cell (?:type )?renal(?: cell)? carcinoma|renal cell carcinoma,? (?:of )?(?:the )?(?:conventional \()?clear[\s-]cell/gi],
  ["Papillary renal cell carcinoma", /papillary renal(?: cell)? carcinoma|renal cell carcinoma,? papillary/gi],
  ["Chromophobe renal cell carcinoma", /chromophobe (?:type )?(?:renal )?(?:cell )?carcinoma|renal cell carcinoma,? chromophobe/gi],
  ["Papillary thyroid carcinoma", /papillary (?:thyroid )?(?:micro)?carcinoma(?=[^.]{0,80}thyroid)|papillary thyroid (?:micro)?carcinoma|carcinoma papilar (?:de tiroides|tiroideo)|(?:سرطانة|سرطان) (?:الغدة )?الدرقية? الحليمي/gi],
  ["Urothelial carcinoma", /(?:urothelial|transitional[\s-]cell) (?:cell )?carcinoma|carcinoma (?:urotelial|de c[eé]lulas transicionales)|(?:سرطانة|سرطان) (?:الخلايا )?(?:الانتقالية|الظهارية البولية)/gi],
  ["Hepatocellular carcinoma", /hepatocellular carcinoma|hepatocarcinoma|carcinoma hepatocelular|(?:سرطانة|سرطان) الخلايا الكبدية/gi],
  ["Cholangiocarcinoma", /cholangiocarcinoma/gi],
  ["Squamous cell carcinoma", /squamous(?:[\s-]cell)? carcinoma|carcinoma planoepitheliale|carcinoma (?:escamoso|epidermoide|de c[eé]lulas escamosas)|(?:سرطانة|سرطان|كارسينوما) (?:الخلايا )?(?:ال)?(?:حرشفية|حرشفي)/gi],
  ["Mucinous adenocarcinoma", /mucinous (?:adeno)?carcinoma/gi],
  ["Acinar adenocarcinoma of the prostate", /(?:prostatic )?adenocarcinoma[^.]{0,40}gleason|acinar adenocarcinoma[^.]{0,30}prostat/gi],
  ["Neuroendocrine carcinoma", /neuroendocrine carcinoma|small[\s-]cell carcinoma/gi],
  ["Melanoma", /melanoma|ميلانوما|(?:الورم|ورم) (?:ال)?ميلانيني/gi],
  ["Glioblastoma", /glioblastoma|ورم (?:أرومي دبقي|الأرومة الدبقية)/gi],
  ["Oligodendroglioma", /oligodendroglioma/gi],
  ["Astrocytoma", /astrocytoma/gi],
  ["Mesothelioma", /mesothelioma/gi],
  ["Thymoma", /thymoma/gi],
  ["Seminoma", /\bseminoma/gi],
  ["Pheochromocytoma or paraganglioma", /pheochromocytoma|paraganglioma/gi],
  ["Adrenocortical carcinoma", /adreno[\s-]?cortical carcinoma/gi],
  ["Lymphoma", /lymphoma(?!tous infiltrat)|linfoma|لمفوما|لمفومة|ليمفوما/gi],
  ["Adenocarcinoma", /adenocarcinoma|(?:سرطانة|سرطان) (?:غدية|غدي|الغدي)|أدينوكارسينوما/gi, true],
  ["Renal cell carcinoma", /renal[\s-]cell carcinoma|carcinoma (?:de c[eé]lulas )?renal(?:es)?\b|(?:سرطانة|سرطان) الخلايا الكلوية/gi, true],
  ["Sarcoma", /sarcoma|ساركوما/gi, true],
];
/** "No evidence of lymphoma" names what was looked for, not what was found. */
const DENIED = /(?:\b(?:no|not|negative for|free of|without|rule out|exclude[ds]?|history of|sin|negativo para|descartar|antecedentes? de)\b|لا يوجد|لا توجد|لا دليل|بدون|عدم وجود|استبعاد|سلبي ل)[^.:;]{0,30}$/i;

function histology(text: string): Finding | null {
  let best: { match: RegExpMatchArray; name: string; times: number; general: boolean } | null = null;
  for (const [name, pattern, general = false] of HISTOLOGY) {
    const said = [...text.matchAll(pattern)].filter((m) => !DENIED.test(text.slice(Math.max(0, m.index - 40), m.index)));
    if (!said.length) continue;
    if (!best || (best.general && !general) || (best.general === general && said.length > best.times)) best = { match: said[0]!, name, times: said.length, general };
  }
  return best ? found(text, best.match, best.name) : null;
}

function nodes(text: string): Finding | null {
  const node = "(?:lymph ?nodes?|\\bganglios?(?![a-z])(?: linf[aá]ticos?)?|العقد (?:اللمفاوية|الليمفاوية|اللمفية))";
  const of = "(\\d{1,2}) ?(?:\\/|of|out of|de|من) ?(\\d{1,3})\\b";
  const pattern = new RegExp(`${node}[^.;]{0,60}?\\(?\\b${of}|\\b${of}[^.;]{0,30}?${node}`, "gi");
  let positive = 0;
  let examined = 0;
  let first: RegExpMatchArray | null = null;
  for (const match of text.matchAll(pattern)) {
    const [some, all] = [Number(match[1] ?? match[3]), Number(match[2] ?? match[4])];
    // The largest count is the total; smaller ones are the groups it was made of.
    if (some <= all && all > examined) [positive, examined, first] = [some, all, match];
  }
  return first ? found(text, first, `${positive}/${examined}`) : null;
}

function margins(text: string): Finding | null {
  const clear = /margins?[^.;]{0,60}?\b(?:negative|free|clear|uninvolved|not involved)\b|\b(?:negative|clear|uninvolved) (?:surgical |resection )?margins?|m[aá]rgen(?:es)?[^.;]{0,60}?\b(?:libres?|negativos?|no (?:afectados?|comprometidos?))\b|(?:الحواف|حواف (?:الاستئصال|القطع)|الهوامش)[^.;]{0,40}?(?:سليمة|خالية|سلبية|غير مصابة)/i;
  const involved = /margins?[^.;]{0,40}?\b(?<!not )(?:positive|involved)\b|\bpositive (?:surgical |resection )?margins?|m[aá]rgen(?:es)?[^.;]{0,40}?\b(?<!no )(?:afectados?|comprometidos?|positivos?)\b|(?:الحواف|حواف (?:الاستئصال|القطع)|الهوامش)[^.;]{0,40}?(?<!غير )(?:مصابة|إيجابية|مرتشحة)/i;
  const bad = text.match(involved);
  if (bad && !/\b(?:not|no)\b[^.;]{0,20}$/i.test(text.slice(Math.max(0, bad.index! - 25), bad.index! + bad[0].length))) return found(text, bad, "involved");
  const good = text.match(clear);
  return good ? found(text, good, "clear") : null;
}

const RESULT = "(positive|negative|equivocal|not amplified|amplified|unmethylated|methylated|not detected|detected|mutated|mutation|wild[\\s-]?type|intact|loss|[0-3]\\+|positiv[oa]s?|negativ[oa]s?|إيجابية|إيجابي|موجبة|موجب|سلبية|سلبي|سالبة|سالب)";
/** The same two answers, whichever language they were written in. */
const inEnglish = (word: string) => (/^(?:positiv|إيجابي|موجب)/.test(word) ? "positive" : /^(?:negativ|سلبي|سالب)/.test(word) ? "negative" : word);
const MARKERS: [string, string][] = [
  ["ER", "(?:estrogen receptors?|oestrogen receptors?|\\bER\\b|receptores? (?:de )?estr[oó]genos?|مستقبلات ال[إا]ستروجين)"],
  ["PR", "(?:progesterone receptors?|\\bPR\\b|\\bPgR\\b|receptores? (?:de )?progesterona|مستقبلات البروجست(?:يرون|رون))"],
  ["HER2", "\\bHER[\\s-]?2(?:\\s?\\/\\s?neu)?"],
  ["EGFR", "\\bEGFR\\b"],
  ["ALK", "\\bALK\\b"],
  ["KRAS", "\\bK-?RAS\\b"],
  ["BRAF", "\\bBRAF\\b"],
  ["PD-L1", "\\bPD-?L1\\b"],
  ["IDH1", "\\bIDH-?1\\b"],
  ["MGMT", "\\bMGMT\\b"],
  ["MSI / MMR", "(?:microsatellite instability|mismatch repair proteins?|\\bMSI\\b|\\bMMR\\b)"],
  ["p53", "\\bp53\\b"],
  ["p16", "\\bp16\\b"],
];

function markers(text: string): Pathology["markers"] {
  const out: Pathology["markers"] = [];
  for (const [name, words] of MARKERS) {
    // The result follows its marker closely: "ER: positive", "HER2 (3+)", "ER-positive". Another marker's
    // name in between would mean the result is that marker's.
    const match = text.match(new RegExp(`${words}(?:(?!\\b(?:ER|PR|HER|Ki)\\b)[^.;]){0,40}?${RESULT}`, "i"));
    if (match) out.push({ name, ...found(text, match, inEnglish(match[1]!.toLowerCase())) });
  }
  const signed = (name: string, pattern: RegExp) => {
    const match = text.match(pattern);
    if (match && !out.some((m) => m.name === name)) out.push({ name, ...found(text, match, match[1] === "+" ? "positive" : "negative") });
  };
  signed("ER", /\bER ?\(?([+-])\)?(?![\w\d])/);
  signed("PR", /\bPR ?\(?([+-])\)?(?![\w\d])/);
  const ki = text.match(/\b(?:Ki-?67|MIB-?1)\b[^.;%]{0,40}?(\d{1,3}) ?%/i);
  if (ki) out.push({ name: "Ki-67", ...found(text, ki, `${ki[1]}%`) });
  const gleason = text.match(/\bgleason(?:'s)?\s*(?:score|grade|sum|pattern)?\s*(?:of )?[:-]?\s*(\d) ?\+ ?(\d)/i);
  if (gleason) out.push({ name: "Gleason", ...found(text, gleason, `${gleason[1]}+${gleason[2]}=${Number(gleason[1]) + Number(gleason[2])}`) });
  return out;
}

export function readPathology(report: string): Pathology {
  // Arabic-Indic digits are read as 0-9, one for one.
  const text = report.replace(/\s+/g, " ").replace(/[\u0660-\u0669]/g, (d) => String(d.charCodeAt(0) - 0x0660));
  return {
    histology: histology(text),
    grade: grade(text),
    t: category(text, "T"),
    n: category(text, "N"),
    m: category(text, "M"),
    stage: stage(text),
    nodes: nodes(text),
    margins: margins(text),
    markers: markers(text),
  };
}

/** Whether a report said anything this reader understands. */
export const saysSomething = (p: Pathology) => Boolean(p.histology || p.grade || p.t || p.n || p.stage || p.markers.length);
