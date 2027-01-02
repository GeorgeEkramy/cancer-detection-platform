import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import axe from "axe-core";
import { MemoryRouter } from "react-router";
import { beforeEach, describe, expect, it, vi } from "vitest";
import App from "../App";
import { Toaster } from "../components/feedback";
import { CANCER_WORDS, GROUPS } from "../lib/cancer-words";
import { AuthProvider } from "../lib/auth";
import groups from "../../../ml/earlylight_ml/cancers.json";
import { dicom } from "./dicom-file";

const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status });
type Sent = { url: string; method: string; body: unknown; headers: Headers };

/** A server that knows the given answers, keyed by the end of the address; everything sent is kept. */
function server(answers: Record<string, unknown>, username = "mona", options: Record<string, unknown> = {}) {
  const sent: Sent[] = [];
  vi.stubGlobal("fetch", vi.fn(async (url: string, init?: RequestInit) => {
    const body = typeof init?.body === "string" ? JSON.parse(init.body) : init?.body;
    sent.push({ url, method: init?.method ?? "GET", body, headers: new Headers(init?.headers) });
    if (url.endsWith("/auth/refresh")) return username ? json({ access_token: "t", username, role: "member" }) : json({}, 401);
    if (url.endsWith("/auth/options")) return json({ demo: true, signup: true, sso: false, dicomweb: false, ...options });
    const found = Object.entries(answers).find(([end]) => url.split("?")[0]!.endsWith(end));
    if (!found) return json({ message: "That could not be found. It may have been removed." }, 404);
    return found[1] instanceof Response ? found[1] : json(found[1]);
  }));
  return sent;
}

function renderApp(path: string) {
  render(
    <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
      <MemoryRouter initialEntries={[path]}>
        <AuthProvider>
          <App />
          <Toaster />
        </AuthProvider>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

/** Rules a browser without layout can judge; contrast and size are fixed by the styles. */
async function problems() {
  const found = await axe.run(document.body, { rules: { "color-contrast": { enabled: false }, region: { enabled: false } } });
  return found.violations.map((v) => `${v.id}: ${v.nodes.map((n) => n.target.join(" ")).join(", ")}`);
}

const measures = { cases: 360, malignant: 117, auc: 0.926, sensitivity_at_95_specificity: 0.6, unsure: 0.25, cancers_called_benign: 0.043, accuracy_when_decided: 0.903, dice: 0.861 };
const MODELS = { breast: { task: "breast", trained: "2026-12-28", classes: ["benign", "malignant"], results: { test: measures, outside: measures } } };
const ANSWER = {
  answer: "malignant",
  probability: 0.94,
  probabilities: { benign: 0.06, malignant: 0.94 },
  lesion: { long: 120, short: 80, ends: [[10, 10], [110, 76]] },
  outline: "data:image/png;base64,AA==",
  heat: "data:image/png;base64,AA==",
  width: 200,
  height: 100,
  receipt: "signed-by-the-server",
};

beforeEach(() => {
  URL.createObjectURL = vi.fn(() => "blob:picture");
  URL.revokeObjectURL = vi.fn();
});

describe("checking a scan", () => {
  it("asks for the clinician's reading first, shows the answer and saves it", async () => {
    const sent = server({ "/models": MODELS, "/analyse/breast": ANSWER, "/cases": { id: 1 } });
    renderApp("/");
    const user = userEvent.setup();
    await user.upload(await screen.findByLabelText("Choose a picture", { selector: "input" }), new File(["x"], "scan.png", { type: "image/png" }));
    await user.selectOptions(screen.getByLabelText("Your reading first (optional)"), "benign");
    await user.click(screen.getByRole("button", { name: "Check the picture" }));

    expect(await screen.findByText("Probability of malignancy: 94%")).toBeInTheDocument();
    expect(screen.getByText("You said “Benign”; the model says “Malignant”.")).toBeInTheDocument();
    expect(screen.getByLabelText("Your reading first (optional)")).toBeDisabled(); // cannot be changed after seeing
    await user.type(screen.getByLabelText("Millimetres per pixel"), "0.1");
    expect(screen.getByText(/About 12\.0 × 8\.0 mm/)).toBeInTheDocument();
    expect(await problems()).toEqual([]);

    await user.type(screen.getByLabelText("Your label"), "Study 7");
    await user.click(screen.getByRole("button", { name: "Save to worklist" }));
    expect(await screen.findByText("Saved to your worklist.")).toBeInTheDocument();
    expect(sent.find((s) => s.url.endsWith("/cases"))!.body).toEqual({ title: "Study 7", receipt: "signed-by-the-server", reading: "benign" });
  });

  it("keeps a reading given before the first picture, and drops it for the next one", async () => {
    server({ "/models": MODELS });
    renderApp("/");
    const user = userEvent.setup();
    const choose = await screen.findByLabelText("Choose a picture", { selector: "input" });
    const reading = screen.getByLabelText("Your reading first (optional)");
    await user.selectOptions(reading, "benign");
    await user.upload(choose, new File(["x"], "scan.png", { type: "image/png" }));
    expect(reading).toHaveValue("benign");
    await user.upload(choose, new File(["y"], "other.png", { type: "image/png" })); // may be another patient's
    expect(reading).toHaveValue("");
  });

  it("gives no answer for the wrong kind of picture, and says why", async () => {
    server({ "/models": MODELS, "/analyse/breast": { ...ANSWER, answer: "other_kind", probability: null, probabilities: null, lesion: null, outline: null, heat: null } });
    renderApp("/");
    const user = userEvent.setup();
    await user.upload(await screen.findByLabelText("Choose a picture", { selector: "input" }), new File(["x"], "skin.png", { type: "image/png" }));
    await user.click(screen.getByRole("button", { name: "Check the picture" }));
    expect(await screen.findByText(/does not look like a breast ultrasound picture/)).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Save to worklist" })).not.toBeInTheDocument();
  });

  it("points out a breast outline that is taller than it is wide, and only then", async () => {
    server({ "/models": MODELS, "/analyse/breast": { ...ANSWER, lesion: { ...ANSWER.lesion, tall: true } } });
    renderApp("/");
    const user = userEvent.setup();
    await user.upload(await screen.findByLabelText("Choose a picture", { selector: "input" }), new File(["x"], "scan.png", { type: "image/png" }));
    await user.click(screen.getByRole("button", { name: "Check the picture" }));
    expect(await screen.findByText(/taller than it is wide/)).toBeInTheDocument();
  });

  it("says a blurred picture is blurred, not that it is the wrong kind", async () => {
    server({ "/models": MODELS, "/analyse/breast": { ...ANSWER, answer: "other_kind", reason: "blurred", probability: null, probabilities: null, lesion: null, outline: null, heat: null } });
    renderApp("/");
    const user = userEvent.setup();
    await user.upload(await screen.findByLabelText("Choose a picture", { selector: "input" }), new File(["x"], "scan.png", { type: "image/png" }));
    await user.click(screen.getByRole("button", { name: "Check the picture" }));
    expect(await screen.findByText(/too blurred to read/)).toBeInTheDocument();
    expect(screen.queryByText(/does not look like/)).not.toBeInTheDocument();
  });

  it("refuses a file it cannot send before sending it", async () => {
    const sent = server({ "/models": MODELS });
    renderApp("/");
    const user = userEvent.setup({ applyAccept: false });
    await user.upload(await screen.findByLabelText("Choose a picture", { selector: "input" }), new File(["x"], "scan.dcm", { type: "application/dicom" }));
    expect(await screen.findByText("Send a PNG or JPEG picture.")).toBeInTheDocument();
    expect(sent.some((s) => s.url.includes("/analyse"))).toBe(false);
  });
});

describe("a skin spot", () => {
  const SKIN = { skin: { task: "skin", trained: "2026-12-28", classes: ["benign", "precancer", "malignant"], answers: { regions: ["ARM", "FACE"], symptoms: ["itch", "bleed"] }, results: { test: measures } } };

  it("offers the check that does recognise a refused picture, and keeps the picture", async () => {
    const refused = { ...ANSWER, answer: "other_kind", probability: null, probabilities: null, lesion: null, outline: null, heat: null };
    const colon = { ...MODELS.breast, task: "colon", classes: ["no_tumor", "tumor"] };
    server({ "/models": { ...MODELS, colon }, "/analyse/breast": { ...refused, looks_like: "colon" } });
    renderApp("/");
    const user = userEvent.setup();
    await user.upload(await screen.findByLabelText("Choose a picture", { selector: "input" }), new File(["x"], "tile.png", { type: "image/png" }));
    await user.click(screen.getByRole("button", { name: "Check the picture" }));
    expect(await screen.findByText(/It looks like a picture for another check: Colon tissue slide/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Use that check" }));
    expect(screen.getByLabelText("Kind of check")).toHaveValue("colon");
    expect(screen.getByRole("button", { name: "Check the picture" })).toBeEnabled(); // the picture is still there
  });

  it("asks about the patient and sends what was answered beside the picture, not in the address", async () => {
    const sent = server({ "/models": SKIN, "/analyse/skin": { ...ANSWER, answer: "precancer", probabilities: { benign: 0.06, precancer: 0.8, malignant: 0.14 }, lesion: null, outline: null } });
    renderApp("/");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Age in years"), "61");
    await user.selectOptions(screen.getByLabelText("Where is the spot?"), "Face");
    await user.click(screen.getByRole("checkbox", { name: "It bleeds" }));
    const photo = () => new File(["x"], "spot.png", { type: "image/png" });
    await user.upload(screen.getByLabelText("Choose a picture", { selector: "input" }), photo());
    expect(screen.getByLabelText("Age in years")).toHaveValue(61); // answers typed before the picture are kept
    await user.click(screen.getByRole("button", { name: "Check the picture" }));

    expect(await screen.findByText("Probability of cancer or precancer: 94%")).toBeInTheDocument();
    const call = sent.find((s) => s.url.includes("/analyse/skin"))!;
    expect(call.url).toBe("/api/v1/analyse/skin");
    expect(JSON.parse(call.headers.get("X-Answers")!)).toEqual({ age: 61, region: "FACE", bleed: true });
    expect(await problems()).toEqual([]);
    await user.upload(screen.getByLabelText("Choose a picture", { selector: "input" }), photo());
    expect(screen.getByLabelText("Age in years")).toHaveValue(null); // another picture may be another patient
  });
});

describe("survival outlook", () => {
  const outlook = { years: [1, 3, 5], survival: [0.9, 0.7, 0.55], low: [0.85, 0.62, 0.45], high: [0.93, 0.76, 0.63], curve: Array.from({ length: 121 }, (_, m) => 1 - m / 200), inputs: { age: 1.2, stage: 2.1 }, patients: 809, events: 112, concordance: 0.71 };

  it("shows what happened to patients like this one, and how much to trust it", async () => {
    const sent = server({ "/outlook": { types: { BRCA: "Breast cancer (invasive)" }, trained: "2026-12-28", results: {}, OS: outlook, PFI: null } });
    renderApp("/survival");
    const user = userEvent.setup();
    await user.selectOptions(await screen.findByLabelText("Cancer"), "BRCA");
    await user.type(screen.getByLabelText("Age at diagnosis"), "58");
    await user.selectOptions(screen.getByLabelText("Stage"), "III");
    await user.click(screen.getByRole("button", { name: "Show the outlook" }));

    expect(await screen.findByText("range 45% to 63%")).toBeInTheDocument();
    expect(screen.getByText("Stage: risk of death × 2.10")).toBeInTheDocument();
    expect(screen.getByText("Based on 809 patients with this cancer, 112 of whom died.")).toBeInTheDocument();
    expect(sent.find((s) => s.method === "POST" && s.url.endsWith("/outlook"))!.body).toEqual({ type: "BRCA", age: 58, stage: "III" });
    expect(await problems()).toEqual([]);
  });
});

describe("the patient file", () => {
  it("lines up lab values and judges response, without an account and without sending anything", async () => {
    const sent = server({}, "");
    renderApp("/patient-file");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: /^Lung cancer on chemotherapy/ }));

    const labs = screen.getByRole("region", { name: "Lab results by visit" });
    expect(within(labs).getByRole("rowheader", { name: /CEA/ }).parentElement).toHaveTextContent("24.6");

    // A made-up patient arrives matched; a size taken away from its lesion stops the judging until it is given back.
    expect(screen.getByRole("region", { name: "Response by visit" })).toHaveTextContent("Partial response");
    await user.selectOptions(screen.getByLabelText(/mass now 2\.6/), "");
    expect(screen.getByText("Every visit needs a size for every chosen lesion before a response can be judged.")).toBeInTheDocument();
    await user.selectOptions(screen.getByLabelText(/mass now 2\.6/), "1");

    const response = screen.getByRole("region", { name: "Response by visit" });
    expect(response).toHaveTextContent("Partial response"); // 81 mm to 47 mm
    // On paper each size keeps the sentence it was read from, and the organ it is in.
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual(expect.arrayContaining([expect.stringMatching(/Lesion 1 \(Lung\): .*mass now 2\.6/)]));
    // RECIST 1.1 takes at most two target lesions from one organ; the made-up patient has one each in lung, node and liver.
    const liver = screen.getByLabelText("Organ of lesion 1");
    await user.clear(liver);
    await user.type(liver, "Liver");
    expect(screen.queryByText(/at most two target lesions from one organ/)).not.toBeInTheDocument();
    const node = screen.getByLabelText("Organ of lesion 2");
    await user.clear(node);
    await user.type(node, "liver");
    expect(screen.getByText("RECIST 1.1 takes at most two target lesions from one organ: 3 are from Liver.")).toBeInTheDocument();
    expect(response).toHaveTextContent("Partial response"); // a warning, not a stop
    await user.clear(liver);
    await user.type(liver, "Lung");
    expect(screen.queryByText(/at most two target lesions from one organ/)).not.toBeInTheDocument();
    // Disease that is followed but not measured counts too, and paper says why the response changed.
    await user.selectOptions(screen.getAllByRole("combobox", { name: "Non-target disease" }).at(-1)!, "progressed");
    expect(response).toHaveTextContent("Progressive disease");
    expect(screen.getAllByRole("listitem").map((item) => item.textContent)).toEqual(expect.arrayContaining([expect.stringContaining("Non-target disease: Clearly worse")]));
    expect(sent.filter((s) => s.method === "POST" && !s.url.includes("/auth/"))).toEqual([]);
    expect(await problems()).toEqual([]);
  });
});

describe("the one-page brief", () => {
  it("puts the tumour, the timeline and the values out of range on one page", async () => {
    server({});
    renderApp("/patient-file");
    await userEvent.setup().click(await screen.findByRole("button", { name: /^Lung cancer on chemotherapy/ }));
    const brief = (await screen.findByRole("heading", { name: "One-page brief" })).closest("section, div.rounded-xl, article") as HTMLElement | null;
    const page = within(brief ?? document.body);
    expect(page.getByText("IIIA")).toBeInTheDocument();
    expect(page.getByText("T2a N2 M0")).toBeInTheDocument();
    expect(page.getByRole("link", { name: "Find recruiting trials on ClinicalTrials.gov" }).getAttribute("href")).toContain("https://clinicaltrials.gov/search?cond=Lung+cancer&term=PD-L1");
    expect(page.getAllByText("Drug treatment").length).toBeGreaterThan(1);
    expect(page.getByText("Dose change")).toBeInTheDocument();
    // A value a person has checked is marked, and the mark is what paper shows.
    const stage = page.getByRole("checkbox", { name: /^Checked against the report\s*: Stage$/ });
    expect(page.queryByText("✓ Checked against the report")).not.toBeInTheDocument();
    await userEvent.setup().click(stage);
    expect(stage).toBeChecked();
    expect(page.getByText("✓ Checked against the report")).toBeInTheDocument();
    expect(await problems()).toEqual([]);
  });
});

describe("the other pages", () => {
  it("tells a patient, without an account, when to see a doctor and when to call for help", async () => {
    const user = userEvent.setup();
    renderApp("/signs");

    expect(await screen.findByText(/That does not mean there is no cancer/)).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "Call your local emergency number now for:" })).toBeInTheDocument();
    await user.click(screen.getByLabelText("Blood in the urine"));
    expect(screen.getByText("See a doctor about what you ticked.")).toBeInTheDocument();
    expect(screen.queryByText(/it can be a stroke/)).not.toBeInTheDocument();
    await user.click(screen.getByLabelText("Drooping of one side of the face"));
    expect(screen.getByText(/it can be a stroke/)).toBeInTheDocument();
    expect(await problems()).toEqual([]);
  });

  it("lists scans from a folder by date, names the other files and packs copies", async () => {
    const user = userEvent.setup();
    const clicked = vi.spyOn(HTMLAnchorElement.prototype, "click").mockImplementation(() => {});
    renderApp("/scan-folders");

    await user.upload(await screen.findByLabelText("Add files"), [dicom("a.dcm"), dicom("b.dcm", "20260301"), new File(["a screenshot"], "shot.png")]);
    expect(await screen.findByText("2 scan files, 1 other files")).toBeInTheDocument();
    expect(screen.getByRole("heading", { name: "5 Jan 2026" })).toBeInTheDocument();
    expect(screen.getAllByText("North Centre")).toHaveLength(2);
    expect(await problems()).toEqual([]);

    await user.click(screen.getByRole("button", { name: "Download the copies" }));
    await vi.waitFor(() => expect(clicked).toHaveBeenCalled());
    expect(vi.mocked(URL.createObjectURL).mock.lastCall![0]).toMatchObject({ type: "application/zip" });
    clicked.mockRestore();
  });

  it("shows the worklist and takes an outcome", async () => {
    const item = { id: 3, task: "brain", title: "Scan 3", answer: "glioma", probability: 0.99, reading: null, outcome: null, created_at: "2026-12-28T10:00:00Z" };
    const sent = server({ "/cases": { items: [item], total: 1 }, "/cases/agreement": { with_outcome: 0 }, "/cases/3": item });
    renderApp("/worklist");
    const user = userEvent.setup();
    await user.selectOptions(await screen.findByLabelText("What Scan 3 turned out to be"), "meningioma");
    expect(screen.getByText("Check withdrawn")).toBeInTheDocument(); // the brain check, on a case saved before
    expect(sent.find((s) => s.method === "PATCH")!.body).toEqual({ outcome: "meningioma" });
    expect(await problems()).toEqual([]);
  });

  it("searches the catalogue and shows the measured results", async () => {
    const cancers = [{ name: "Glioblastoma", group: "nervous", note: "" }, { name: "Colon cancer", group: "digestive", note: "" }];
    server({ "/cancers": cancers, "/models": MODELS }, "");
    renderApp("/cancers");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Find a cancer"), "glio");
    expect(screen.getByRole("link", { name: "Image check" })).toBeInTheDocument();
    expect(screen.queryByText("Colon cancer")).not.toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: "How good is it" }));
    expect(await screen.findAllByRole("cell", { name: "0.926" })).toHaveLength(2); // unseen patients and unseen hospital
    expect(screen.getByRole("heading", { name: "Withdrawn: Brain MRI" })).toBeInTheDocument();
    expect(await problems()).toEqual([]);
  });

  it("offers hospital single sign-on only when the server has it set up", async () => {
    server({}, "", { demo: false, signup: false, sso: true });
    renderApp("/login?sso_error=domain");
    expect(await screen.findByRole("link", { name: "Sign in with hospital account" })).toHaveAttribute("href", "/api/v1/auth/sso/start");
    expect(await screen.findByText("Your email address is not from an allowed hospital.")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Try the demo" })).not.toBeInTheDocument();
    expect(await problems()).toEqual([]);
  });

  it("does not show a hospital sign-in button when single sign-on is off", async () => {
    server({}, "");
    renderApp("/login");
    expect(await screen.findByRole("button", { name: "Try the demo" })).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Sign in with hospital account" })).not.toBeInTheDocument();
  });

  it("lists every cancer of the catalogue for translation", () => {
    const names = groups.flatMap((g) => g.cancers.flatMap((c) => (typeof c === "string" ? [c] : [c.name, c.note])));
    expect([...CANCER_WORDS].sort()).toEqual([...names].sort());
    expect(Object.keys(GROUPS)).toEqual(groups.map((g) => g.group));
  });
});
describe("a hospital archive", () => {
  const STUDY = "1.2.840.113619.2.55.3.604688119.1";
  const SERIES = "1.2.840.113619.2.55.3.604688119.2";
  const INSTANCE = "1.2.840.113619.2.55.3.604688119.3";
  const STUDY_ROW = {
    study: STUDY,
    patient_name: "Doe^Jane",
    patient_id: "P-42",
    study_date: "20260105",
    description: "Breast ultrasound",
    modalities: ["US"],
    series_count: 1,
    instances_count: 1,
  };
  const SERIES_ROW = { series: SERIES, description: "Lesion", modality: "US", number: 1, instances_count: 1 };
  const INSTANCE_ROW = { instance: INSTANCE, number: 1 };

  it("offers the archive only when the server has one set up", async () => {
    server({ "/models": MODELS });
    renderApp("/");
    await screen.findByLabelText("Choose a picture", { selector: "input" });
    expect(screen.queryByRole("button", { name: "From hospital archive" })).not.toBeInTheDocument();
  });

  it("searches, brings one rendered picture in and never puts the patient name in the address", async () => {
    const sent = server(
      {
        "/models": MODELS,
        "/dicomweb/studies": [STUDY_ROW],
        "/dicomweb/series": [SERIES_ROW],
        "/dicomweb/instances": [INSTANCE_ROW],
        "/dicomweb/image": new Response(new Uint8Array([0x89, 0x50, 0x4e, 0x47]), { headers: { "Content-Type": "image/png" } }),
        "/analyse/breast": ANSWER,
      },
      "mona",
      { dicomweb: true },
    );
    renderApp("/");
    const user = userEvent.setup();
    await user.click(await screen.findByRole("button", { name: "From hospital archive" }));
    expect(screen.getByRole("heading", { name: "Search the hospital archive" })).toBeInTheDocument();

    await user.type(screen.getByLabelText("Patient name"), "Doe");
    await user.type(screen.getByLabelText("Study date (optional)"), "2026-01-05");
    await user.click(screen.getByRole("button", { name: "Search" }));

    expect(await screen.findByText("Doe^Jane")).toBeInTheDocument();
    const search = sent.find((s) => s.url.endsWith("/dicomweb/studies"))!;
    expect(search.method).toBe("POST");
    expect(search.url).not.toContain("Doe");
    expect(search.body).toEqual({ name: "Doe", date: "2026-01-05" });

    await user.click(screen.getByRole("button", { name: "Choose Breast ultrasound" }));
    await user.selectOptions(await screen.findByLabelText("Series"), SERIES);
    const use = await screen.findByRole("button", { name: "Use this picture" });
    await vi.waitFor(() => expect(use).toBeEnabled());
    expect(await problems()).toEqual([]);
    await user.click(use);

    expect(await screen.findByAltText("The picture you chose")).toBeInTheDocument();
    await vi.waitFor(() => expect(screen.queryByRole("heading", { name: "Search the hospital archive" })).not.toBeInTheDocument());
    const picture = sent.find((s) => s.url.endsWith("/dicomweb/image"))!;
    expect(picture.url).not.toContain(STUDY);
    expect(picture.body).toEqual({ study: STUDY, series: SERIES, instance: INSTANCE });

    await user.click(screen.getByRole("button", { name: "Check the picture" }));
    expect(await screen.findByText("Probability of malignancy: 94%")).toBeInTheDocument();
  });
});
