# Shortcut learning: a lesson from the held-back checks

A network learns whatever separates the classes in its training pictures. That may be disease, or it may be how each
class was photographed. A high score on held-out pictures **of the same set** cannot tell the two apart.

**On this page:** [The test](Shortcut-learning.md#the-test) · [The cervical smear check](Shortcut-learning.md#the-cervical-smear-check) · [The same pattern elsewhere](Shortcut-learning.md#the-same-pattern-elsewhere) · [The rule that follows](Shortcut-learning.md#the-rule-that-follows)

## The test

A logistic regression that sees only the mean and spread of each colour channel cannot see shapes, cells or lesions.
If it does nearly as well as the network, the set gives itself away.

```sh
python -m earlylight_ml.shortcut cervix --work data/work
```

![The model against colour and brightness alone](https://raw.githubusercontent.com/GeorgeEkramy/cancer-detection-platform/main/docs/figures/colour-alone.svg)

## The cervical smear check

| | Its own test pictures | Another laboratory |
|---|---:|---:|
| The network, AUC | 1.000 | 0.625 |
| Colour alone, AUC | **1.000** | |
| Abnormal fields called normal | 0% | **95%** |

Splitting by slide could not catch this: the difference lay **between the classes**, not between slides. A perfect
score on the publisher's split was a perfect measure of the wrong thing.
([model card](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/model-card-cervix.md))

## The same pattern elsewhere

- **Thyroid ultrasound:** AUC 0.958 on its own test pictures, 0.755 on a second collection, 38% of cancers called
  benign.
- **Mammogram:** trained on two hospitals, AUC 0.89 on two outside collections, yet 43% of the cancers of one of
  them called benign ([model card](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/model-card-mammogram.md)).
- **Mouth slides:** 1.3% of carcinomas missed on unseen patients of the collection it mostly learnt from, 65% and 61%
  on two others. Its validation patients came from the training collections and scored AUC 0.97 to 0.99
  ([model card](https://github.com/GeorgeEkramy/cancer-detection-platform/blob/main/docs/model-card-mouth.md)).
- All three are held back. Colour alone does poorly on the thyroid and mammogram tests (0.58 and 0.54), so their
  failure is one of too little, too narrow data rather than a single give-away.

## The rule that follows

```mermaid
flowchart LR
  new["new picture task"] --> colour{"colour alone<br/>near the network's score?"}
  colour -->|yes| find["find other data first:<br/>no GPU time spent"]
  colour -->|no| train["train"] --> elsewhere{"holds on another<br/>collection?"}
  elsewhere -->|no| hold["held back,<br/>with a card saying why"]
  elsewhere -->|yes| ship["release"]
```

If you use a public medical picture set, run this test before trusting a number on its test split.

---

Next: [Results](Results.md)
