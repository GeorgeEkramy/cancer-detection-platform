/** Search the hospital's DICOMweb archive and bring one rendered picture into the check. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { Search } from "lucide-react";
import { type FormEvent, useState } from "react";
import { locale, msg, t } from "../i18n";
import { archiveImage, archiveInstances, archiveSeries, archiveStudies, type ArchiveSearchBy } from "../lib/api";
import { whole } from "../lib/format";
import type { ArchiveInstance, ArchiveSeries, ArchiveStudy } from "../lib/types";
import { Button, Card, ErrorNote, Field, Loading, Select, Table } from "./ui";

const BY = {
  name: msg("Patient name"),
  patient_id: msg("Patient ID"),
  accession: msg("Accession number"),
} as const satisfies Record<ArchiveSearchBy, string>;

/** The archive writes dates as YYYYMMDD; show them the reader's way. */
function studyDay(value: string) {
  const match = /^(\d{4})(\d{2})(\d{2})$/.exec(value);
  if (!match) return value;
  const date = new Date(Date.UTC(Number(match[1]), Number(match[2]) - 1, Number(match[3])));
  return new Intl.DateTimeFormat(locale(), { dateStyle: "medium", timeZone: "UTC" }).format(date);
}

function seriesName(item: ArchiveSeries) {
  const name = [item.modality, item.description].filter(Boolean).join(" · ") || item.series;
  return item.instances_count === null ? name : `${name} (${whole(item.instances_count)})`;
}

export function HospitalArchive({ onUse, onClose }: { onUse: (picture: Blob) => void; onClose: () => void }) {
  const [by, setBy] = useState<ArchiveSearchBy>("name");
  const [term, setTerm] = useState("");
  const [date, setDate] = useState("");
  const [study, setStudy] = useState<ArchiveStudy | null>(null);
  const [series, setSeries] = useState<ArchiveSeries | null>(null);
  const [instance, setInstance] = useState<ArchiveInstance | null>(null);

  const search = useMutation({
    mutationFn: (asked: { by: ArchiveSearchBy; term: string; date: string }) =>
      archiveStudies(asked.by, asked.term, asked.date),
  });
  const seriesList = useQuery({
    queryKey: ["archive-series", study?.study],
    queryFn: () => archiveSeries(study!.study),
    enabled: Boolean(study),
  });
  const instanceList = useQuery({
    queryKey: ["archive-instances", study?.study, series?.series],
    queryFn: () => archiveInstances(study!.study, series!.series),
    enabled: Boolean(study && series),
  });
  const bring = useMutation({
    mutationFn: (chosen: { study: string; series: string; instance: string }) =>
      archiveImage(chosen.study, chosen.series, chosen.instance),
    onSuccess: (picture) => onUse(picture),
  });

  // A series with one picture needs no second choice.
  const picked = instance ?? (instanceList.data?.length === 1 ? instanceList.data[0]! : null);

  function find(event: FormEvent) {
    event.preventDefault();
    setStudy(null);
    setSeries(null);
    setInstance(null);
    bring.reset();
    search.reset();
    search.mutate({ by, term: term.trim(), date });
  }

  function chooseStudy(item: ArchiveStudy) {
    setStudy(item);
    setSeries(null);
    setInstance(null);
    bring.reset();
  }

  return (
    <Card title={t("Search the hospital archive")}>
      <form onSubmit={find} className="grid gap-3 sm:grid-cols-2">
        <Select label={t("Search by")} value={by} onChange={(event) => setBy(event.target.value as ArchiveSearchBy)}>
          {(Object.keys(BY) as ArchiveSearchBy[]).map((key) => (
            <option key={key} value={key}>
              {t(BY[key])}
            </option>
          ))}
        </Select>
        <Field
          label={t(BY[by])}
          value={term}
          onChange={(event) => setTerm(event.target.value)}
          maxLength={100}
          required
          autoComplete="off"
        />
        <Field
          label={t("Study date (optional)")}
          type="date"
          value={date}
          onChange={(event) => setDate(event.target.value)}
        />
        <div className="flex items-end">
          <Button type="submit" variant="primary" busy={search.isPending} disabled={!term.trim()} className="w-full sm:w-auto">
            <Search aria-hidden className="size-4" /> {t("Search")}
          </Button>
        </div>
      </form>

      {search.error !== null && (
        <div className="mt-3">
          <ErrorNote error={search.error} onRetry={() => search.mutate(search.variables!)} />
        </div>
      )}
      {search.isSuccess && search.data.length === 0 && (
        <p className="mt-3 text-sm text-ink-soft">{t("No matching studies were found in the hospital archive.")}</p>
      )}
      {search.data && search.data.length > 0 && (
        <div className="mt-4">
          <Table caption={t("Studies in the hospital archive")} head={[t("Date"), t("Patient"), t("Study"), t("Action")]}>
            {search.data.map((item) => (
              <tr key={item.study}>
                <td className="whitespace-nowrap">{studyDay(item.study_date)}</td>
                <td>
                  <div>{item.patient_name}</div>
                  <div className="text-xs text-ink-soft">{item.patient_id}</div>
                </td>
                <td>
                  <div>{item.description}</div>
                  <div className="text-xs text-ink-soft">{item.modalities.join(", ")}</div>
                </td>
                <td>
                  <Button
                    onClick={() => chooseStudy(item)}
                    aria-pressed={study?.study === item.study}
                    aria-label={`${t("Choose")} ${item.description || item.patient_name || t("Study")}`}
                  >
                    {t("Choose")}
                  </Button>
                </td>
              </tr>
            ))}
          </Table>
        </div>
      )}

      {study && (
        <div className="mt-5 space-y-3 border-t border-line pt-4">
          <p className="text-sm font-medium">
            {t("Study")}: {study.description || study.patient_name || study.study}
          </p>
          {seriesList.isPending ? (
            <Loading />
          ) : seriesList.error ? (
            <ErrorNote error={seriesList.error} onRetry={() => void seriesList.refetch()} />
          ) : (
            <Select
              label={t("Series")}
              value={series?.series ?? ""}
              onChange={(event) => {
                setSeries(seriesList.data?.find((item) => item.series === event.target.value) ?? null);
                setInstance(null);
                bring.reset();
              }}
            >
              <option value="">{t("Choose a series")}</option>
              {seriesList.data?.map((item) => (
                <option key={item.series} value={item.series}>
                  {seriesName(item)}
                </option>
              ))}
            </Select>
          )}
          {series &&
            (instanceList.isPending ? (
              <Loading />
            ) : instanceList.error ? (
              <ErrorNote error={instanceList.error} onRetry={() => void instanceList.refetch()} />
            ) : (
              <Select
                label={t("Image")}
                value={picked?.instance ?? ""}
                onChange={(event) => {
                  setInstance(instanceList.data?.find((item) => item.instance === event.target.value) ?? null);
                  bring.reset();
                }}
              >
                <option value="">{t("Choose an image")}</option>
                {instanceList.data?.map((item) => (
                  <option key={item.instance} value={item.instance}>
                    {item.number === null ? item.instance : t("Image {number}", { number: item.number })}
                  </option>
                ))}
              </Select>
            ))}
          <div className="flex flex-wrap gap-2">
            <Button
              variant="primary"
              busy={bring.isPending}
              disabled={!picked}
              onClick={() => study && series && picked && bring.mutate({ study: study.study, series: series.series, instance: picked.instance })}
            >
              {t("Use this picture")}
            </Button>
            <Button onClick={onClose}>{t("Close")}</Button>
          </div>
          {bring.error !== null && (
            <ErrorNote error={bring.error} onRetry={() => bring.mutate(bring.variables!)} />
          )}
        </div>
      )}
      {!study && (
        <div className="mt-4">
          <Button onClick={onClose}>{t("Close")}</Button>
        </div>
      )}
    </Card>
  );
}
