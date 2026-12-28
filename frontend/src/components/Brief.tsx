/** One page to hand over: what the tumour is, what happened and when, and the latest values out of range. */
import { ExternalLink, Printer } from "lucide-react";
import { msg, t } from "../i18n";
import { dayOf, decimal } from "../lib/format";
import { type Kind, readEvents } from "../lib/patient/events";
import { flag, readLabs } from "../lib/patient/labs";
import { type Fact, factsOf, trialsSearch, tumoursIn } from "../lib/patient/tumours";
import type { Visit } from "../pages/PatientFile";
import { LAB_NAMES } from "./LabTable";
import { Badge, Button, Card } from "./ui";

const KINDS: Record<Kind, string> = {
  scan: msg("Scan"),
  biopsy: msg("Biopsy"),
  surgery: msg("Surgery"),
  drug: msg("Drug treatment"),
  radiation: msg("Radiotherapy"),
  dose: msg("Dose change"),
};
const MARGINS: Record<string, string> = { clear: msg("Clear"), involved: msg("Involved") };

function Facts({ facts }: { facts: Fact[] }) {
  const show = (label: string, value: string) => (label === "Margins" ? t(MARGINS[value]!) : value);
  return (
    <>
      <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-3">
        {facts.map(({ label, values: [first, ...others] }) => (
          <div key={label}>
            <dt className="text-xs text-ink-soft">{t(label)}</dt>
            {first ? (
              <dd dir="auto" className="font-medium">
                {show(label, first.value)}
              </dd>
            ) : (
              <dd className="text-ink-soft">{t("Not found in these papers")}</dd>
            )}
            {others.length > 0 && (
              <dd className="mt-1 flex flex-wrap items-center gap-2 text-xs">
                <Badge tone="warn">{t("Reports differ")}</Badge>
                {t("Also written: {values}", { values: others.map((other) => show(label, other.value)).join(", ") })}
              </dd>
            )}
          </div>
        ))}
      </dl>
      <details className="mt-2 text-sm print:hidden">
        <summary className="min-h-11 cursor-pointer py-2 text-brand underline">{t("Show the words each was read from")}</summary>
        <ul className="space-y-1">
          {facts.flatMap(({ label, values }) =>
            values.map(({ value, from }) => (
              <li key={`${label} ${value}`}>
                <strong>
                  {t(label)} ({show(label, value)}):
                </strong>
                <q dir="auto" className="block">{from}</q>
              </li>
            )),
          )}
        </ul>
      </details>
    </>
  );
}

export function Brief({ visits }: { visits: Visit[] }) {
  const tumours = tumoursIn(visits.map((v) => v.text))
    .map((tumour) => ({ site: tumour.site, facts: factsOf(tumour.reports), trials: trialsSearch(tumour) }))
    .filter((tumour) => tumour.facts.some((fact) => fact.values.length));
  const several = tumours.length > 1;
  const events = readEvents(visits);
  const latest = readLabs(visits.at(-1)!.text).filter((r) => flag(r) !== "normal");
  if (!tumours.length && !events.length) return null;

  return (
    <Card title={t("One-page brief")} hint={t("Read from the papers above by fixed rules. Check each against the report before relying on it.")}>
      {several && (
        <p className="mb-3 rounded-lg border border-line p-3 text-sm font-medium">
          {t("These papers name tumours in more than one organ. Check whether they are separate cancers or one that has spread. A report that calls a tumour metastatic is not counted as a new cancer.")}
        </p>
      )}
      {tumours.map(({ site, facts, trials }) => (
        <section key={site ?? "apart"} className="not-first:mt-4">
          {several && <h3 className="mb-2 font-medium">{site ? t("Tumour: {organ}", { organ: t(site) }) : t("Not tied to one tumour")}</h3>}
          <Facts facts={facts} />
          {trials && (
            <div className="mt-2 text-sm print:hidden">
              <a className="inline-flex min-h-11 items-center gap-2 text-brand underline" href={trials} target="_blank" rel="noopener noreferrer">
                <ExternalLink aria-hidden className="size-4" /> {t("Find recruiting trials on ClinicalTrials.gov")}
              </a>
              <p className="text-xs text-ink-soft">{t("Opens their search with the kind of tumour and at most one marker. Nothing else from these papers is sent.")}</p>
            </div>
          )}
        </section>
      ))}
      {events.length > 0 && (
        <>
          <h3 className="mt-4 font-medium">{t("Timeline")}</h3>
          <ol className="mt-2 space-y-2 border-s-2 border-line ps-4 text-sm">
            {events.map((event) => (
              <li key={`${event.date}${event.kind}${event.line}`} className="flex flex-wrap items-baseline gap-x-3 gap-y-1">
                <time dateTime={event.date} className="tabular font-medium">
                  {dayOf(new Date(event.date))}
                </time>
                <Badge tone="neutral">{t(KINDS[event.kind])}</Badge>
                <span dir="auto" className="min-w-0 flex-1 basis-60">
                  {event.line}
                </span>
              </li>
            ))}
          </ol>
        </>
      )}
      {latest.length > 0 && (
        <>
          <h3 className="mt-4 font-medium">{t("Out of range at the latest visit")}</h3>
          <ul className="mt-1 flex flex-wrap gap-2 text-sm">
            {latest.map((r, i) => (
              <li key={`${r.key}${i}`}>
                <Badge tone="warn">
                  {t(LAB_NAMES[r.key]!)} {decimal(r.value, r.value % 1 ? 1 : 0)} {r.unit} {flag(r) === "high" ? "↑" : "↓"}
                </Badge>
              </li>
            ))}
          </ul>
        </>
      )}
      <Button className="mt-4 print:hidden" onClick={() => window.print()}>
        <Printer aria-hidden className="size-4" /> {t("Print the brief")}
      </Button>
    </Card>
  );
}
