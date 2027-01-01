import csv
import io
import json
import zipfile

import numpy as np
import pytest
from PIL import Image

from earlylight_ml.picture import erase_marks
from earlylight_ml.prepare import HERE, disputed, fingerprint, groups_of, letterbox, outline, prepare, split
from earlylight_ml.readers import READERS, Folder


def picture(seed: int, size=(120, 90)) -> Image.Image:
    blocks = np.random.default_rng(seed).integers(0, 255, (9, 12), dtype=np.uint8)
    return Image.fromarray(blocks).resize(size, Image.Resampling.NEAREST)


def test_a_near_fingerprint_with_other_pixels_is_not_a_copy_where_pixels_are_asked():
    prints = np.zeros((3, 32), dtype=np.uint8)  # all three look the same to the fingerprint
    small = np.stack([np.full((4, 4), v, dtype=np.float32) for v in (10, 11, 90)])
    grouped = groups_of(["a", "b", "c"], prints, small, 3)
    assert grouped[0] == grouped[1] != grouped[2]
    assert len(set(groups_of(["a", "b", "c"], prints))) == 1


def test_a_resized_copy_is_grouped_with_its_original_and_patients_stay_together():
    prints = np.stack(
        [
            fingerprint(picture(1)),
            fingerprint(picture(2)),
            fingerprint(picture(1, (240, 180))),
            fingerprint(picture(3)),
        ]
    )
    groups = groups_of(["a", "b", "c", "b"], prints)
    assert groups[0] == groups[2]  # same picture, two patient names
    assert groups[1] == groups[3]  # same patient, two pictures
    assert len(set(groups)) == 2


def test_copies_with_different_labels_are_set_aside():
    prints = np.stack([fingerprint(picture(1)), fingerprint(picture(1)), fingerprint(picture(2))])
    groups = groups_of(["a", "b", "c"], prints)
    assert list(disputed(groups, ["benign", "malignant", "benign"], prints)) == [True, True, False]
    # two people of sets that number their patients are two people, however alike their pictures
    numbered = np.array([True, True, False])
    apart = groups_of(["a", "b", "c"], prints, numbered=numbered)
    assert apart[0] != apart[1]
    assert not disputed(groups, ["benign", "malignant", "benign"], prints, numbered=numbered).any()


def test_no_group_is_on_two_sides_and_outside_sets_stay_outside():
    labels = ["benign", "malignant"] * 70
    groups = np.repeat(np.arange(70), 2)
    outside = np.zeros(140, dtype=bool)
    outside[-20:] = True
    groups[0] = groups[-1]  # an inside image that also appears in the outside set
    sides = split(labels, groups, outside)
    assert sides[0] == "leaked"
    assert set(sides[-20:]) == {"outside"}
    for group in np.unique(groups):
        assert len({sides[i] for i in np.flatnonzero(groups == group) if sides[i] != "leaked"}) <= 1
    assert {"train", "val", "test"} <= set(sides)


def test_pictures_added_to_learn_from_leave_validation_and_test_as_they_were(tmp_path, monkeypatch):
    monkeypatch.setattr("earlylight_ml.prepare.FREE_DISK_GB", 0)
    data = tmp_path / "raw"

    def save(folder, pictures):
        (data / folder).mkdir(parents=True)
        (data / folder / "source.json").write_text("{}")
        rows = ["id,set,hospital,patient,class,diagnosis"]
        side = next((s for s in ("more", "fresh") if folder.endswith(f"-{s}")), "train")
        for i, (name, patient, number) in enumerate(pictures):
            picture(number).convert("RGB").save(data / folder / f"{name}.jpg")
            rows.append(f"{name},{side},h,{patient},{'melanoma' if i % 2 else 'benign'},d")
        (data / folder / "manifest.csv").write_text("\n".join(rows))

    def sides(datasets):
        prepare("dermoscopy", data, tmp_path / "work", datasets=datasets)
        with (tmp_path / "work" / "dermoscopy" / "table.csv").open(encoding="utf-8") as handle:
            return {row["image"]: row["side"] for row in csv.DictReader(handle)}

    save("isic-dermoscopy", [(f"a{i}", f"p{i}", i) for i in range(28)])
    before = sides(["isic-dermoscopy"])
    tested = next(int(name[1:-4]) for name, side in before.items() if side == "test")
    # a new patient, and another picture of a patient who is already in the test part
    save("isic-dermoscopy-more", [("new", "p99", 99), ("again", f"p{tested}", 98), ("twin", "p97", 96)])
    save("isic-dermoscopy-fresh", [("unseen", "q1", 96)])  # the same picture as "twin", in a later test set
    after = sides(["isic-dermoscopy", "isic-dermoscopy-more", "isic-dermoscopy-fresh"])

    assert {name: after[name] for name in before} == before
    assert after["new.jpg"] == "train" and after["again.jpg"] == "leaked" and after["twin.jpg"] == "leaked"
    assert after["unseen.jpg"] == "outside"


def test_letterbox_keeps_the_shape():
    boxed = np.asarray(letterbox(Image.new("L", (100, 50), 255), 64, Image.Resampling.NEAREST))
    assert boxed.shape == (64, 64)
    assert boxed[:16].max() == 0 and boxed[16:48].min() == 255


def test_prepare_reads_an_archive_without_unpacking_it(tmp_path, monkeypatch):
    monkeypatch.setattr("earlylight_ml.prepare.FREE_DISK_GB", 0)
    data = tmp_path / "raw"

    def add(archive, name, image):
        buffer = io.BytesIO()
        image.save(buffer, "PNG")
        archive.writestr(name, buffer.getvalue())

    (data / "busi").mkdir(parents=True)
    (data / "bus-bra").mkdir(parents=True)
    for folder in ("busi", "bus-bra"):
        (data / folder / "source.json").write_text("{}")
    with zipfile.ZipFile(data / "busi" / "busi.zip", "w") as archive:
        for i in range(1, 13):
            label = "benign" if i % 2 else "malignant"
            add(archive, f"Dataset_BUSI_with_GT/{label}/{label} ({i}).png", picture(i))
            add(
                archive,
                f"Dataset_BUSI_with_GT/{label}/{label} ({i})_mask.png",
                Image.new("L", (120, 90), 255),
            )
    with zipfile.ZipFile(data / "bus-bra" / "BUSBRA.zip", "w") as archive:
        lines = ["ID,Case,Histology,Pathology,BIRADS,Device"]
        for i in range(12):
            lines.append(f"bus_{i},{i // 2},x,{'benign' if (i // 2) % 2 else 'malignant'},4,d")
            add(archive, f"BUSBRA/Images/bus_{i}.png", picture(100 + i))
            add(archive, f"BUSBRA/Masks/mask_{i}.png", Image.new("L", (120, 90), 0))
        archive.writestr("BUSBRA/bus_data.csv", "\n".join(lines))

    loose = data / "bus-uclm" / "BUS-UCLM"
    (loose / "images").mkdir(parents=True)
    (loose / "masks").mkdir()
    (data / "bus-uclm" / "source.json").write_text("{}")
    for i, colour in enumerate([(255, 0, 0), (0, 255, 0), (0, 0, 0)]):
        picture(200 + i).save(loose / "images" / f"AAAA_00{i}.png")
        Image.new("RGB", (120, 90), colour).save(loose / "masks" / f"AAAA_00{i}.png")

    summary = prepare("breast", data, tmp_path / "work")

    assert summary["images"] == 27 and summary["groups"] == 19  # the Spanish patient is one group
    assert summary["counts"]["outside"] == {"malignant": 1, "benign": 1, "normal": 1}
    images = np.load(tmp_path / "work" / "breast" / "images.npy")
    masks = np.unpackbits(np.load(tmp_path / "work" / "breast" / "masks.npy"), axis=-1)
    assert images.shape == (27, 256, 256) and masks.shape == (27, 256, 256)
    assert [bool(m.any()) for m in masks[-3:]] == [True, True, False]  # red and green outlines both count
    assert not (data / "busi" / "Dataset_BUSI_with_GT").exists()
    with pytest.raises(FileNotFoundError, match="not downloaded"):
        (data / "busi" / "source.json").unlink()
        prepare("breast", data, tmp_path / "work")


def test_brisc_outlines_tumours_and_knows_that_no_tumour_has_none(tmp_path):
    with zipfile.ZipFile(tmp_path / "brisc.zip", "w") as archive:
        base = "brisc2025/classification_task/train"
        archive.writestr(f"{base}/glioma/brisc2025_train_00001_gl_ax_t1.jpg", b"")
        archive.writestr(f"{base}/no_tumor/brisc2025_train_00002_nt_co_t1.jpg", b"")
        archive.writestr(f"{base}/pituitary/brisc2025_train_00003_pi_sa_t1.jpg", b"")
        archive.writestr("brisc2025/segmentation_task/train/masks/brisc2025_train_00001_gl_ax_t1.png", b"")
    with zipfile.ZipFile(tmp_path / "brisc.zip") as archive:
        glioma, none, unknown = READERS["brisc"](archive)
    assert (len(glioma.masks), none.masks, unknown.masks) == (1, (), None)
    assert (none.label, none.extra["plane"]) == ("no_tumor", "co")


def test_pmram_reads_classes_and_knows_only_healthy_outlines(tmp_path):
    with zipfile.ZipFile(tmp_path / "raw.zip", "w") as archive:
        archive.writestr("Raw/512Glioma/glioma (1).jpg", b"")
        archive.writestr("Raw/512Normal/normal (1).jpg", b"")
    with zipfile.ZipFile(tmp_path / "raw.zip") as archive:
        glioma, healthy = READERS["pmram"](archive)
    assert (glioma.label, glioma.masks) == ("glioma", None)
    assert (healthy.label, healthy.masks) == ("no_tumor", ())


def test_two_laboratories_colon_tiles_share_one_set_of_answers(tmp_path):
    with zipfile.ZipFile(tmp_path / "tiles.zip", "w") as archive:
        base = "Kather_texture_2016_image_tiles_5000"
        for folder in ("01_TUMOR", "03_COMPLEX", "06_MUCOSA", "08_EMPTY"):
            archive.writestr(f"{base}/{folder}/1A_CRC-Prim-HE-07_002.tif_Row_1_Col_1.tif", b"")
        for name in ("MUS/MUS-TCGA-A.tif", "TUM/TUM-TCGA-B.tif", "BACK/BACK-TCGA-C.tif"):
            archive.writestr(f"CRC-VAL-HE-7K/{name}", b"")
    with zipfile.ZipFile(tmp_path / "tiles.zip") as archive:
        first = list(READERS["kather-2016"](archive))
        second = list(READERS["crc-val-7k"](archive, each=1))
    assert [(s.label, s.extra["tissue"]) for s in first] == [("tumor", "tumor"), ("no_tumor", "mucosa")]
    assert {s.patient for s in first} == {"kather:CRC-Prim-HE-07"}  # the slide, so tiles never split
    assert [(s.label, s.crop) for s in second] == [("no_tumor", 150), ("tumor", 150)]


def test_pap_smear_folders_become_what_happens_next(tmp_path):
    with zipfile.ZipFile(tmp_path / "smears.zip", "w") as archive:
        for folder in ("High squamous intra-epithelial lesion", "Squamous cell carcinoma", "Extra"):
            archive.writestr(f"{folder}/a (1).jpg", b"")
    with zipfile.ZipFile(tmp_path / "smears.zip") as archive:
        found = [s.label for s in READERS["lbc-cervix"](archive)]
    assert found == ["abnormal", "abnormal"]


def test_fields_of_one_smear_slide_are_one_patient(tmp_path):
    folder = "Low squamous intra-epithelial lesion"
    with zipfile.ZipFile(tmp_path / "smears.zip", "w") as archive:
        for name in ("LSIL_1 (1).jpg", "LSIL_1 (12).jpg", "lsil_2 (1).jpg", "NL_10_ (3).jpg"):
            archive.writestr(f"{folder}/{name}", b"")
    with zipfile.ZipFile(tmp_path / "smears.zip") as archive:
        slides = [s.patient.split(":")[-1] for s in READERS["lbc-cervix"](archive)]
    assert slides == ["lsil_1", "lsil_1", "nl_10", "lsil_2"]


def test_a_thyroid_box_becomes_the_answer_and_a_rough_outline(tmp_path):
    xml = """<annotation><owner><name>someone</name></owner><object><name>{}</name><pose>Unspecified</pose>
      <bndbox><xmin>2</xmin><ymin>3</ymin><xmax>6</xmax><ymax>5</ymax></bndbox></object></annotation>"""
    with zipfile.ZipFile(tmp_path / "nodules.zip", "w") as archive:
        archive.writestr("TN/Annotations/000001.xml", xml.format(0))
        archive.writestr("TN/Annotations/000002.xml", xml.format(1))
    with zipfile.ZipFile(tmp_path / "nodules.zip") as archive:
        first, second = READERS["tn5000"](archive)
        drawn = np.asarray(outline(archive, first, (8, 8))) > 0
    assert (first.label, second.label, second.image) == ("benign", "malignant", "TN/JPEGImages/000002.jpg")
    assert drawn.sum() == 8 and drawn[3:5, 2:6].all()


def test_measurement_marks_are_erased_and_lines_are_left():
    grey = np.full((120, 160), 60, dtype=np.uint8)
    for row, column in ((40, 40), (80, 100)):
        grey[row - 5 : row + 6, column - 1 : column + 1] = 230
        grey[row - 1 : row + 1, column - 5 : column + 6] = 230
    grey[30:41, 30:33] = 230  # the number beside a mark
    grey[:, 140:142] = 230  # a screen line, which has no ends
    grey[100:102, :] = 230
    cleared, count = erase_marks(Image.fromarray(grey))
    after = np.asarray(cleared)
    assert count == 2
    assert after[25:100, 25:120].max() == 60
    assert after[:, 140].min() == 230 and after[100].min() == 230


def test_mammograms_take_their_answer_from_the_published_sheet(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    sheet = book.active
    sheet.title = "all"
    sheet.append(["Image_name", "Patient_ID", "Type", "View", "Pathology Classification/ Follow up"])
    sheet.append(["P1_L_DM_CC", 1, "DM", "CC", "Malignant"])
    sheet.append(["P1_R_DM_CC", 1, "DM", "CC", "Normal"])
    sheet.append(["P1_L_CM_CC", 1, "CESM", "CC", "Malignant"])
    sheet.append(["P2_L_DM_CC", 2, "DM", "CC", "Benign"])  # no picture of it
    (tmp_path / "cdd-cesm-notes").mkdir()
    book.save(tmp_path / "cdd-cesm-notes" / "Radiology-manual-annotations.xlsx")
    (tmp_path / "cdd-cesm").mkdir()
    for name in ("P1_L_DM_CC", "P1_R_DM_CC", "P1_L_CM_CC"):
        (tmp_path / "cdd-cesm" / f"{name}.jpg").write_bytes(b"")
    with Folder(tmp_path / "cdd-cesm") as folder:
        found = list(READERS["cdd-cesm"](folder))
    assert [(s.patient, s.label) for s in found] == [("cdd-cesm:1", "malignant"), ("cdd-cesm:1", "benign")]


def test_a_second_thyroid_collection_is_labelled_by_its_folder(tmp_path):
    for folder in ("benign thyroid lesions", "papillary thyroid carcinoma"):
        (tmp_path / folder).mkdir()
        Image.new("L", (8, 8)).save(tmp_path / folder / "1.jpg")
    with Folder(tmp_path) as archive:
        assert [sample.label for sample in READERS["thyroid-ptc-us"](archive)] == ["benign", "malignant"]


def test_mammograms_are_cut_to_the_breast_before_they_are_resized(tmp_path, monkeypatch):
    monkeypatch.setattr("earlylight_ml.prepare.FREE_DISK_GB", 0)
    folder = tmp_path / "raw" / "mammogram-mastery"
    for k, kind in enumerate(["Cancer", "Non-Cancer"]):
        film = Image.new("L", (400, 400))
        film.paste(150 + k, (250, 100, 350, 300))  # a breast at one side of the film
        (folder / kind).mkdir(parents=True)
        film.save(folder / kind / f"{k}.jpg")
    (folder / "source.json").write_text("{}")
    prepare("mammogram", tmp_path / "raw", tmp_path / "work", datasets=["mammogram-mastery"])
    images = np.load(tmp_path / "work" / "mammogram" / "images.npy")
    size = json.loads((HERE / "tasks.json").read_text(encoding="utf-8"))["mammogram"]["size"]
    assert images.shape == (2, size, size)
    # cut to the breast, half as wide as tall: it fills the middle half of the square
    middle, side = images[0][:, int(0.4 * size) : int(0.6 * size)], images[0][:, : size // 5]
    assert middle.mean() > 100 and side.max() < 20


def test_mastery_mammograms_are_cancer_or_not_by_their_folder(tmp_path):
    for folder in ("Cancer", "Non-Cancer"):
        (tmp_path / "Original Dataset" / folder).mkdir(parents=True)
        Image.new("L", (8, 8)).save(tmp_path / "Original Dataset" / folder / "1.jpg")
    with Folder(tmp_path) as archive:
        assert [sample.label for sample in READERS["mammogram-mastery"](archive)] == ["malignant", "benign"]


def test_a_graded_smear_field_is_abnormal_when_any_of_its_cells_is(tmp_path):
    (tmp_path / "csv").mkdir()
    for number, grades in (("0001", ["Negative", "Negative"]), ("0002", ["Negative", "HSIL"])):
        lines = "\n".join(["cell_id,bethesda_system", *(f"{i},{grade}" for i, grade in enumerate(grades))])
        (tmp_path / "csv" / f"{number}.csv").write_text(lines, encoding="utf-8")
        Image.new("RGB", (8, 8)).save(tmp_path / f"{number} field (1).jpg")
    with Folder(tmp_path) as archive:
        assert [sample.label for sample in READERS["apcdata-cervix"](archive)] == ["normal", "abnormal"]


def test_the_polish_breast_set_takes_its_answers_from_the_spreadsheet_and_can_be_prepared_alone(tmp_path):
    openpyxl = pytest.importorskip("openpyxl")
    book = openpyxl.Workbook()
    columns = ["CaseID", "Image_filename", "Mask_tumor_filename", "BIRADS", "Verification", "Classification"]
    book.active.append([*columns, "Age", "Tissue_composition"])
    malignant = [1, "case001.png", "case001_tumor.png", "4a", "confirmed by biopsy", "malignant"]
    book.active.append([*malignant, 61, "heterogeneous: predominantly fat"])
    book.active.append([2, "case002.png", None, 1, "not applicable", "normal", "not available", "lactating"])
    book.save(tmp_path / "clinical.xlsx")
    for name in ("case001.png", "case001_tumor.png", "case002.png"):
        picture(1).save(tmp_path / name)
    with Folder(tmp_path) as archive:
        first, second = READERS["breast-lesions-usg"](archive)
    assert (first.label, first.masks, first.extra["birads"]) == ("malignant", ("case001_tumor.png",), "4a")
    assert (second.label, second.masks) == ("normal", ())
    assert (first.extra["age"], first.extra["tissue"]) == ("60 and over", "fat")
    assert (second.extra["age"], second.extra["tissue"]) == ("not recorded", "lactating")
    assert split(["malignant", "normal"], np.array([0, 1]), np.array([True, True])) == ["outside", "outside"]


def test_mouth_slides_are_carcinoma_or_not_and_benign_tumours_are_counted_apart(tmp_path):
    for folder in ("Class_0 Normal", "Class_1 Oral Squamous Cell Carcinoma", "Class_4 Pleomorphic Adenoma"):
        (tmp_path / folder).mkdir()
        picture(2).save(tmp_path / folder / "img001.jpg")
    with Folder(tmp_path) as archive:
        labels = [sample.label for sample in READERS["sinaiu-omp"](archive)]
    assert labels == ["other_tissue", "carcinoma", "benign_tumour"]


def test_orchid_fields_are_carcinoma_or_not_and_grouped_by_patient_sample(tmp_path):
    for place in ("normal/o-0-00-01", "osmf/o-1-00-02", "mdoscc/o-3-00-07"):
        folder = tmp_path / "pictures" / place
        folder.mkdir(parents=True)
        picture(2).save(folder / "train-a.jpg")
    with Folder(tmp_path) as archive:
        found = sorted((s.patient, s.label) for s in READERS["orchid"](archive))
    assert found == [
        ("orchid:o-0-00-01", "no_carcinoma"),
        ("orchid:o-1-00-02", "no_carcinoma"),
        ("orchid:o-3-00-07", "carcinoma"),
    ]
