/** RECIST 1.1 (Eisenhauer et al., European Journal of Cancer 2009): is measured disease shrinking or growing? */

export interface Lesion {
  id: string;
  node: boolean;
  /** Longest diameter in mm; for a lymph node, the short axis. 0 once it can no longer be seen. */
  mm: number;
  /** Where it is, in the clinician's words, if they said; only used to check the two-per-organ limit. */
  organ?: string;
}
export interface Visit {
  date: string;
  lesions: Lesion[];
  newLesions?: boolean;
  /** Disease that is followed but not measured. */
  others?: "gone" | "present" | "progressed";
}
export type Response = "baseline" | "complete" | "partial" | "stable" | "progression";
export interface Assessment {
  date: string;
  sum: number;
  response: Response;
  /** Change of the sum, as a share of the first visit's and of the smallest one before this visit. */
  fromFirst: number;
  fromSmallest: number;
}

const total = (visit: Visit) => Math.round(visit.lesions.reduce((sum, l) => sum + l.mm, 0) * 10) / 10;
const change = (now: number, before: number) => (before ? (now - before) / before : now ? Infinity : 0);

export function assess(visits: Visit[]): Assessment[] {
  const ordered = [...visits].sort((a, b) => a.date.localeCompare(b.date));
  const sums = ordered.map(total);
  return ordered.map((visit, i) => {
    const sum = sums[i]!;
    const first = sums[0]!;
    const smallest = i ? Math.min(...sums.slice(0, i)) : sum;
    const grew = sum - smallest;
    const gone = visit.lesions.every((l) => (l.node ? l.mm < 10 : l.mm === 0));
    let response: Response = "stable";
    if (!i) response = "baseline";
    // Progression needs both a fifth and 5 mm, compared with the smallest sum so far, not with the first.
    else if (visit.newLesions || visit.others === "progressed" || (grew >= 5 && grew * 5 >= smallest)) response = "progression";
    else if (gone) response = visit.others === "present" ? "partial" : "complete";
    else if (sum * 10 <= first * 7) response = "partial";
    return { date: visit.date, sum, response, fromFirst: change(sum, first), fromSmallest: change(sum, smallest) };
  });
}

export type Problem =
  | { kind: "too-small"; id: string }
  | { kind: "too-many" }
  | { kind: "two-per-organ"; organ: string; count: number };

/** "Liver", "liver" and " liver  " are the same organ; the first spelling is kept to show it. */
const organKey = (organ: string) => organ.trim().replace(/\s+/g, " ").toLowerCase();

/** What makes a first visit's choice of lesions unusable for RECIST. */
export function problems(first: Visit): Problem[] {
  const small: Problem[] = first.lesions.filter((l) => l.mm < (l.node ? 15 : 10)).map((l) => ({ kind: "too-small", id: l.id }));
  const organs = new Map<string, { organ: string; count: number }>();
  for (const lesion of first.lesions) {
    const key = organKey(lesion.organ ?? "");
    if (!key) continue;
    const seen = organs.get(key);
    if (seen) seen.count += 1;
    else organs.set(key, { organ: lesion.organ!.trim().replace(/\s+/g, " "), count: 1 });
  }
  const crowded: Problem[] = [...organs.values()].filter((one) => one.count > 2).map((one) => ({ kind: "two-per-organ", organ: one.organ, count: one.count }));
  const many: Problem[] = first.lesions.length > 5 ? [{ kind: "too-many" }] : [];
  return [...small, ...many, ...crowded];
}
