"""A worklist case as a FHIR R4 DiagnosticReport: preliminary, and in words rather than guessed codes."""

from ..domain.entities import Case

TASKS = {
    "breast": ("Breast ultrasound", "malignancy"),
    "thyroid": ("Thyroid ultrasound", "malignancy"),
    "mammogram": ("Mammogram", "malignancy"),
    "brain": ("Brain MRI", "a tumour"),
    "skin": ("Skin spot photograph", "cancer or precancer"),
    "dermoscopy": ("Dermoscope picture of a skin spot", "cancer or precancer"),
    "colon": ("Colon tissue slide", "tumour tissue"),
    "lymph": ("Lymph node tissue", "tumour tissue"),
    "cervix": ("Cervix smear", "cancer or precancer"),
    "mouth": ("Mouth tissue slide", "carcinoma"),
}
ANSWERS = {
    "benign": "likely benign",
    "malignant": "suspicious for malignancy",
    "precancer": "appearance of a precancer",
    "melanoma": "appearance of a melanoma",
    "basal_cell": "appearance of a basal cell carcinoma",
    "squamous_cell": "appearance of a squamous cell carcinoma",
    "abnormal": "abnormal cells seen",
    "no_tumor": "no tumour seen",
    "tumor": "tumour tissue seen",
    "normal": "no abnormal cells seen",
    "glioma": "appearance of a glioma",
    "meningioma": "appearance of a meningioma",
    "pituitary": "appearance of a pituitary tumour",
    "carcinoma": "carcinoma seen",
    "no_carcinoma": "no carcinoma seen",
    "unsure": "uncertain",
}


def report(case: Case) -> dict:
    check, finding = TASKS[case.task]
    said = [f"Decision support: {ANSWERS[case.answer]} (probability of {finding} {case.probability:.0%})."]
    if case.reading:
        said.append(f"Clinician's own reading: {ANSWERS[case.reading]}.")
    if case.outcome:
        said.append(f"Confirmed outcome: {case.outcome.replace('no_tumor', 'no tumour').replace('_', ' ')}.")
    if case.model:
        said.append(f"Model file {case.model}.")
    said.append("Software decision support, not a diagnosis.")
    when = case.created_at.isoformat()
    return {
        "resourceType": "DiagnosticReport",
        "id": f"earlylight-{case.id}",
        "status": "preliminary",
        "category": [
            {"coding": [{"system": "http://terminology.hl7.org/CodeSystem/v2-0074", "code": "RAD"}]}
        ],
        "code": {"text": f"{check} decision support"},
        "identifier": [{"type": {"text": "Worklist label"}, "value": case.title}],
        "effectiveDateTime": when,
        "issued": when,
        "contained": [
            {
                "resourceType": "Observation",
                "id": "probability",
                "status": "preliminary",
                "code": {"text": f"Model probability of {finding}"},
                "valueQuantity": {"value": round(case.probability, 4), "unit": "probability"},
            }
        ],
        "result": [{"reference": "#probability"}],
        "conclusion": " ".join(said),
    }
