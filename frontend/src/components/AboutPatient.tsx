/** A few questions about the patient, for checks that use them. Everything is optional. */
import { t } from "../i18n";
import { REGIONS, SYMPTOMS } from "../lib/labels";
import type { ModelInfo } from "../lib/types";
import { Field, Select } from "./ui";

/** Only what was actually answered: an age, a place, and the boxes that are ticked. */
export type PatientAnswers = { age?: number; region?: string; [symptom: string]: number | string | boolean | undefined };

export function AboutPatient({ asked, value, onChange }: { asked: NonNullable<ModelInfo["answers"]>; value: PatientAnswers; onChange: (next: PatientAnswers) => void }) {
  const set = (key: string, answer: number | string | boolean | undefined) => {
    const next = { ...value, [key]: answer };
    if (answer === undefined) delete next[key];
    onChange(next);
  };
  return (
    <fieldset className="mt-4 border-t border-line pt-3">
      <legend className="pe-2 text-sm font-semibold">{t("About the patient (optional)")}</legend>
      <div className="grid gap-4 sm:grid-cols-2">
        <Field
          label={t("Age in years")}
          type="number"
          min="0"
          max="120"
          inputMode="numeric"
          value={value.age ?? ""}
          onChange={(event) => {
            const age = Number(event.target.value);
            set("age", event.target.value !== "" && Number.isInteger(age) && age >= 0 && age <= 120 ? age : undefined);
          }}
        />
        <Select label={t("Where is the spot?")} value={value.region ?? ""} onChange={(event) => set("region", event.target.value || undefined)}>
          <option value="">{t("Not given")}</option>
          {asked.regions.map((region) => (
            <option key={region} value={region}>
              {t(REGIONS[region] ?? region)}
            </option>
          ))}
        </Select>
      </div>
      <div className="mt-2 grid gap-x-4 sm:grid-cols-2">
        {asked.symptoms.map((symptom) => (
          <label key={symptom} className="flex min-h-11 items-center gap-2 text-sm">
            <input type="checkbox" className="size-5" checked={Boolean(value[symptom])} onChange={(event) => set(symptom, event.target.checked || undefined)} />
            {t(SYMPTOMS[symptom] ?? symptom)}
          </label>
        ))}
      </div>
      <p className="text-xs text-ink-soft">{t("Tick what applies. A box left empty counts as no.")}</p>
    </fieldset>
  );
}
