"""Fit and compare survival models on curated TCGA records, test once, and check on CPTAC patients.

    python -m earlylight_ml.survival --data DIR --out DIR

Four models are compared by cross-validation: a Cox model with one baseline per cancer type, a neural Cox
model (DeepSurv), boosted trees over time intervals and, where scikit-survival is installed, a random survival
forest. The scores compare patients of the same cancer only, so that knowing the cancer's type earns nothing.
The Cox model is exported: its numbers can be read.
"""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

from earlylight_ml.outlook import YEARS, columns, encode, estimate, grade_of, stage_of

MONTH = 30.4375  # days
HORIZON = 120  # months kept of each curve
# PFI, the progression-free interval: progression, recurrence, a new tumour or death with the cancer. A death
# from something else is censored, so it is not "alive without progression" and can lie above survival.
ENDPOINTS = {"OS": "Alive", "PFI": "No progression"}
PENALTY = 0.01
RESAMPLES = 100
# CPTAC names organs and diagnoses, TCGA projects: (organ, word in the diagnosis) to TCGA's code.
CPTAC = [
    ("Bronchus and lung", "adenocarcinoma", "LUAD"),
    ("Bronchus and lung", "squamous", "LUSC"),
    ("Kidney", "renal cell", "KIRC"),
    ("Uterus, NOS", "adenocarcinoma", "UCEC"),
    ("Brain", "glioblastoma", "GBM"),
    ("Skin", "melanoma", "SKCM"),
    ("Hematopoietic and reticuloendothelial systems", "myeloid leukemia", "LAML"),
    ("Pancreas", "adenocarcinoma", "PAAD"),
    ("Stomach", "adenocarcinoma", "STAD"),
    ("Breast", "carcinoma", "BRCA"),
    ("Colon", "adenocarcinoma", "COAD"),
    ("Ovary", "serous", "OV"),
    ("Larynx", "squamous", "HNSC"),
    ("Other and unspecified parts of tongue", "squamous", "HNSC"),
    ("Floor of mouth", "squamous", "HNSC"),
]


def tcga(data: Path) -> pd.DataFrame:
    """The curated outcomes of Liu et al. (2018), one row per patient."""
    table = pd.read_excel(data / "tcga-cdr" / "TCGA-CDR-SupplementalTableS1.xlsx", sheet_name="TCGA-CDR")
    table = table[table["Redaction"].fillna("") == ""]
    stage = table["ajcc_pathologic_tumor_stage"].map(stage_of)
    out = pd.DataFrame(
        {
            "type": table["type"],
            "age": pd.to_numeric(table["age_at_initial_pathologic_diagnosis"], errors="coerce"),
            "sex": table["gender"].astype(str).str.lower(),
            "race": table["race"].astype(str),
            "stage": stage.where(stage != "", table["clinical_stage"].map(stage_of)),
            "grade": table["histological_grade"].map(grade_of),
        }
    )
    for name in ENDPOINTS:
        out[f"{name} event"] = pd.to_numeric(table[name], errors="coerce")
        out[f"{name} months"] = pd.to_numeric(table[f"{name}.time"], errors="coerce") / MONTH
    return out.reset_index(drop=True)


def cptac(data: Path) -> pd.DataFrame:
    """Another programme's patients: only whether they lived, and only cancers TCGA also has."""
    cases = json.loads((data / "cptac-clinical" / "cases.json").read_text(encoding="utf-8"))["data"]["hits"]
    rows = []
    for case in cases:
        diagnoses = case.get("diagnoses") or []

        def first(key: str, diagnoses=diagnoses):
            return next((d[key] for d in diagnoses if d.get(key) not in (None, "", "Not Reported")), None)

        word = str(first("primary_diagnosis") or "").lower()
        kind = next(
            (code for organ, part, code in CPTAC if case.get("primary_site") == organ and part in word), None
        )
        person = case.get("demographic") or {}
        dead = person.get("vital_status") == "Dead"
        seen = [f.get("days_to_follow_up") for f in case.get("follow_ups") or []]
        seen += [d.get("days_to_last_follow_up") for d in diagnoses]
        days = person.get("days_to_death") if dead else max((v for v in seen if v is not None), default=None)
        if not kind or days is None or person.get("vital_status") not in ("Alive", "Dead"):
            continue
        age = first("age_at_diagnosis")
        rows.append(
            {
                "type": kind,
                "age": age / 365.25 if age else person.get("age_at_index"),
                "sex": str(person.get("sex_at_birth") or person.get("gender") or "").lower(),
                "stage": stage_of(first("ajcc_pathologic_stage")) or stage_of(first("figo_stage")),
                "grade": grade_of(first("tumor_grade")),
                "OS event": float(dead),
                "OS months": days / MONTH,
            }
        )
    return pd.DataFrame(rows)


def usable(table: pd.DataFrame, endpoint: str) -> pd.DataFrame:
    kept = table.dropna(subset=[f"{endpoint} event", f"{endpoint} months"])
    return kept[kept[f"{endpoint} months"] > 0].reset_index(drop=True)


def design(types: list[str], table: pd.DataFrame) -> np.ndarray:
    return np.stack([encode(types, row) for row in table.to_dict("records")])


def concordance(table: pd.DataFrame, risk: np.ndarray, endpoint: str) -> tuple[float, dict[str, float]]:
    """How often the patient who did worse was given the higher risk, among pairs with the same cancer."""
    from lifelines.utils import concordance_index

    each, weights = {}, {}
    for kind, index in table.groupby("type").indices.items():
        events = table[f"{endpoint} event"].to_numpy()[index]
        if events.sum() < 5:
            continue
        months = table[f"{endpoint} months"].to_numpy()[index]
        each[str(kind)] = float(concordance_index(months, -risk[index], events))
        weights[str(kind)] = float(events.sum() * len(index))  # about the number of comparable pairs
    total = sum(weights.values())
    return sum(each[k] * weights[k] for k in each) / total, each


def brier(table: pd.DataFrame, alive: np.ndarray, month: float, endpoint: str) -> float:
    """Squared error of "alive at this month", with censored patients weighted for (Graf et al. 1999)."""
    from lifelines import KaplanMeierFitter

    months, events = table[f"{endpoint} months"].to_numpy(), table[f"{endpoint} event"].to_numpy()
    censoring = KaplanMeierFitter().fit(months, 1 - events)
    seen = np.maximum(censoring.survival_function_at_times(np.minimum(months, month)).to_numpy(), 0.05)
    died, lasted = (months <= month) & (events == 1), months > month
    return float(np.mean(died * alive**2 / seen + lasted * (1 - alive) ** 2 / seen))


# --- the three models: each takes a training table and returns a function giving risk scores ---


def fit_cox(types: list[str], train: pd.DataFrame, endpoint: str):
    from lifelines import CoxPHFitter

    frame = pd.DataFrame(design(types, train), columns=columns(types))
    frame = frame.loc[:, frame.std() > 0]  # a cancer no one graded has nothing to learn from its grade
    frame["type"] = train["type"].to_numpy()
    frame["months"] = train[f"{endpoint} months"].to_numpy()
    frame["event"] = train[f"{endpoint} event"].to_numpy()
    model = CoxPHFitter(penalizer=PENALTY).fit(frame, "months", "event", strata=["type"])
    coefficients = model.params_.reindex(columns(types)).fillna(0).to_numpy()
    center = model._norm_mean.reindex(columns(types)).fillna(0).to_numpy()  # what the baseline stands for
    return model, coefficients, center


def cox_scores(types: list[str], train: pd.DataFrame, endpoint: str):
    _, coefficients, _ = fit_cox(types, train, endpoint)
    return lambda table: design(types, table) @ coefficients


def one_hot(types: list[str], table: pd.DataFrame) -> np.ndarray:
    kinds = np.array([[float(k == t) for t in types] for k in table["type"]])
    return np.hstack([design([], table), kinds]).astype(np.float32)


def deep_scores(types: list[str], train: pd.DataFrame, endpoint: str, steps: int = 300, seed: int = 0):
    """DeepSurv: a small network trained on the Cox likelihood, risk sets taken within each cancer."""
    import torch

    torch.manual_seed(seed)
    x = torch.from_numpy(one_hot(types, train))
    months = train[f"{endpoint} months"].to_numpy()
    events = torch.from_numpy(train[f"{endpoint} event"].to_numpy(dtype=np.float32))
    groups = []  # each cancer's patients, longest followed first
    for index in train.groupby("type").indices.values():
        groups.append(torch.from_numpy(index[np.argsort(-months[index], kind="stable")].copy()))
    net = torch.nn.Sequential(
        torch.nn.Linear(x.shape[1], 64), torch.nn.SiLU(), torch.nn.Dropout(0.2), torch.nn.Linear(64, 32),
        torch.nn.SiLU(), torch.nn.Linear(32, 1),
    )  # fmt: skip
    optimiser = torch.optim.AdamW(net.parameters(), lr=5e-3, weight_decay=0.05)
    for _ in range(steps):
        risk = net(x)[:, 0]
        loss = 0
        for index in groups:
            own = risk[index]
            loss = loss - ((own - torch.logcumsumexp(own, 0)) * events[index]).sum()
        optimiser.zero_grad()
        (loss / events.sum()).backward()
        optimiser.step()
    net.eval()

    def scores(table: pd.DataFrame) -> np.ndarray:
        with torch.no_grad():
            return net(torch.from_numpy(one_hot(types, table)))[:, 0].numpy()

    return scores


def boosted_scores(types: list[str], train: pd.DataFrame, endpoint: str):
    """Boosted trees asked, interval by interval, how likely the event is for those still being followed."""
    from sklearn.ensemble import HistGradientBoostingClassifier

    edges = np.array([0, 6, 12, 18, 24, 36, 48, 60, 84, 120], dtype=float)
    x = one_hot(types, train)
    months, events = train[f"{endpoint} months"].to_numpy(), train[f"{endpoint} event"].to_numpy()
    rows, targets = [], []
    for number, start in enumerate(edges[:-1]):
        at_risk = months > start
        rows.append(np.hstack([x[at_risk], np.full((at_risk.sum(), 1), number, np.float32)]))
        targets.append((events[at_risk] == 1) & (months[at_risk] <= edges[number + 1]))
    model = HistGradientBoostingClassifier(
        max_depth=3, learning_rate=0.03, max_iter=250, min_samples_leaf=50, l2_regularization=1.0,
        random_state=0,
    ).fit(np.vstack(rows), np.concatenate(targets))  # fmt: skip

    def scores(table: pd.DataFrame) -> np.ndarray:
        own = one_hot(types, table)
        alive = np.ones(len(own))
        for number in range(7):  # up to five years
            part = np.hstack([own, np.full((len(own), 1), number, np.float32)])
            alive *= 1 - model.predict_proba(part)[:, 1]
        return 1 - alive

    return scores


def forest_scores(types: list[str], train: pd.DataFrame, endpoint: str):
    """Random survival forest (Ishwaran et al. 2008)."""
    from sksurv.ensemble import RandomSurvivalForest
    from sksurv.util import Surv

    outcome = Surv.from_arrays(train[f"{endpoint} event"].astype(bool), train[f"{endpoint} months"])
    model = RandomSurvivalForest(
        n_estimators=200, min_samples_leaf=30, max_features=0.5, low_memory=True, n_jobs=4, random_state=0
    ).fit(one_hot(types, train), outcome)
    return lambda table: model.predict(one_hot(types, table))


MODELS = {
    "Cox, one baseline per cancer": cox_scores,
    "DeepSurv": deep_scores,
    "Boosted trees": boosted_scores,
}
# scikit-survival has no ready-made package for every system, so it is not required.
if importlib.util.find_spec("sksurv"):
    MODELS["Random survival forest"] = forest_scores


def export(types: list[str], train: pd.DataFrame, endpoint: str, resamples: int = RESAMPLES) -> dict:
    """The fitted numbers, with resampled refits so that every estimate comes with its uncertainty."""
    months = np.arange(HORIZON + 1)

    def curves(model) -> dict[str, np.ndarray]:
        baseline = model.baseline_survival_
        times = baseline.index.to_numpy()
        at = np.searchsorted(times, months, side="right") - 1
        return {
            str(kind): np.where(at >= 0, baseline[kind].to_numpy()[np.clip(at, 0, None)], 1.0)
            for kind in baseline.columns
        }

    model, coefficients, center = fit_cox(types, train, endpoint)
    drawn = curves(model)
    rng = np.random.default_rng(0)
    samples, resampled = [], {kind: [] for kind in types}
    groups = list(train.groupby("type").indices.values())
    for _ in range(resamples):
        index = np.concatenate([rng.choice(g, len(g)) for g in groups])  # within each cancer
        again, beta, middle = fit_cox(types, train.iloc[index].reset_index(drop=True), endpoint)
        # moved to the first fit's average patient, so that one centre serves all
        shift = float(np.exp(beta @ (center - middle)))
        samples.append(beta.round(5).tolist())
        for kind, curve in curves(again).items():
            resampled[kind].append((curve**shift)[[12 * year for year in YEARS]].round(4).tolist())
    x = design(types, train)
    cancers = {}
    for kind, index in train.groupby("type").indices.items():
        events = train[f"{endpoint} event"].to_numpy()[index]
        cancers[str(kind)] = {
            "patients": len(index),
            "events": int(events.sum()),
            "baseline": drawn[str(kind)].round(5).tolist(),
            "samples": resampled[str(kind)],
            "usual": x[index].mean(axis=0).round(5).tolist(),
            "concordance": None,  # filled in from the test
        }
    return {
        "types": types,
        "coefficients": coefficients.round(6).tolist(),
        "center": center.round(6).tolist(),
        "samples": samples,
        "cancers": cancers,
    }


def run(data: Path, out: Path, resamples: int = RESAMPLES, models: dict | None = None) -> dict:
    from sklearn.model_selection import StratifiedKFold, train_test_split

    models = models or MODELS
    everyone, other = tcga(data), cptac(data)
    result, exported = {}, {}
    for endpoint in ENDPOINTS:
        table = usable(everyone, endpoint)
        types = sorted(table["type"].unique())
        strata = table["type"] + table[f"{endpoint} event"].astype(str)
        train, test = train_test_split(table, test_size=0.25, random_state=0, stratify=strata)
        train, test = train.reset_index(drop=True), test.reset_index(drop=True)
        folds = list(StratifiedKFold(5, shuffle=True, random_state=0).split(train, train["type"]))
        compared = {}
        for name, fit in models.items():
            scores = []
            for inside, held in folds:
                score = fit(types, train.iloc[inside].reset_index(drop=True), endpoint)
                part = train.iloc[held].reset_index(drop=True)
                scores.append(concordance(part, score(part), endpoint)[0])
            compared[name] = {"cross_validation": float(np.mean(scores)), "spread": float(np.std(scores))}
            score = fit(types, train, endpoint)
            compared[name]["test"] = concordance(test, score(test), endpoint)[0]
            print(f"{endpoint} {name}: {compared[name]}", flush=True)
        model = export(types, train, endpoint, resamples)
        risk = design(types, test) @ np.array(model["coefficients"])
        each = concordance(test, risk, endpoint)[1]
        for kind, cancer in model["cancers"].items():
            cancer["concordance"] = round(each[kind], 3) if kind in each else None
        curves = np.array(
            [estimate(model | {"samples": []}, row)["curve"] for row in test.to_dict("records")]
        )
        entry = {
            "patients": {"train": len(train), "test": len(test)},
            "types": len(types),
            "models": compared,
            "by_cancer": each,
            "brier": {f"{y} years": brier(test, curves[:, 12 * y], 12 * y, endpoint) for y in YEARS},
            "calibration": calibration(test, curves[:, 60], 60, endpoint),
        }
        # Fairness: the model never sees race; does it order patients as well within each group?
        entry["by_group"] = {}
        for key, groups in (("sex", ("female", "male")), ("race", test["race"].value_counts().index[:4])):
            for value in groups:
                index = np.flatnonzero(test[key] == value)
                if not str(value).startswith("[") and test[f"{endpoint} event"].iloc[index].sum() >= 30:
                    part = test.iloc[index].reset_index(drop=True)
                    entry["by_group"][f"{key}: {str(value).lower()}"] = concordance(
                        part, risk[index], endpoint
                    )[0]
        if endpoint == "OS" and len(other):
            out_table = usable(other[other["type"].isin(types)], endpoint)
            score = design(types, out_table) @ np.array(model["coefficients"])
            value, kinds = concordance(out_table, score, endpoint)
            entry["outside"] = {"patients": len(out_table), "concordance": value, "by_cancer": kinds}
        result[endpoint], exported[endpoint] = entry, model
    out.mkdir(parents=True, exist_ok=True)
    meta = {"trained": dt.date.today().isoformat(), "results": result}
    (out / "survival.json").write_text(json.dumps(meta | {"models": exported}), encoding="utf-8")
    (out / "results.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    return meta


def calibration(table: pd.DataFrame, alive: np.ndarray, month: float, endpoint: str) -> list[dict]:
    """Five groups by predicted survival: what was predicted against what Kaplan-Meier saw."""
    from lifelines import KaplanMeierFitter

    out = []
    for index in np.array_split(np.argsort(alive), 5):
        seen = KaplanMeierFitter().fit(
            table[f"{endpoint} months"].iloc[index], table[f"{endpoint} event"].iloc[index]
        )
        out.append(
            {
                "predicted": float(alive[index].mean()),
                "observed": float(seen.survival_function_at_times(month).iloc[0]),
            }
        )
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--resamples", type=int, default=RESAMPLES)
    args = parser.parse_args()
    meta = run(args.data, args.out / "survival", args.resamples)
    print(json.dumps(meta["results"], indent=1))


if __name__ == "__main__":
    main()
