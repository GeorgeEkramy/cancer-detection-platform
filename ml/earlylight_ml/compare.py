"""Is a large model trained on other pictures better? Frozen, then adapted with LoRA, on the same splits.

    python -m earlylight_ml.compare breast --work DIR --out DIR --weights DIR [--adapt]

Frozen: a linear probe on its features. `--adapt` also trains small LoRA adapters inside it (Hu et al.,
2021, arXiv:2106.09685) and a new last layer; every setting is chosen on the validation cases.

`--weights` holds two sets of open weights, each in its own folder:

* timm/vit_small_patch14_dinov2.lvd142m (Apache 2.0):
  vit_small_patch14_dinov2.lvd142m/model.safetensors
* microsoft/BiomedCLIP-PubMedBERT_256-vit_base_patch16_224 (MIT):
  biomedclip/open_clip_pytorch_model.bin
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from earlylight_ml import metrics
from earlylight_ml.confidence import RESAMPLES
from earlylight_ml.train import augment, load, log

SIZE = 224
# Each backbone's own colour scaling.
IMAGENET = ((0.485, 0.456, 0.406), (0.229, 0.224, 0.225))
CLIP = ((0.48145466, 0.4578275, 0.40821073), (0.26862954, 0.26130258, 0.27577711))


def dinov2(weights: Path) -> tuple[torch.nn.Module, tuple]:
    import timm
    from safetensors.torch import load_file

    name = "vit_small_patch14_dinov2.lvd142m"
    model = timm.create_model(name, pretrained=False, num_classes=0, img_size=SIZE)
    state = load_file(weights / name / "model.safetensors")
    state["pos_embed"] = timm.layers.resample_abs_pos_embed(state["pos_embed"], (SIZE // 14, SIZE // 14))
    model.load_state_dict(state)
    return model, IMAGENET


def biomedclip(weights: Path) -> tuple[torch.nn.Module, tuple]:
    import timm

    model = timm.create_model("vit_base_patch16_224", pretrained=False, num_classes=0)
    state = torch.load(
        weights / "biomedclip" / "open_clip_pytorch_model.bin", map_location="cpu", weights_only=True
    )
    trunk = "visual.trunk."  # the picture half; the text half is not needed
    model.load_state_dict({k.removeprefix(trunk): v for k, v in state.items() if k.startswith(trunk)})
    return model, CLIP


BACKBONES = {"DINOv2 ViT-S/14": dinov2, "BiomedCLIP ViT-B/16": biomedclip}
RATES = (1e-4, 5e-4)  # the learning rates tried when adapting; validation picks one
RANK, EPOCHS, PATIENCE, BATCH = 8, 20, 5, 8


class LoRA(torch.nn.Module):
    """A frozen linear layer plus a low-rank correction that is learnt. It starts as the layer itself."""

    def __init__(self, base: torch.nn.Linear, rank: int):
        super().__init__()
        self.base = base.requires_grad_(False)
        self.down = torch.nn.Linear(base.in_features, rank, bias=False)
        self.up = torch.nn.Linear(rank, base.out_features, bias=False)
        torch.nn.init.zeros_(self.up.weight)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.base(x) + self.up(self.down(x))


def with_adapters(model: torch.nn.Module, rank: int = RANK) -> torch.nn.Module:
    """Freeze a timm vision transformer and put adapters on every linear layer of its blocks."""
    model.requires_grad_(False)
    for block in model.blocks:
        for part in (block.attn, block.mlp):
            for name, child in list(part.named_children()):
                if isinstance(child, torch.nn.Linear):
                    setattr(part, name, LoRA(child, rank))
    return model


def adapt(
    model: torch.nn.Module,
    scaling: tuple,
    images: np.ndarray,
    labels: np.ndarray,
    side: np.ndarray,
    device: str,
    rate: float,
    seed: int = 0,
) -> tuple[float, np.ndarray]:
    """Train adapters and a new last layer: (best validation AUC, chances for every case)."""
    torch.manual_seed(seed)
    mean, std = (torch.tensor(v, device=device).view(1, 3, 1, 1) for v in scaling)
    train, val = (np.flatnonzero((side == s) & (labels >= 0)) for s in ("train", "val"))
    net = with_adapters(model)
    head = torch.nn.Linear(net.num_features, int(labels.max()) + 1)
    net, head = net.to(device), head.to(device)
    learnt = [p for p in (*net.parameters(), *head.parameters()) if p.requires_grad]
    counts = np.bincount(labels[train])
    weight = torch.tensor(counts.sum() / (len(counts) * counts), dtype=torch.float32, device=device)
    steps = math.ceil(len(train) / BATCH)
    optimiser = torch.optim.AdamW(learnt, lr=rate, weight_decay=0.05)
    schedule = torch.optim.lr_scheduler.OneCycleLR(optimiser, rate, total_steps=EPOCHS * steps, pct_start=0.1)

    def pictures(index: np.ndarray) -> torch.Tensor:
        return torch.from_numpy(np.ascontiguousarray(images[index])).to(device).float() / 255

    def scores(x: torch.Tensor) -> torch.Tensor:
        x = torch.nn.functional.interpolate(x, size=SIZE, mode="bilinear", antialias=True)
        return head(net((x.expand(-1, 3, -1, -1) - mean) / std))

    @torch.no_grad()
    def chances(index: np.ndarray) -> np.ndarray:
        net.eval()
        parts = [scores(pictures(index[i : i + 32])) for i in range(0, len(index), 32)]
        return torch.cat(parts).softmax(1).cpu().numpy()

    best, waited, kept = 0.0, 0, None
    for epoch in range(EPOCHS):
        net.train()
        order = np.random.default_rng(1000 * seed + epoch).permutation(train)
        for step in range(steps):
            index = order[step * BATCH : (step + 1) * BATCH]
            x = pictures(index)
            x = augment(x, torch.zeros_like(x[:, :1]))[0]
            loss = torch.nn.functional.cross_entropy(
                scores(x), torch.from_numpy(labels[index]).to(device), weight=weight
            )
            optimiser.zero_grad(set_to_none=True)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(learnt, 1.0)
            optimiser.step()
            schedule.step()
        score = roc_auc_score(labels[val] != 0, 1 - chances(val)[:, 0])
        log(f"  epoch {epoch + 1}: validation AUC {score:.4f}")
        if score > best:
            best, waited, kept = score, 0, [p.detach().clone() for p in learnt]
        else:
            waited += 1
            if waited >= PATIENCE:
                break
    with torch.no_grad():
        for parameter, value in zip(learnt, kept, strict=True):
            parameter.copy_(value)
    return float(best), chances(np.arange(len(labels)))


def difference(
    truth: np.ndarray, theirs: np.ndarray, ours: np.ndarray, groups: np.ndarray, seed: int = 0
) -> list[float]:
    """Their AUC minus ours on the same cases, with 95% of its values over resampled patients."""
    members = [np.flatnonzero(groups == g) for g in np.unique(groups)]
    draw = np.random.default_rng(seed)
    found = []
    for _ in range(RESAMPLES):
        picked = np.concatenate([members[i] for i in draw.integers(0, len(members), len(members))])
        if 0 < truth[picked].sum() < len(picked):
            t = truth[picked]
            found.append(roc_auc_score(t, theirs[picked]) - roc_auc_score(t, ours[picked]))
    low, high = np.percentile(found, [2.5, 97.5])
    value = roc_auc_score(truth, theirs) - roc_auc_score(truth, ours)
    return [float(value), float(low), float(high)]


@torch.no_grad()
def features(model: torch.nn.Module, scaling: tuple, images: np.ndarray, device: str) -> np.ndarray:
    mean, std = (torch.tensor(v, device=device).view(1, 3, 1, 1) for v in scaling)
    model = model.eval().to(device)
    out = []
    for start in range(0, len(images), 32):
        x = torch.from_numpy(images[start : start + 32]).to(device).float() / 255
        x = torch.nn.functional.interpolate(x, size=SIZE, mode="bilinear", antialias=True)
        out.append(model((x.expand(-1, 3, -1, -1) - mean) / std).float().cpu().numpy())
    return np.concatenate(out)


def probe(seen: np.ndarray, labels: np.ndarray, side: np.ndarray) -> np.ndarray:
    """Probabilities for every case from a logistic regression; its strength is chosen on validation."""
    train, val = (side == "train") & (labels >= 0), (side == "val") & (labels >= 0)
    best, chosen = -1.0, None
    for strength in (0.001, 0.01, 0.1, 1.0):
        model = make_pipeline(
            StandardScaler(),
            LogisticRegression(C=strength, class_weight="balanced", max_iter=5000),
        ).fit(seen[train], labels[train])
        score = roc_auc_score(labels[val] != 0, 1 - model.predict_proba(seen[val])[:, 0])
        if score > best:
            best, chosen = score, model
    return chosen.predict_proba(seen)


def measure(labels: np.ndarray, worry: np.ndarray, best: np.ndarray) -> dict:
    truth = (labels != 0).astype(int)
    found = [float(np.mean(best[labels == k] == k)) for k in np.unique(labels)]
    return {
        "auc": float(roc_auc_score(truth, worry)),
        "sensitivity_at_95_specificity": metrics.sensitivity_at_specificity(truth, worry),
        "balanced_accuracy": float(np.mean(found)),
    }


def table(results: dict) -> str:
    lines = [
        "| Model | Cases | AUC | Found at 95% specificity | Balanced accuracy |",
        "|---|---|---:|---:|---:|",
    ]
    for name, sides in results.items():
        for side, r in sides.items():
            where = {"test": "Unseen patients", "outside": "Outside set"}[side]
            lines.append(
                f"| {name} | {where} | {r['auc']:.3f} | {r['sensitivity_at_95_specificity']:.0%} "
                f"| {r['balanced_accuracy']:.1%} |"
            )
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("task")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--adapt", action="store_true", help="also train LoRA adapters inside each model")
    args = parser.parse_args()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    config, rows, images, _, labels = load(args.task, args.work)
    side = np.array([row["side"] for row in rows])
    sides = [s for s in ("test", "outside") if ((side == s) & (labels >= 0)).any()]

    # Our own model, from the answers saved when it was measured.
    with (args.out / args.task / "predictions.csv").open(encoding="utf-8") as handle:
        ours = list(csv.DictReader(handle))
    results = {"EfficientNet-B0, fine-tuned (ours)": {}}
    for name in sides:
        part = [r for r in ours if r["side"] == name]
        number = config["classes"].index
        truth = np.array([number(r["label"]) if "label" in r else int(r["truth"]) for r in part])
        worry = np.array([float(r["probability"]) for r in part])
        best = np.array([number(r["best"]) for r in part]) if "best" in part[0] else (worry > 0.5).astype(int)
        results["EfficientNet-B0, fine-tuned (ours)"][name] = measure(truth, worry, best)

    for label, build in BACKBONES.items():
        model, scaling = build(args.weights)
        p = probe(features(model, scaling, images, device), labels, side)
        results[label] = {}
        for name in sides:
            index = (side == name) & (labels >= 0)
            results[label][name] = measure(labels[index], 1 - p[index, 0], p[index].argmax(axis=1))
    if args.adapt:
        mine = {(r.get("dataset"), r["image"]): float(r["probability"]) for r in ours}
        groups = np.array([row["group"] for row in rows])
        for label, build in BACKBONES.items():
            tried = []
            for rate in RATES:
                # Kept as each run ends, so a stopped run does not start over.
                done = args.out / args.task / f"adapt-{build.__name__}-{rate:g}.npz"
                if not done.exists():
                    log(f"{label}, learning rate {rate:g}")
                    model, scaling = build(args.weights)
                    score, p = adapt(model, scaling, images, labels, side, device, rate)
                    np.savez(done, score=score, chances=p)
                saved = np.load(done)
                tried.append((float(saved["score"]), rate, saved["chances"]))
            score, rate, p = max(tried, key=lambda run: run[:2])
            name_of = f"{label}, LoRA"
            results[name_of] = {}
            for name in sides:
                index = np.flatnonzero((side == name) & (labels >= 0))
                result = measure(labels[index], 1 - p[index, 0], p[index].argmax(axis=1))
                result["auc_minus_ours"] = difference(
                    (labels[index] != 0).astype(int),
                    1 - p[index, 0],
                    np.array([mine[rows[i].get("dataset"), rows[i]["image"]] for i in index]),
                    groups[index],
                )
                result["validation_auc"], result["rate"] = score, rate
                results[name_of][name] = result
    (args.out / args.task / "compare.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(table(results))
    for name, per_side in results.items():
        for side_name, r in per_side.items():
            if "auc_minus_ours" in r:
                value, low, high = r["auc_minus_ours"]
                print(f"{name}, {side_name}: AUC minus ours {value:+.3f} ({low:+.3f} to {high:+.3f})")


if __name__ == "__main__":
    main()
