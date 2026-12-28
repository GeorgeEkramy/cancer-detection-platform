/** The hundred cancers the app knows by name, and which of them it can help look for. */
import { useQuery } from "@tanstack/react-query";
import { ScanSearch } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router";
import { Card, Empty, ErrorNote, Field, Loading, PageHeader } from "../components/ui";
import { t } from "../i18n";
import { get } from "../lib/api";
import { GROUPS } from "../lib/cancer-words";
import type { Cancer } from "../lib/types";

// The image checks and the names of what they were trained on. Everything else is listed only.
const CHECKED: RegExp[] = [
  /breast carcinoma/i,
  /^(glioblastoma|astrocytoma|oligodendroglioma|meningioma)$/i,
];

export default function Cancers() {
  const cancers = useQuery({ queryKey: ["cancers"], queryFn: () => get<Cancer[]>("/cancers"), staleTime: Infinity });
  const [search, setSearch] = useState("");

  if (cancers.isPending) return <Loading />;
  if (cancers.error) return <ErrorNote error={cancers.error} onRetry={() => void cancers.refetch()} />;
  const wanted = search.trim().toLocaleLowerCase();
  // Found by the name in the reader's language or in English.
  const shown = cancers.data.filter((c) => !wanted || t(c.name).toLocaleLowerCase().includes(wanted) || c.name.toLowerCase().includes(wanted));
  const groups = Object.keys(GROUPS).filter((group) => shown.some((c) => c.group === group));

  return (
    <>
      <PageHeader title={t("Cancers covered")} subtitle={t("A catalogue of cancer types. Image checks exist only where enough open, licensed pictures do.")} />
      <div className="mb-4 max-w-sm">
        <Field label={t("Find a cancer")} type="search" value={search} onChange={(event) => setSearch(event.target.value)} />
      </div>
      <p role="status" className="sr-only">
        {t("{count} found", { count: shown.length })}
      </p>
      {!shown.length && <Empty title={t("No cancer by that name")} />}
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {groups.map((group) => (
          <Card key={group} title={t(GROUPS[group]!)}>
            <ul className="space-y-2 text-sm">
              {shown
                .filter((c) => c.group === group)
                .map((c) => (
                  <li key={c.name}>
                    {t(c.name)}
                    {c.note && <span className="block text-xs text-ink-soft">{t(c.note)}</span>}
                    {CHECKED.some((check) => check.test(c.name)) && (
                      <Link to="/" className="inline-flex min-h-11 items-center gap-1 font-medium text-brand underline">
                        <ScanSearch aria-hidden className="size-4" /> {t("Image check")}
                      </Link>
                    )}
                  </li>
                ))}
            </ul>
          </Card>
        ))}
      </div>
    </>
  );
}
