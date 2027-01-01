/** Saved answers, the most worrying open ones first; outcomes added later show how often each side was right. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { Badge, Button, Card, Empty, ErrorNote, Loading, PageHeader, Stat } from "../components/ui";
import { t } from "../i18n";
import { download, get, post, remove } from "../lib/api";
import { isDemo, useAuth } from "../lib/auth";
import { chance, dateTime, whole } from "../lib/format";
import { ANSWERS, CHECKS, WITHDRAWN, classesOf, toneOf } from "../lib/labels";
import { notify } from "../lib/notify";
import type { Agreement, Case, CasePage, Tally } from "../lib/types";

const PAGE = 50;

export default function Worklist() {
  const { session } = useAuth();
  const [offset, setOffset] = useState(0);
  const queries = useQueryClient();
  const cases = useQuery({ queryKey: ["cases", offset], queryFn: () => get<CasePage>(`/cases?offset=${offset}&limit=${PAGE}`) });
  const agreement = useQuery({ queryKey: ["cases", "agreement"], queryFn: () => get<Agreement>("/cases/agreement") });
  const [asked, setAsked] = useState<number | null>(null); // the case waiting for "yes, delete"
  const changed = () => queries.invalidateQueries({ queryKey: ["cases"] });
  const fail = (error: unknown) => notify({ error });
  const outcome = useMutation({ mutationFn: (c: { id: number; outcome: string }) => post<Case>(`/cases/${c.id}`, { outcome: c.outcome }, "PATCH"), onSuccess: changed, onError: fail });
  const drop = useMutation({ mutationFn: (id: number) => remove(`/cases/${id}`), onSuccess: changed, onError: fail });
  const locked = isDemo(session);

  if (cases.isPending) return <Loading />;
  if (cases.error) return <ErrorNote error={cases.error} onRetry={() => void cases.refetch()} />;
  const { items, total } = cases.data;

  return (
    <>
      <PageHeader title={t("Worklist")} subtitle={t("Open cases first, the most worrying at the top.")} />
      {locked && <p className="mb-3 text-sm text-ink-soft">{t("These are made-up examples. Create your own account to keep real results.")}</p>}
      {!total ? (
        <Card>
          <Empty title={t("Nothing on your worklist yet")}>
            <Link to="/" className="font-medium text-brand underline">
              {t("Check a scan")}
            </Link>
          </Empty>
        </Card>
      ) : (
        <Card>
          {/* One row per case on a wide screen, stacked on a phone: nothing is ever off the side. */}
          <ul aria-label={t("Saved cases")} className="divide-y divide-line">
            {items.map((c) => (
              <li key={c.id} className="grid grid-cols-2 items-center gap-x-4 gap-y-3 py-4 first:pt-0 last:pb-0 xl:grid-cols-[minmax(0,1.4fr)_1fr_1fr_minmax(0,1.2fr)_auto]">
                <div className="col-span-2 min-w-0 xl:col-span-1">
                  <h2 className="font-medium wrap-anywhere">{c.title}</h2>
                  <p className="text-xs text-ink-soft">
                    {t(CHECKS[c.task] ?? c.task)} · {dateTime(c.created_at)}
                  </p>
                  {c.task in WITHDRAWN && <Badge tone="warn">{t("Check withdrawn")}</Badge>}
                </div>
                <div className="text-sm">
                  <span className="block text-xs text-ink-soft">{t("Model")}</span>
                  <Badge tone={toneOf(c.task, c.answer)}>{t(ANSWERS[c.answer]!)}</Badge> <span className="tabular">{chance(c.probability)}</span>
                </div>
                <div className="text-sm">
                  <span className="block text-xs text-ink-soft">{t("Your reading")}</span>
                  {c.reading ? t(ANSWERS[c.reading]!) : "–"}
                </div>
                <label className="min-w-0 text-sm">
                  <span className="block text-xs text-ink-soft">{t("What it turned out to be")}</span>
                  <select
                    aria-label={t("What {label} turned out to be", { label: c.title })}
                    className="min-h-11 w-full rounded-lg border border-line bg-surface px-2 text-base sm:text-sm"
                    value={c.outcome ?? ""}
                    disabled={locked}
                    onChange={(event) => outcome.mutate({ id: c.id, outcome: event.target.value })}
                  >
                    <option value="" disabled>
                      {t("Not known yet")}
                    </option>
                    {classesOf(c.task).map((name) => (
                      <option key={name} value={name}>
                        {t(ANSWERS[name]!)}
                      </option>
                    ))}
                  </select>
                </label>
                <div className="flex justify-end gap-2">
                  <Button aria-label={t("Download {label} as a FHIR report", { label: c.title })} title={t("FHIR report")} className="min-w-11 px-0" onClick={() => void download(`/cases/${c.id}/fhir`, `case-${c.id}.json`).catch(fail)}>
                    <Download aria-hidden className="size-4" />
                  </Button>
                  {asked === c.id ? (
                    <Button variant="danger" autoFocus onBlur={() => setAsked(null)} busy={drop.isPending} onClick={() => drop.mutate(c.id)}>
                      {t("Delete for good?")}
                    </Button>
                  ) : (
                    <Button aria-label={t("Delete {label}", { label: c.title })} title={t("Delete")} className="min-w-11 px-0" disabled={locked} onClick={() => setAsked(c.id)}>
                      <Trash2 aria-hidden className="size-4" />
                    </Button>
                  )}
                </div>
              </li>
            ))}
          </ul>
          {total > PAGE && (
            <div className="mt-3 flex items-center justify-end gap-2">
              <span className="text-sm text-ink-soft">{t("{from} to {to} of {total}", { from: offset + 1, to: offset + items.length, total })}</span>
              <Button disabled={!offset} onClick={() => setOffset(offset - PAGE)}>
                {t("Previous")}
              </Button>
              <Button disabled={offset + PAGE >= total} onClick={() => setOffset(offset + PAGE)}>
                {t("Next")}
              </Button>
            </div>
          )}
        </Card>
      )}
      {agreement.data && agreement.data.with_outcome > 0 && (
        <section aria-labelledby="record" className="mt-6">
          <h2 id="record" className="text-lg font-semibold">
            {t("How often each was right, on your own cases")}
          </h2>
          <p className="text-sm text-ink-soft">{t("Counted on cases whose outcome you have entered. A few cases say little.")}</p>
          <Record title={t("The model")} tally={agreement.data.model} />
          <Record title={t("Your first reading")} tally={agreement.data.reader} />
        </section>
      )}
    </>
  );
}

function Record({ title, tally }: { title: string; tally: Tally }) {
  if (!tally.cases) return null;
  return (
    <div className="mt-3">
      <h3 className="mb-2 font-medium">{title}</h3>
      <div className="grid gap-3 sm:grid-cols-3">
        <Stat label={t("Right")} value={t("{right} of {cases}", { right: whole(tally.right), cases: whole(tally.cases) })} />
        <Stat label={t("Answered “not sure”")} value={whole(tally.unsure)} />
        <Stat label={t("Findings called harmless")} value={t("{right} of {cases}", { right: whole(tally.missed), cases: whole(tally.to_find) })} />
      </div>
    </div>
  );
}
