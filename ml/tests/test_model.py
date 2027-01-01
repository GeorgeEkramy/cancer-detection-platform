import numpy as np
import pytest

torch = pytest.importorskip(
    "torch"
)  # the training libraries are not installed where only the data is checked
pytest.importorskip("torchvision")

from earlylight_ml import train  # noqa: E402
from earlylight_ml.model import Net  # noqa: E402
from earlylight_ml.train import augment, fit, load, losses, restained  # noqa: E402


def test_one_pass_gives_a_class_an_outline_and_a_heat_map():
    scores, outline, heat, features = Net(2, pretrained=False).eval()(torch.zeros(2, 1, 256, 256))
    assert scores.shape == (2, 2) and outline.shape == (2, 1, 256, 256) and heat.shape == (2, 2, 8, 8)
    assert features.shape == (2, 80)  # mean and spread of 40 channels


def test_outline_moves_with_the_picture():
    torch.manual_seed(1)
    picture = torch.zeros(4, 1, 64, 64)
    picture[:, :, 10:30, 20:50] = 1
    images, masks = augment(picture, picture.clone())
    assert ((images > 0.5) == (masks > 0.5)).float().mean() > 0.95


def test_scanner_changes_leave_shapes_where_they_are_and_values_in_range():
    everything = {
        "stretch": 0.3,
        "speckle": 0.2,
        "gain": 0.4,
        "shadow": 0.5,
        "tint": 0.3,
        "soften": 1.0,
        "gamma": 0.8,
    }
    torch.manual_seed(2)
    picture = torch.zeros(4, 3, 64, 64)
    picture[:, :, 10:40, 20:50] = 0.8
    mask = (picture[:, :1] > 0.5).float()
    images, masks = augment(picture, mask, extra=everything)
    assert images.shape == picture.shape and images.min() >= 0 and images.max() <= 1
    assert set(masks.unique().tolist()) <= {0.0, 1.0}
    assert not torch.equal(images, picture)


def test_restaining_keeps_the_picture_when_nothing_is_asked_and_the_shapes_otherwise():
    torch.manual_seed(0)
    picture = torch.rand(4, 3, 16, 16).clamp(1 / 255, 1)
    assert torch.allclose(restained(picture, 0), picture, atol=1e-5)  # taken apart and put back
    other = restained(picture, 0.3)
    assert other.shape == picture.shape and other.min() >= 0 and other.max() <= 1
    assert (other - picture).abs().mean() > 0.01
    assert other.is_contiguous()  # channels last made every training step ten times slower


def test_without_extra_changes_a_seed_gives_the_same_result_as_before():
    picture = torch.rand(3, 1, 32, 32)
    torch.manual_seed(5)
    plain = augment(picture, picture.clone())
    torch.manual_seed(5)
    empty = augment(picture, picture.clone(), extra={})
    assert torch.equal(plain[0], empty[0]) and torch.equal(plain[1], empty[1])


def test_a_picture_without_a_class_still_teaches_the_outline():
    scores, outline = torch.zeros(2, 2, requires_grad=True), torch.zeros(2, 1, 8, 8, requires_grad=True)
    classify, draw = losses(
        scores, outline, torch.tensor([-1, -1]), torch.zeros(2, 1, 8, 8), torch.tensor([True, True]), None
    )
    assert classify.item() == 0 and draw.item() > 0


def test_a_saved_run_is_carried_on_only_with_the_same_split(tmp_path, capsys):
    side = 256
    (tmp_path / "breast").mkdir()
    np.save(
        tmp_path / "breast" / "images.npy",
        np.random.default_rng(0).integers(0, 255, (6, side, side), dtype=np.uint8),
    )
    np.save(tmp_path / "breast" / "masks.npy", np.zeros((6, side, side // 8), dtype=np.uint8))

    def table(sides):
        rows = [f"{'benign' if i % 2 else 'malignant'},False,{s}" for i, s in enumerate(sides)]
        (tmp_path / "breast" / "table.csv").write_text(
            "\n".join(["label,outlined,side", *rows]), encoding="utf-8"
        )

    def run():
        fit("breast", tmp_path, tmp_path / "out", epochs=1, pretrained=False)
        return capsys.readouterr().out

    table(["train"] * 4 + ["val"] * 2)
    run()
    assert "carrying on after epoch 1" in run()
    table(["train"] * 3 + ["val"] * 3)  # the data was prepared again
    assert "starting afresh" in run()


def test_a_set_without_outlines_takes_no_memory_for_them(tmp_path):
    (tmp_path / "breast").mkdir()
    np.save(tmp_path / "breast" / "images.npy", np.zeros((3, 64, 64), dtype=np.uint8))
    rows = ["label,outlined,side", *["benign,False,train"] * 3]
    (tmp_path / "breast" / "table.csv").write_text("\n".join(rows), encoding="utf-8")

    masks = load("breast", tmp_path)[3]

    assert masks.shape == (3, 1, 64, 64) and masks.strides[0] == 0 and not masks[[0, 2]].any()


def test_frozen_norm_keeps_its_statistics_while_the_weights_learn(tmp_path, monkeypatch):
    (tmp_path / "breast").mkdir()
    pictures = np.random.default_rng(0).integers(0, 255, (6, 64, 64), dtype=np.uint8)
    np.save(tmp_path / "breast" / "images.npy", pictures)
    rows = [f"{'benign' if i % 2 else 'malignant'},False,{'train' if i < 4 else 'val'}" for i in range(6)]
    (tmp_path / "breast" / "table.csv").write_text("\n".join(["label,outlined,side", *rows]), "utf-8")
    plain = train.load

    def large(task, work):
        config, *rest = plain(task, work)
        config["train"] = {**config["train"], "batch": 2, "freeze_norm": True, "accumulate": 2}
        return (config, *rest)

    monkeypatch.setattr(train, "load", large)
    # three epochs: in a two-step run the schedule has decayed to nothing by the first weight update
    fit("breast", tmp_path, tmp_path / "out", epochs=3, pretrained=False)

    state = torch.load(next((tmp_path / "out").rglob("last.pt")), weights_only=True)["model"]
    assert not state["encoder.0.1.running_mean"].any()  # as it started: not re-estimated
    torch.manual_seed(0)  # the weights the run started from
    assert not torch.equal(state["head.weight"], Net(2, pretrained=False).head.weight)
