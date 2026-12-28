/** How each model did, on patients and on a collection it had not seen, and where it falls short. */
import { useQuery } from "@tanstack/react-query";
import { Card, Empty, ErrorNote, Loading, PageHeader, Table } from "../components/ui";
import { msg, t } from "../i18n";
import { get } from "../lib/api";
import { decimal, percent, whole } from "../lib/format";
import { ANSWERS, CHECKS } from "../lib/labels";
import type { Measures, ModelInfo, Models, OutlookAbout } from "../lib/types";

const SHORTFALLS: Record<string, string[]> = {
  breast: [
    msg("Among lesions radiologists rate “probably benign” (BI-RADS 3), it called 2 of 7 cancers benign."),
    msg("Outlines are clearly worse on a hospital it was not trained on: check them before using a size."),
    msg("Trained on patients from Brazil and Egypt, tested further in Spain. Doppler and elastography were not measured."),
  ],
  brain: [
    msg("The pictures carry no patient numbers, so slices of one patient may be in both training and testing. The first column is likely optimistic."),
    msg("The other collection shared many pictures with the training set; only those without a copy are scored, with no pituitary tumour among them."),
    msg("It reads one slice and knows three tumour types. It cannot rule out a tumour."),
  ],
};
const DATA: Record<string, string> = {
  breast: "BUS-BRA · BUSI · BUS-UCLM (CC BY 4.0)",
  brain: "BRISC 2025 · PMRAM (CC BY 4.0)",
};

export default function About() {
  const models = useQuery({ queryKey: ["models"], queryFn: () => get<Models>("/models") });
  if (models.isPending) return <Loading />;
  if (models.error) return <ErrorNote error={models.error} onRetry={() => void models.refetch()} />;
  const installed = Object.values(models.data);

  return (
    <>
      <PageHeader title={t("How good is it")} subtitle={t("Measured on the files that run here, on pictures kept away from training.")} />
      {!installed.length && <Empty title={t("This check is not installed on this server.")} />}
      <div className="space-y-4">
        {installed.map((model) => (
          <Model key={model.task} model={model} />
        ))}
        <SurvivalResults />
        <Card title={t("What none of them can do")}>
          <ul className="list-disc space-y-2 ps-5 text-sm">
            <li>{t("Screen people without symptoms, or decide against a biopsy.")}</li>
            <li>{t("Show whether results differ by age or ethnicity: the data does not record them.")}</li>
            <li>{t("Replace a radiologist or a pathologist. It has no regulatory approval.")}</li>
          </ul>
        </Card>
      </div>
    </>
  );
}

const share = (value: number) => percent(value, 1);
const SHIPPED = "Cox, one baseline per cancer"; // the survival model the server runs, as survival.py names it

/** Nothing is shown where no survival model has been fitted. */
function SurvivalResults() {
  const about = useQuery({ queryKey: ["outlook"], queryFn: () => get<OutlookAbout>("/outlook"), retry: false });
  const { OS: alive, PFI: free } = about.data?.results ?? {};
  if (!alive || !free) return null;
  const rows: [string, string, string][] = [
    [t("Patients learnt from"), whole(alive.patients.train), whole(free.patients.train)],
    [t("Patients tested"), whole(alive.patients.test), whole(free.patients.test)],
    [t("Pairs put in the right order"), share(alive.models[SHIPPED]!.test), share(free.models[SHIPPED]!.test)],
    [t("The same, at another programme"), alive.outside ? share(alive.outside.concordance) : "–", "–"],
  ];
  return (
    <Card title={t("Survival outlook")} hint="TCGA · TCGA-CDR · CPTAC (NIH)">
      <Table caption={t("Results of {check}", { check: t("Survival outlook") })} head={[t("Measure"), t("Alive"), t("No progression of the cancer")]}>
        {rows.map(([name, ...values]) => (
          <tr key={name}>
            <th scope="row" className="px-3 py-2.5 text-start font-normal">
              {name}
            </th>
            {values.map((value, i) => (
              <td key={i}>{value}</td>
            ))}
          </tr>
        ))}
      </Table>
      <h3 className="mt-4 font-medium">{t("Where it falls short")}</h3>
      <ul className="mt-1 list-disc space-y-1 ps-5 text-sm">
        <li>{t("It knows the cancer, age, sex, stage and grade only: not the treatment, the spread or the genes.")}</li>
        <li>{t("Survival has improved for several cancers since these patients were treated.")}</li>
        <li>{t("Two times in three or so, it picks which of two patients did worse. That is a rough guide, not a forecast.")}</li>
      </ul>
    </Card>
  );
}

function Model({ model }: { model: ModelInfo }) {
  const sides = [model.results.test, model.results.outside].filter((side): side is Measures => !!side);
  const breast = model.task === "breast";
  const rows: [string, (m: Measures) => string][] = [
    [t("Pictures tested"), (m) => whole(m.cases)],
    [t("Area under the ROC curve"), (m) => decimal(m.auc, 3)],
    [t("Accuracy when it does answer"), (m) => share(m.accuracy_when_decided)],
    [t("Answered “not sure”"), (m) => share(m.unsure)],
    [breast ? t("Cancers called benign") : t("Tumours called no tumour"), (m) => share(m.cancers_called_benign)],
    [t("Outline overlap (Dice)"), (m) => (m.dice === null ? "–" : decimal(m.dice, 3))],
  ];
  if (model.classes.length > 2) {
    for (const name of model.classes.slice(1)) {
      rows.push([t("{kind} found", { kind: t(ANSWERS[name]!) }), (m) => (m.per_class?.[name] ? share(m.per_class[name].found) : "–")]);
    }
  }
  const head = [t("Measure"), t("Unseen patients"), ...(model.results.outside ? [breast ? t("Unseen hospital") : t("Other collection")] : [])];

  return (
    <Card title={t(CHECKS[model.task] ?? model.task)} hint={DATA[model.task]}>
      <Table caption={t("Results of {check}", { check: t(CHECKS[model.task] ?? model.task) })} head={head}>
        {rows.map(([name, show]) => (
          <tr key={name}>
            <th scope="row" className="px-3 py-2.5 text-start font-normal">
              {name}
            </th>
            {sides.map((side, i) => (
              <td key={i}>{show(side)}</td>
            ))}
          </tr>
        ))}
      </Table>
      <h3 className="mt-4 font-medium">{t("Where it falls short")}</h3>
      <ul className="mt-1 list-disc space-y-1 ps-5 text-sm">
        {(SHORTFALLS[model.task] ?? []).map((line) => (
          <li key={line}>{t(line)}</li>
        ))}
      </ul>
    </Card>
  );
}
