/**
 * One patient's papers across visits: lab values in one unit with trends, sizes written in scan reports, and
 * RECIST 1.1 response. Everything is read and worked out on this device; nothing is sent or kept.
 */
import { Download, Plus, Trash2 } from "lucide-react";
import { useState } from "react";
import { Brief } from "../components/Brief";
import { DocumentInput } from "../components/DocumentInput";
import { LabTable } from "../components/LabTable";
import { Response } from "../components/Response";
import { Button, Card, Field, PageHeader } from "../components/ui";
import { t } from "../i18n";
import { CASES, type DemoCase, matched } from "../lib/patient/cases";

export interface Visit {
  id: number;
  date: string;
  text: string;
}

const today = () => new Date().toISOString().slice(0, 10);

export default function PatientFile() {
  const [visits, setVisits] = useState<Visit[]>([{ id: 1, date: today(), text: "" }]);
  const [demo, setDemo] = useState<DemoCase | null>(null);
  const change = (id: number, next: Partial<Visit>) => setVisits((all) => all.map((v) => (v.id === id ? { ...v, ...next } : v)));
  const dated = visits.filter((v) => v.date && v.text.trim()).sort((a, b) => a.date.localeCompare(b.date) || a.id - b.id);
  function load(next: DemoCase | null) {
    setDemo(next);
    setVisits(next ? next.visits.map(({ date, text }, i) => ({ id: i + 1, date, text })) : [{ id: 1, date: today(), text: "" }]);
  }

  return (
    <>
      <PageHeader
        title={t("Patient file")}
        subtitle={t("Lab results and scan sizes from each visit, side by side. Read on this device: nothing is sent or kept.")}
      />
      <div className="space-y-4">
        {!demo && dated.length === 0 && (
          <Card title={t("Try a made-up patient")} hint={t("One click fills the file with papers written for this page.")}>
            <ul className="grid gap-2 sm:grid-cols-2">
              {CASES.map((one) => (
                <li key={one.id}>
                  <button type="button" onClick={() => load(one)} className="size-full min-h-11 rounded-lg border border-line p-3 text-start hover:bg-raised">
                    <span className="block font-medium">{t(one.title)}</span>
                    <span className="block text-sm text-ink-soft">{t(one.about)}</span>
                  </button>
                </li>
              ))}
            </ul>
          </Card>
        )}
        {/* Printed with the brief, so that a printed page cannot pass for a real patient's. */}
        {demo && (
          <div className="flex flex-wrap items-center gap-3 rounded-lg border border-line bg-raised p-3 text-sm">
            <p className="min-w-0 flex-1 font-medium">{t("This is a made-up patient, written to try the page. Nothing here is about a real person.")}</p>
            <div className="print:hidden">
              <Button onClick={() => load(null)}>{t("Start an empty file")}</Button>
            </div>
          </div>
        )}
        {/* Printing gives the brief alone. */}
        <div className="space-y-4 print:hidden">
        {visits.map((visit, i) => (
          <Card key={`${visit.id}-${demo?.id}`} title={t("Visit {number}", { number: i + 1 })}>
            <div className="mb-3 flex flex-wrap items-end gap-3">
              <Field label={t("Date")} type="date" value={visit.date} onChange={(event) => change(visit.id, { date: event.target.value })} />
              {visits.length > 1 && (
                <Button onClick={() => setVisits((all) => all.filter((v) => v.id !== visit.id))}>
                  <Trash2 aria-hidden className="size-4" /> {t("Remove this visit")}
                </Button>
              )}
            </div>
            <DocumentInput label={t("Scan report or lab slip")} value={visit.text} onChange={(text) => change(visit.id, { text })} rows={6} example={CASES[0]!.visits[0]!.text} />
          </Card>
        ))}
        <Button onClick={() => setVisits((all) => [...all, { id: Math.max(...all.map((v) => v.id)) + 1, date: today(), text: "" }])} disabled={visits.length >= 12}>
          <Plus aria-hidden className="size-4" /> {t("Add a visit")}
        </Button>
        </div>
        {dated.length > 0 ? (
          <>
            <Brief visits={dated} />
            {/* Printed after the brief: together they are the tumour board's pages. */}
            <div className="space-y-4">
              <LabTable visits={dated} />
              <Response key={demo?.id ?? "own"} visits={dated} start={demo ? matched(demo) : undefined} />
            </div>
          </>
        ) : (
          <p className="flex items-center gap-2 text-sm text-ink-soft">
            <Download aria-hidden className="size-4" /> {t("Paste or open a report above, and its values appear here.")}
          </p>
        )}
      </div>
    </>
  );
}
