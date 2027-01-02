# How the labels were made

A model can be no better than the labels it learnt from and is marked against. This is what each publisher says about
them, read from the pages linked on 28 December 2026 (BrEaST-Lesions-USG: its paper, on 31 December 2026). **Not
stated** means the page does not say, not that it was not done; the publisher's paper may say more.

| Set | How a label was established | Who marked it | Equipment | Source |
|---|---|---|---|---|
| BUS-BRA (breast, training) | "biopsy-proven tumor cases", with BI-RADS categories 2 to 5 | Not stated | Not stated | [Zenodo](https://zenodo.org/records/8231412) |
| BUS-UCLM (breast, outside test) | Not stated | "expert radiologists" drew the outlines; number not stated | Siemens ACUSON S2000, 2022 to 2023; 38 patients | [Mendeley](https://data.mendeley.com/datasets/7fvgj4jsp7) |
| BrEaST-Lesions-USG (breast, outside test) | Core needle biopsy (197 of 256) or more than two years of follow-up | Five radiologists or oncologists, each outlining and grading the patients they scanned | Hitachi, Esaote, Samsung and Philips scanners, 2019 to 2022, centres in Poland | [Scientific Data](https://doi.org/10.1038/s41597-024-02984-z) |
| BUSI (breast, training) | The article could not be read | | | [Data in Brief](https://doi.org/10.1016/j.dib.2019.104863) |
| BRISC 2025 (brain, training) | The article could not be read | | | [Scientific Data](https://doi.org/10.1038/s41597-026-06753-y) |
| PMRAM (brain, outside test) | The method is not stated; the files include an expert validation certificate (not read) | A listed medical officer (neurology); number not stated | Not stated; three hospitals in Bangladesh | [Mendeley](https://data.mendeley.com/datasets/m7w55sw88b) |
| ReMIND (brain, training) | The patients whose pathology is a glioma; MRI before surgery | Not stated | Not stated | [TCIA](https://doi.org/10.7937/3RAG-D070) |
| Seoul meningioma (brain, training) | Meningiomas and healthy brains; how each label was established is not stated on the page | Not stated | Not stated; one hospital | [Zenodo](https://zenodo.org/records/5945963) |
| MOTUM (brain, outside test) | High-grade gliomas and brain metastases; the scanners' own volumes with the authors' tumour outlines | Not stated | Not stated; several hospitals | [G-Node](https://doi.gin.g-node.org/10.12751/g-node.tvzqc5/) |
| OpenNeuro ds007345 (brain, outside test) | Olfactory groove meningiomas before surgery; tumour outline published with the scans | Not stated | Not stated; one centre of neurosurgery | [OpenNeuro](https://openneuro.org/datasets/ds007345) |
| Figshare 27894084 (brain, outside test) | Pituitary tumours; tumour outline published | Not stated | Not stated; one London hospital | [Figshare](https://doi.org/10.6084/m9.figshare.27894084) |
| PAD-UFES-20 (skin, training) | "All BCC, SCC, and MEL are biopsy-proven"; others may be the consensus of dermatologists. About 58% of all samples are biopsy-proven | Dermatologists; number not stated | Different smartphones | [Mendeley](https://data.mendeley.com/datasets/zr7vgbcyr2) |
| ISIC 2024 permissive (skin, outside test) | Called "gold standard" values; the method is not stated on this page | Not stated | 15 mm crops from 3D total body photographs | [ISIC](https://challenge.isic-archive.com/data/2024/) |
| Kather 2016 (colon, training) | Not stated | Not stated | Aperio ScanScope, 20×, 0.495 µm a pixel | [Zenodo](https://zenodo.org/records/53169) |
| CRC-VAL-HE-7K (colon, second test) | Not stated | Not stated | 0.5 µm a pixel; 50 patients | [Zenodo](https://zenodo.org/records/1214456) |

## What this means for the results

- **Only PAD-UFES-20 and BUS-BRA say that biopsy stands behind their cancers.** For the other sets the models are
  measured against somebody's reading, or against a method this project has not been able to confirm.
- **No set reports how much two readers disagree**, so there is no human figure to compare a model with.
- Before any clinical study, labels at the study site should come from pathology or follow-up, as the
  [validation plan](validation-plan.md) describes.
