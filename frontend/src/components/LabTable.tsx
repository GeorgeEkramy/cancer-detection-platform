/** Every lab test found, one row each, in one unit, with its trend against the range printed on the slip. */
import { Download } from "lucide-react";
import { msg, t } from "../i18n";
import { saveFile } from "../lib/api";
import { dayOf, decimal } from "../lib/format";
import { flag, readLabs, type Result } from "../lib/patient/labs";
import type { Visit } from "../pages/PatientFile";
import { Badge, Button, Card, Table } from "./ui";

export const LAB_NAMES: Record<string, string> = {
  cea: "CEA", ca125: "CA-125", ca199: "CA 19-9", ca153: "CA 15-3", afp: "AFP", psa: "PSA", bhcg: "β-hCG", ldh: "LDH",
  hgb: msg("Haemoglobin"), wbc: msg("White cells"), neutrophils: msg("Neutrophils"), platelets: msg("Platelets"),
  creatinine: msg("Creatinine"), alt: "ALT", ast: "AST", alp: "ALP", bilirubin: msg("Bilirubin"), calcium: msg("Calcium"),
};

const number = (value: number) => decimal(value, value < 10 ? 2 : value % 1 === 0 ? 0 : 1);

/** Values over the visits, with the normal range as a band. The numbers beside it say the same for those who cannot see it. */
function Trend({ points }: { points: Result[] }) {
  const [low, high] = points.at(-1)!.range;
  const all = [...points.map((p) => p.value), ...(low === null ? [] : [low]), ...(high === null ? [] : [high])];
  const bottom = Math.min(...all);
  const span = Math.max(...all) - bottom || 1;
  const x = (i: number) => 4 + (points.length > 1 ? (i * 112) / (points.length - 1) : 56);
  const y = (v: number) => 36 - ((v - bottom) / span) * 32;
  return (
    <svg aria-hidden viewBox="0 0 120 40" className="h-10 w-30" style={{ direction: "ltr" }}>
      <rect x={0} width={120} y={y(high ?? bottom + span)} height={Math.max(y(low ?? bottom) - y(high ?? bottom + span), 1)} fill="var(--ok)" opacity={0.14} />
      <polyline points={points.map((p, i) => `${x(i)},${y(p.value)}`).join(" ")} fill="none" stroke="var(--series-line)" strokeWidth={2} />
      {points.map((p, i) => (
        <circle key={i} cx={x(i)} cy={y(p.value)} r={3} fill={flag(p) === "normal" ? "var(--series-line)" : "var(--series-mark)"} />
      ))}
    </svg>
  );
}

export function LabTable({ visits }: { visits: Visit[] }) {
  // The first line naming a test wins: slips repeat a name in comments.
  const read = visits.map((v) => {
    const found = new Map<string, Result>();
    for (const result of readLabs(v.text)) if (!found.has(result.key)) found.set(result.key, result);
    return found;
  });
  const keys = [...new Set(read.flatMap((found) => [...found.keys()]))];
  if (!keys.length) return null;

  const csv = () => {
    const rows = [["date", "test", "value", "unit", "low", "high", "flag"].join(",")];
    visits.forEach((visit, i) =>
      read[i]!.forEach((r) => rows.push([visit.date, LAB_NAMES[r.key]!.replace(/,/g, " "), r.value, r.unit, r.range[0] ?? "", r.range[1] ?? "", flag(r)].join(","))),
    );
    saveFile(new Blob([`\ufeff${rows.join("\n")}\n`], { type: "text/csv" }), "lab-results.csv");
  };
  const unsure = read.some((found) => [...found.values()].some((r) => r.unsure));

  return (
    <Card className="print:break-inside-avoid" title={t("Lab results")} hint={t("Converted to one unit per test. The shaded band is the range printed on the latest slip, or a usual adult range.")}>
      <Table caption={t("Lab results by visit")} head={[t("Test"), ...visits.map((v) => dayOf(new Date(v.date))), t("Trend")]}>
        {keys.map((key) => {
          const points = read.flatMap((found) => found.get(key) ?? []);
          return (
            <tr key={key}>
              <th scope="row" className="px-3 py-2.5 text-start font-medium">
                {t(LAB_NAMES[key]!)} <span dir="ltr" className="block text-xs font-normal text-ink-soft">{points[0]!.unit}</span>
              </th>
              {read.map((found, i) => {
                const r = found.get(key);
                return (
                  <td key={visits[i]!.id} className="whitespace-nowrap">
                    {r ? (
                      <>
                        {number(r.value)}
                        {r.unsure && <span title={t("No unit found: check this one")}> *</span>}{" "}
                        {flag(r) !== "normal" && <Badge tone="danger">{flag(r) === "low" ? t("Low") : t("High")}</Badge>}
                      </>
                    ) : (
                      "–"
                    )}
                  </td>
                );
              })}
              <td>
                <Trend points={points} />
              </td>
            </tr>
          );
        })}
      </Table>
      {unsure && <p className="mt-2 text-xs text-ink-soft">{t("* No unit was found next to this value, so the number is taken as written. Check it.")}</p>}
      <Button className="mt-3 print:hidden" onClick={csv}>
        <Download aria-hidden className="size-4" /> {t("Download as CSV")}
      </Button>
    </Card>
  );
}
