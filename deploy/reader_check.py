"""Read a picture of a report in a real browser, on the built site with its real security policy.

The text reader is WebAssembly in a worker, which a strict policy can silently forbid.

    python deploy/reader_check.py BASE_URL [--channel msedge]
"""

import argparse
import base64
import sys

from playwright.sync_api import expect, sync_playwright

DRAW = """() => {
  const canvas = Object.assign(document.createElement('canvas'), { width: 1400, height: 260 });
  const paper = canvas.getContext('2d');
  paper.fillStyle = 'white';
  paper.fillRect(0, 0, canvas.width, canvas.height);
  paper.fillStyle = 'black';
  paper.font = '48px sans-serif';
  paper.fillText('Invasive ductal carcinoma, grade 2.', 40, 100);
  paper.fillText('Liver lesion 18 mm. Margins are clear.', 40, 190);
  return canvas.toDataURL('image/png').split(',')[1];
}"""


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("--channel", help="use an installed browser, for example msedge")
    args = parser.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=args.channel)
        page = browser.new_page()
        said: list[str] = []
        page.on("console", lambda message: said.append(message.text))
        page.goto(args.base.rstrip("/") + "/patient-file")
        report = page.get_by_label("Scan report or lab slip")
        report.wait_for()
        drawn = base64.b64decode(page.evaluate(DRAW))
        picture = {"name": "report.png", "mimeType": "image/png", "buffer": drawn}
        page.locator("input[type=file]").first.set_input_files(picture)
        # An assertion, not wait_for_function: that one needs eval, which the page rightly forbids.
        try:
            expect(report).not_to_have_value("", timeout=120_000)
        except AssertionError:
            print(page.locator("main").inner_text(), file=sys.stderr)
        read = report.input_value()
        browser.close()
    print(f"read from the picture: {read!r}")
    if "carcinoma" in read.lower() and "18 mm" in read:
        return 0
    print("\n".join(said), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
