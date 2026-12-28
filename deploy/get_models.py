"""Download the released models and check each file against the checksum committed beside this script.

    python deploy/get_models.py [--out artifacts]

Files already there and correct are left alone, so it is safe to run again.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import urllib.request
from pathlib import Path

MANIFEST = Path(__file__).with_name("models.json")


def checksum(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def get(out: Path, manifest: dict, scheme: str = "https://") -> list[str]:
    """The files that had to be downloaded. Tests pass another scheme to read from a folder.

    A file added after the manifest's own release names its release with its own "base".
    """
    for base in [manifest["base"], *(file["base"] for file in manifest["files"].values() if "base" in file)]:
        if not base.startswith(scheme):
            raise ValueError(f"models are fetched over https, not from {base}")
    fetched = []
    for name, file in manifest["files"].items():
        target = out / name
        if target.is_file() and checksum(target) == file["sha256"]:
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        partial = target.with_name(target.name + ".part")
        url = file.get("base", manifest["base"]) + file["asset"]
        with (
            urllib.request.urlopen(url, timeout=120) as response,  # noqa: S310  # nosec B310: checked above
            partial.open("wb") as handle,
        ):
            shutil.copyfileobj(response, handle)
        if checksum(partial) != file["sha256"]:
            partial.unlink()
            raise ValueError(f"{name}: what arrived is not the released file")
        partial.replace(target)
        fetched.append(name)
    return fetched


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--out", type=Path, default=Path("artifacts"))
    args = parser.parse_args()
    fetched = get(args.out, json.loads(MANIFEST.read_text(encoding="utf-8")))
    print(f"{len(fetched)} downloaded into {args.out}: {', '.join(fetched) or 'all were already there'}")


if __name__ == "__main__":
    main()
