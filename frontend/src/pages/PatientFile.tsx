/**
 * One patient's papers across visits: lab values in one unit with trends, sizes written in scan reports, and
 * RECIST 1.1 response. Everything is read and worked out on this device; nothing is sent or kept.
 */
import { Download, Plus, Sparkles, Trash2 } from "lucide-react";
import { useState } from "react";
import { Brief } from "../components/Brief";
import { DocumentInput } from "../components/DocumentInput";
import { LabTable } from "../components/LabTable";
import { Response } from "../components/Response";
import { Button, Card, Field, PageHeader } from "../components/ui";
import { t } from "../i18n";

export interface Visit {
  id: number;
  date: string;
  text: string;
}

const EXAMPLE: Visit[] = [
  {
    id: 1,
    date: "2026-03-02",
    text: "CT chest and abdomen.\nMass in the right lower lobe measuring 4.2 x 3.1 cm.\nEnlarged subcarinal lymph node, short axis 2.1 cm.\nLiver lesion 18 mm.\nSlice thickness 1 mm.\nCore needle biopsy on 2026-03-09: invasive adenocarcinoma, moderately differentiated, pT2a N2 M0, stage IIIA. EGFR negative, ALK negative, PD-L1 positive.\nCarboplatin and paclitaxel, cycle 1 on 2026-03-23.\n\nLab results\nCEA 24.6 ng/mL (0 - 5)\nHaemoglobin 11.2 g/dL (12 - 16)\nWBC 6.8 10^9/L (4 - 11)\nPlatelets 310 10^9/L (150 - 450)\nCreatinine 0.9 mg/dL (0.6 - 1.3)",
  },
  {
    id: 2,
    date: "2026-06-08",
    text: "CT chest and abdomen.\nRight lower lobe mass now 2.6 x 2.0 cm.\nSubcarinal node short axis 1.2 cm.\nLiver lesion 9 mm.\nCycle 4 given on 2026-05-25. Paclitaxel dose reduced by 20% for neuropathy.\n\nLab results\nCEA 8.1 ng/mL (0 - 5)\nHaemoglobin 11.9 g/dL (12 - 16)\nWBC 3.6 10^9/L (4 - 11)\nPlatelets 221 10^9/L (150 - 450)\nCreatinine 1.0 mg/dL (0.6 - 1.3)",
  },
];

const today = () => new Date().toISOString().slice(0, 10);

export default function PatientFile() {
  const [visits, setVisits] = useState<Visit[]>([{ id: 1, date: today(), text: "" }]);
  const [example, setExample] = useState(false);
  const change = (id: number, next: Partial<Visit>) => setVisits((all) => all.map((v) => (v.id === id ? { ...v, ...next } : v)));
  const dated = visits.filter((v) => v.date && v.text.trim()).sort((a, b) => a.date.localeCompare(b.date) || a.id - b.id);

  return (
    <>
      <PageHeader
        title={t("Patient file")}
        subtitle={t("Lab results and scan sizes from each visit, side by side. Read on this device: nothing is sent or kept.")}
        actions={
          <Button
            onClick={() => {
              setVisits(EXAMPLE);
              setExample(true);
            }}
          >
            <Sparkles aria-hidden className="size-4" /> {t("Show an example")}
          </Button>
        }
      />
      <div className="space-y-4">
        {/* Printing gives the brief alone. */}
        <div className="space-y-4 print:hidden">
        {visits.map((visit, i) => (
          <Card key={`${visit.id}-${example}`} title={t("Visit {number}", { number: i + 1 })}>
            <div className="mb-3 flex flex-wrap items-end gap-3">
              <Field label={t("Date")} type="date" value={visit.date} onChange={(event) => change(visit.id, { date: event.target.value })} />
              {visits.length > 1 && (
                <Button onClick={() => setVisits((all) => all.filter((v) => v.id !== visit.id))}>
                  <Trash2 aria-hidden className="size-4" /> {t("Remove this visit")}
                </Button>
              )}
            </div>
            <DocumentInput label={t("Scan report or lab slip")} value={visit.text} onChange={(text) => change(visit.id, { text })} rows={6} example={EXAMPLE[0]!.text} />
          </Card>
        ))}
        <Button onClick={() => setVisits((all) => [...all, { id: Math.max(...all.map((v) => v.id)) + 1, date: today(), text: "" }])} disabled={visits.length >= 12}>
          <Plus aria-hidden className="size-4" /> {t("Add a visit")}
        </Button>
        </div>
        {dated.length > 0 ? (
          <>
            <Brief visits={dated} />
            <div className="space-y-4 print:hidden">
              <LabTable visits={dated} />
              <Response key={String(example)} visits={dated} />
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
