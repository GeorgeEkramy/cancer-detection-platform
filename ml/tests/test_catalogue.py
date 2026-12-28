from earlylight_ml.catalogue import catalogue


def test_a_hundred_different_types_in_ten_groups():
    types = catalogue()
    assert len({c.name.lower() for c in types}) == len(types) == 100
    assert len({c.group for c in types}) == 10


def test_names_that_are_often_benign_say_so():
    notes = {c.name: c.note for c in catalogue() if c.note}
    for name in ("Meningioma", "Ameloblastoma", "Malignant peripheral nerve sheath tumor"):
        assert "benign" in notes[name].lower()
