"""Download the datasets in datasets.json, after asking each host what its licence is.

A copy's licence label proves nothing, so `licence` in the registry is what the original publisher states. The
download stops if the host serving the files says something else; `host_says` records a known difference.

    python -m earlylight_ml.fetch --data DIR [id ...]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path

REGISTRY = Path(__file__).with_name("datasets.json")
ALLOWED = (
    "CC0-1.0",
    "CC-BY-3.0",
    "CC-BY-4.0",  # free to use, commercially too, with credit
    "NIH-OPEN",  # open-access tier of the US National Cancer Institute's data commons: credit is asked
)


@dataclass(frozen=True)
class File:
    path: str
    url: str
    checksum: str = ""  # "md5:..." or "sha256:..."; empty when the host publishes none
    every: int = 0  # a parquet file of pictures, of which every n-th block of rows is kept


def licence_code(label: str) -> str:
    """One spelling for the ways hosts write a licence. One with extra conditions is returned unchanged."""
    text = label.lower().replace("-", " ")
    if text.startswith("cc0"):
        return "CC0-1.0"
    words = set(text.replace("(", " ").replace(")", " ").split())
    if words & {"nc", "nd", "sa", "noncommercial", "sharealike", "noderivatives"}:
        return label
    return next((f"CC-BY-{v}" for v in ("4.0", "3.0") if f"cc by {v}" in text), label)


def _json(url: str):
    request = urllib.request.Request(  # noqa: S310 - fixed https hosts
        url, headers={"Accept": "application/json", "User-Agent": "earlylight-fetch"}
    )
    for attempt in range(1, 6):
        try:
            with urllib.request.urlopen(request, timeout=300) as response:  # noqa: S310  # nosec B310
                return json.load(response)
        except urllib.error.HTTPError as error:
            if error.code < 500 or attempt == 5:
                raise
            time.sleep(5 * attempt)  # the host's fault and usually brief


# Each host answers with: its licence label, who to credit, and the files.
def zenodo(entry: dict) -> tuple[str, dict, list[File]]:
    record = _json(f"https://zenodo.org/api/records/{entry['ref']}")
    meta = record["metadata"]
    credit = {
        "title": meta["title"],
        "authors": [a["name"] for a in meta["creators"]],
        "doi": record.get("doi"),
    }
    files = [File(f["key"], f["links"]["self"], f["checksum"]) for f in record["files"]]
    return meta["license"]["id"], credit, files


def mendeley(entry: dict) -> tuple[str, dict, list[File]]:
    base, version = f"https://data.mendeley.com/public-api/datasets/{entry['ref']}", entry["version"]
    info = _json(base)
    folders = {f["id"]: f for f in _json(f"{base}/folders/{version}")}

    def path(folder_id: str) -> str:
        folder = folders.get(folder_id)
        return path(folder.get("parent_id", "")) + folder["name"] + "/" if folder else ""

    files = [
        File(
            path(folder) + f["filename"],
            f["content_details"]["download_url"],
            "sha256:" + f["content_details"]["sha256_hash"],
        )
        for folder in ["root", *folders]
        for f in _json(f"{base}/files?folder_id={folder}&version={version}")
    ]
    credit = {
        "title": info["name"],
        "authors": [
            f"{c.get('first_name', '')} {c.get('last_name', '')}".strip()
            for c in info.get("contributors", [])
        ],
        "doi": (info.get("doi") or {}).get("id"),
    }
    return info["data_licence"]["short_name"], credit, files


def kaggle(entry: dict) -> tuple[str, dict, list[File]]:
    info = _json(f"https://www.kaggle.com/api/v1/datasets/view/{entry['ref']}")
    url = f"https://www.kaggle.com/api/v1/datasets/download/{entry['ref']}?datasetVersionNumber={entry['version']}"
    checksum = f"sha256:{entry['sha256']}" if entry.get("sha256") else ""
    credit = {
        "title": info.get("title"),
        "authors": [info.get("ownerName")],
        "url": f"https://www.kaggle.com/datasets/{entry['ref']}",
    }
    return info["licenseName"], credit, [File(f"{entry['id']}.zip", url, checksum)]


def figshare(entry: dict) -> tuple[str, dict, list[File]]:
    article = _json(f"https://api.figshare.com/v2/articles/{entry['ref']}")
    licence = article["license"]
    # figshare names the licence "CC BY" and gives its version only in the licence's address
    label = "CC BY 4.0" if "/licenses/by/4.0" in licence["url"] else licence["name"]
    credit = {
        "title": article["title"],
        "authors": [a["full_name"] for a in article["authors"]],
        "doi": article.get("doi"),
    }
    files = [File(f["name"], f["download_url"], "md5:" + f["computed_md5"]) for f in article["files"]]
    return label, credit, files


def direct(entry: dict) -> tuple[str, dict, list[File]]:
    """Fixed addresses, licence read by hand on the publisher's page. `urls` may be {file name: url}."""
    urls = entry["urls"]
    named = urls if isinstance(urls, dict) else {url.rsplit("/", 1)[1]: url for url in urls}
    return entry["licence"], {"url": entry["page"]}, [File(name, url) for name, url in named.items()]


def huggingface(entry: dict) -> tuple[str, dict, list[File]]:
    """A set published as large parquet files of pictures, of which a sample is enough.

    `every` is {file: n}: every n-th block of that file's rows is kept, always the same ones at a fixed
    `revision`.
    """
    label = _json(f"https://huggingface.co/api/datasets/{entry['ref']}")["cardData"]["license"]
    root = f"datasets/{entry['ref']}@{entry['revision']}/data"
    files = [
        File(f"{name}.zip", f"{root}/{name}.parquet", every=step) for name, step in entry["every"].items()
    ]
    return label, {"url": entry["page"]}, files


GDC_FIELDS = (
    "submitter_id,project.project_id,primary_site,"
    "demographic.vital_status,demographic.days_to_death,demographic.sex_at_birth,demographic.gender,demographic.race,demographic.age_at_index,"
    "diagnoses.age_at_diagnosis,diagnoses.days_to_last_follow_up,diagnoses.primary_diagnosis,diagnoses.tumor_grade,"
    "diagnoses.ajcc_pathologic_stage,diagnoses.figo_stage,diagnoses.ann_arbor_clinical_stage,follow_ups.days_to_follow_up,"
    "diagnoses.ajcc_pathologic_t,diagnoses.ajcc_pathologic_n"
)


def gdc(entry: dict) -> tuple[str, dict, list[File]]:
    """Clinical records of one programme from the US National Cancer Institute's Genomic Data Commons."""
    query = {
        "filters": json.dumps(
            {"op": "=", "content": {"field": "project.program.name", "value": entry["ref"]}}
        ),
        "fields": GDC_FIELDS,
        "size": "20000",
        "format": "JSON",
    }
    url = "https://api.gdc.cancer.gov/cases?" + urllib.parse.urlencode(query)
    return entry["licence"], {"url": "https://portal.gdc.cancer.gov/"}, [File("cases.json", url)]


HOSTS = {
    "zenodo": zenodo,
    "mendeley": mendeley,
    "kaggle": kaggle,
    "figshare": figshare,
    "gdc": gdc,
    "direct": direct,
    "huggingface": huggingface,
}


def _digest(path: Path, algorithm: str) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, algorithm).hexdigest()


def sample_rows(source, target: Path, every: int) -> None:
    """Every n-th block of rows of a parquet file of pictures, as a zip of the pictures and their table."""
    import pyarrow.parquet as pq  # only the sampled sets need it

    file = pq.ParquetFile(source)
    part, stem = target.with_name(target.name + ".part"), target.stem
    lines, writer = io.StringIO(), None
    with zipfile.ZipFile(part, "w") as archive:  # stored as they are: PNG is compressed already
        for number in range(0, file.num_row_groups, every):
            for row in file.read_row_group(number).to_pylist():
                image = f"{stem}/{row['image_id']}.png"
                archive.writestr(image, row.pop("image")["bytes"])
                if writer is None:
                    writer = csv.DictWriter(lines, ["image", *row])
                    writer.writeheader()
                writer.writerow({"image": image, **row})
        archive.writestr(f"{stem}.csv", lines.getvalue())
    part.replace(target)


def sample(file: File, target: Path, tries: int) -> Path:
    """Read only the wanted blocks over the network, starting the file again after a broken connection."""
    from huggingface_hub import HfFileSystem

    for attempt in range(1, tries + 1):
        try:
            with HfFileSystem(token=False).open(file.url, block_size=2**20) as remote:  # nobody's own token
                sample_rows(remote, target, file.every)
            return target
        except Exception:  # the library raises its own kinds for a dropped connection
            if attempt == tries:
                raise
            time.sleep(min(30, 2 * attempt))
    raise ValueError("tries must be at least one")


def download(file: File, folder: Path, tries: int = 12, shrink: int = 0) -> Path:
    """Fetch one file, resuming after a broken connection, and check it against the host's checksum.

    `shrink` keeps a picture no longer than that on its longer side, for sets published far larger than the
    models read.
    """
    target = (folder / file.path).resolve()
    if not target.is_relative_to(folder.resolve()):
        raise ValueError(f"file name leaves the dataset folder: {file.path}")
    if target.exists():
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    if file.every:
        return sample(file, target, tries)
    part = target.with_name(target.name + ".part")
    for attempt in range(1, tries + 1):
        start = part.stat().st_size if part.exists() else 0
        headers = {"User-Agent": "earlylight-fetch", **({"Range": f"bytes={start}-"} if start else {})}
        try:
            request = urllib.request.Request(file.url, headers=headers)  # noqa: S310 - registry hosts
            with urllib.request.urlopen(request, timeout=300) as response:  # noqa: S310  # nosec B310
                length = int(response.headers.get("Content-Length") or 0)
                with part.open("ab" if response.status == 206 else "wb") as out:
                    while chunk := response.read(1 << 20):
                        out.write(chunk)
                    short = length and out.tell() < length + (start if response.status == 206 else 0)
            if not short:
                break
        except urllib.error.HTTPError as error:
            if error.code == 416:  # nothing left to ask for: the part is already whole
                break
            if error.code < 500 and error.code not in (408, 429):
                raise  # a refusal: asking again will not change it
            if attempt == tries:
                raise
        except OSError:
            if attempt == tries:
                raise
        time.sleep(min(30, 2 * attempt))
    else:
        raise OSError(f"incomplete after {tries} tries: {file.path}")
    if file.checksum:
        algorithm, expected = file.checksum.split(":", 1)
        if _digest(part, algorithm) != expected:
            part.unlink()
            raise ValueError(f"checksum does not match: {file.path}")
    if shrink and target.suffix.lower() in (".jpg", ".jpeg", ".png"):
        from PIL import Image  # only these sets need it

        with Image.open(part) as picture:
            picture.thumbnail((shrink, shrink))
            picture.convert("RGB").save(target, quality=95)
        part.unlink()
    else:
        part.rename(target)
    return target


def from_matlab(path: Path) -> None:
    """One publisher gives its scans as a MATLAB file: write each frame as a picture, named by patient."""
    from PIL import Image
    from scipy.io import loadmat  # comes with scikit-learn

    for patient in loadmat(path)["data"].ravel():
        name = int(patient["id"].squeeze())
        for number, frame in enumerate(patient["images"]):
            Image.fromarray(frame).save(path.with_name(f"p{name:02d}-{number}.png"))


def fetch(entry: dict, data: Path) -> None:
    label, credit, files = HOSTS[entry["source"]](entry)
    expected = entry.get("host_says", entry["licence"])
    if licence_code(label) != expected or entry["licence"] not in ALLOWED:
        raise ValueError(
            f"{entry['id']}: host says licence {label!r}, registry expects {expected!r}: not downloading"
        )
    if "only" in entry:  # the originals, not the publisher's augmented copies
        files = [file for file in files if file.path in entry["only"]]
    if "under" in entry:  # the same, for a folder of originals
        files = [file for file in files if file.path.startswith(tuple(entry["under"]))]
    folder = data / entry["id"]
    folder.mkdir(parents=True, exist_ok=True)
    total = 0
    for number, file in enumerate(files, 1):
        got = download(file, folder, shrink=entry.get("shrink", 0))
        total += got.stat().st_size
        if got.suffix == ".mat":
            from_matlab(got)
        if number % 100 == 0:
            print(f"  {entry['id']}: {number}/{len(files)} files", flush=True)
    credit |= {"licence": entry["licence"], "cite": entry.get("cite"), "bytes": total, "files": len(files)}
    if entry["source"] == "kaggle":
        credit["sha256"] = _digest(folder / files[0].path, "sha256")
    (folder / "source.json").write_text(json.dumps(credit, indent=1, ensure_ascii=False), encoding="utf-8")
    print(
        f"got {entry['id']}: {len(files)} files, {total / 1e6:.0f} MB, {entry['licence']}"
        + (f", sha256 {credit['sha256']}" if "sha256" in credit else ""),
        flush=True,
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("ids", nargs="*", help="datasets to fetch (default: all but the excluded ones)")
    args = parser.parse_args()
    registry = {e["id"]: e for e in json.loads(REGISTRY.read_text(encoding="utf-8"))}
    unknown = set(args.ids) - set(registry)
    if unknown:
        parser.error(f"unknown dataset: {', '.join(sorted(unknown))}")
    wanted = [name for name, entry in registry.items() if entry["role"] != "excluded"]
    for name in args.ids or wanted:
        fetch(registry[name], args.data)


if __name__ == "__main__":
    main()
