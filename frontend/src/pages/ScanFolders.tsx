/** Scans from several discs in one list by date, type and body part, with copies that do not name the patient. */
import { Download, FolderOpen, Sparkles } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Badge, Button, Card, Empty, PageHeader, Select, Table, Warning } from "../components/ui";
import { msg, t } from "../i18n";
import { group, preview, readScan, type Scan, type Skipped, sortedPaths, withoutDetails, zip } from "../lib/dicom";
import { exampleScans } from "../lib/example-scans";
import { dayOf, percent, whole } from "../lib/format";
import { notify } from "../lib/notify";

const LIMIT = 1024 ** 3; // the copies are built in memory
const WHY = { not_dicom: msg("Not a DICOM file"), unreadable: msg("Damaged, or in a form that cannot be read here") };
const COVERS = [0.1, 0.2, 0.3]; // of the picture's height

/** The first marked picture as it would be copied, so that the reader sees whether the name is gone. */
function Preview({ file, cover }: { file: File; cover: number }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const [readable, setReadable] = useState(true);
  useEffect(() => {
    let current = true;
    preview(file, cover)
      .catch(() => null)
      .then((shot) => {
        if (!current) return;
        setReadable(!!shot);
        const at = canvas.current;
        if (!shot || !at) return;
        at.width = shot.width;
        at.height = shot.height;
        at.getContext("2d")?.putImageData(new ImageData(shot.rgba, shot.width, shot.height), 0, 0);
      });
    return () => {
      current = false;
    };
  }, [file, cover]);
  return (
    <>
      <canvas ref={canvas} role="img" aria-label={t("The first marked picture, as it will be copied")} className={readable ? "mt-2 max-h-72 max-w-full rounded-lg border border-line" : "hidden"} />
      {!readable && <p className="mt-2 text-sm">{t("This picture is stored compressed, so it cannot be shown or blacked out here.")}</p>}
    </>
  );
}

export default function ScanFolders() {
  const [scans, setScans] = useState<Scan[]>([]);
  const [skipped, setSkipped] = useState<Skipped[]>([]);
  const [left, setLeft] = useState(0);
  const [hide, setHide] = useState(true);
  const [packing, setPacking] = useState(false);
  const [cover, setCover] = useState(0);
  const [missed, setMissed] = useState(0); // files the last copies could not black out

  async function add(files: File[]) {
    setLeft(files.length);
    for (const file of files) {
      const read = await readScan(file);
      if ("why" in read) setSkipped((all) => [...all, read]);
      else setScans((all) => [...all, read]);
      setLeft((n) => n - 1);
    }
  }

  const groups = group(scans);
  const days = [...new Set(groups.map((row) => row.date))];
  const marked = groups.filter((row) => row.burned);
  const stamped = marked.length;
  const tooBig = scans.reduce((sum, { file }) => sum + file.size, 0) > LIMIT;

  async function save() {
    setPacking(true);
    try {
      const copies = [];
      let kept = 0;
      for (const { file, path, burned } of sortedPaths(groups)) {
        const done = hide ? await withoutDetails(file, burned ? cover : 0) : { copy: file, covered: true };
        if (!done.covered) kept++;
        copies.push({ path, data: done.copy });
      }
      setMissed(kept);
      const link = document.createElement("a");
      link.href = URL.createObjectURL(await zip(copies));
      link.download = "scans.zip";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 60_000);
    } catch {
      notify({ message: msg("The copies could not be made. Try fewer folders at a time.") });
    } finally {
      setPacking(false);
    }
  }

  // The same input for a whole folder or for single files.
  const picker = (label: string, folder: boolean) => (
    <label className="inline-flex min-h-11 cursor-pointer items-center gap-2 rounded-lg border border-line bg-surface px-4 text-sm font-medium focus-within:outline-2 hover:bg-raised">
      <FolderOpen aria-hidden className="size-4" /> {label}
      <input
        type="file"
        multiple
        className="sr-only"
        {...(folder && { webkitdirectory: "" })}
        onChange={(event) => {
          if (event.target.files) void add([...event.target.files]);
        }}
      />
    </label>
  );

  return (
    <>
      <PageHeader title={t("Scan folders")} subtitle={t("Add the discs one after another. The files stay on this device and are not changed.")} />
      <Card>
        <div className="flex flex-wrap gap-2">
          {picker(t("Add a folder"), true)}
          {picker(t("Add files"), false)}
          {scans.length + skipped.length + left === 0 && (
            <Button onClick={() => void add(exampleScans())}>
              <Sparkles aria-hidden className="size-4" /> {t("Try an example")}
            </Button>
          )}
          {scans.length + skipped.length > 0 && (
            <Button
              onClick={() => {
                setScans([]);
                setSkipped([]);
              }}
              disabled={left > 0}
            >
              {t("Start again")}
            </Button>
          )}
        </div>
        <p role="status" className="mt-2 text-sm text-ink-soft">
          {left > 0 ? t("Reading: {count} files to go", { count: whole(left) }) : scans.length + skipped.length > 0 && t("{scans} scan files, {others} other files", { scans: whole(scans.length), others: whole(skipped.length) })}
        </p>
      </Card>

      {!scans.length && !left && (
        <Empty title={t("No scans yet")}>{t("Choose the folder of a disc or a download. Pictures of a screen and other files are listed apart.")}</Empty>
      )}

      <div className="mt-4 space-y-4">
        {days.map((day) => (
          <Card key={day} title={day ? dayOf(new Date(`${day}T00:00`)) : t("Date not recorded")}>
            <Table caption={day || t("Date not recorded")} head={[t("Type"), t("Body part"), t("Series"), t("Centre"), t("Files")]} className="[&_th]:whitespace-normal">
              {groups
                .filter((row) => row.date === day)
                .map((row, i) => (
                  <tr key={i}>
                    <td>
                      {row.modality || "–"}
                      {row.burned && (
                        <span className="mt-1 block">
                          <Badge tone="warn">{t("Look for a name")}</Badge>
                        </span>
                      )}
                    </td>
                    <td>{row.region || "–"}</td>
                    <td className="wrap-anywhere">
                      <bdi>{row.description || "–"}</bdi>
                    </td>
                    <td className="wrap-anywhere">
                      <bdi>{row.centre || "–"}</bdi>
                    </td>
                    <td>{whole(row.files.length)}</td>
                  </tr>
                ))}
            </Table>
          </Card>
        ))}

        {scans.length > 0 && (
          <Card title={t("Sorted copies")} hint={t("A zip with folders by date, type and body part. The files are renamed. The pictures inside are changed only if you black out part of them below.")}>
            <label className="flex min-h-11 items-center gap-2 text-sm">
              <input type="checkbox" className="size-5 shrink-0" checked={hide} onChange={(event) => setHide(event.target.checked)} />
              {t("Remove the patient’s details from the copies")}
            </label>
            {hide && <Warning>{t("This writes over names, numbers, dates of birth and the makers’ private fields. It cannot see a name burned into a picture, or typed into a description. Look before you share.")}</Warning>}
            {stamped > 0 && <p className="mt-2 text-sm">{t("Series that may show the patient’s name in the picture itself: {count}. They are marked above. Open them before sharing.", { count: whole(stamped) })}</p>}
            {hide && stamped > 0 && (
              <div className="mt-3">
                <Select label={t("Black out the top of the marked pictures")} value={cover} onChange={(event) => setCover(Number(event.target.value))}>
                  <option value={0}>{t("No, leave the pictures as they are")}</option>
                  {COVERS.map((part) => (
                    <option key={part} value={part}>
                      {t("The top {share}", { share: percent(part) })}
                    </option>
                  ))}
                </Select>
                {cover > 0 && <Preview file={marked[0]!.files[0]!} cover={cover} />}
              </div>
            )}
            {tooBig && <p className="mt-2 text-sm">{t("More than 1 GB at once is too much for a browser. Start again with fewer folders.")}</p>}
            <Button variant="primary" className="mt-3" busy={packing} disabled={tooBig || left > 0} onClick={() => void save()}>
              <Download aria-hidden className="size-4" /> {t("Download the copies")}
            </Button>
            {missed > 0 && <Warning>{t("Files that could not be blacked out because their pictures are stored compressed: {count}. Open them before sharing.", { count: whole(missed) })}</Warning>}
          </Card>
        )}

        {skipped.length > 0 && (
          <Card title={t("Other files")}>
            <details>
              <summary className="min-h-11 cursor-pointer py-2 text-sm text-brand underline">{t("Show {count} files", { count: whole(skipped.length) })}</summary>
              <ul className="space-y-1 text-sm">
                {skipped.map(({ file, why }, i) => (
                  <li key={i} className="wrap-anywhere">
                    <bdi>{file.webkitRelativePath || file.name}</bdi> – {t(WHY[why])}
                  </li>
                ))}
              </ul>
            </details>
          </Card>
        )}
      </div>
    </>
  );
}
