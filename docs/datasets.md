# Datasets

Every dataset the project was built or tested on: 49 of them, about 95 GB in all. None is stored in the
repository; each keeps its own licence. This page is written from
[`datasets.json`](../ml/earlylight_ml/datasets.json), and a scheduled job asks each host every month whether it still
serves its set.

## Get them

[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/GeorgeEkramy/cancer-detection-platform/blob/main/notebooks/download_data_colab.ipynb)

or on your own machine, with Python 3.11 or later:

```bash
pip install -e ".[data]"
python -m earlylight_ml.fetch --data data/raw                  # all of them but the very large
python -m earlylight_ml.fetch --data data/raw bus-bra busi     # or only some, by the name in the last column
python -m earlylight_ml.fetch --data data/raw brain-meningioma brain-pituitary brain-glioma brain-motum brain-motum-metastases brain-pituitary-unread brain-ogm orchid cmmd   # the very large, by name
python -m earlylight_ml.fetch --check                          # are they all still there?
```

A download that breaks off carries on where it stopped. The downloader asks each host what the licence is and stops if
it differs from what the original publisher states.

## Breast

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [bus-bra](https://zenodo.org/records/8231412) | Breast ultrasound with outlines, BI-RADS and tissue diagnosis | Brazil | CC-BY-4.0 | 134 MB | Training: breast | `bus-bra` |
| [busi](https://www.kaggle.com/datasets/aryashah2k/breast-ultrasound-images-dataset) | Breast ultrasound with outlines, Baheya Hospital | Egypt | CC-BY-4.0 | 204 MB | Training: breast | `busi` |
| [bus-uclm](https://data.mendeley.com/datasets/7fvgj4jsp7/3) | Breast ultrasound with outlines | Spain | CC-BY-4.0 | 338 MB | Outside test: breast | `bus-uclm` |
| [breast-lesions-usg](https://www.cancerimagingarchive.net/collection/breast-lesions-usg/) | Breast ultrasound with outlines, BI-RADS grades and biopsy or follow-up | Poland | CC-BY-4.0 | 67 MB | Outside test: no released check | `breast-lesions-usg` |
| [rodrigues-us](https://data.mendeley.com/datasets/wmy84gzngw/1) | Breast ultrasound pictures | unstated | CC-BY-4.0 | 3 MB | Outside test: kind-of-picture model | `rodrigues-us` |
| [mammogram-mastery](https://data.mendeley.com/datasets/fvjhtskg93/1) | Mammograms | Iraq | CC-BY-4.0 | 189 MB | Outside test: mammogram | `mammogram-mastery` |
| [cdd-cesm](https://www.kaggle.com/datasets/hanaraafatt/cdd-cesm) | Contrast-enhanced mammograms | Egypt | CC-BY-4.0 | 1.5 GB | Training: mammogram | `cdd-cesm` |
| [cdd-cesm-notes](https://www.cancerimagingarchive.net/collection/cdd-cesm/) | The archive's own labels for CDD-CESM | Egypt | CC-BY-4.0 | 2 MB | Labels for cdd-cesm | `cdd-cesm-notes` |
| [cyprus-masses](https://zenodo.org/records/11446259) | Recent screening mammograms of 100 women: normal, benign, biopsy-confirmed cancer | Cyprus | CC-BY-4.0 | 1.1 GB | Outside test: mammogram | `cyprus-masses` |
| [cmmd](https://doi.org/10.7937/tcia.eqde-4b16) | Mammograms of 1,775 women with a diagnosis confirmed by biopsy | China | CC-BY-4.0 | 22.9 GB | Training: mammogram | `cmmd` |

## Brain

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [brisc](https://www.kaggle.com/datasets/briscdataset/brisc2025) | Brain MRI slices with tumour outlines | several | CC-BY-4.0 | 262 MB | Training: brain | `brisc` |
| [bdneuro](https://data.mendeley.com/datasets/zwr4ntf94j/9) | Brain MRI, four classes | Bangladesh | CC-BY-4.0 | 112 MB | **Left out.** 47% of its files are byte for byte files of BRISC and 55% near copies: no test of anything. | `bdneuro` |
| [brain-multiclass-2026](https://data.mendeley.com/datasets/82mtzd8x72/3) | Brain MRI | unstated | CC-BY-4.0 | 18 MB | **Left out.** 54% of its pictures are near copies of BRISC pictures, and it does not name its sources. | `brain-multiclass-2026` |
| [pmram](https://data.mendeley.com/datasets/m7w55sw88b/2) | Brain MRI, four classes | Bangladesh | CC-BY-4.0 | 627 MB | Outside test: brain | `pmram` |
| [brain-meningioma](https://zenodo.org/records/5945963) | MRI volumes: 91 people with meningioma and 10 with a healthy brain, one hospital | South Korea | CC-BY-4.0 | 20.9 GB | Training: brain | `brain-meningioma` |
| [brain-pituitary](https://doi.org/10.6084/m9.figshare.27894084) | MRI volumes of pituitary tumours, one London hospital; every second patient is used | United Kingdom | CC-BY-4.0 | 14.0 GB | Outside test: brain | `brain-pituitary` |
| [brain-glioma](https://doi.org/10.7937/3RAG-D070) | MRI before surgery (ReMIND, Boston): the patients whose pathology is a glioma | United States | CC-BY-4.0 | 2.0 GB | Training: brain | `brain-glioma` |
| [brain-motum](https://doi.gin.g-node.org/10.12751/g-node.tvzqc5/) | MRI of high-grade gliomas from several hospitals, the scanners' own files | several | CC-BY-4.0 | 90 MB | Outside test: no released check | `brain-motum` |
| [brain-motum-metastases](https://doi.gin.g-node.org/10.12751/g-node.tvzqc5/) | The same collection's brain metastases: a tumour the check does not name | several | CC-BY-4.0 | 120 MB | Outside test: no released check | `brain-motum-metastases` |
| [brain-pituitary-unread](https://doi.org/10.6084/m9.figshare.27894084) | The same London hospital, patients no version had read: every fourth from the second | United Kingdom | CC-BY-4.0 | 8.0 GB | Outside test: no released check | `brain-pituitary-unread` |
| [brain-ogm](https://openneuro.org/datasets/ds007345) | MRI before surgery of olfactory groove meningiomas, one centre of neurosurgery | Russia | CC0-1.0 | 1.1 GB | Outside test: no released check | `brain-ogm` |
| [brain-bahawalpur](https://zenodo.org/records/7047164) | Brain MRI pictures of gliomas, meningiomas and pituitary adenomas, one hospital (Bahawal Victoria) | Pakistan | CC-BY-4.0 | 254 MB | **Left out.** Mostly T2, FLAIR and diffusion pictures, not the T1 with contrast that the check reads. | `brain-bahawalpur` |

## Skin

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [pad-ufes-20](https://data.mendeley.com/datasets/zr7vgbcyr2/1) | Phone photos of skin lesions with patient answers | Brazil | CC-BY-4.0 | 3.6 GB | Training: skin | `pad-ufes-20` |
| [isic2024-permissive](https://challenge.isic-archive.com/data/) | Lesion close-ups cut from whole-body 3D photographs | several | CC-BY-4.0 | 679 MB | Outside test: skin | `isic2024-permissive` |
| [isic-dermoscopy](https://www.isic-archive.com) | Dermoscope pictures confirmed by biopsy, New York and unattributed | several | CC-BY-4.0 | 73 MB | Training: dermoscopy | `isic-dermoscopy` |
| [isic-dermoscopy-outside](https://www.isic-archive.com) | Dermoscope pictures confirmed by biopsy, Buenos Aires, Sydney, Brisbane and Athens | several | CC-BY-4.0 | 12 MB | Outside test: dermoscopy | `isic-dermoscopy-outside` |
| [isic-dermoscopy-more](https://www.isic-archive.com) | More dermoscope pictures confirmed by biopsy, most with no patient number: learnt from only | several | CC-BY-4.0 | 62 MB | Training: dermoscopy | `isic-dermoscopy-more` |
| [isic-dermoscopy-fresh](https://www.isic-archive.com) | Dermoscope pictures confirmed by biopsy: Imperial College London (all cancers) and Navarrete (all harmless) | several | CC-BY-4.0 | 15 MB | Outside test: dermoscopy | `isic-dermoscopy-fresh` |

## Many cancers

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [tcga-clinical](https://portal.gdc.cancer.gov/) | Clinical records of TCGA patients | United States | NIH-OPEN | 7 MB | Training: survival | `tcga-clinical` |
| [cptac-clinical](https://portal.gdc.cancer.gov/) | Clinical records of CPTAC patients | several | NIH-OPEN | 1 MB | Outside test: survival | `cptac-clinical` |

## Colon

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [kather-2016](https://zenodo.org/records/53169) | Colon tissue tiles, eight tissue types | Germany | CC-BY-4.0 | 258 MB | Training: colon | `kather-2016` |
| [crc-val-7k](https://zenodo.org/records/1214456) | Colon tissue tiles from 50 patients, nine tissue types | Germany | CC-BY-4.0 | 800 MB | Outside test: colon | `crc-val-7k` |

## Lymph node

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [camelyon17](https://camelyon17.grand-challenge.org/Data/) | Lymph node tissue tiles, a sample from the training hospitals | Netherlands | CC0-1.0 | 720 MB | Training: lymph | `camelyon17` |
| [camelyon17-hospital1](https://camelyon17.grand-challenge.org/Data/) | Lymph node tissue tiles, the hospital used to choose settings | Netherlands | CC0-1.0 | 67 MB | Choosing a threshold: lymph | `camelyon17-hospital1` |
| [camelyon17-hospital2](https://camelyon17.grand-challenge.org/Data/) | Lymph node tissue tiles, the hospital held out | Netherlands | CC0-1.0 | 213 MB | Outside test: lymph | `camelyon17-hospital2` |
| [pcam](https://github.com/basveeling/pcam) | PatchCamelyon test tiles: Camelyon16 slides from two of the Camelyon17 hospitals, another year | Netherlands | CC0-1.0 | 803 MB | Outside test: no released check | `pcam` |

## Many cancers

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [tcga-cdr](https://gdc.cancer.gov/about-data/publications/pancanatlas) | Curated survival outcomes of TCGA patients | several | NIH-OPEN | 3 MB | Training: survival | `tcga-cdr` |
| [tcga-reports](https://data.mendeley.com/datasets/hyg5xkznpx/1) | Text of TCGA pathology reports | several | CC-BY-4.0 | 11 MB | Training: reading report text | `tcga-reports` |

## Lung

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [iq-othnccd](https://data.mendeley.com/datasets/bhmdr45bh2/4) | Chest CT slices: normal, benign, malignant | Iraq | CC-BY-4.0 | 157 MB | Training: kind-of-picture model | `iq-othnccd` |

## Cervix

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [lbc-cervix](https://data.mendeley.com/datasets/zddtpgzv63/4) | Pap smear fields (liquid-based cytology), four classes | unstated | CC-BY-4.0 | 121 MB | Training: cervix | `lbc-cervix` |
| [apcdata-cervix](https://data.mendeley.com/datasets/ytd568rh3p/1) | Pap smear cells | Uruguay | CC-BY-4.0 | 38 MB | Outside test: cervix | `apcdata-cervix` |

## Mouth

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [oral-histology](https://data.mendeley.com/datasets/ftmp4cvtmb/2) | Mouth tissue slides: normal and carcinoma, no patient numbers. Never learnt from | unstated | CC-BY-4.0 | 279 MB | Outside test: mouth | `oral-histology` |
| [orchid](https://zenodo.org/records/12636426) | Fields of mouth lining from 150 patient samples: normal, submucous fibrosis, three grades of carcinoma | India | CC-BY-4.0 | 11.0 GB | Training: mouth | `orchid` |
| [ndb-ufes](https://data.mendeley.com/datasets/bbmmm4wgr8/4) | Mouth tissue slide photos: carcinoma and leukoplakia, patients numbered | Brazil | CC-BY-4.0 | 1.7 GB | Training: mouth | `ndb-ufes` |
| [sinaiu-omp](https://data.mendeley.com/datasets/y9cjhmf8rz/1) | Mouth tissue slide photos: carcinoma and benign tumours. Its normal folder is mostly not mouth lining | Egypt | CC-BY-4.0 | 595 MB | Outside test: mouth | `sinaiu-omp` |

## Thyroid

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [tn5000](https://doi.org/10.6084/m9.figshare.28455641) | Thyroid nodule ultrasound | China | CC-BY-4.0 | 206 MB | Training: thyroid | `tn5000` |
| [thyroid-ptc-us](https://data.mendeley.com/datasets/dp7zp2pb2v/1) | Thyroid ultrasound of papillary carcinoma | unstated | CC-BY-4.0 | 105 MB | Outside test: kind-of-picture model | `thyroid-ptc-us` |

## Liver

| Dataset | What it is | From | Licence | Size | Used for | Name |
|---|---|---|---|---:|---|---|
| [liver-us](https://zenodo.org/records/7272660) | Liver ultrasound: benign, malignant, normal | unstated | CC-BY-4.0 | 70 MB | Training: kind-of-picture model | `liver-us` |
| [liver-byra](https://zenodo.org/records/1009146) | Liver ultrasound, fatty liver | Poland | CC-BY-4.0 | 52 MB | Outside test: kind-of-picture model | `liver-byra` |

## Citations the publishers ask for

- **busi**: Al-Dhabyani W, Gomaa M, Khaled H, Fahmy A. Dataset of breast ultrasound images. Data in Brief 28 (2020) 104863.
- **breast-lesions-usg**: Pawłowska A et al. Curated benchmark dataset for ultrasound based breast lesion analysis. Scientific Data 11, 148 (2024). https://doi.org/10.1038/s41597-024-02984-z. Data: https://doi.org/10.7937/9WKK-Q141
- **brisc**: BRISC, Scientific Data. https://doi.org/10.1038/s41597-026-06753-y
- **brain-meningioma**: Kim M. et al., Journal of Imaging (2022). https://doi.org/10.3390/jimaging8120327
- **brain-pituitary**: Figshare 27894084. https://doi.org/10.6084/m9.figshare.27894084
- **brain-glioma**: Juvekar P. et al., ReMIND, The Cancer Imaging Archive (2023). https://doi.org/10.7937/3RAG-D070
- **brain-motum**: Gong Z. et al., MOTUM, G-Node (2024). https://doi.org/10.12751/g-node.tvzqc5
- **brain-motum-metastases**: Gong Z. et al., MOTUM, G-Node (2024). https://doi.org/10.12751/g-node.tvzqc5
- **brain-pituitary-unread**: Figshare 27894084. https://doi.org/10.6084/m9.figshare.27894084
- **brain-ogm**: Filimonova E. et al., OpenNeuro ds007345. https://doi.org/10.18112/openneuro.ds007345.v1.0.2
- **brain-bahawalpur**: Brain tumor MR image data set, Bahawal Victoria Hospital. https://doi.org/10.5281/zenodo.7047164
- **isic2024-permissive**: International Skin Imaging Collaboration. SLICE-3D 2024 Permissive Challenge Dataset. https://doi.org/10.34970/2024-slice-3d-permissive (2024).
- **isic-dermoscopy**: International Skin Imaging Collaboration. ISIC Archive. https://www.isic-archive.com. The list names whom to credit for each picture.
- **isic-dermoscopy-outside**: International Skin Imaging Collaboration. ISIC Archive. https://www.isic-archive.com. The list names whom to credit for each picture.
- **isic-dermoscopy-more**: International Skin Imaging Collaboration. ISIC Archive. https://www.isic-archive.com. The list names whom to credit for each picture.
- **isic-dermoscopy-fresh**: International Skin Imaging Collaboration. ISIC Archive. https://www.isic-archive.com. The list names whom to credit for each picture.
- **tcga-clinical**: Results are in whole or part based upon data generated by the TCGA Research Network: https://www.cancer.gov/tcga.
- **camelyon17**: Bándi P et al. From detection of individual metastases to classification of lymph node status at the patient level: the CAMELYON17 challenge. IEEE Trans Med Imaging 38 (2019) 550-560.
- **camelyon17-hospital1**: Bándi P et al. From detection of individual metastases to classification of lymph node status at the patient level: the CAMELYON17 challenge. IEEE Trans Med Imaging 38 (2019) 550-560.
- **camelyon17-hospital2**: Bándi P et al. From detection of individual metastases to classification of lymph node status at the patient level: the CAMELYON17 challenge. IEEE Trans Med Imaging 38 (2019) 550-560.
- **pcam**: Veeling B S et al. Rotation equivariant CNNs for digital pathology. MICCAI 2018.
- **tcga-cdr**: Liu J et al. An integrated TCGA pan-cancer clinical data resource. Cell 173 (2018) 400-416.
- **tcga-reports**: Kefeli J, Tatonetti N. TCGA-Reports: a machine-readable pathology report resource. Patterns 5 (2024) 100933.
- **apcdata-cervix**: Cuña Cabrera P. et al., APCData cervical cytology cells, Mendeley Data (2024). https://doi.org/10.17632/ytd568rh3p.1
- **orchid**: Chaudhary N. et al., ORCHID, Scientific Data (2024). https://doi.org/10.1038/s41597-024-03836-6
- **tn5000**: Zhang H. et al., TN5000: an ultrasound image dataset for thyroid nodule detection and classification, Scientific Data 12, 1437 (2025). https://doi.org/10.6084/m9.figshare.28455641
- **liver-us**: Xu Y. et al., Annotated Ultrasound Liver images, Zenodo (2022). https://doi.org/10.5281/zenodo.7272660
- **thyroid-ptc-us**: Construction of a Multimodal Machine Learning Model for Papillary Thyroid Carcinoma Based on Pathomics and Ultrasound Radiomics Data, Mendeley Data. https://doi.org/10.17632/dp7zp2pb2v.1
- **liver-byra**: Byra M. et al., Transfer learning with deep convolutional neural network for liver steatosis assessment in ultrasound images, IJCARS (2018). https://doi.org/10.5281/zenodo.1009146
- **mammogram-mastery**: Aqdar et al., Mammogram Mastery, Mendeley Data. https://doi.org/10.17632/fvjhtskg93.1
- **cdd-cesm**: Khaled R. et al., CDD-CESM, The Cancer Imaging Archive (2021). https://doi.org/10.7937/29kw-ae92
- **cyprus-masses**: Loizidou K. et al., Breast masses dataset with precisely annotated sequential mammograms. https://doi.org/10.5281/zenodo.11446259
- **cmmd**: Cui C. et al., The Chinese Mammography Database, The Cancer Imaging Archive (2021). https://doi.org/10.7937/tcia.eqde-4b16

BibTeX for the datasets and methods is in [`references.bib`](references.bib).
