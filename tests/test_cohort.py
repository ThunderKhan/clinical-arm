from collections import Counter
from random import Random

import pytest

from clinical_arm.cohort import fingerprint, partition, related


def studies():
    return [dict(nct_id=f"NCT{i:08}", bucket=f"b{i % 10}") for i in range(100)]


def test_five_folds():
    rows = studies()
    pilots = {r["nct_id"] for r in rows[:10]}
    plan = partition(rows, pilots)
    Random(44).shuffle(rows)
    assert partition(rows, pilots) == plan
    test, dev = set(plan["test"]), set(plan["development"])
    assert len(dev) == 80 and len(test) == 20 and not dev & test
    assert set(Counter(r["bucket"] for r in rows if r["nct_id"] in test).values()) == {2}
    validations = []
    for fold in plan["folds"]:
        train, val = set(fold["train"]), set(fold["validation"])
        assert pilots <= train and not train & val
        assert train | val == dev and len(val) == 14 and len(train) == 66
        validations.extend(val)
    assert sorted(validations) == sorted(dev - pilots)


def test_invalid_partitions():
    rows = studies()
    for data, pilots in [(rows + [rows[0]], set()), (rows[:11], set()), (rows, {"missing"})]:
        with pytest.raises(ValueError):
            partition(data, pilots)


def test_screening():
    a = dict(nct_id="A", sha256="a", protocol="P", title=["a"], links=[], sketch=[1, 3])
    b = dict(nct_id="B", sha256="b", protocol="Q", title=["b"], links=[], sketch=[2, 4])
    assert not related(a, b)
    for key in ["nct_id", "sha256", "protocol", "title", "sketch"]:
        assert related(a, {**b, key: a[key]})
    assert related(a, dict(b, links=["A"]))
    assert related(dict(a, links=["B"]), b)


def test_similar_text():
    def study(i, suffix):
        record = {"protocolSection": {"identificationModule": {"nctId": str(i)}}}
        text = " ".join(map(str, range(2000))) + suffix
        return fingerprint(record, text, str(i))
    assert related(study(1, " abc"), study(2, " def")) == "similar sketch"


def test_passages_cover_all_assessment_fields():
    from clinical_arm.passages import passages
    from clinical_arm.schema import ASSIGNMENT_FIELDS
    out = passages(["Study title: Example", "Phase III study design. Study duration: 3 months."])
    assert set(out) == set(ASSIGNMENT_FIELDS) - {"nct_id"}
    assert out["phase"][0]["page"] == 2
    assert not out["therapeutic_area"]


def test_reference_assignment():
    import json
    from clinical_arm.config import DATA_DIR
    reference = json.loads((DATA_DIR / "cohort-v1.json").read_text(encoding="utf-8"))
    pilot = json.loads((DATA_DIR / "manifest.json").read_text(encoding="utf-8"))
    pilots = {r["nct_id"] for r in pilot["trials"]}
    rows = reference["studies"]
    assert len(rows) == len({r["sha256"] for r in rows}) == 100
    assert reference["split"] == partition(rows, pilots)


@pytest.mark.parametrize("fold,study", [(0, "NCT00000002"), (0, "NCT00000003"),
                                        (-1, "NCT00000001"), (1, "NCT00000001")])
def test_training_guard_before_io(tmp_path, fold, study):
    from clinical_arm.cohort import training_pages
    cohort = {"split": {"folds": [{"train": ["NCT00000001"], "validation": ["NCT00000002"]}],
                        "development": ["NCT00000001", "NCT00000002"], "test": ["NCT00000003"]}}
    with pytest.raises(ValueError):
        training_pages(cohort, fold, study, tmp_path)
