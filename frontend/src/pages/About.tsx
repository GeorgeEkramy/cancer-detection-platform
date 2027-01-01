/** How each model did, on patients and on a collection it had not seen, and where it falls short. */
import { useQuery } from "@tanstack/react-query";
import { Card, Empty, ErrorNote, Loading, PageHeader, Table } from "../components/ui";
import { msg, t } from "../i18n";
import { get } from "../lib/api";
import { decimal, percent, whole } from "../lib/format";
import { ANSWERS, CHECKS, WITHDRAWN } from "../lib/labels";
import type { Measures, ModelInfo, Models, OutlookAbout } from "../lib/types";

/** What differs from check to check: its data, what a missed case is called, what its columns are, its limits. */
const WORDS: Record<string, { data: string; missed: string; unseen?: string; outside: string; shortfalls: string[] }> = {
  breast: {
    data: "BUS-BRA · BUSI · BUS-UCLM (CC BY 4.0)",
    missed: msg("Cancers called benign"),
    outside: msg("Unseen hospital"),
    shortfalls: [
      msg("Among lesions radiologists rate “probably benign” (BI-RADS 3), it called 2 of 7 cancers benign."),
      msg("Outlines are clearly worse on a hospital it was not trained on: check them before using a size."),
      msg("Trained on patients from Brazil and Egypt, tested further in Spain. Doppler and elastography were not measured."),
    ],
  },
  brain: {
    data: "BRISC 2025 · PMRAM (CC BY 4.0)",
    unseen: msg("Unseen pictures"),
    missed: msg("Tumours called no tumour"),
    outside: msg("Other collection"),
    shortfalls: [
      msg("The pictures carry no patient numbers, so slices of one patient may be in both training and testing. The first column is likely optimistic."),
      msg("The other collection shared many pictures with the training set; only those without a copy are scored, with no pituitary tumour among them."),
      msg("It reads one slice and knows three tumour types. It cannot rule out a tumour."),
    ],
  },
  skin: {
    data: "PAD-UFES-20 · ISIC 2024 (CC BY 4.0)",
    missed: msg("Cancer or precancer called benign"),
    outside: msg("Another camera"),
    shortfalls: [
      msg("Nearly all the harmless spots it was tested on were judged by eye, not biopsy. On biopsied spots it answered “not sure” more often than not."),
      msg("On small pictures from a body scanner, another kind of camera, it called 27% of cancers benign."),
      msg("Darker skin is barely tested: nine test pictures. A pen mark beside a spot can sway it."),
    ],
  },
  colon: {
    data: "Kather 2016 · CRC-VAL-HE-7K (CC BY 4.0)",
    missed: msg("Tumour tiles called tumour-free"),
    unseen: msg("Unseen slides"),
    outside: msg("Second tile set"),
    shortfalls: [
      msg("Learnt from seven slides and tested on two, all from one hospital’s archive: a narrow base."),
      msg("The second set comes from the same research group, with its colours evened out by software. Slides from your own laboratory will differ."),
      msg("On that second set it refused nearly one tile in five as the wrong kind of picture."),
    ],
  },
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
        {Object.entries(WITHDRAWN).map(([task, why]) => (
          <Card key={task} title={t("Withdrawn: {check}", { check: t(CHECKS[task]!) })}>
            <p className="text-sm">{t(why)}</p>
          </Card>
        ))}
        <SurvivalResults />
        <Card title={t("What none of them can do")}>
          <ul className="list-disc space-y-2 ps-5 text-sm">
            <li>{t("Screen people without symptoms, or decide against a biopsy.")}</li>
            <li>{t("Turn away every wrong picture: choose the check that matches the picture you have.")}</li>
            <li>{t("Show that results hold for darker skin, or for every ethnicity: the data has too little to tell.")}</li>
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
  const words = WORDS[model.task];
  const rows: [string, (m: Measures) => string][] = [
    [t("Pictures tested"), (m) => whole(m.cases)],
    [t("Area under the ROC curve"), (m) => decimal(m.auc, 3)],
    [t("Accuracy when it does answer"), (m) => share(m.accuracy_when_decided)],
    [t("Answered “not sure”"), (m) => share(m.unsure)],
    [t(words?.missed ?? "Cancers called benign"), (m) => share(m.cancers_called_benign)],
    [t("Outline overlap (Dice)"), (m) => (m.dice === null ? "–" : decimal(m.dice, 3))],
  ];
  if (model.classes.length > 2) {
    for (const name of model.classes.slice(1)) {
      rows.push([t("{kind} found", { kind: t(ANSWERS[name]!) }), (m) => (m.per_class?.[name] ? share(m.per_class[name].found) : "–")]);
    }
  }
  const head = [t("Measure"), words?.unseen ? t(words.unseen) : t("Unseen patients"), ...(model.results.outside ? [t(words?.outside ?? "Other collection")] : [])];

  return (
    <Card title={t(CHECKS[model.task] ?? model.task)} hint={words?.data}>
      <Table caption={t("Results of {check}", { check: t(CHECKS[model.task] ?? model.task) })} head={head}>
        {rows.filter(([, show]) => sides.some((side) => show(side) !== "–")).map(([name, show]) => (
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
        {(words?.shortfalls ?? []).map((line) => (
          <li key={line}>{t(line)}</li>
        ))}
      </ul>
    </Card>
  );
}
