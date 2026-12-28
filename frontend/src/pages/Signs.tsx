/** For patients: tick what you have noticed, and see how soon to get it looked at. Nothing is sent anywhere. */
import { Printer } from "lucide-react";
import { useState } from "react";
import { Button, Card, cx, PageHeader, Warning } from "../components/ui";
import { t, useLanguage } from "../i18n";
import { SIGNS } from "../lib/signs";

export default function Signs() {
  const [ticked, setTicked] = useState<ReadonlySet<string>>(new Set());
  const language = useLanguage();
  const chosen = SIGNS.flatMap(({ items }) => items).filter(({ id }) => ticked.has(id));
  const toggle = (id: string, on: boolean) => {
    const next = new Set(ticked);
    if (on) next.add(id);
    else next.delete(id);
    setTicked(next);
  };

  return (
    <>
      <PageHeader title={t("Warning signs")} subtitle={t("Tick what you have noticed. Nothing you tick leaves your device.")} />
      <section aria-labelledby="emergency" className="rounded-lg border-2 border-danger bg-surface p-3 text-sm print:hidden">
        <h2 id="emergency" className="font-semibold">{t("Call your local emergency number now for:")}</h2>
        <ul className="mt-1 list-disc ps-5">
          <li>{t("A sudden drooping face, weakness or numbness on one side, trouble speaking or seeing, loss of balance, or a very bad headache with no known cause")}</li>
          <li>{t("A first fit, a fit longer than 5 minutes, or trouble breathing or waking after one")}</li>
          <li>{t("Heavy bleeding that will not stop, or trouble breathing")}</li>
        </ul>
      </section>
      <div className="mt-4 grid grid-cols-[minmax(0,1fr)] items-start gap-4 lg:grid-cols-[minmax(0,1.6fr)_minmax(0,1fr)]">
        <Card className="print:hidden">
          <div className="grid gap-x-6 gap-y-4 sm:grid-cols-2">
            {SIGNS.map(({ group, items }) => (
              <fieldset key={group}>
                <legend className="text-sm font-semibold">{t(group)}</legend>
                {items.map(({ id, text }) => (
                  <label key={id} className="flex min-h-11 items-center gap-3 py-1 text-sm">
                    <input type="checkbox" className="size-5 shrink-0" checked={ticked.has(id)} onChange={(event) => toggle(id, event.target.checked)} />
                    {t(text)}
                  </label>
                ))}
              </fieldset>
            ))}
          </div>
        </Card>
        <div aria-live="polite" className="space-y-4 lg:sticky lg:top-4">
          <Card title={t("What to do")}>
            {chosen.length === 0 ? (
              <p className="text-sm">{t("Nothing ticked. That does not mean there is no cancer: if something feels wrong, see a doctor.")}</p>
            ) : (
              <div className="space-y-2 text-sm">
                {chosen.map((sign) => sign.urgent && <Warning key={sign.id}>{t(sign.urgent)}</Warning>)}
                <p className="text-base font-semibold">{t("See a doctor about what you ticked.")}</p>
                <p>{t("If it has lasted a couple of weeks or more, make the appointment now. Do not wait for pain: cancer often causes none.")}</p>
                <p>{t("Most of the time these signs have other causes. Only a doctor can tell.")}</p>
                <p className="pt-1 font-semibold">{t("To tell the doctor")}</p>
                <ul className="list-disc ps-5">
                  {chosen.map((sign) => (
                    <li key={sign.id}>{t(sign.text)}</li>
                  ))}
                </ul>
                <Button onClick={() => window.print()} className={cx("print:hidden")}>
                  <Printer aria-hidden className="size-4" /> {t("Print this list")}
                </Button>
              </div>
            )}
          </Card>
        </div>
      </div>
      <p className="mt-4 max-w-prose text-xs text-ink-soft">
        {t("Adapted from the National Cancer Institute and, for emergencies, the Centers for Disease Control and Prevention of the United States. Neither endorses this page.")}
        {language !== "en" && <> {t("The National Cancer Institute (NCI) does not endorse this translation and no endorsement by NCI should be inferred.")}</>}
      </p>
    </>
  );
}
