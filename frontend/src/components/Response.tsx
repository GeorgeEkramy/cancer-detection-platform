/** Sizes written in each visit's report, matched by the clinician to lesions, and judged by RECIST 1.1. */
import { useState } from "react";
import { msg, t } from "../i18n";
import { dayOf, decimal, percent, whole } from "../lib/format";
import { findMeasurements } from "../lib/patient/measurements";
import { assess, problems, type Visit as Measured } from "../lib/patient/recist";
import type { Visit } from "../pages/PatientFile";
import { Badge, Card, Table, Warning } from "./ui";

const LESIONS = ["1", "2", "3", "4", "5"];
const SAID: Record<string, string> = {
  baseline: msg("Baseline"),
  complete: msg("Complete response"),
  partial: msg("Partial response"),
  stable: msg("Stable disease"),
  progression: msg("Progressive disease"),
};
const TONES = { baseline: "neutral", complete: "ok", partial: "ok", stable: "warn", progression: "danger" } as const;

export function Response({ visits }: { visits: Visit[] }) {
  const found = visits.map((v) => findMeasurements(v.text));
  // Which lesion each size belongs to, keyed by visit and position. Only the clinician can tell.
  const [chosen, setChosen] = useState<Record<string, string>>({});
  const [nodes, setNodes] = useState<Record<string, boolean>>({});
  const [fresh, setFresh] = useState<Record<number, boolean>>({});
  if (!found.some((list) => list.length)) return null;

  const measured: Measured[] = visits.map((visit, i) => ({
    date: visit.date,
    newLesions: fresh[visit.id],
    lesions: LESIONS.flatMap((id) => {
      const at = found[i]!.findIndex((_, j) => chosen[`${visit.id}:${j}`] === id);
      if (at < 0) return [];
      const { sides } = found[i]![at]!;
      // RECIST: the longest diameter, but the short axis for a lymph node.
      return [{ id, node: !!nodes[id], mm: nodes[id] ? sides.at(-1)! : sides[0]! }];
    }),
  }));
  const used = LESIONS.filter((id) => measured.some((v) => v.lesions.some((l) => l.id === id)));
  // Judging needs the same lesions at every visit: a missing one would look like shrinkage.
  const incomplete = used.length > 0 && measured.some((v) => v.lesions.length !== used.length);
  const results = used.length && !incomplete ? assess(measured) : [];
  const wrong = results.length ? problems(measured[0]!) : [];

  return (
    <Card title={t("Scan sizes and response (RECIST 1.1)")} hint={t("Match each size to a lesion. Give the same lesion the same number at every visit; write “0 mm” in the report if it can no longer be seen.")}>
      {visits.map((visit, i) => (
        <fieldset key={visit.id} className="mb-4">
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
            <label className="mt-1 flex min-h-11 items-center gap-2 text-sm">
              <input type="checkbox" className="size-5" checked={!!fresh[visit.id]} onChange={(event) => setFresh((all) => ({ ...all, [visit.id]: event.target.checked }))} />
              {t("New lesions seen at this visit")}
            </label>
          )}
        </fieldset>
      ))}
      {used.map((id) => (
        <label key={id} className="me-6 inline-flex min-h-11 items-center gap-2 text-sm">
          <input type="checkbox" className="size-5" checked={!!nodes[id]} onChange={(event) => setNodes((all) => ({ ...all, [id]: event.target.checked }))} />
          {t("Lesion {number} is a lymph node", { number: id })}
        </label>
      ))}
      {incomplete && <Warning>{t("Every visit needs a size for every chosen lesion before a response can be judged.")}</Warning>}
      {wrong.map((p, i) => (
        <Warning key={i}>
          {p.kind === "too-many"
            ? t("RECIST 1.1 takes at most five target lesions.")
            : t("Lesion {number} is too small to be a target at the first visit (10 mm, or 15 mm for a node).", { number: p.id })}
        </Warning>
      ))}
      {results.length > 0 && (
        <Table caption={t("Response by visit")} head={[t("Date"), t("Sum of target lesions"), t("From the first visit"), t("From the smallest"), t("Response")]}>
          {results.map((r, i) => (
            <tr key={visits[i]!.id}>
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
      <p className="mt-3 text-xs text-ink-soft">{t("A calculator, not a report: check each size against the images, and judge non-target disease yourself.")}</p>
    </Card>
  );
}
