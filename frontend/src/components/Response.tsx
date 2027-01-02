/** Sizes written in each visit's report, matched by the clinician to lesions, and judged by RECIST 1.1. */
import { Fragment, useState } from "react";
import { msg, t } from "../i18n";
import { dayOf, decimal, percent, whole } from "../lib/format";
import { findMeasurements } from "../lib/patient/measurements";
import { assess, problems, type Visit as Measured } from "../lib/patient/recist";
import type { Visit } from "../pages/PatientFile";
import { Badge, Card, Field, Table, Warning } from "./ui";

const LESIONS = ["1", "2", "3", "4", "5"];
/** Common places a target lesion is found, offered as suggestions; the organ field stays free text. */
const ORGANS = [
  msg("Liver"),
  msg("Lung"),
  msg("Lymph node"),
  msg("Breast"),
  msg("Colon or rectum"),
  msg("Bone"),
  msg("Brain"),
  msg("Kidney"),
  msg("Adrenal gland"),
];
const SAID: Record<string, string> = {
  baseline: msg("Baseline"),
  complete: msg("Complete response"),
  partial: msg("Partial response"),
  stable: msg("Stable disease"),
  progression: msg("Progressive disease"),
};
const TONES = { baseline: "neutral", complete: "ok", partial: "ok", stable: "warn", progression: "danger" } as const;
/** Disease that is followed but not measured. */
const OTHERS = { gone: msg("Gone"), present: msg("Still there"), progressed: msg("Clearly worse") };

/** Matching already made, for a made-up patient. */
export interface Matching {
  chosen: Record<string, string>;
  nodes: Record<string, boolean>;
  fresh: Record<string, boolean>;
  organs?: Record<string, string>;
}

export function Response({ visits, start }: { visits: Visit[]; start?: Matching }) {
  const found = visits.map((v) => findMeasurements(v.text));
  // Which lesion each size belongs to, keyed by visit and position. Only the clinician can tell.
  const [chosen, setChosen] = useState<Record<string, string>>(start?.chosen ?? {});
  const [nodes, setNodes] = useState<Record<string, boolean>>(start?.nodes ?? {});
  const [fresh, setFresh] = useState<Record<string, boolean>>(start?.fresh ?? {});
  const [organs, setOrgans] = useState<Record<string, string>>(start?.organs ?? {});
  const [others, setOthers] = useState<Record<string, Measured["others"]>>({});
  if (!found.some((list) => list.length)) return null;

  // A visit with no sizes at all is not a scan (a lab slip, an operation note), so it is not judged; unless something
  // was recorded for it, which must not be dropped without a word.
  const scans = visits.map((visit, i) => ({ visit, sizes: found[i]! })).filter(({ visit, sizes }) => sizes.length || fresh[visit.id] || others[visit.id]);
  const measured: Measured[] = scans.map(({ visit, sizes }) => ({
    date: visit.date,
    newLesions: fresh[visit.id],
    others: others[visit.id],
    lesions: LESIONS.flatMap((id) => {
      const at = sizes.findIndex((_, j) => chosen[`${visit.id}:${j}`] === id);
      if (at < 0) return [];
      const { sides } = sizes[at]!;
      const organ = organs[id]?.trim();
      // RECIST: the longest diameter, but the short axis for a lymph node.
      return [{ id, node: !!nodes[id], mm: nodes[id] ? sides.at(-1)! : sides[0]!, ...(organ ? { organ } : {}) }];
    }),
  }));
  const used = LESIONS.filter((id) => measured.some((v) => v.lesions.some((l) => l.id === id)));
  // Judging needs the same lesions at every visit: a missing one would look like shrinkage.
  const incomplete = used.length > 0 && measured.some((v) => v.lesions.length !== used.length);
  const results = used.length && !incomplete ? assess(measured) : [];
  const wrong = results.length ? problems(measured[0]!) : [];

  return (
    // On paper only a finished table is worth a page: no controls, and no instructions for using them.
    <Card className={results.length ? "print:break-inside-avoid print:[&>p]:hidden" : "print:hidden"} title={t("Scan sizes and response (RECIST 1.1)")} hint={t("Match each size to a lesion. Give the same lesion the same number at every visit; write “0 mm” in the report if it can no longer be seen.")}>
      {visits.map((visit, i) => (
        <fieldset key={visit.id} className="mb-4 print:hidden">
          <legend className="font-medium">{dayOf(new Date(visit.date))}</legend>
          {!found[i]!.length && <p className="text-sm text-ink-soft">{t("No sizes found in this report.")}</p>}
          <ul className="mt-1 space-y-2">
            {found[i]!.map((m, j) => (
              <li key={`${m.start}`} className="flex flex-wrap items-center gap-3 rounded-lg border border-line p-2">
                <span className="min-w-0 flex-1 text-sm">
                  <strong dir="ltr">{m.sides.map((side) => decimal(side, side % 1 ? 1 : 0)).join(" × ")} mm</strong>{" "}
                  <span dir="auto" className="text-ink-soft">{m.sentence}</span>
                </span>
                <select
                  aria-label={t("Lesion for “{sentence}”", { sentence: m.sentence })}
                  className="min-h-11 rounded-lg border border-line bg-surface px-2 text-base sm:text-sm"
                  value={chosen[`${visit.id}:${j}`] ?? ""}
                  onChange={(event) => setChosen((all) => ({ ...all, [`${visit.id}:${j}`]: event.target.value }))}
                >
                  <option value="">{t("Not a target")}</option>
                  {LESIONS.map((id) => (
                    <option key={id} value={id}>
                      {t("Lesion {number}", { number: id })}
                    </option>
                  ))}
                </select>
              </li>
            ))}
          </ul>
          {i > 0 && (
            <div className="mt-1 flex flex-wrap items-center gap-x-6 gap-y-2 text-sm">
              <label className="flex min-h-11 items-center gap-2">
                <input type="checkbox" className="size-5" checked={!!fresh[visit.id]} onChange={(event) => setFresh((all) => ({ ...all, [visit.id]: event.target.checked }))} />
                {t("New lesions seen at this visit")}
              </label>
              <label className="flex min-h-11 flex-wrap items-center gap-2">
                {t("Non-target disease")}
                <select
                  className="min-h-11 rounded-lg border border-line bg-surface px-2 text-base sm:text-sm"
                  value={others[visit.id] ?? ""}
                  onChange={(event) => setOthers((all) => ({ ...all, [visit.id]: (event.target.value || undefined) as Measured["others"] }))}
                >
                  <option value="">{t("Not recorded")}</option>
                  {Object.entries(OTHERS).map(([value, said]) => (
                    <option key={value} value={value}>
                      {t(said)}
                    </option>
                  ))}
                </select>
              </label>
            </div>
          )}
        </fieldset>
      ))}
      {used.map((id) => (
        <label key={id} className="me-6 inline-flex min-h-11 items-center gap-2 text-sm print:hidden">
          <input type="checkbox" className="size-5" checked={!!nodes[id]} onChange={(event) => setNodes((all) => ({ ...all, [id]: event.target.checked }))} />
          {t("Lesion {number} is a lymph node", { number: id })}
        </label>
      ))}
      {used.length > 0 && (
        <div className="mt-3 grid gap-3 sm:grid-cols-3 print:hidden">
          {used.map((id) => (
            <Field
              key={id}
              label={t("Organ of lesion {number}", { number: id })}
              value={organs[id] ?? ""}
              onChange={(event) => setOrgans((all) => ({ ...all, [id]: event.target.value }))}
              list="recist-organs"
              placeholder={t("such as liver or lung")}
              maxLength={40}
              autoComplete="off"
            />
          ))}
          <datalist id="recist-organs">
            {ORGANS.map((organ) => (
              <option key={organ} value={t(organ)} />
            ))}
          </datalist>
        </div>
      )}
      {incomplete && <Warning>{t("Every visit needs a size for every chosen lesion before a response can be judged.")}</Warning>}
      {wrong.map((p, i) => (
        <Warning key={i}>
          {p.kind === "too-many"
            ? t("RECIST 1.1 takes at most five target lesions.")
            : p.kind === "two-per-organ"
              ? t("RECIST 1.1 takes at most two target lesions from one organ: {count} are from {organ}.", { count: whole(p.count), organ: t(p.organ) })
              : t("Lesion {number} is too small to be a target at the first visit (10 mm, or 15 mm for a node).", { number: p.id })}
        </Warning>
      ))}
      {results.length > 0 && (
        <Table caption={t("Response by visit")} head={[t("Date"), t("Sum of target lesions"), t("From the first visit"), t("From the smallest"), t("Response")]}>
          {results.map((r, i) => (
            <tr key={scans[i]!.visit.id}>
              <td className="whitespace-nowrap">{dayOf(new Date(r.date))}</td>
              <td dir="ltr">{whole(r.sum)} mm</td>
              <td dir="ltr">{i ? percent(r.fromFirst) : "–"}</td>
              <td dir="ltr">{i && Number.isFinite(r.fromSmallest) ? percent(r.fromSmallest) : "–"}</td>
              <td>
                <Badge tone={TONES[r.response]}>{t(SAID[r.response]!)}</Badge>
              </td>
            </tr>
          ))}
        </Table>
      )}
      {results.length > 0 && (
        <ul className="mt-2 hidden space-y-1 text-xs print:block">
          {scans.flatMap(({ visit, sizes }) =>
            used.map((id) => (
              <li key={`${visit.id}:${id}`}>
                {dayOf(new Date(visit.date))}, {t("Lesion {number}", { number: id })}
                {organs[id]?.trim() ? ` (${t(organs[id]!.trim())})` : ""}: <q dir="auto">{sizes.find((_, j) => chosen[`${visit.id}:${j}`] === id)!.sentence}</q>
              </li>
            )),
          )}
          {/* Paper has no controls, so it says what was recorded that the sizes cannot show. */}
          {scans.slice(1).map(({ visit }) => (
            <Fragment key={visit.id}>
              {fresh[visit.id] && <li>{dayOf(new Date(visit.date))}: {t("New lesions seen at this visit")}</li>}
              {others[visit.id] && (
                <li>
                  {dayOf(new Date(visit.date))}: {t("Non-target disease")}: {t(OTHERS[others[visit.id]!])}
                </li>
              )}
            </Fragment>
          ))}
        </ul>
      )}
      {results.length > 0 && scans.length < visits.length && <p className="mt-2 text-sm text-ink-soft">{t("Visits with no sizes in their papers are left out of the table.")}</p>}
      <p className="mt-3 text-xs text-ink-soft">{t("A calculator, not a report: check each size and the non-target disease against the images.")}</p>
    </Card>
  );
}
