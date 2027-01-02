/** Choose a picture, give your own reading if you like, then see the model's. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { ImageUp, Search, Sparkles } from "lucide-react";
import { type DragEvent, useEffect, useRef, useState } from "react";
import { AboutPatient, type PatientAnswers } from "../components/AboutPatient";
import { Finding } from "../components/Finding";
import { HospitalArchive } from "../components/HospitalArchive";
import { ScanView } from "../components/ScanView";
import { Button, Card, cx, ErrorNote, Loading, PageHeader, Select } from "../components/ui";
import { msg, t } from "../i18n";
import { analyse, authOptions, get } from "../lib/api";
import { asPng, looksDicom, openPicture } from "../lib/dicom";
import { AppError } from "../lib/errors";
import { ANSWERS, CHECKS, CHECK_WORDS, classesOf } from "../lib/labels";
import type { Models } from "../lib/types";

const KINDS = ["image/png", "image/jpeg"];
const MOST_BYTES = 20_000_000; // large ones are made smaller before they are sent
// One open picture of each kind, to try the page with. Credit is shown beside it.
const EXAMPLES: Record<string, { file: string; credit: string }> = {
  breast: { file: "/examples/breast.png", credit: "BUSI (Al-Dhabyani et al., 2020), CC BY 4.0" },
  brain: { file: "/examples/brain.jpg", credit: "BRISC 2025, CC BY 4.0" },
  skin: { file: "/examples/skin.jpg", credit: "PAD-UFES-20 (Pacheco et al., 2020), CC BY 4.0" },
  colon: { file: "/examples/colon.png", credit: "Kather et al., 2016, CC BY 4.0" },
};

export default function Check() {
  const models = useQuery({ queryKey: ["models"], queryFn: () => get<Models>("/models") });
  const options = useQuery({ queryKey: ["auth-options"], queryFn: authOptions });
  const installed = Object.keys(models.data ?? {});
  const [chosen, setChosen] = useState("breast");
  const task = installed.includes(chosen) ? chosen : (installed[0] ?? chosen);
  // `credit` is set for an example picture: whose it is stays with it, whichever check reads it.
  // `scan` is set for a picture taken out of a DICOM file: `mm` to a pixel, where the file says.
  const [picture, setPicture] = useState<{ file: Blob; url: string; credit: string | null; scan: { mm: number | null } | null } | null>(null);
  const [reading, setReading] = useState("");
  const [patient, setPatient] = useState<PatientAnswers>({});
  const [problem, setProblem] = useState<unknown>(null);
  const [over, setOver] = useState(false);
  const [archive, setArchive] = useState(false);
  const input = useRef<HTMLInputElement>(null);
  const check = useMutation({
    mutationFn: (sent: { task: string; file: Blob; answers?: PatientAnswers }) => analyse(sent.task, sent.file, sent.answers),
  });
  const asked = models.data?.[task]?.answers;

  /** The picture of a DICOM file, made here: the file and what it says about the patient stay on this device. */
  async function open(file: Blob) {
    const shot = await openPicture(file);
    return shot && { png: await asPng(shot), mm: shot.mm };
  }

  async function take(chosenFile: Blob | undefined, credit: string | null = null) {
    if (!chosenFile) return;
    setProblem(null);
    let file = chosenFile;
    let scan: { mm: number | null } | null = null;
    if (!KINDS.includes(file.type) && (await looksDicom(file))) {
      const opened = await open(file).catch(() => null);
      if (!opened) return setProblem(new AppError(msg("This DICOM file’s picture is in a form that cannot be opened here. Export it as PNG or JPEG.")));
      [file, scan] = [opened.png, { mm: opened.mm }];
    }
    if (!KINDS.includes(file.type)) return setProblem(new AppError(msg("Send a PNG or JPEG picture.")));
    if (file.size > MOST_BYTES) return setProblem(new AppError(msg("The file is too large. Choose a smaller one."), {}, 413));
    setPicture({ file, url: URL.createObjectURL(file), credit, scan });
    // A second picture may be of another patient. Before the first, what has been filled in is about this one.
    if (picture) {
      setReading("");
      setPatient({});
    }
    check.reset();
  }

  useEffect(() => () => void (picture && URL.revokeObjectURL(picture.url)), [picture]);
  // A screenshot from the picture viewer can be pasted straight in.
  useEffect(() => {
    const paste = (event: ClipboardEvent) => void take([...(event.clipboardData?.files ?? [])][0]);
    window.addEventListener("paste", paste);
    return () => window.removeEventListener("paste", paste);
  }); // listens afresh each time, so that it always sees the current state

  async function tryExample() {
    try {
      const response = await fetch(EXAMPLES[task]!.file);
      if (!response.ok) throw new Error();
      await take(await response.blob(), EXAMPLES[task]!.credit);
    } catch {
      setProblem(new AppError(msg("The example could not be loaded. Choose a picture of your own."), {}, 0));
    }
  }

  const drop = (event: DragEvent) => {
    event.preventDefault();
    setOver(false);
    void take(event.dataTransfer.files[0]);
  };

  if (models.isPending) return <Loading />;
  if (models.error) return <ErrorNote error={models.error} onRetry={() => void models.refetch()} />;

  return (
    <>
      <PageHeader title={t("Check a scan")} subtitle={t("A second opinion that shows where it looked and says when it is unsure.")} />
      <div className="grid items-start gap-4 lg:grid-cols-[minmax(0,1.2fr)_minmax(0,1fr)]">
        <div className="space-y-4">
          <Card>
            <div className="grid gap-4 sm:grid-cols-2">
              <Select
                label={t("Kind of check")}
                value={task}
                onChange={(event) => {
                  setChosen(event.target.value);
                  setPicture(null);
                  setReading("");
                  setPatient({});
                  check.reset();
                }}
              >
                {(installed.length ? installed : [task]).map((name) => (
                  <option key={name} value={name}>
                    {t(CHECKS[name] ?? name)}
                  </option>
                ))}
              </Select>
              {/* Asked before the answer is shown, so that it cannot sway it. */}
              <Select label={t("Your reading first (optional)")} value={reading} disabled={Boolean(check.data)} onChange={(event) => setReading(event.target.value)}>
                <option value="">{t("Not given")}</option>
                {[...classesOf(task), "unsure"].map((name) => (
                  <option key={name} value={name}>
                    {t(ANSWERS[name]!)}
                  </option>
                ))}
              </Select>
            </div>

            <div
              onDragOver={(event) => {
                event.preventDefault();
                setOver(true);
              }}
              onDragLeave={() => setOver(false)}
              onDrop={drop}
              className={cx("mt-4 rounded-xl border-2 border-dashed p-4 text-center", over ? "border-brand bg-raised" : "border-line")}
            >
              {picture ? (
                <ScanView url={picture.url} result={check.data ?? null} />
              ) : (
                <div className="py-8">
                  <ImageUp aria-hidden className="mx-auto size-10 text-ink-soft" />
                  <p className="mt-2 text-sm">{t("Drop a PNG, JPEG or DICOM file here, paste a screenshot, or choose a file.")}</p>
                </div>
              )}
              {picture?.scan && <p className="mt-2 text-xs text-ink-soft">{t("Only the picture is sent, none of the file’s details. Look for a name in it before you check.")}</p>}
              {picture?.credit && <p className="mt-2 text-xs text-ink-soft">{/* isolated, so an English credit keeps its order in right-to-left text */}
                  {t("Example picture: {source}", { source: `\u2068${picture.credit}\u2069` })}</p>}
            </div>

            {asked && (
              <AboutPatient
                asked={asked}
                value={patient}
                onChange={(next) => {
                  setPatient(next);
                  check.reset(); // the answer shown was for other answers
                }}
              />
            )}
            {problem !== null && <div className="mt-3"><ErrorNote error={problem} /></div>}
            <div className="mt-4 flex flex-wrap gap-2">
              <Button variant="primary" busy={check.isPending} disabled={!picture || !installed.includes(task)} onClick={() => check.mutate({ task, file: picture!.file, answers: asked ? patient : undefined })}>
                {t("Check the picture")}
              </Button>
              <Button onClick={() => input.current!.click()}>{picture ? t("Choose another picture") : t("Choose a picture")}</Button>
              <input
                ref={input}
                type="file"
                accept={[...KINDS, ".dcm", "application/dicom"].join(",")}
                className="hidden"
                tabIndex={-1}
                aria-label={t("Choose a picture")}
                onChange={(event) => {
                  void take(event.target.files?.[0]);
                  event.target.value = ""; // the same file can be chosen again
                }}
              />
              {EXAMPLES[task] && (
                <Button onClick={() => void tryExample()}>
                  <Sparkles aria-hidden className="size-4" /> {t("Try an example")}
                </Button>
              )}
              {options.data?.dicomweb && (
                <Button onClick={() => setArchive(!archive)} aria-expanded={archive}>
                  <Search aria-hidden className="size-4" /> {t("From hospital archive")}
                </Button>
              )}
            </div>
            {!installed.length && <p className="mt-3 text-sm">{t("This check is not installed on this server.")}</p>}
          </Card>
          {archive && options.data?.dicomweb && (
            <HospitalArchive
              onUse={(blob) => {
                void take(blob);
                setArchive(false);
              }}
              onClose={() => setArchive(false)}
            />
          )}
        </div>

        <div className="space-y-4" aria-live="polite">
          {check.isPending && <Loading label={t("Reading the picture")} />}
          {check.error && <ErrorNote error={check.error} onRetry={() => check.mutate(check.variables!)} />}
          {check.data && (
            <Finding
              key={picture?.url}
              task={check.variables!.task}
              result={check.data}
              reading={reading}
              mm={picture?.scan?.mm}
              onUse={(name) => {
                setChosen(name); // the picture stays; only the check that reads it changes
                setReading("");
                setPatient({});
                check.reset();
              }}
            />
          )}
          {!check.data && !check.isPending && !check.error && (
            <Card title={t("Before you start")}>
              <ul className="list-disc space-y-2 ps-5 text-sm">
                <li>{t("Remove the patient's name from the picture: crop any text burnt into the corners.")}</li>
                <li>{t("The picture is sent to the server, read, and forgotten. It is never stored.")}</li>
                <li>{t(CHECK_WORDS[task]?.picture ?? msg("One clear picture of one finding."))}</li>
                <li>{t("It was tested on a few hospitals only. Yours may differ.")}</li>
              </ul>
            </Card>
          )}
        </div>
      </div>
    </>
  );
}
