# Reproducing the results

Every number in the model cards comes from public data and the commands below. All of the data, with links and sizes, is in
[the dataset catalogue](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/datasets.md). The released model files are on the
[releases page](https://github.com/GeorgeEkramy/cancer-detection-platform/releases) with their SHA-256.

```mermaid
flowchart LR
  fetch["fetch<br/>(licence checked)"] --> prepare["prepare<br/>(patient split)"] --> train["train<br/>(3 seeds, export,<br/>evaluate)"] --> gate["gate"]
  prepare --> shortcut["shortcut<br/>(colour alone)"]
  train --> confidence["confidence<br/>(95% intervals)"] --> figures["figures"]
```

```sh
git clone https://github.com/GeorgeEkramy/cancer-detection-platform && cd cancer-detection-platform
python -m venv .venv && . .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -e ".[train,dev]"

python -m earlylight_ml.fetch --data data/raw bus-bra busi bus-uclm
python -m earlylight_ml.prepare breast --data data/raw --out data/work
python -m earlylight_ml.shortcut breast --work data/work

# either train it again (about an hour on a 2 GB NVIDIA card)...
# on Windows, this opens the run in its own console window, on the GPU only, with a line every tenth of an epoch
# (running loss, seconds a step, time left); the same lines are saved to runs/train-breast.log
python deploy/train_window.py breast --work data/work --out runs
# or the same training directly, with --device cuda to refuse the CPU and --log FILE to save the lines shown
python -m earlylight_ml.train breast --work data/work --out runs --device cuda
python -m earlylight_ml.gate breast --work data/work --out runs --data data/raw --wrong brisc kather-2016 lbc-cervix
python -m earlylight_ml.gate breast --work data/work --out runs --blur     # the limit for blurred pictures

# ...or measure the released file, with intervals
python deploy/get_models.py
python -m earlylight_ml.confidence breast --work data/work --model artifacts/breast --out docs/results
python -m earlylight_ml.figures --results docs/results --out docs/figures
```

Without a graphics card,
[the Colab notebook](https://colab.research.google.com/github/GeorgeEkramy/cancer-detection-platform/blob/main/notebooks/train_colab.ipynb)
downloads the data and trains there.

**What will differ:** retraining on another card or library version gives slightly different weights and numbers.
Measuring the released file gives the published numbers.

## Citing

Use the **Cite this repository** button (from `CITATION.cff`), and cite the datasets you use: each has its citation in
`ml/earlylight_ml/datasets.json`.

---

Next: [Architecture](Architecture.md)
