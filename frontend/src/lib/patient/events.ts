/**
 * What happened and when, read sentence by sentence from each visit's papers: scans, biopsies, operations, treatment
 * and dose changes. A sentence is put on its own date, or else its line's, or else the visit's.
 */

export type Kind = "scan" | "biopsy" | "surgery" | "drug" | "radiation" | "dose";
export interface ClinicalEvent {
  date: string; // YYYY-MM-DD
  kind: Kind;
  line: string;
}

const KINDS: [Kind, RegExp][] = [
  ["dose", /\bdose\b[^.]{0,30}\b(?:reduc|increas|held|delay|modif|chang|interrupt|omit)\w*|\b(?:reduc|held|delay|omit|increas)\w*[^.]{0,20}\bdose\b|تخفيض الجرعة|تعديل الجرعة/i],
  ["biopsy", /\bbiops|\bFNA\b|core needle|خزعة/i],
  ["radiation", /\bradio ?therapy\b|\bradiation\b|\bSBRT\b|\b\d+(?:\.\d+)? ?Gy\b|إشعاعي/i],
  ["drug", /\bcycle ?\d+|\bC\d+ ?D\d+\b|chemotherapy|immunotherapy|FOLFOX|FOLFIRI|CAPOX|carboplatin|cisplatin|paclitaxel|docetaxel|pembrolizumab|nivolumab|trastuzumab|pertuzumab|bevacizumab|doxorubicin|cyclophosphamide|temozolomide|gemcitabine|capecitabine|oxaliplatin|irinotecan|etoposide|tamoxifen|letrozole|imatinib|osimertinib|كيماوي|كيميائي/i],
  ["surgery", /\w*(?:ectomy|otomy)\b|\b(?:resection|excision|surgery|whipple|operation)\b|جراحة|استئصال/i],
  ["scan", /^\W*(?:CT|MRI|PET(?:[- ]?CT)?|ultrasound|mammogra\w*|bone scan|chest x-?ray|أشعة|رنين)/i],
];
const MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];

const iso = (year: number, month: number, day: number) => {
  const date = new Date(Date.UTC(year, month - 1, day));
  // 31 February rolls over into March: such a date was not one.
  return date.getUTCMonth() === month - 1 && date.getUTCDate() === day ? date.toISOString().slice(0, 10) : null;
};

/** The first date written in a line. Numbers only are read day first, unless that is impossible. */
export function dateIn(line: string): string | null {
  const year = line.match(/\b(20\d\d)-(\d\d?)-(\d\d?)\b/);
  if (year) return iso(Number(year[1]), Number(year[2]), Number(year[3]));
  const numbers = line.match(/\b(\d\d?)[/.](\d\d?)[/.](20\d\d)\b/);
  if (numbers) {
    const [first, second] = [Number(numbers[1]), Number(numbers[2])];
    const monthFirst = second > 12;
    return iso(Number(numbers[3]), monthFirst ? first : second, monthFirst ? second : first);
  }
  const words = line.match(/\b(?:(\d\d?)(?:st|nd|rd|th)? )?(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\.?(?: (\d\d?)(?:st|nd|rd|th)?)?,? (20\d\d)\b/i);
  const day = Number(words?.[1] ?? words?.[3]);
  if (!words || !day) return null;
  return iso(Number(words[4]), MONTHS.findIndex((m) => m.startsWith(words[2]!.toLowerCase())) + 1, day);
}

export function readEvents(visits: { date: string; text: string }[]): ClinicalEvent[] {
  const found = new Map<string, ClinicalEvent>(); // the same line pasted into two visits is one event
  for (const visit of visits) {
    for (const row of visit.text.split("\n")) {
      const rowDate = dateIn(row);
      // "Cycle 4 given on 25/05. Dose reduced." is two events: the second takes the date of the line.
      for (const raw of row.split(/(?<=[.!?؟])\s+(?=\p{Lu}|\p{Lo})/u)) {
        const line = raw.trim().slice(0, 200);
        const kind = line && KINDS.find(([, words]) => words.test(line))?.[0];
        if (!kind) continue;
        const date = dateIn(line) ?? rowDate ?? visit.date;
        found.set(`${date} ${kind} ${line.toLowerCase()}`, { date, kind, line });
      }
    }
  }
  return [...found.values()].sort((a, b) => a.date.localeCompare(b.date));
}
