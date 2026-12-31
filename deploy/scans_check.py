"""Black out the top of a JPEG scan in a real browser, on the built site; then open it to be checked.
Also try the page's made-up scans, whose made-up name only a browser can draw.

The unit tests stand in for the browser's JPEG reader and writer; this is where the real ones run.

    python deploy/scans_check.py BASE_URL [--channel msedge]
"""

import argparse
import base64
import io
import secrets
import struct
import sys
import zipfile

from PIL import Image
from playwright.sync_api import Page, sync_playwright

DRAW = """() => {
  const canvas = Object.assign(document.createElement('canvas'), { width: 400, height: 300 });
  const paper = canvas.getContext('2d');
  paper.fillStyle = '#b4b4b4';
  paper.fillRect(0, 0, canvas.width, canvas.height);
  return canvas.toDataURL('image/jpeg').split(',')[1];
}"""


def element(group: int, number: int, kind: bytes, value: bytes) -> bytes:
    value += (b"\0" if kind == b"UI" else b" ") * (len(value) % 2)  # padded to an even length
    return struct.pack("<HH2sH", group, number, kind, len(value)) + value


def item(number: int, value: bytes) -> bytes:
    value += b"\0" * (len(value) % 2)
    return struct.pack("<HHI", 0xFFFE, number, len(value)) + value


def scan(jpeg: bytes) -> bytes:
    """An ultrasound picture as machines commonly store it: colour, JPEG baseline."""
    meta = element(0x0002, 0x0010, b"UI", b"1.2.840.10008.1.2.4.50")
    body = [
        element(0x0008, 0x0060, b"CS", b"US"),
        element(0x0010, 0x0010, b"PN", b"Doe^Jane"),
        element(0x0028, 0x0002, b"US", struct.pack("<H", 3)),
        element(0x0028, 0x0004, b"CS", b"YBR_FULL_422"),
        element(0x0028, 0x0010, b"US", struct.pack("<H", 300)),
        element(0x0028, 0x0011, b"US", struct.pack("<H", 400)),
        element(0x0028, 0x0100, b"US", struct.pack("<H", 8)),
        struct.pack("<HH2sHI", 0x7FE0, 0x0010, b"OB", 0, 0xFFFFFFFF),
        item(0xE000, b""),
        item(0xE000, jpeg),
        item(0xE0DD, b""),
    ]
    start = bytes(128) + b"DICM" + element(0x0002, 0x0000, b"UL", struct.pack("<I", len(meta)))
    return start + meta + b"".join(body)


def try_the_example(page: Page, base: str) -> bool:
    """The made-up name is written into the ultrasound, and covering the top takes it out."""
    page.goto(base + "/scan-folders")
    page.get_by_role("button", name="Try an example").click()
    cover = page.get_by_label("Black out the top of the marked pictures")

    def ultrasound(share: str) -> bytes:
        cover.select_option(share)
        with page.expect_download() as download:
            page.get_by_role("button", name="Download the copies").click()
        with zipfile.ZipFile(download.value.path()) as archive:
            [name] = [entry for entry in archive.namelist() if "/US/" in entry]
            return archive.read(name)

    named, hidden = ultrasound("0"), ultrasound("0.1")
    top = slice(-256 * 256, -230 * 256)  # the pixels end the file, a byte each; these are their first 26 rows
    written = sum(value > 230 for value in named[top])  # the grain stays under 140
    print(f"example: {written} pixels of the name written, brightest after covering {max(hidden[top])}")
    return written > 50 and max(hidden[top]) == 0 and b"Example^Patient" not in named


def open_to_check(page: Page, base: str, upload: dict) -> list[int]:
    """The size of the picture the check page shows for this file. That page needs an account."""
    page.goto(base + "/register")
    demo = page.get_by_role("button", name="Try the demo")
    create = page.get_by_role("button", name="Create account")
    demo.or_(create).first.wait_for()
    if demo.count():
        demo.click()
    else:
        page.get_by_label("Username").fill("scan-" + secrets.token_hex(4))
        page.get_by_label("Password", exact=True).fill(secrets.token_urlsafe(18))
        create.click()
        page.get_by_role("button", name="I saved it, continue").click()
    page.get_by_role("heading", level=1, name="Check a scan").wait_for()
    page.get_by_label("Choose a picture", exact=True).set_input_files(upload)
    page.get_by_text("Only the picture is sent").wait_for()
    shown = page.locator("main img[src^='blob:']").first
    shown.wait_for()
    size = "async (img) => (await img.decode(), [img.naturalWidth, img.naturalHeight])"
    return shown.evaluate(size)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("base")
    parser.add_argument("--channel", help="use an installed browser, for example msedge")
    args = parser.parse_args()
    with sync_playwright() as p:
        browser = p.chromium.launch(channel=args.channel)
        page = browser.new_page()
        page.goto(args.base.rstrip("/") + "/scan-folders")
        page.get_by_role("heading", level=1).wait_for()
        jpeg = base64.b64decode(page.evaluate(DRAW))
        upload = {"name": "us.dcm", "mimeType": "application/dicom", "buffer": scan(jpeg)}
        page.locator("input[type=file]:not([webkitdirectory])").set_input_files(upload)
        page.get_by_label("Black out the top of the marked pictures").select_option("0.2")
        page.locator("canvas[role=img]").wait_for()  # the preview drew, so the browser read the JPEG
        with page.expect_download() as download:
            page.get_by_role("button", name="Download the copies").click()
        path = download.value.path()
        with zipfile.ZipFile(path) as archive:
            copy = archive.read(archive.namelist()[0])
        opened = open_to_check(page, args.base.rstrip("/"), upload)
        example = try_the_example(page, args.base.rstrip("/"))
        browser.close()

    picture = Image.open(io.BytesIO(copy[copy.index(b"\xff\xd8") :])).convert("L")
    top, below = picture.getpixel((200, 30)), picture.getpixel((200, 200))
    print(f"top of the copy {top}, below the cover {below}, size {picture.size}, opened to check {opened}")
    copied = top < 10 and below > 150 and picture.size == (400, 300) and b"Doe^Jane" not in copy
    return 0 if copied and opened == [400, 300] and example else 1


if __name__ == "__main__":
    sys.exit(main())
