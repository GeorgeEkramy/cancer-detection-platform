import numpy as np
import pytest

torch = pytest.importorskip(
    "torch"
)  # the training libraries are not installed where only the data is checked
pytest.importorskip("torchvision")

from earlylight_ml import train  # noqa: E402


def test_the_card_is_used_when_available_and_asked_for_by_name_it_must_be(monkeypatch):
    monkeypatch.setattr(torch.cuda, "is_available", lambda: True)
    assert train.choose_device("auto") == "cuda" and train.choose_device("cuda") == "cuda"
    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    assert train.choose_device("auto") == "cpu" and train.choose_device("cpu") == "cpu"
    with pytest.raises(SystemExit, match="graphics card"):
        train.choose_device("cuda")


def test_clock_reads_as_minutes_under_an_hour():
    assert train.clock(0) == "0:00"
    assert train.clock(61.4) == "1:01"
    assert train.clock(3725) == "1:02:05"


def test_every_step_is_shown_and_saved_to_the_log(tmp_path, monkeypatch, capsys):
    (tmp_path / "breast").mkdir()
    pictures = np.random.default_rng(0).integers(0, 255, (6, 64, 64), dtype=np.uint8)
    np.save(tmp_path / "breast" / "images.npy", pictures)
    rows = [f"{'benign' if i % 2 else 'malignant'},False,{'train' if i < 4 else 'val'}" for i in range(6)]
    (tmp_path / "breast" / "table.csv").write_text("\n".join(["label,outlined,side", *rows]), "utf-8")
    plain = train.load

    def one_at_a_time(task, work):  # four steps an epoch, so a report per step
        config, *rest = plain(task, work)
        config["train"] = {**config["train"], "batch": 1}
        return (config, *rest)

    monkeypatch.setattr(train, "load", one_at_a_time)
    log = tmp_path / "logs" / "train.log"
    monkeypatch.setattr(train, "LOG_FILE", log)

    train.fit("breast", tmp_path, tmp_path / "out", epochs=1, pretrained=False, device="cpu")

    shown = capsys.readouterr().out
    for step, share in enumerate((25, 50, 75, 100), start=1):
        assert f"step {step}/4 ({share}%)" in shown
    assert "s/step" in shown and "left in this epoch" in shown and "left in the run" in shown
    assert "training on cpu" in shown
    saved = log.read_text(encoding="utf-8")
    assert "training on cpu" in saved and "step 4/4 (100%)" in saved and "val AUC" in saved
