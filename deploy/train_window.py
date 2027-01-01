"""Train one check in a console window of its own, on the graphics card, with every step shown.

usage: python deploy/train_window.py TASK [options for earlylight_ml.train]

    python deploy/train_window.py breast --work data/work --out runs

On Windows a new window opens, titled with the task, and stays open at the end so the result can be read.
The run always asks for the GPU (--device cuda): without a usable card it stops instead of crawling on the
CPU. Every line shown is also saved to <out>/train-<task>.log.
"""

import contextlib
import os
import subprocess  # nosec B404 - runs this project's own training module, fixed arguments
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ML = ROOT / "ml"


def option(args: list[str], name: str) -> str | None:
    """The last value written for --name (as '--name VALUE' or '--name=VALUE'), if any."""
    value = None
    for i, word in enumerate(args):
        if word == name and i + 1 < len(args):
            value = args[i + 1]
        elif word.startswith(name + "="):
            value = word.split("=", 1)[1]
    return value


def command(task: str, rest: list[str]) -> tuple[list[str], Path]:
    """The training command for the new window, and where its log goes. GPU only, flags last so they win."""
    log = Path(option(rest, "--out") or "runs") / f"train-{task}.log"
    args = [
        sys.executable,
        "-P",
        "-X",
        "utf8",
        "-u",
        "-W",
        "ignore",
        "-m",
        "earlylight_ml.train",
        task,
        *rest,
        "--device",
        "cuda",
        "--log",
        str(log),
    ]
    return args, log


def environment() -> dict[str, str]:
    env = dict(os.environ)
    paths = [str(ML)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])
    env["PYTHONPATH"] = os.pathsep.join(paths)
    return env


def train_here(task: str, rest: list[str]) -> int:
    """Run the training in this terminal and return its exit code."""
    args, log = command(task, rest)
    print(f"Training {task} on the GPU. Progress is shown below and saved to {log}\n", flush=True)
    return subprocess.call(args, cwd=str(ROOT), env=environment())  # noqa: S603  # nosec B603 - own module


def inside(task: str, rest: list[str]) -> int:
    """Runs in the new window: gives it a title, trains, and keeps it open so the end can be read."""
    if os.name == "nt":
        import ctypes

        ctypes.windll.kernel32.SetConsoleTitleW(f"EarlyLight training: {task}")
    code = train_here(task, rest)
    print(
        f"\nTraining {task} {'finished' if code == 0 else f'stopped with code {code}'}. "
        f"Log: {command(task, rest)[1]}",
        flush=True,
    )
    if os.name == "nt" and sys.stdin and sys.stdin.isatty():
        with contextlib.suppress(EOFError):
            input("Press Enter to close this window...")
    return code


def main() -> int:
    argv = sys.argv[1:]
    if argv[:1] == ["--inside"]:
        if len(argv) < 2:
            print("usage: python deploy/train_window.py TASK [options for earlylight_ml.train]")
            return 2
        return inside(argv[1], argv[2:])
    if not argv or argv[0].startswith("-"):
        print(__doc__.strip())
        return 2
    task, rest = argv[0], argv[1:]
    if os.name != "nt":  # no new console to open: train in this terminal
        return train_here(task, rest)
    flags = getattr(subprocess, "CREATE_NEW_CONSOLE", 0)
    subprocess.Popen(  # noqa: S603  # nosec B603 - this same script, list arguments
        [sys.executable, "-P", "-X", "utf8", str(Path(__file__).resolve()), "--inside", task, *rest],
        cwd=str(ROOT),
        env=environment(),
        creationflags=flags,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
