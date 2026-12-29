/** The model's answer in words and numbers, with what to keep in mind and a way to put it on the worklist. */
import { useState } from "react";
import { Link } from "react-router";
import { t } from "../i18n";
import { post } from "../lib/api";
import { isDemo, useAuth } from "../lib/auth";
import { chance, decimal, whole } from "../lib/format";
import { ANSWERS, CHECKS, CHECK_WORDS, classesOf, toneOf } from "../lib/labels";
import type { Analysis, Case } from "../lib/types";
import { Action, text } from "./Action";
import { Badge, Bar, Card, Field, Warning } from "./ui";

// What a reassuring answer does not mean, for each check.
export function Finding({ task, result, reading, mm, onUse }: { task: string; result: Analysis; reading: string; mm?: number | null; onUse: (task: string) => void }) {
  const { session } = useAuth();
  const [spacing, setSpacing] = useState(mm ? String(Number(mm.toFixed(4))) : ""); // millimetres per pixel, from the scanner
  const [kept, setKept] = useState<Case | null>(null);
  const { answer, probability, probabilities, lesion } = result;
  if (answer === "other_kind") {
    const other = result.looks_like;
    return (
      <Warning>
        {result.reason === "blurred"
          ? t("This picture is too blurred to read. Use the original file from the machine, not a photograph of the screen or a forwarded copy.")
          : t(CHECK_WORDS[task]!.wrong)}
        {other && (
          <span className="mt-2 block">
            {t("It looks like a picture for another check: {check}.", { check: t(CHECKS[other] ?? other) })}{" "}
            <button type="button" className="inline-flex min-h-11 items-center underline" onClick={() => onUse(other)}>
              {t("Use that check")}
            </button>
          </span>
        )}
      </Warning>
    );
  }
  const scale = Number(spacing);
  const safe = classesOf(task)[0];

  return (
    <Card title={t("Second opinion")}>
      <div role="status" className="flex flex-wrap items-center gap-3">
        <Badge tone={toneOf(task, answer)}>{t(ANSWERS[answer]!)}</Badge>
        <p className="text-sm">
          {t(CHECK_WORDS[task]!.of, { chance: chance(probability!) })}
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
          {task === "breast" && lesion.tall && <p className="text-sm font-medium">{t("This outline is taller than it is wide, a warning sign on ultrasound. In testing, cancers had this shape more often than harmless lumps.")}</p>}
          <div className="max-w-xs">
            <Field label={t("Millimetres per pixel")} hint={t("From the scanner or the DICOM header, to read the size in mm.")} type="number" min="0.01" max="10" step="any" inputMode="decimal" value={spacing} onChange={(event) => setSpacing(event.target.value)} />
          </div>
          {scale > 0 && scale <= 10 && (
            <p className="text-sm font-medium">{t("About {long} × {short} mm. Check it against your own calipers.", { long: decimal(lesion.long * scale, 1), short: decimal(lesion.short * scale, 1) })}</p>
          )}
        </div>
      )}

      <div className="mt-4 space-y-3 border-t border-line pt-4">
        {answer === safe && <Warning>{t(CHECK_WORDS[task]!.limit)}</Warning>}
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
              setKept(await post<Case>("/cases", { title: text(form, "title"), receipt: result.receipt, reading: reading || null }))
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
