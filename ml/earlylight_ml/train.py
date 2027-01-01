"""Train one task's model on a laptop card or a Colab card, export it and measure the exported file.

    python -m earlylight_ml.train breast --work DIR --out DIR

A run that stops carries on from its last finished epoch. It waits whenever the card gets hot.
"""

from __future__ import annotations

import argparse
import contextlib
import csv
import ctypes
import datetime as dt
import hashlib
import json
import math
import shutil
import subprocess  # nosec B404 - only nvidia-smi, with fixed arguments
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F
from sklearn.metrics import roc_auc_score

from earlylight_ml import metrics
from earlylight_ml.model import Net
from earlylight_ml.picture import answers, encode

HERE = Path(__file__).parent
TOO_HOT, COOL_ENOUGH = 85, 75  # degrees Celsius
FORGET = 0.3  # share of training cases whose answers are hidden, so that a photograph alone still works
# What each stain takes of red, green and blue light: haematoxylin, eosin, DAB (Ruifrok and Johnston 2001).
STAINS = ((0.65, 0.70, 0.29), (0.07, 0.99, 0.11), (0.27, 0.57, 0.78))


LOG_FILE: Path | None = None  # set by --log: every line shown is also written here


def log(message: str) -> None:
    line = f"{dt.datetime.now():%H:%M:%S} {message}"
    print(line, flush=True)
    if LOG_FILE is not None:
        LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")


def choose_device(choice: str = "auto") -> str:
    """The graphics card when there is one; 'cuda' refuses to train without one; CPU only when named."""
    if choice == "cpu":
        return "cpu"
    if torch.cuda.is_available():
        return "cuda"
    if choice == "cuda":
        raise SystemExit("no usable NVIDIA graphics card was found: training runs on the GPU only")
    return "cpu"


def device_name(device: str) -> str:
    if device == "cuda":
        card = torch.cuda.get_device_properties(0)
        return f"cuda ({card.name}, {card.total_memory / 2**30:.1f} GB)"
    return "cpu"


def clock(seconds: float) -> str:
    """Seconds as m:ss, or h:mm:ss from an hour on."""
    seconds = round(max(0.0, seconds))
    hours, rest = divmod(seconds, 3600)
    return f"{hours}:{rest // 60:02d}:{rest % 60:02d}" if hours else f"{rest // 60}:{rest % 60:02d}"


def card_temperature() -> int | None:
    tool = shutil.which("nvidia-smi")
    if not tool:
        return None
    out = subprocess.run(  # noqa: S603  # nosec B603 - fixed arguments
        [tool, "--query-gpu=temperature.gpu", "--format=csv,noheader"],
        capture_output=True,
        text=True,
        check=False,
    ).stdout.split()
    return int(out[0]) if out and out[0].isdigit() else None


def cool_down() -> None:
    now = card_temperature()
    if now is None or now < TOO_HOT:
        return
    log(f"graphics card at {now} C: pausing")
    while (now := card_temperature()) is not None and now > COOL_ENOUGH:
        time.sleep(20)


def keep_awake() -> None:
    """A laptop that goes to sleep stops training: ask Windows to stay up while this process runs."""
    with contextlib.suppress(AttributeError):  # not Windows
        ctypes.windll.kernel32.SetThreadExecutionState(0x80000001)


def load(task: str, work: Path) -> tuple[dict, list[dict], np.ndarray, np.ndarray, np.ndarray]:
    config = json.loads((HERE / "tasks.json").read_text(encoding="utf-8"))[task]
    with (work / task / "table.csv").open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    # Read from disk as batches ask for them: the skin set alone is 800 MB, a lot for a small laptop.
    images = np.load(work / task / "images.npy", mmap_mode="r")
    images = images[:, None] if images.ndim == 3 else images.transpose(0, 3, 1, 2)
    if any(r["outlined"] == "True" for r in rows):
        masks = np.unpackbits(np.load(work / task / "masks.npy"), axis=-1)[:, None, :, : images.shape[-1]]
    else:  # nothing is outlined: one empty picture stands for all, not a gigabyte of zeros
        blank = np.zeros((1, 1, *images.shape[2:]), np.uint8)
        masks = np.broadcast_to(blank, (len(rows), *blank.shape[1:]))
    # -1: no class of this task (a picture without a lesion). It still teaches the outline there is nothing.
    labels = np.array(
        [config["classes"].index(r["label"]) if r["label"] in config["classes"] else -1 for r in rows]
    )
    return config, rows, images, masks, labels


def answers_of(config: dict, rows: list[dict]) -> np.ndarray | None:
    """One line of numbers per case where the check asks the patient questions, else nothing."""
    return np.stack([encode(config["answers"], row) for row in rows]) if "answers" in config else None


def augment(
    images: torch.Tensor, masks: torch.Tensor, turn: float = 24, extra: dict | None = None
) -> tuple[torch.Tensor, torch.Tensor]:
    """Mirror, turn, zoom and shift picture and outline alike; vary the picture's brightness and contrast.

    `extra` adds what differs between the machines and laboratories the model has not seen (tasks.json
    "augment"): stretch, width against height; speckle, ultrasound's grain; gain, brighter or darker with
    depth; shadow, the dark strip behind a dense lesion; tint, each colour channel on its own, as stains
    differ; stain, more or less of each tissue stain, as laboratories differ; soften, a smaller picture or
    softer lens; gamma, mid greys lighter or darker, as MRI scanners and window settings differ.
    """
    extra = extra or {}
    n, device = images.shape[0], images.device
    spread = lambda width: (torch.rand(n, device=device) - 0.5) * width  # noqa: E731
    angle, scale = spread(math.radians(turn)), 1 + spread(0.3)
    mirror = torch.where(torch.rand(n, device=device) < 0.5, -1.0, 1.0)
    cos, sin = torch.cos(angle) * scale, torch.sin(angle) * scale
    if "stretch" in extra:
        mirror = mirror * (1 + spread(extra["stretch"]))
    rows = [
        torch.stack([cos * mirror, -sin, spread(0.1)], 1),
        torch.stack([sin * mirror, cos, spread(0.1)], 1),
    ]
    grid = F.affine_grid(torch.stack(rows, 1), list(images.shape), align_corners=False)
    images = F.grid_sample(images, grid, align_corners=False)
    masks = F.grid_sample(masks, grid, mode="nearest", align_corners=False)
    images = scanner_changes(images, extra)
    images = images * (1 + spread(0.4).view(n, 1, 1, 1)) + spread(0.2).view(n, 1, 1, 1)
    return images.clamp(0, 1), masks


def scanner_changes(images: torch.Tensor, extra: dict) -> torch.Tensor:
    """What changes a picture's grey levels and colours from one machine to the next, never its shapes."""
    (n, channels, height, width), device = images.shape, images.device
    some = lambda *shape: torch.rand(*shape, device=device)  # noqa: E731
    if "soften" in extra:  # shrunk by up to 1 + soften, then grown back
        scale = 1 / (1 + extra["soften"] * some(1).item())
        small = F.interpolate(images, scale_factor=scale, mode="bilinear", antialias=True)
        images = F.interpolate(small, size=(height, width), mode="bilinear")
    if "gamma" in extra:
        images = images.clamp(0, 1) ** torch.exp((some(n, 1, 1, 1) - 0.5) * extra["gamma"])
    if "stain" in extra:
        images = restained(images, extra["stain"])
    if "tint" in extra:
        images = images * (1 + (some(n, channels, 1, 1) - 0.5) * extra["tint"])
    if "gain" in extra:
        depth = torch.linspace(-1, 1, height, device=device).view(1, 1, height, 1)
        images = images * (1 + (some(n, 1, 1, 1) - 0.5) * extra["gain"] * depth)
    if "shadow" in extra:
        across = torch.linspace(0, 1, width, device=device).view(1, 1, 1, width)
        down = torch.linspace(0, 1, height, device=device).view(1, 1, height, 1)
        centre, half = some(n, 1, 1, 1), 0.02 + 0.08 * some(n, 1, 1, 1)
        top, strength = 0.2 + 0.6 * some(n, 1, 1, 1), extra["shadow"] * some(n, 1, 1, 1)
        band = torch.sigmoid((half - (across - centre).abs()) * 80) * torch.sigmoid((down - top) * 40)
        images = images * (1 - strength * band)
    if "speckle" in extra:  # multiplies, so dark stays dark, as in ultrasound
        grain = torch.randn((n, 1, height, width), device=device)
        images = images * (1 + extra["speckle"] * some(n, 1, 1, 1) * grain)
    return images


def restained(images: torch.Tensor, spread: float) -> torch.Tensor:
    """The same tissue as another laboratory might stain it (Tellez et al. 2019, arXiv:1902.06543): the
    picture is taken apart into its stains, each stain's amount is scaled by up to 1 +/- `spread` and moved
    by up to a third of that, and the stains are put back together."""
    n, device = images.shape[0], images.device
    mix = torch.tensor(STAINS, device=device)
    absorbed = -torch.log(images.clamp(1 / 255, 1))  # optical density, which adds up stain by stain
    amounts = torch.einsum("nchw,cs->nshw", absorbed, torch.linalg.inv(mix))
    draw = lambda: (torch.rand(n, 3, 1, 1, device=device) - 0.5) * 2  # noqa: E731 - from -1 to 1
    amounts = amounts * (1 + spread * draw()) + spread / 3 * draw()
    # einsum leaves the channels last in memory. The network then runs that way too, ten times slower on a
    # 2 GB card, so the picture is laid out again.
    return torch.exp(-torch.einsum("nshw,sc->nchw", amounts, mix)).clamp(0, 1).contiguous()


def losses(scores, outline, labels, masks, outlined, weight) -> tuple[torch.Tensor, torch.Tensor]:
    known = labels >= 0
    classify = (
        F.cross_entropy(scores[known], labels[known], weight=weight) if known.any() else scores.sum() * 0
    )
    if not outlined.any():
        return classify, outline.sum() * 0
    logit, truth = outline[outlined], masks[outlined]
    found = torch.sigmoid(logit)
    overlap = (2 * (found * truth).sum((1, 2, 3)) + 1) / (found.sum((1, 2, 3)) + truth.sum((1, 2, 3)) + 1)
    return classify, F.binary_cross_entropy_with_logits(logit, truth) + 1 - overlap.mean()


def batch(images, masks, index, device) -> tuple[torch.Tensor, torch.Tensor]:
    return (
        torch.from_numpy(images[index]).to(device).float() / 255,
        torch.from_numpy(masks[index]).to(device).float(),
    )


@torch.no_grad()
def predict(model, images, masks, index: np.ndarray, device: str, asked=None, size: int = 32):
    """Class scores and outline overlap, per case."""
    model.eval()
    class_scores, overlaps = [], []
    for start in range(0, len(index), size):
        part = index[start : start + size]
        x, m = batch(images, masks, part, device)
        scores, outline = model(x, *([] if asked is None else [torch.from_numpy(asked[part]).to(device)]))[:2]
        class_scores.append(scores.cpu().numpy())
        found = (outline > 0).cpu().numpy()
        overlaps += [metrics.dice(t > 0.5, f) for t, f in zip(m.cpu().numpy(), found, strict=True)]
    return np.concatenate(class_scores), np.array(overlaps)


def fit(
    task: str,
    work: Path,
    out: Path,
    epochs: int | None = None,
    pretrained: bool = True,
    seed: int = 0,
    device: str = "auto",
) -> Path:
    config, rows, images, masks, labels = load(task, work)
    hp = config["train"]
    epochs = epochs or hp["epochs"]
    device = choose_device(device)
    torch.manual_seed(seed)
    if device == "cuda":
        # Past the card's own memory Windows spills into ordinary memory and training crawls (16 times slower
        # here). An error is better: lower "batch" in tasks.json.
        torch.cuda.set_per_process_memory_fraction(0.95)
        torch.backends.cudnn.benchmark = True
    side = np.array([r["side"] for r in rows])
    outlined = np.array([r["outlined"] == "True" for r in rows])
    train, val = np.flatnonzero(side == "train"), np.flatnonzero((side == "val") & (labels >= 0))
    missing = [name for k, name in enumerate(config["classes"]) if not (labels[val] == k).any()]
    if missing:  # no score to pick the best model by, and no threshold for that class
        raise ValueError(f"no {', '.join(missing)} pictures to validate on: too few patients of that class")
    # outlines are scored where there is something to outline: two empty ones agreeing would flatter the score
    scored = val[outlined[val] & masks[val].any(axis=(1, 2, 3))]
    drawing = bool(outlined[train].any())  # some sets have no outlines at all: then only the class is learned
    asked = answers_of(config, rows)
    size = 0 if asked is None else asked.shape[1]

    model = Net(len(config["classes"]), pretrained=pretrained, answers=size).to(device)
    counts = np.bincount(labels[train][labels[train] >= 0], minlength=len(config["classes"]))
    weight = torch.tensor(counts.sum() / (len(counts) * counts), dtype=torch.float32, device=device)
    # Kendall et al. 2018: the two tasks' weights are learned instead of guessed.
    balance = torch.zeros(2, device=device, requires_grad=True)
    fresh = [p for n, p in model.named_parameters() if not n.startswith("encoder.")]
    optimiser = torch.optim.AdamW(
        [
            {"params": model.encoder.parameters(), "lr": hp["lr"] / 3},
            {"params": [*fresh, balance], "lr": hp["lr"]},
        ],
        weight_decay=0.05,
    )
    steps = math.ceil(len(train) / hp["batch"])
    schedule = torch.optim.lr_scheduler.OneCycleLR(
        optimiser, [hp["lr"] / 3, hp["lr"]], total_steps=epochs * steps, pct_start=0.1
    )

    out.mkdir(parents=True, exist_ok=True)
    state, start, best, waited, history = out / "last.pt", 0, 0.0, 0, []
    # A run is only carried on for the same settings and split: old weights must not slip into a new one.
    recipe = json.dumps([config, epochs, len(train), len(val)], sort_keys=True)
    saved = torch.load(state, map_location=device, weights_only=True) if state.exists() else None
    if saved and saved.get("recipe") != recipe:
        log("the saved run had other settings or another split: starting afresh")
        saved = None
    if saved:
        model.load_state_dict(saved["model"])
        optimiser.load_state_dict(saved["optimiser"])
        schedule.load_state_dict(saved["schedule"])
        with torch.no_grad():
            balance.copy_(saved["balance"])
        start, best, waited, history = saved["epoch"] + 1, saved["best"], saved["waited"], saved["history"]
        log(f"carrying on after epoch {start}")

    log(
        f"training on {device_name(device)}: {len(train)} images, {len(val)} to validate, "
        f"{steps} steps an epoch, {epochs} epochs"
    )
    every = max(1, steps // 10)  # ten reports an epoch: often enough to watch, rare enough to read
    run_started = time.monotonic()
    for epoch in range(start, epochs):
        if waited >= hp["patience"]:
            break
        epoch_started = time.monotonic()
        model.train()
        if hp.get("freeze_norm"):  # a few large pictures a step say too little to re-estimate these from
            model.encoder.apply(lambda m: m.eval() if isinstance(m, torch.nn.BatchNorm2d) else None)
        accumulate = hp.get("accumulate", 1)  # steps whose gradients add up before the weights move
        order = np.random.default_rng(1000 * seed + epoch).permutation(train)
        total = 0.0
        for step in range(steps):
            index = order[step * hp["batch"] : (step + 1) * hp["batch"]]
            turn, changes = hp.get("turn", 24), hp.get("augment")
            x, m = augment(*batch(images, masks, index, device), turn, changes)
            extra = []
            if asked is not None:
                told = torch.from_numpy(asked[index]).to(device)
                extra = [told * (torch.rand(len(index), 1, device=device) >= FORGET)]
            scores, outline = model(x, *extra)[:2]
            classify, draw = losses(
                scores,
                outline,
                torch.from_numpy(labels[index]).to(device),
                m,
                torch.from_numpy(outlined[index]).to(device),
                weight,
            )
            parts = (classify, draw) if drawing else (classify,)
            loss = sum(torch.exp(-s) * part + s for s, part in zip(balance, parts, strict=False))
            (loss / accumulate).backward()
            if (step + 1) % accumulate == 0 or step + 1 == steps:
                torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
                optimiser.step()
                optimiser.zero_grad(set_to_none=True)
            schedule.step()
            total += float(loss.detach())
            if step % 20 == 0:
                cool_down()
            if (step + 1) % every == 0 or step + 1 == steps:
                each = (time.monotonic() - epoch_started) / (step + 1)
                log(
                    f"epoch {epoch + 1}/{epochs} step {step + 1}/{steps} ({100 * (step + 1) // steps}%) "
                    f"loss {total / (step + 1):.3f}, {each:.2f} s/step, "
                    f"{clock(each * (steps - step - 1))} left in this epoch"
                )
        # no gradients to keep, so twice the training batch fits; more runs out of memory on large pictures
        scores, overlap = predict(model, images, masks, val, device, asked, size=2 * hp["batch"])
        chances = metrics.softmax(scores)
        # one class against the rest, averaged; with two classes this is the ordinary AUC
        auc = float(np.mean([roc_auc_score(labels[val] == k, p) for k, p in enumerate(chances.T)]))
        drawn = float(overlap[np.isin(val, scored)].mean()) if len(scored) else None
        score = auc if drawn is None else (auc + drawn) / 2
        history.append(
            {
                "epoch": epoch + 1,
                "loss": total / steps,
                "val_auc": auc,
                "val_dice": drawn,
            }
        )
        spent = time.monotonic() - epoch_started
        left = (time.monotonic() - run_started) / (epoch + 1 - start) * (epochs - 1 - epoch)
        log(
            f"epoch {epoch + 1}/{epochs} loss {total / steps:.3f} val AUC {auc:.3f}"
            + ("" if drawn is None else f" dice {drawn:.3f}")
            + f" ({clock(spent)} this epoch, {clock(left)} left in the run)"
        )
        if score > best:
            best, waited = score, 0
            torch.save(model.state_dict(), out / "best.pt")
        else:
            waited += 1
        torch.save(
            {
                "model": model.state_dict(),
                "optimiser": optimiser.state_dict(),
                "schedule": schedule.state_dict(),
                "balance": balance.detach(),
                "epoch": epoch,
                "best": best,
                "waited": waited,
                "history": history,
                "recipe": recipe,
            },
            state,
        )
    (out / "history.json").write_text(json.dumps(history, indent=1), encoding="utf-8")
    return out / "best.pt"


class Ensemble(torch.nn.Module):
    """The members' answers averaged, in one file. The picture summary is the first member's."""

    def __init__(self, members: list[Net]):
        super().__init__()
        self.members = torch.nn.ModuleList(members)

    def forward(self, images: torch.Tensor, answers: torch.Tensor | None = None) -> tuple[torch.Tensor, ...]:
        each = [member(images, answers) for member in self.members]
        scores, outline, heat = (torch.stack([one[i] for one in each]).mean(dim=0) for i in range(3))
        return scores, outline, heat, each[0][3]


def export(weights: list[Path], out: Path, size: int, channels: int, classes: int, asked: int = 0) -> Path:
    members = []
    for path in weights:
        member = Net(classes, pretrained=False, answers=asked)
        member.load_state_dict(torch.load(path, map_location="cpu", weights_only=True))
        members.append(member)
    names = ["scores", "outline", "heat", "features"]
    inputs = ["images", "answers"] if asked else ["images"]
    example = (torch.zeros(1, channels, size, size), *([torch.zeros(1, asked)] if asked else []))
    target = out / "model.onnx"
    torch.onnx.export(
        Ensemble(members).eval(),
        example,
        str(target),
        dynamo=False,
        opset_version=17,
        input_names=inputs,
        output_names=names,
        dynamic_axes={name: {0: "batch"} for name in [*inputs, *names]},
    )
    return target


def evaluate(task: str, work: Path, out: Path) -> dict:
    """Measure the file that ships, not the model it came from."""
    import onnxruntime as ort

    config, rows, images, masks, labels = load(task, work)
    session = ort.InferenceSession(str(out / "model.onnx"), providers=["CPUExecutionProvider"])
    side = np.array([r["side"] for r in rows])
    outlined = np.array([r["outlined"] == "True" for r in rows])

    classes = config["classes"]
    asked = answers_of(config, rows)

    def run(index: np.ndarray, told: bool = True):
        class_scores, overlaps = [], []
        for start in range(0, len(index), 4):  # sixteen large pictures through three models ran out of memory
            part = index[start : start + 4]
            feed = {"images": images[part].astype(np.float32) / 255}
            if asked is not None:
                feed["answers"] = asked[part] * told
            scores, outline = session.run(["scores", "outline"], feed)
            class_scores.append(scores)
            overlaps += [metrics.dice(masks[i] > 0, o > 0) for i, o in zip(part, outline, strict=True)]
        return np.concatenate(class_scores), np.array(overlaps)

    val = np.flatnonzero((side == "val") & (labels >= 0))
    scores, _ = run(val)
    heat = metrics.temperature(labels[val], scores)
    q = metrics.thresholds(
        labels[val],
        metrics.softmax(scores / heat),
        classes,
        harmless_first=config.get("harmless_first", False),
    )
    result = {"temperature": heat, "thresholds": q, "splits": {}}
    cases = []
    for name in ("test", "outside"):
        index = np.flatnonzero((side == name) & (labels >= 0))
        if not len(index):
            continue
        scores, overlap = run(index)
        p = metrics.softmax(scores / heat)
        cases += [
            {
                "dataset": rows[i]["dataset"],
                "image": rows[i]["image"],
                "side": name,
                "truth": int(labels[i] != 0),
                "label": classes[labels[i]],
                "best": classes[int(chances.argmax())],
                "probability": f"{1 - chances[0]:.5f}",
                "dice": f"{shared:.4f}",
            }
            for i, chances, shared in zip(index, p, overlap, strict=True)
        ]
        there = outlined[index] & np.array([masks[i].any() for i in index])
        there &= config.get("outlines", True)  # overlap with a box would not be overlap with the lesion
        entry = metrics.report(labels[index], p, classes, q) | {
            "dice": float(overlap[there].mean()) if there.any() else None
        }
        if asked is not None:  # what the photograph is worth on its own
            alone = metrics.softmax(run(index, told=False)[0] / heat)
            entry["without_answers"] = metrics.report(labels[index], alone, classes, q)
        kinds = [rows[i].get("diagnosis") or "" for i in index]
        if any(kinds):  # how often each named disease was called harmless
            said = answers(p, classes, q)
            entry["by_diagnosis"] = {
                kind: {
                    "cases": kinds.count(kind),
                    "called_harmless": int(sum(said[np.array(kinds) == kind] == classes[0])),
                }
                for kind in sorted(set(kinds) - {""})
            }
        groups = {}
        for key in ("dataset", "birads", "device", "plane", "marks", "hospital"):
            for value in sorted({rows[i].get(key) or "" for i in index} - {""}):
                members = np.array([rows[i].get(key) == value for i in index])
                if np.bincount(labels[index][members], minlength=len(classes)).min() >= 5:
                    inside = metrics.report(labels[index][members], p[members], classes, q)
                    groups[f"{key}={value}"] = {
                        k: v for k, v in inside.items() if k not in ("decision_curve", "confusion")
                    }
        result["splits"][name] = entry | {"subgroups": groups}
    with (out / "predictions.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(
            handle, ["dataset", "image", "side", "truth", "label", "best", "probability", "dice"]
        )
        writer.writeheader()
        writer.writerows(cases)
    return result


def run(
    task: str, work: Path, out: Path, epochs: int | None = None, pretrained: bool = True, device: str = "auto"
) -> dict:
    config = json.loads((HERE / "tasks.json").read_text(encoding="utf-8"))[task]
    out = out / task
    count = config["train"].get("members", 1)
    weights = [
        fit(task, work, out / f"member{k}", epochs, pretrained, seed=k, device=device) for k in range(count)
    ]
    shutil.copy(out / "member0" / "history.json", out / "history.json")
    asked = len(encode(config["answers"], {})) if "answers" in config else 0
    model = export(weights, out, config["size"], 3 if config["colour"] else 1, len(config["classes"]), asked)
    result = evaluate(task, work, out)
    rows = load(task, work)[1]
    meta = {
        "task": task,
        "trained": dt.date.today().isoformat(),
        "classes": config["classes"],
        "safe": config["classes"][0],
        "size": config["size"],
        "colour": config["colour"],
        # false in tasks.json where the training outlines are only boxes: they guide learning, not shown
        "outlines": config.get("outlines", any(r["outlined"] == "True" for r in rows)),
        **({"erase_marks": True} if config.get("erase_marks") else {}),
        **({"crop_to_scan": True} if config.get("crop_to_scan") else {}),
        **({"answers": config["answers"]} if asked else {}),
        "members": count,
        "temperature": result["temperature"],
        "thresholds": result["thresholds"],
        "bytes": {model.name: model.stat().st_size},
        "sha256": {model.name: hashlib.sha256(model.read_bytes()).hexdigest()},
        "results": result["splits"],
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("task")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--epochs", type=int)
    parser.add_argument(
        "--device",
        choices=("auto", "cuda", "cpu"),
        default="auto",
        help="auto: the graphics card when there is one; cuda: refuse to train without one; cpu: tests only",
    )
    parser.add_argument("--log", type=Path, help="also write every line shown to this file")
    args = parser.parse_args()
    global LOG_FILE
    LOG_FILE = args.log
    keep_awake()
    meta = run(args.task, args.work, args.out, args.epochs, device=args.device)
    for name, entry in meta["results"].items():
        log(f"{name}: " + ", ".join(f"{k} {v:.3f}" for k, v in entry.items() if isinstance(v, float)))


if __name__ == "__main__":
    main()
