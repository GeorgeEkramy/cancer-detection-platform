"""Record the README's walkthrough of the app: docs/demo.webp (shown in the README) and docs/demo.mp4.

usage: python deploy/record_demo.py BASE_URL [--out docs] [--channel msedge]

Record it again whenever the app changes, and commit both files. The server needs the released models
(python deploy/get_models.py), sign-up open (EARLYLIGHT_SIGNUP=true) and a hospital archive for the
archive part of the tour: this script starts a small stand-in DICOMweb archive on 127.0.0.1:8765, so start
the app with EARLYLIGHT_DICOMWEB_URL=http://127.0.0.1:8765/dicom-web. The script makes its own account.

Every frame is a screenshot, so the video is sharp and comes out the same each time.
Needs: pip install playwright imageio-ffmpeg
"""

import argparse
import json
import secrets
import subprocess  # nosec B404
import tempfile
import threading
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

import imageio_ffmpeg
from playwright.sync_api import Locator, Page, sync_playwright

SIZE = {"width": 1280, "height": 800}
STEP = 0.08  # seconds a frame of movement stays up
FRONTEND = Path(__file__).parents[1] / "frontend"

# A stand-in hospital archive for the tour. The app server must point at http://127.0.0.1:8765/dicom-web.
ARCHIVE_PORT = 8765
ARCHIVE_BASE = f"http://127.0.0.1:{ARCHIVE_PORT}/dicom-web"
STUDY_UID = "1.2.826.0.1.3680043.8.498.1001"
SERIES_UID = "1.2.826.0.1.3680043.8.498.1002"
INSTANCE_UID = "1.2.826.0.1.3680043.8.498.1003"
EXAMPLE_PICTURE = FRONTEND / "public/examples/breast.png"


def _tag(vr: str, value: object) -> dict:
    return {"vr": vr, "Value": value if isinstance(value, list) else [value]}


STUDY = {
    "0020000D": _tag("UI", STUDY_UID),
    "00100010": _tag("PN", [{"Alphabetic": "Example^Patient"}]),
    "00100020": _tag("LO", "DEMO-1"),
    "00080020": _tag("DA", "20260105"),
    "00081030": _tag("LO", "Breast ultrasound"),
    "00080061": _tag("CS", "US"),
    "00201206": _tag("IS", "1"),
    "00201208": _tag("IS", "1"),
}
SERIES = {
    "0020000E": _tag("UI", SERIES_UID),
    "0008103E": _tag("LO", "Lesion"),
    "00080060": _tag("CS", "US"),
    "00200011": _tag("IS", "1"),
    "00201209": _tag("IS", "1"),
}
INSTANCE = {"00080018": _tag("UI", INSTANCE_UID), "00200013": _tag("IS", "1")}


class StandInArchive(BaseHTTPRequestHandler):
    """Answers the archive's part of DICOMweb with one made-up study and the example breast picture."""

    def log_message(self, *args: object) -> None:
        pass

    def _answer(self, status: int, content_type: str, body: bytes) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _json(self, rows: list[dict]) -> None:
        self._answer(200, "application/dicom+json", json.dumps(rows).encode("utf-8"))

    def do_GET(self) -> None:
        path = urlsplit(self.path).path
        if path == "/dicom-web/studies":
            self._json([STUDY])
        elif path == f"/dicom-web/studies/{STUDY_UID}/series":
            self._json([SERIES])
        elif path == f"/dicom-web/studies/{STUDY_UID}/series/{SERIES_UID}/instances":
            self._json([INSTANCE])
        elif path == f"/dicom-web/studies/{STUDY_UID}/series/{SERIES_UID}/instances/{INSTANCE_UID}/rendered":
            self._answer(200, "image/png", EXAMPLE_PICTURE.read_bytes())
        else:
            self._answer(404, "text/plain", b"not found")


# A screenshot has no pointer and no captions, so both are drawn on the page.
DRAW = """([x, y, caption, pressed]) => {
  const ns = "http://www.w3.org/2000/svg";
  let pointer = document.getElementById("demo-pointer");
  if (!pointer) {
    pointer = document.createElementNS(ns, "svg");
    pointer.id = "demo-pointer";
    pointer.setAttribute("width", "28");
    pointer.setAttribute("height", "28");
    const arrow = document.createElementNS(ns, "path");
    arrow.setAttribute("d", "M3 2 L3 22 L8.5 17 L12 25 L15.5 23.5 L12 16 L19 16 Z");
    arrow.setAttribute("fill", "#fff");
    arrow.setAttribute("stroke", "#000");
    arrow.setAttribute("stroke-width", "1.5");
    pointer.append(arrow);
    const ring = document.createElement("div");
    ring.id = "demo-ring";
    const text = document.createElement("div");
    text.id = "demo-caption";
    text.dir = "ltr";
    Object.assign(pointer.style, { position: "fixed", zIndex: 100000, pointerEvents: "none" });
    Object.assign(ring.style, { position: "fixed", width: "34px", height: "34px", margin: "-17px 0 0 -17px",
      borderRadius: "50%", border: "3px solid #f59e0b", zIndex: 99999, pointerEvents: "none" });
    Object.assign(text.style, { position: "fixed", left: "50%", bottom: "20px", transform: "translateX(-50%)",
      width: "max-content", maxWidth: "88%", padding: "12px 24px", borderRadius: "14px", textAlign: "center",
      background: "rgba(15, 23, 42, 0.94)", color: "#fff", font: "600 20px system-ui, sans-serif",
      zIndex: 99999, pointerEvents: "none" });
    document.body.append(ring, pointer, text);
  }
  const ring = document.getElementById("demo-ring");
  const text = document.getElementById("demo-caption");
  Object.assign(pointer.style, { left: x + "px", top: y + "px" });
  Object.assign(ring.style, { left: x + 2 + "px", top: y + 2 + "px", display: pressed ? "block" : "none" });
  text.textContent = caption;
  text.style.display = caption ? "block" : "none";
}"""


class Recorder:
    def __init__(self, page: Page, folder: Path):
        self.page, self.folder = page, folder
        self.frames: list[tuple[str, float]] = []
        self.pointer = (SIZE["width"] * 0.6, SIZE["height"] * 0.55)
        self.caption = ""

    def shot(self, hold: float = STEP, pressed: bool = False) -> None:
        self.page.evaluate(DRAW, [*self.pointer, self.caption, pressed])
        name = f"{len(self.frames):04d}.png"
        self.page.screenshot(path=self.folder / name)
        self.frames.append((name, hold))

    def say(self, caption: str, hold: float) -> None:
        self.caption = caption
        self.shot(hold)

    def scroll(self, y: float, steps: int = 8) -> None:
        start = self.page.evaluate("window.scrollY")
        for step in range(1, steps + 1):
            self.page.evaluate("y => window.scrollTo(0, y)", start + (y - start) * step / steps)
            self.shot()

    def show(self, target: Locator) -> None:
        """Scroll until the target is clear of the caption, then point at it."""
        target.wait_for(state="attached")
        box = target.bounding_box()
        if not 20 <= box["y"] <= SIZE["height"] - 150:
            self.scroll(max(0, self.page.evaluate("window.scrollY") + box["y"] - SIZE["height"] * 0.45))
            box = target.bounding_box()
        end = (box["x"] + min(box["width"] / 2, 90), box["y"] + box["height"] / 2)
        start = self.pointer
        for step in range(1, 7):
            eased = step / 6 * step / 6 * (3 - 2 * step / 6)
            self.pointer = tuple(a + (b - a) * eased for a, b in zip(start, end, strict=True))
            self.shot()

    def click(self, target: Locator, hold: float = 0.6, wait: Locator | None = None) -> None:
        self.show(target)
        self.shot(0.2, pressed=True)
        target.click()
        if wait:
            self.shot(0.4)  # what is on screen while it works
            wait.wait_for(timeout=180_000)
        self.page.wait_for_timeout(600)
        self.shot(hold)

    def choose(self, target: Locator, hold: float = 0.6, **option) -> None:
        # A browser's own drop-down is not part of a screenshot, so the choice is made without opening it.
        self.show(target)
        self.shot(0.2, pressed=True)
        target.select_option(**option)
        self.page.wait_for_timeout(400)
        self.shot(hold)

    def type(self, target: Locator, text: str) -> None:
        self.show(target)
        target.click()
        for end in range(2, len(text) + 2, 2):
            target.fill(text[:end])
            self.shot(0.05)

    def encode(self, out: Path) -> None:
        lines = [f"file '{name}'\nduration {hold}" for name, hold in self.frames]
        lines.append(f"file '{self.frames[-1][0]}'")  # the last hold counts only with a frame after it
        (self.folder / "frames.txt").write_text("\n".join(lines), encoding="utf-8")
        ffmpeg = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-v", "error", "-f", "concat", "-i", "frames.txt"]
        out = out.resolve()
        mp4 = ["-vf", "fps=15,format=yuv420p", "-c:v", "libx264", "-crf", "24", "-movflags", "+faststart"]
        webp = ["-vf", "fps=12.5,scale=960:-2:flags=lanczos", "-c:v", "libwebp_anim", "-quality", "80"]
        webp += ["-loop", "0"]
        for name, options in (("demo.mp4", mp4), ("demo.webp", webp)):
            # The program is the one imageio-ffmpeg ships; every argument is written here.
            subprocess.run([*ffmpeg, *options, str(out / name)], cwd=self.folder, check=True)  # noqa: S603  # nosec B603
            print(f"{out / name}: {(out / name).stat().st_size / 1e6:.1f} MB")


def tour(rec: Recorder, page: Page, base: str, username: str, password: str) -> None:
    main = page.get_by_role("main")

    def heading(name: str) -> Locator:
        return page.get_by_role("heading", name=name, exact=True)

    def button(name: str) -> Locator:
        return main.get_by_role("button", name=name, exact=True)

    def menu(name: str, caption: str, title: str | None = None) -> None:
        """Open a page from the menu, then say what it is for. The title is its heading, if it differs."""
        link = page.get_by_role("navigation").get_by_role("link", name=name, exact=True)
        rec.click(link, wait=heading(title or name))
        rec.say(caption, 0.8)

    page.goto(base)
    heading("Sign in to EarlyLight").wait_for()
    rec.say("EarlyLight: a second opinion on medical pictures, which says when it is unsure", 2.5)
    rec.type(page.get_by_label("Username", exact=True), username)
    rec.type(page.get_by_label("Password", exact=True), password)
    rec.click(page.get_by_role("button", name="Sign in", exact=True), wait=heading("Check a scan"))

    rec.say("Give it a picture, here a breast ultrasound", 1.2)
    rec.click(button("Try an example"), wait=page.get_by_role("img", name="The picture you chose"))
    rec.say("Say what you see first, so that the model cannot sway you", 0.8)
    rec.choose(page.get_by_label("Your reading first (optional)"), value="benign")
    rec.click(button("Check the picture"), wait=heading("Second opinion"), hold=0.2)
    rec.scroll(0)
    rec.say("Its answer beside yours, how sure it is, and an outline of what it found", 4)
    rec.caption = "And where it looked"
    rec.click(page.get_by_label("Where the model looked"), hold=2.5)

    rec.caption = "Keep the case on a worklist, under a bed or study number, never a name"
    rec.type(page.get_by_label("Your label"), "Bed 12")
    rec.click(button("Save to worklist"), wait=page.get_by_role("link", name="Open the worklist"))
    rec.click(page.get_by_role("link", name="Open the worklist"), wait=heading("Worklist"), hold=3)

    menu("Check a scan", "Studies already in the hospital's DICOMweb archive can come straight in")
    rec.click(button("From hospital archive"), wait=heading("Search the hospital archive"))
    rec.type(page.get_by_label("Patient name", exact=True), "Example")
    rec.click(button("Search"), wait=main.get_by_role("button", name="Choose Breast ultrasound"))
    rec.say("Search the archive, here a stand-in, and choose the study", 1.2)
    rec.click(
        main.get_by_role("button", name="Choose Breast ultrasound"),
        wait=page.get_by_label("Series", exact=True),
    )
    rec.choose(page.get_by_label("Series", exact=True), index=1, hold=0.6)
    rec.caption = "One picture comes in, as if uploaded; it is never stored"
    rec.click(
        button("Use this picture"), wait=main.get_by_role("img", name="The picture you chose"), hold=0.8
    )
    rec.click(button("Check the picture"), wait=heading("Second opinion"), hold=0.2)
    rec.scroll(0)
    rec.shot(2.5)

    page.goto(base)  # a fresh check page: the archive picture is not kept
    heading("Check a scan").wait_for()
    rec.say("A picture meant for another check gets no answer", 0.8)
    rec.show(button("Choose a picture"))
    rec.shot(0.2, pressed=True)
    page.locator("input[type=file]").set_input_files(FRONTEND / "public/examples/skin.jpg")
    rec.shot(0.8)
    offer = main.get_by_role("button", name="Use that check")
    rec.click(button("Check the picture"), wait=offer, hold=2.5)
    rec.caption = "...and the right check is offered"
    rec.click(offer)
    rec.click(button("Check the picture"), wait=heading("Second opinion"), hold=0.2)
    rec.scroll(0)
    rec.shot(2.5)

    menu("Survival outlook", "What happened to past patients with a cancer like this one")
    rec.choose(page.get_by_label("Cancer", exact=True), value="BRCA", hold=0.3)
    rec.type(page.get_by_label("Age at diagnosis", exact=True), "52")
    rec.choose(page.get_by_label("Sex", exact=True), index=1, hold=0.3)
    rec.choose(page.get_by_label("Stage", exact=True), index=2, hold=0.3)
    rec.click(page.locator("form button[type=submit]"), wait=heading("Share of patients"), hold=0.5)
    rec.scroll(page.evaluate("document.documentElement.scrollHeight - window.innerHeight") * 0.6)
    rec.shot(3)

    menu("How good is it", "Every check's tested figures, including what was held back or withdrawn")
    page.get_by_role("table").first.wait_for()
    rec.shot(1.5)
    bottom = page.evaluate("document.documentElement.scrollHeight - window.innerHeight")
    for part in (0.25, 0.5, 0.75, 1.0):
        rec.scroll(bottom * part)
        rec.shot(1.2)
    rec.scroll(0)

    menu("Check a scan", "Light or dark, ten languages, Arabic right to left")
    rec.click(page.get_by_role("button", name="Switch to dark theme"), hold=1.5)
    rec.choose(page.get_by_label("Language"), value="ar", hold=0.2)
    page.wait_for_function("document.documentElement.dir === 'rtl'")
    page.wait_for_timeout(1000)
    rec.shot(1.5)
    arabic = json.loads((FRONTEND / "src/i18n/locales/ar.json").read_text(encoding="utf-8"))
    rec.click(button(arabic["Try an example"]), wait=main.get_by_role("img"))
    rec.click(button(arabic["Check the picture"]), wait=heading(arabic["Second opinion"]), hold=0.2)
    rec.scroll(0)
    rec.shot(3)
    rec.say("A research project, not a medical device", 3)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("base", help="the app's address, such as http://127.0.0.1:8000")
    parser.add_argument("--out", type=Path, default=Path("docs"))
    parser.add_argument("--channel", help="use an installed browser, such as msedge or chrome")
    args = parser.parse_args()
    username, password = f"clinician-{secrets.token_hex(2)}", secrets.token_urlsafe(12)
    with urllib.request.urlopen(f"{args.base}/api/v1/auth/options", timeout=30) as answer:  # noqa: S310  # nosec B310
        options = json.loads(answer.read().decode("utf-8"))
    if not options.get("dicomweb"):
        raise SystemExit(
            "this server has no hospital archive set up: start it with "
            f"EARLYLIGHT_DICOMWEB_URL={ARCHIVE_BASE} (see CONTRIBUTING.md)"
        )
    archive = ThreadingHTTPServer(("127.0.0.1", ARCHIVE_PORT), StandInArchive)
    threading.Thread(target=archive.serve_forever, daemon=True).start()
    try:
        with tempfile.TemporaryDirectory() as folder, sync_playwright() as p:
            browser = p.chromium.launch(channel=args.channel)
            context = browser.new_context(viewport=SIZE, color_scheme="light", reduced_motion="reduce")
            made = context.request.post(
                f"{args.base}/api/v1/auth/register",
                data={"username": username, "password": password},
                headers={"x-requested-with": "earlylight"},
            )
            if made.status != 201:
                raise SystemExit(
                    f"could not make an account ({made.status}): is sign-up open on this server?"
                )
            context.clear_cookies()  # the recording starts signed out
            page = context.new_page()
            page.set_default_timeout(60_000)
            recorder = Recorder(page, Path(folder))
            tour(recorder, page, args.base, username, password)
            browser.close()
            recorder.encode(args.out)
            print(f"{len(recorder.frames)} frames, {sum(hold for _, hold in recorder.frames):.0f} seconds")
    finally:
        archive.shutdown()
        archive.server_close()


if __name__ == "__main__":
    main()
