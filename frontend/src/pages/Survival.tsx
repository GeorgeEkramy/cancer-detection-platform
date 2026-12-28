/** A few facts about a patient's cancer in; what happened to past patients like them out. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { type FormEvent } from "react";
import { type Line, SurvivalChart } from "../components/SurvivalChart";
import { Button, Card, ErrorNote, Field, Loading, PageHeader, Select, Table, Warning } from "../components/ui";
import { msg, t } from "../i18n";
import { get, post } from "../lib/api";
import { decimal, percent, whole } from "../lib/format";
import { CANCER_TYPES } from "../lib/labels";
import type { OutlookAbout, Outlooks } from "../lib/types";

const MEASURES = [
  { key: "OS", name: msg("Alive"), color: "var(--series-line)", dashed: false },
  { key: "PFI", name: msg("No progression of the cancer"), color: "var(--series-2)", dashed: true },
] as const;
const ANSWERED: Record<string, string> = { age: msg("Age"), sex: msg("Sex"), stage: msg("Stage"), grade: msg("Grade") };
const FEW_EVENTS = 50;

export default function Survival() {
  const about = useQuery({ queryKey: ["outlook"], queryFn: () => get<OutlookAbout>("/outlook") });
  const estimate = useMutation({ mutationFn: (patient: Record<string, unknown>) => post<Outlooks>("/outlook", patient) });

  if (about.isPending) return <Loading />;
  if (about.error) return <ErrorNote error={about.error} onRetry={() => void about.refetch()} />;

  const nameOf = (code: string) => t(CANCER_TYPES[code] ?? about.data.types[code]!);
  const submit = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const given = [...new FormData(event.currentTarget)].filter(([, value]) => value !== "");
    estimate.mutate(Object.fromEntries(given.map(([key, value]) => [key, key === "age" ? Number(value) : value])));
  };
  const lines: Line[] = MEASURES.flatMap(({ key, name, color, dashed }) => {
    const outlook = estimate.data?.[key];
    return outlook ? [{ name: t(name), color, dashed, outlook }] : [];
  });
  const first = lines[0]?.outlook;

  return (
    <>
      <PageHeader title={t("Survival outlook")} subtitle={t("What happened to past patients with a cancer like this one.")} />
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.6fr)]">
        <Card>
          <form onSubmit={submit} onChange={() => estimate.reset()} className="space-y-4">
            <Select label={t("Cancer")} name="type" required defaultValue="">
              <option value="" disabled>
                {t("Choose a cancer")}
              </option>
              {Object.keys(about.data.types)
                .sort((a, b) => nameOf(a).localeCompare(nameOf(b)))
                .map((code) => (
                  <option key={code} value={code}>
                    {nameOf(code)}
                  </option>
                ))}
            </Select>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label={t("Age at diagnosis")} name="age" type="number" min="0" max="120" step="1" inputMode="numeric" />
              <Select label={t("Sex")} name="sex">
                <option value="">{t("Not given")}</option>
                <option value="female">{t("Female")}</option>
                <option value="male">{t("Male")}</option>
              </Select>
              <Select label={t("Stage")} name="stage">
                <option value="">{t("Not known or not staged")}</option>
                {["I", "II", "III", "IV"].map((stage) => (
                  <option key={stage}>{stage}</option>
                ))}
              </Select>
              <Select label={t("Grade")} name="grade">
                <option value="">{t("Not known or not graded")}</option>
                {["G1", "G2", "G3", "G4"].map((grade) => (
                  <option key={grade}>{grade}</option>
                ))}
              </Select>
            </div>
            <Button type="submit" variant="primary" busy={estimate.isPending}>
              {t("Show the outlook")}
            </Button>
          </form>
        </Card>

        <div className="min-w-0 space-y-4" aria-live="polite">
          {estimate.error && <ErrorNote error={estimate.error} />}
          <Warning>{t("This is what happened to past patients, most treated in the United States before 2015. It is not a forecast for one person, and it knows nothing about the treatment.")}</Warning>
          {first && (
            <>
              <Card title={t("Share of patients")}>
                <Table caption={t("Share of patients")} head={[t("After"), ...lines.map((line) => line.name)]} className="[&_th]:whitespace-normal">
                  {first.years.map((year, at) => (
                    <tr key={year}>
                      <th scope="row" className="px-3 py-2.5 text-start font-medium whitespace-nowrap">
                        {year === 1 ? t("1 year") : t("{count} years", { count: whole(year) })}
                      </th>
                      {lines.map((line) => (
                        <td key={line.name}>
                          <strong className="block text-base">{percent(line.outlook.survival[at]!)}</strong>
                          <span className="text-ink-soft">{t("range {low} to {high}", { low: percent(line.outlook.low[at]!), high: percent(line.outlook.high[at]!) })}</span>
                        </td>
                      ))}
                    </tr>
                  ))}
                </Table>
                {lines.length > 1 && (
                  <p className="mt-2 text-xs text-ink-soft">{t("Progression means the cancer grew, spread or came back, or caused a death. A death from another cause does not count, so this line can be above the survival line.")}</p>
                )}
                <div className="mt-4">
                  <SurvivalChart lines={lines} />
                </div>
              </Card>
              <Card title={t("What moves this estimate")}>
                {Object.keys(first.inputs).length ? (
                  <ul className="space-y-1 text-sm">
                    {Object.entries(first.inputs).map(([name, ratio]) => (
                      <li key={name}>{t("{answer}: risk of death × {ratio}", { answer: t(ANSWERED[name]!), ratio: decimal(ratio) })}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="text-sm">{t("Only the cancer was given, so this is its average patient.")}</p>
                )}
                <p className="mt-2 text-xs text-ink-soft">{t("Compared with the average patient with this cancer: above 1 is more risk, below 1 is less.")} {t("This is what went together in past patients, not what changing anything would do.")}</p>
              </Card>
              <Card title={t("How much to trust it")}>
                <p className="text-sm">{t("Based on {patients} patients with this cancer, {events} of whom died.", { patients: whole(first.patients), events: whole(first.events) })}</p>
                <p className="mt-2 text-sm">
                  {first.concordance === null
                    ? t("Too few of the patients kept for testing died to check the estimate for this cancer.")
                    : t("Tested on other patients: of two with this cancer, the one who died first had been given the higher risk {share} of the time. A coin toss is 50%.", { share: percent(first.concordance) })}
                </p>
                {first.events < FEW_EVENTS && <div className="mt-2"><Warning>{t("Very few deaths are on record for this cancer: read the range, not the single number.")}</Warning></div>}
              </Card>
            </>
          )}
        </div>
      </div>
    </>
  );
}
