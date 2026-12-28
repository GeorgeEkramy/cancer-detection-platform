"""Audit every page in a real browser: axe rules for WCAG 2.2 A, AA and AAA, and what axe misses
(reflow at 320px, 44px targets, focus that is visible and not covered). English in both themes, then Arabic,
which reads right to left.

usage: EARLYLIGHT_ADMIN_PASSWORD=... python deploy/a11y_audit.py BASE_URL AXE_JS [--shots DIR]
           [--channel msedge]

AXE_JS is frontend/node_modules/axe-core/axe.min.js. The server needs sign-up open and the released models.
--shots keeps a picture of every page state.

An automated audit cannot prove conformance. It does not replace testing with a screen reader by a person.
"""

import argparse
import json
import os
import secrets
import struct
import sys
from collections.abc import Callable
from pathlib import Path

from playwright.sync_api import sync_playwright

TAGS = ["wcag2a", "wcag2aa", "wcag2aaa", "wcag21a", "wcag21aa", "wcag22aa"]
SIZES = {"desktop": (1280, 900), "phone": (320, 640)}
LOCALES = Path(__file__).parents[1] / "frontend/src/i18n/locales"

AXE = """async (tags) => {
  const rules = { "color-contrast-enhanced": { enabled: true }, "target-size": { enabled: true } };
  const found = await axe.run(document, { runOnly: { type: "tag", values: tags }, rules });
  return found.violations.map((v) => {
    const where = v.nodes.slice(0, 3).map((n) => n.target.join(" ")).join(" | ");
    return `${v.id}: ${where}\n      ${(v.nodes[0].any[0]?.message ?? v.help).slice(0, 160)}`;
  });
}"""

# WCAG 2.5.5: 44 by 44 CSS pixels, except links inside a sentence.
SMALL_TARGETS = """() => [
    ...document.querySelectorAll("a[href], button, input, select, textarea, summary, [tabindex='0']"),
  ].filter((el) => {
    const box = (el.closest("label") ?? el).getBoundingClientRect();
    const hidden = !el.checkVisibility() || box.width <= 1;
    const inline = el.tagName === "A" && getComputedStyle(el).display === "inline";
    return !hidden && !inline && (box.width < 43.5 || box.height < 43.5);
  })
  .map((el) => {
    const box = el.getBoundingClientRect();
    const name = (el.getAttribute("aria-label") || el.textContent || el.getAttribute("type") || "").trim();
    const size = `${Math.round(box.width)}x${Math.round(box.height)}`;
    return `${el.tagName.toLowerCase()} "${name.slice(0, 30)}" ${size}`;
  })"""

# WCAG 2.4.7 and 2.4.12: the focused element shows an outline and nothing covers it.
FOCUS = """() => {
  const el = document.activeElement;
  if (!el || el === document.body) return null;
  const target = el.closest("label") ?? el;
  const style = getComputedStyle(target);
  const text = (el.getAttribute("aria-label") || el.textContent || "").trim().slice(0, 30);
  const name = `${el.tagName.toLowerCase()} "${text}"`;
  const problems = [];
  const outlines = [style.outlineStyle, getComputedStyle(el).outlineStyle];
  if (outlines.every((outline) => outline === "none")) problems.push("no visible focus");
  const box = target.getBoundingClientRect();
  const centre = [box.left + box.width / 2, box.top + box.height / 2];
  const points = [[box.left + 3, box.top + 3], [box.right - 3, box.bottom - 3], centre];
  const covered = points.some(([x, y]) => {
    const top = document.elementFromPoint(x, y);
    return top && !target.contains(top) && !top.contains(target);
  });
  if (covered) problems.push("focus is covered");
  return problems.length ? `${name}: ${problems.join(", ")}` : null;
}"""


class Audit:
    def __init__(self, axe: str, shots: Path | None = None):
        self.axe = axe
        self.shots = shots
        self.problems: dict[str, list[str]] = {}  # problem -> where it was seen
        self.states = 0

    def add(self, problem: str, where: str) -> None:
        self.problems.setdefault(problem, []).append(where)

    def check(self, page, where: str) -> None:
        self.states += 1
        page.get_by_role("heading").first.wait_for()
        page.wait_for_timeout(800)
        page.wait_for_function("!document.querySelector('svg.animate-spin')")
        page.evaluate(
            "document.querySelectorAll('details').forEach((d) => (d.open = true))"
        )  # folded parts too
        if not page.evaluate("typeof window.axe === 'object'"):
            page.add_script_tag(path=self.axe)
        for violation in page.evaluate(AXE, TAGS):
            self.add(violation, where)
        wide = page.evaluate("document.documentElement.scrollWidth - document.documentElement.clientWidth")
        if wide > 0:
            self.add(f"reflow: the page scrolls sideways by {wide}px", where)
        for target in page.evaluate(SMALL_TARGETS):
            self.add(f"target under 44px: {target}", where)
        if not page.title().strip():
            self.add("page has no title", where)
        if self.shots:
            name = f"{self.states:03d}-{where.replace('/', '-').replace(' ', '-')}.png"
            page.screenshot(path=self.shots / name, full_page=True)

    def walk_focus(self, page, where: str, steps: int = 40) -> None:
        for _ in range(steps):
            page.keyboard.press("Tab")
            if problem := page.evaluate(FOCUS):
                self.add(problem, where)


Say = Callable[[str], str]  # the English text of a control, to what the page shows


def dicom() -> bytes:
    """A small scan made by hand, so that the sorted view has something to show."""

    def element(group: int, number: int, kind: bytes, value: bytes) -> bytes:
        value += b" " * (len(value) % 2)  # padded to an even length, as the standard asks
        return struct.pack("<HH2sH", group, number, kind, len(value)) + value

    meta = element(0x0002, 0x0010, b"UI", b"1.2.840.10008.1.2.1\x00")
    body = [
        element(0x0008, 0x0020, b"DA", b"20260105"),
        element(0x0008, 0x0060, b"CS", b"MR"),
        element(0x0008, 0x103E, b"LO", b"T1 axial"),
        element(0x0010, 0x0010, b"PN", b"Doe^Jane"),
        element(0x0018, 0x0015, b"CS", b"HEAD"),
        element(0x0020, 0x000E, b"UI", b"1.2.3\x00"),
        struct.pack("<HH2sHI", 0x7FE0, 0x0010, b"OW", 0, 4) + bytes(4),
    ]
    start = bytes(128) + b"DICM" + element(0x0002, 0x0000, b"UL", struct.pack("<I", len(meta)))
    return start + meta + b"".join(body)


def go(page, base: str, path: str, say: Say, heading: str) -> None:
    page.goto(f"{base}/{path}")
    page.get_by_role("heading", level=1, name=say(heading)).wait_for()


def press(page, say: Say, name: str) -> None:
    page.get_by_role("main").get_by_role("button", name=say(name), exact=True).click()


def check_example(audit: Audit, page, base: str, label: str, say: Say) -> None:
    """A picture checked, so that the whole answer is on the page when it is audited."""
    go(page, base, "", say, "Check a scan")
    page.get_by_label(say("Kind of check"), exact=True).select_option("brain")
    press(page, say, "Try an example")
    audit.check(page, f"{label} check with a picture")
    press(page, say, "Check the picture")
    page.get_by_role("heading", name=say("Second opinion"), exact=True).wait_for(timeout=180_000)
    audit.check(page, f"{label} check result")
    audit.walk_focus(page, f"{label} check focus")


def console(audit: Audit, page, base: str, label: str, say: Say, password: str) -> None:
    for path, heading in (
        ("cancers", "Cancers covered"),
        ("developers", "Hospital API"),
        ("about", "How good is it"),
    ):
        go(page, base, path, say, heading)
        if path == "about":
            page.get_by_role("table").first.wait_for()
        audit.check(page, f"{label} {path}")
        audit.walk_focus(page, f"{label} {path} focus", steps=20)

    go(page, base, "patient-file", say, "Patient file")
    audit.check(page, f"{label} patient file")
    # Two made-up patients: one fills the response table, the other gives the brief two tumours.
    for made_up in ("Colon cancer that has spread to the liver", "Two separate cancers"):
        page.get_by_role("main").get_by_role("button", name=say(made_up)).click()  # the name holds more text
        audit.check(page, f"{label} patient file {made_up}")
        audit.walk_focus(page, f"{label} patient file focus")
        press(page, say, "Start an empty file")

    go(page, base, "signs", say, "Warning signs")
    audit.check(page, f"{label} warning signs")
    page.get_by_role("main").get_by_role("checkbox").first.check()
    page.get_by_text(say("What to do"), exact=True).wait_for()
    audit.check(page, f"{label} warning signs ticked")
    audit.walk_focus(page, f"{label} warning signs focus")

    go(page, base, "scan-folders", say, "Scan folders")
    audit.check(page, f"{label} scan folders")
    scan = {"name": "scan.dcm", "mimeType": "application/dicom", "buffer": dicom()}
    page.locator("input[type=file]:not([webkitdirectory])").set_input_files(scan)
    page.get_by_text(say("Sorted copies"), exact=True).wait_for()
    audit.check(page, f"{label} scan folders sorted")
    audit.walk_focus(page, f"{label} scan folders focus")

    go(page, base, "login", say, "Sign in to EarlyLight")
    audit.check(page, f"{label} sign in")
    audit.walk_focus(page, f"{label} sign in focus")
    page.get_by_role("button", name=say("Forgot your password?")).click()
    audit.check(page, f"{label} reset password")
    page.get_by_role("button", name=say("Sign in instead")).click()
    page.get_by_role("button", name=say("Create an account"), exact=True).click()
    page.get_by_label(say("Username"), exact=True).fill(f"audit-{secrets.token_hex(4)}")
    secret = secrets.token_urlsafe(18)
    page.get_by_label(say("Password"), exact=True).fill(secret)
    audit.check(page, f"{label} create account")
    page.get_by_role("button", name=say("Create account"), exact=True).click()
    page.get_by_text(say("Your recovery code")).wait_for()
    audit.check(page, f"{label} recovery code")
    page.get_by_role("button", name=say("I saved it, continue")).click()
    go(page, base, "worklist", say, "Worklist")  # the session comes back from its cookie
    page.get_by_text(say("Nothing on your worklist yet")).wait_for()
    audit.check(page, f"{label} empty worklist")
    go(page, base, "account", say, "My account")
    audit.check(page, f"{label} account")
    audit.walk_focus(page, f"{label} account focus")
    page.get_by_label(say("Current password"), exact=True).last.fill(secret)
    page.get_by_label(say("I understand this cannot be undone"), exact=True).check()
    page.get_by_role("button", name=say("Delete my account")).click()
    page.get_by_text(say("Your account was deleted.")).wait_for()

    go(page, base, "login", say, "Sign in to EarlyLight")
    page.get_by_label(say("Username"), exact=True).fill("admin")
    page.get_by_label(say("Password"), exact=True).fill(password)
    page.get_by_role("button", name=say("Sign in"), exact=True).click()
    page.get_by_role("heading", level=1, name=say("Check a scan")).wait_for()
    audit.check(page, f"{label} check")
    check_example(audit, page, base, label, say)

    # A kept case, so that the worklist has something on it.
    title = f"Audit {secrets.token_hex(2)}"
    page.get_by_label(say("Your label"), exact=True).fill(title)
    press(page, say, "Save to worklist")
    page.get_by_role("link", name=say("Open the worklist")).wait_for()
    audit.check(page, f"{label} saved")
    go(page, base, "worklist", say, "Worklist")
    page.get_by_text(title).wait_for()
    audit.check(page, f"{label} worklist")
    audit.walk_focus(page, f"{label} worklist focus", steps=25)
    delete = say("Delete {label}").replace("{label}", title)
    page.get_by_role("button", name=delete).click()
    audit.check(page, f"{label} confirm deletion")
    page.get_by_role("button", name=say("Delete for good?"), exact=True).click()
    page.get_by_text(title).wait_for(state="detached")

    go(page, base, "survival", say, "Survival outlook")
    audit.check(page, f"{label} survival")
    page.get_by_label(say("Cancer"), exact=True).select_option("BRCA")
    page.get_by_label(say("Age at diagnosis"), exact=True).fill("52")
    page.get_by_label(say("Sex"), exact=True).select_option(index=1)
    page.get_by_label(say("Stage"), exact=True).select_option(index=2)
    page.locator("form button[type=submit]").click()
    page.get_by_role("heading", name=say("Share of patients"), exact=True).wait_for()
    audit.check(page, f"{label} survival estimate")
    audit.walk_focus(page, f"{label} survival focus")

    go(page, base, "admin", say, "Administration")
    page.get_by_role("table").first.wait_for()
    audit.check(page, f"{label} admin")
    audit.walk_focus(page, f"{label} admin focus")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("axe")
    parser.add_argument("--channel", help="use an installed browser, for example msedge")
    parser.add_argument("--shots", type=Path, help="save a picture of every page state here")
    args = parser.parse_args()
    base = args.base.rstrip("/")
    if args.shots:
        args.shots.mkdir(parents=True, exist_ok=True)
    audit = Audit(args.axe, args.shots)
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=args.channel)
        runs = [(scheme, size, "en") for scheme in ("light", "dark") for size in SIZES]
        runs += [("light", "desktop", "ar"), ("dark", "phone", "ar")]
        for scheme, size, language in runs:
            width, height = SIZES[size]
            # The site's policy blocks injected scripts, so it is bypassed to load the audit tool.
            context = browser.new_context(
                viewport={"width": width, "height": height},
                color_scheme=scheme,
                reduced_motion="reduce",
                bypass_csp=True,
            )
            context.add_init_script(f"localStorage.setItem('language', '{language}')")
            words = (
                {}
                if language == "en"
                else json.loads((LOCALES / f"{language}.json").read_text(encoding="utf-8"))
            )
            say = lambda text, words=words: words.get(text, text)  # noqa: E731
            label = f"{language}/{scheme}/{size}"
            page = context.new_page()
            console(audit, page, base, label, say, os.environ["EARLYLIGHT_ADMIN_PASSWORD"])
            context.close()
        browser.close()

    for problem, seen in sorted(audit.problems.items()):
        print(f"- {problem}\n      seen in {len(seen)} state(s), e.g. {', '.join(seen[:3])}")
    print(f"{audit.states} page states audited, {len(audit.problems)} distinct problem(s)")
    return 1 if audit.problems else 0


if __name__ == "__main__":
    sys.exit(main())
