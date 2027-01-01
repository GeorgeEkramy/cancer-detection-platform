import importlib.util
from pathlib import Path

ROOT = Path(__file__).parents[2]
spec = importlib.util.spec_from_file_location("train_window", ROOT / "deploy" / "train_window.py")
train_window = importlib.util.module_from_spec(spec)
spec.loader.exec_module(train_window)


def test_training_in_a_window_always_asks_for_the_gpu_and_keeps_a_log():
    args, log = train_window.command("breast", ["--work", "data/work", "--out", "runs"])

    assert args[args.index("-m") + 1] == "earlylight_ml.train" and "breast" in args
    assert args[-4:] == ["--device", "cuda", "--log", str(log)]
    assert log == Path("runs") / "train-breast.log"


def test_our_gpu_and_log_win_over_earlier_ones_so_a_run_is_never_on_the_cpu():
    args, log = train_window.command("brain", ["--device", "cpu", "--out=runs/brain", "--log", "old.log"])

    assert args[-4:] == ["--device", "cuda", "--log", str(log)]
    assert log == Path("runs/brain") / "train-brain.log"


def test_without_an_out_folder_the_log_goes_beside_the_default_runs():
    _, log = train_window.command("skin", ["--work", "data/work"])

    assert log == Path("runs") / "train-skin.log"


def test_the_ml_folder_is_on_the_path_of_the_training_command():
    assert str(ROOT / "ml") in train_window.environment()["PYTHONPATH"].split(train_window.os.pathsep)
