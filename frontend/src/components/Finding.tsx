/** The model's answer in words and numbers, with what to keep in mind and a way to put it on the worklist. */
import { useState } from "react";
import { Link } from "react-router";
import { msg, t } from "../i18n";
import { post } from "../lib/api";
import { isDemo, useAuth } from "../lib/auth";
import { chance, decimal, whole } from "../lib/format";
import { ANSWERS, classesOf, toneOf } from "../lib/labels";
import type { Analysis, Case } from "../lib/types";
import { Action, text } from "./Action";
import { Badge, Bar, Card, Field, Warning } from "./ui";

// What a reassuring answer does not mean, for each check.
const LIMITS: Record<string, string> = {
  breast: msg("A benign answer is no reason to skip follow-up or a biopsy that is otherwise indicated. Among lesions rated BI-RADS 3, it called 2 of 7 cancers benign."),
  brain: msg("One slice without a tumour does not rule one out elsewhere in the brain. The model only knows glioma, meningioma and pituitary tumours."),
  skin: msg("A benign answer does not rule out cancer. A spot that grows, bleeds, changes or does not heal needs a doctor to look at it."),
};
const WRONG_PICTURE: Record<string, string> = {
  breast: msg("This does not look like a breast ultrasound picture, so no answer is given."),
  brain: msg("This does not look like a brain MRI slice, so no answer is given."),
  skin: msg("This does not look like a photograph of a skin spot, so no answer is given."),
};
// The probability shown is of anything but the harmless answer.
const OF: Record<string, string> = {
  breast: msg("Probability of malignancy: {chance}"),
  brain: msg("Probability of a tumour: {chance}"),
  skin: msg("Probability of cancer or precancer: {chance}"),
};

export function Finding({ task, result, reading }: { task: string; result: Analysis; reading: string }) {
  const { session } = useAuth();
  const [spacing, setSpacing] = useState(""); // millimetres per pixel, from the scanner
  const [kept, setKept] = useState<Case | null>(null);
  const { answer, probability, probabilities, lesion } = result;
  if (answer === "other_kind") return <Warning>{t(WRONG_PICTURE[task]!)}</Warning>;
  const scale = Number(spacing);
  const safe = classesOf(task)[0];

  return (
    <Card title={t("Second opinion")}>
      <div role="status" className="flex flex-wrap items-center gap-3">
        <Badge tone={toneOf(task, answer)}>{t(ANSWERS[answer]!)}</Badge>
        <p className="text-sm">
          {t(OF[task]!, { chance: chance(probability!) })}
        </p>
      </div>
      {answer === "unsure" && <p className="mt-2 text-sm">{t("The model cannot tell. Decide as you would without it.")}</p>}
      {reading && (
        <p className="mt-2 text-sm font-medium">
          {reading === answer
            ? t("You and the model agree.")
            : t("You said “{yours}”; the model says “{theirs}”.", { yours: t(ANSWERS[reading]!), theirs: t(ANSWERS[answer]!) })}
        </p>
      )}

      <ul className="mt-4 space-y-2">
        {Object.entries(probabilities!).map(([name, share]) => (
          <li key={name} className="grid grid-cols-[minmax(6rem,9rem)_1fr_auto] items-center gap-3 text-sm">
            <span>{t(ANSWERS[name]!)}</span>
            <Bar share={share} color={name === safe ? "var(--ok)" : "var(--danger)"} />
            <span className="tabular text-end">{chance(share)}</span>
          </li>
        ))}
      </ul>

      {lesion && (
        <div className="mt-4 space-y-2 border-t border-line pt-4">
          <p className="text-sm">{t("Outlined area: {long} × {short} pixels (longest × across).", { long: whole(lesion.long), short: whole(lesion.short) })}</p>
          <div className="max-w-xs">
            <Field label={t("Millimetres per pixel")} hint={t("From the scanner or the DICOM header, to read the size in mm.")} type="number" min="0.01" max="10" step="any" inputMode="decimal" value={spacing} onChange={(event) => setSpacing(event.target.value)} />
          </div>
          {scale > 0 && scale <= 10 && (
            <p className="text-sm font-medium">{t("About {long} × {short} mm. Check it against your own calipers.", { long: decimal(lesion.long * scale, 1), short: decimal(lesion.short * scale, 1) })}</p>
          )}
        </div>
      )}

      <div className="mt-4 space-y-3 border-t border-line pt-4">
        {answer === safe && <Warning>{t(LIMITS[task]!)}</Warning>}
        <p className="text-sm text-ink-soft">{t("A second opinion for a clinician, not a diagnosis. It has no regulatory approval.")}</p>
        {isDemo(session) ? (
          <p className="text-sm text-ink-soft">{t("The demo is shared, so nothing can be saved in it. Create your own account to keep your results.")}</p>
        ) : kept ? (
          <p role="status" className="text-sm font-medium">
            {t("Saved to your worklist.")}{" "}
            <Link to="/worklist" className="text-brand underline">
              {t("Open the worklist")}
            </Link>
          </p>
        ) : (
          <Action
            label={t("Save to worklist")}
            submit={async (form) =>
              setKept(await post<Case>("/cases", { task, title: text(form, "title"), answer, probability, reading: reading || null }))
            }
          >
            <div className="max-w-xs">
              <Field label={t("Your label")} name="title" required maxLength={80} hint={t("A study or bed number, never the patient's name.")} />
            </div>
          </Action>
        )}
      </div>
    </Card>
  );
}
