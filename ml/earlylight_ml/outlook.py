"""The share of patients like this one alive, or with no progression, 1, 3 and 5 years after diagnosis.

A Cox model with one baseline per cancer type. Only numpy, so that a small server can run it; survival.py
fits it and writes the file read here.
"""

from __future__ import annotations

import math
import re

import numpy as np

STAGES = ("I", "II", "III", "IV")
GRADES = ("G1", "G2", "G3", "G4")
YEARS = (1, 3, 5)
# The cancers in the records, by their TCGA codes.
TYPES = {
    "ACC": "Adrenocortical carcinoma",
    "BLCA": "Bladder cancer (urothelial)",
    "BRCA": "Breast cancer (invasive)",
    "CESC": "Cervical cancer",
    "CHOL": "Bile duct cancer (cholangiocarcinoma)",
    "COAD": "Colon cancer (adenocarcinoma)",
    "DLBC": "Diffuse large B-cell lymphoma",
    "ESCA": "Oesophageal cancer",
    "GBM": "Glioblastoma",
    "HNSC": "Head and neck cancer (squamous cell)",
    "KICH": "Kidney cancer (chromophobe)",
    "KIRC": "Kidney cancer (clear cell)",
    "KIRP": "Kidney cancer (papillary)",
    "LAML": "Acute myeloid leukaemia",
    "LGG": "Lower-grade glioma",
    "LIHC": "Liver cancer (hepatocellular)",
    "LUAD": "Lung adenocarcinoma",
    "LUSC": "Lung cancer (squamous cell)",
    "MESO": "Mesothelioma",
    "OV": "Ovarian cancer (serous)",
    "PAAD": "Pancreatic cancer",
    "PCPG": "Pheochromocytoma and paraganglioma",
    "PRAD": "Prostate cancer",
    "READ": "Rectal cancer",
    "SARC": "Sarcoma",
    "SKCM": "Melanoma of the skin",
    "STAD": "Stomach cancer",
    "TGCT": "Testicular germ cell cancer",
    "THCA": "Thyroid cancer",
    "THYM": "Thymoma",
    "UCEC": "Endometrial (womb lining) cancer",
    "UCS": "Uterine carcinosarcoma",
    "UVM": "Melanoma of the eye",
}
# The answers a clinician gives, and the columns each one fills.
INPUTS = ("age", "sex", "stage", "grade")


def stage_of(text: str | None) -> str:
    """ "Stage IIIA" is "III". Anything else ("[Not Available]", "I/II") is not a stage."""
    found = re.fullmatch(r"(?:stage )?(iv|i{1,3})[abc]?\d?", (text or "").strip().lower())
    return found[1].upper() if found else ""


def grade_of(text: str | None) -> str:
    """G1 to G4. Some cancers are graded only low or high, taken as the ends of the usual three."""
    value = (text or "").strip().upper()
    value = {"LOW GRADE": "G1", "LOW": "G1", "HIGH GRADE": "G3", "HIGH": "G3"}.get(value, value)
    return value if value in GRADES else ""


def columns(types: list[str]) -> list[str]:
    """Age, sex, stage and grade count alike in every cancer, plus what each cancer adds of its own."""
    shared = ["age", "male", *(f"stage {s}" for s in STAGES), *(f"grade {g}" for g in GRADES)]
    return shared + [f"{kind} {name}" for kind in types for name in ("age", "stage", "grade")]


def encode(types: list[str], given: dict) -> np.ndarray:
    """given: type, age (years), sex, stage, grade, as one patient's record holds them.

    What a record lacks is encoded as such (age 60; no sex, stage or grade), as when the model was fitted.
    A question left blank is not that: see `estimate`.
    """
    age = given.get("age")
    age = 60.0 if age in (None, "") else float(age)
    age = 0.0 if math.isnan(age) else (age - 60) / 10  # a table's missing value
    stage, grade = stage_of(given.get("stage")), grade_of(given.get("grade"))
    values = [age, float(str(given.get("sex", "")).lower() == "male")]
    values += [float(stage == s) for s in STAGES] + [float(grade == g) for g in GRADES]
    for kind in types:
        here = float(given.get("type") == kind)
        level = (STAGES.index(stage) + 1) / 2 if stage else 0.0
        rank = (GRADES.index(grade) + 1) / 2 if grade else 0.0
        values += [here * age, here * level, here * rank]
    return np.array(values)


def known(name: str, value: object) -> bool:
    """Whether an answer says something: a blank, or words that are no stage or grade, does not."""
    if name == "stage":
        return bool(stage_of(value))
    if name == "grade":
        return bool(grade_of(value))
    if name == "sex":
        return str(value).lower() in ("female", "male")
    return value not in (None, "") and not math.isnan(float(value))


def parts(types: list[str]) -> dict[str, list[int]]:
    """Which columns belong to which answer."""
    names = columns(types)
    words = {"age": ("age",), "sex": ("male",), "stage": ("stage",), "grade": ("grade",)}
    return {
        key: [i for i, name in enumerate(names) if any(w in name.split() for w in words[key])]
        for key in INPUTS
    }


def estimate(model: dict, given: dict) -> dict:
    """`model` is one endpoint of survival.json. Raises KeyError for a cancer it has no patients of.

    A blank answer takes the average of this cancer's patients, so that with only the cancer given this is its
    average patient.
    """
    types = model["types"]
    cancer = model["cancers"][given["type"]]
    usual = np.array(cancer["usual"])  # the average patient with this cancer
    x = encode(types, given)
    where = parts(types)
    answered = [name for name in INPUTS if known(name, given.get(name))]
    for name in set(INPUTS) - set(answered):
        x[where[name]] = usual[where[name]]
    coefficients = np.array(model["coefficients"])
    # Against the average patient the baseline was drawn for.
    risk = float(np.exp(coefficients @ (x - np.array(model["center"]))))
    curve = np.array(cancer["baseline"]) ** risk
    at = [12 * year for year in YEARS]
    spread = np.array(
        [
            np.array(cancer["samples"][n]) ** np.exp(np.array(beta) @ (x - np.array(model["center"])))
            for n, beta in enumerate(model["samples"])
        ]
    )
    low, high = np.quantile(spread, [0.025, 0.975], axis=0) if len(spread) else (curve[at], curve[at])
    return {
        "years": list(YEARS),
        "survival": [float(curve[m]) for m in at],
        "low": [float(v) for v in low],
        "high": [float(v) for v in high],
        "curve": [float(v) for v in curve],  # month by month, from diagnosis
        # how each answer moves the risk, against the average patient with this cancer
        "inputs": {
            name: float(np.exp(coefficients[where[name]] @ (x - usual)[where[name]])) for name in answered
        },
        "patients": cancer["patients"],
        "events": cancer["events"],
        "concordance": cancer["concordance"],
    }
