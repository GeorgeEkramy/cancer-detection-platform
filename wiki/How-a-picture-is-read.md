# How a picture is read

One picture check, from the doctor's click to the answer. The code is in
[`predict.py`](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/ml/earlylight_ml/predict.py).

```mermaid
flowchart TB
  up["PNG, JPEG or DICOM<br/>(DICOM is opened in the browser; only the picture is sent)"] --> limits["Size and pixel limits<br/>before any pixel is unpacked"]
  limits --> kind{"Kind-of-picture model:<br/>is it this check's kind?"}
  kind -->|no| screen{"A capture of a whole<br/>scanner screen?"}
  screen -->|"yes (breast)"| crop["Cut out the scan and look again"] --> kind
  screen -->|no| other["<b>Refused</b>, with the check<br/>it looks to be for"]
  kind -->|yes| prep["Fit into a square<br/>(grey picture refused by colour checks)"]
  prep --> net["Three networks, averaged<br/>in one ONNX file"]
  net --> gate{"Texture unlike the<br/>training pictures?"}
  gate -->|yes| other2["<b>Refused</b>"]
  gate -->|no| cal["Temperature scaling"]
  cal --> conf{"Exactly one class possible,<br/>and it is the likeliest?"}
  conf -->|no| unsure["<b>Not sure</b>"]
  conf -->|yes| answer["<b>Answer</b>"]
  answer --> extras["Probability, outline and size,<br/>heat map, signed receipt"]
  unsure --> extras
```

## The network

An EfficientNet-B0 encoder, started from ImageNet weights, with three outputs from the same pass:

```mermaid
flowchart LR
  img["picture<br/>224–320 px"] --> enc["EfficientNet-B0"]
  enc --> pool["average pooling"] --> cls["class scores"]
  ask["patient's answers<br/>(skin only)"] --> mlp["small layer"] --> cls
  enc --> fpn["feature pyramid<br/>1/4 to 1/32"] --> out["lesion outline"]
  enc --> cam["class activation map"] --> heat["heat map"]
  enc --> tex["texture statistics<br/>of a middle stage"] --> gate["refusal gate"]
```

- **Outline:** where training sets have outlines, the network learns them too. The two tasks' weights are learnt
  ([Kendall et al., 2018](https://openaccess.thecvf.com/content_cvpr_2018/html/Kendall_Multi-Task_Learning_Using_CVPR_2018_paper.html)).
  The app shows an outline only where training outlines were real ones, and sizes it in millimetres when the DICOM
  file gives the pixel spacing.
- **Heat map:** where the network's evidence for the likeliest class was. It explains where it looked, not why.
- **Ensemble:** three seeds averaged, which steadies the probabilities.

## What a clinician sees

| Shown | Meaning |
|---|---|
| "Benign", "Malignant", … | Only that class fits this picture well enough, and it is the likeliest |
| "Not sure" | Examine as if there were no model |
| "Other kind of picture" | The check did not read it; try the check it names |
| Probability | Calibrated on validation patients; see [calibration figures](Results.md#are-the-probabilities-honest) |
| Outline and heat map | So the answer can be checked by eye |

Nothing is stored: the picture is read in memory and thrown away.

---

Next: [Not sure and refusals](Not-sure-and-refusals.md)
