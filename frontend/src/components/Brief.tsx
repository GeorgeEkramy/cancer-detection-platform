/** One page to hand over: what the tumour is, what happened and when, and the latest values out of range. */
import { Printer } from "lucide-react";
import { msg, t } from "../i18n";
import { dayOf, decimal } from "../lib/format";
import { type Kind, readEvents } from "../lib/patient/events";
import { flag, readLabs } from "../lib/patient/labs";
import { type Finding, type Pathology, readPathology } from "../lib/patient/pathology";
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

/** Later papers correct earlier ones, so the newest visit that says something wins. */
function newest(papers: Pathology[]) {
  const last = <K extends keyof Omit<Pathology, "markers">>(key: K): Finding | null => papers.findLast((p) => p[key])?.[key] ?? null;
  const markers = new Map(papers.flatMap((p) => p.markers).map((m) => [m.name, m]));
  return {
    histology: last("histology"),
    grade: last("grade"),
    t: last("t"),
    n: last("n"),
    m: last("m"),
    stage: last("stage"),
    nodes: last("nodes"),
    margins: last("margins"),
    markers: [...markers.values()],
  };
}

export function Brief({ visits }: { visits: Visit[] }) {
  const tumour = newest(visits.map((v) => readPathology(v.text)));
  const events = readEvents(visits);
  const latest = readLabs(visits.at(-1)!.text).filter((r) => flag(r) !== "normal");
  const tnm = [tumour.t, tumour.n, tumour.m].flatMap((f) => f?.value ?? []).join(" ");
  // A label, what to show, and the words of the report it was read from.
  const facts: [string, string, string | undefined][] = (
    [
      [t("Tumour type"), tumour.histology?.value, tumour.histology?.from],
      [t("Grade"), tumour.grade?.value, tumour.grade?.from],
      ["TNM", tnm || undefined, (tumour.t ?? tumour.n)?.from],
      [t("Stage"), tumour.stage?.value, tumour.stage?.from],
      [t("Lymph nodes with cancer"), tumour.nodes?.value, tumour.nodes?.from],
      [t("Margins"), tumour.margins && t(MARGINS[tumour.margins.value]!), tumour.margins?.from],
      ...tumour.markers.map((m) => [m.name, m.value, m.from]),
    ] as [string, string | null | undefined, string | undefined][]
  ).filter((fact): fact is [string, string, string | undefined] => Boolean(fact[1]));
  if (!facts.length && !events.length) return null;

  return (
    <Card title={t("One-page brief")} hint={t("Read from the papers above by fixed rules. Check each against the report before relying on it.")}>
      {facts.length > 0 && (
        <>
          <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-3">
            {facts.map(([label, value]) => (
              <div key={label}>
                <dt className="text-xs text-ink-soft">{label}</dt>
                <dd dir="auto" className="font-medium">
                  {value}
                </dd>
              </div>
            ))}
          </dl>
          <details className="mt-2 text-sm print:hidden">
            <summary className="min-h-11 cursor-pointer py-2 text-brand underline">{t("Show the words each was read from")}</summary>
            <ul className="space-y-1">
              {facts.map(([label, , from]) => (
                <li key={label}>
                  <strong>{label}:</strong>
                  <q dir="auto" className="block">{from}</q>
                </li>
              ))}
            </ul>
          </details>
        </>
      )}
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
