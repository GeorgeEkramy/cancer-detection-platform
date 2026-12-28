"""Is a large model trained on other pictures better? A linear probe on its frozen features, same splits.

    python -m earlylight_ml.compare breast --work DIR --out DIR --weights DIR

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
from pathlib import Path

import numpy as np
import torch
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from earlylight_ml import metrics
from earlylight_ml.train import load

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
    (args.out / args.task / "compare.json").write_text(json.dumps(results, indent=1), encoding="utf-8")
    print(table(results))


if __name__ == "__main__":
    main()
