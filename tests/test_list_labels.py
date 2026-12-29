from hashlib import sha256
import json

import pytest

from clinical_arm.list_labels import build, example, FIELDS

STUDY = "NCT12345678"
FIELD = "inclusion_criteria"
TEXT = "1. Age ≥18 2. BMI <30 3. Other"
SPEC = dict(study_id=STUDY, field=FIELD, page=2, sha256=sha256(TEXT.encode()).hexdigest(),
            spans=[[3, 10], [14, 21]])
CHUNKS = [[dict(page=2, text=TEXT)]]


def test_exact_operator_and_scope():
    row = example(SPEC, CHUNKS)
    assert row["scope"] == "first_two" and row["status"] == "partial_silver"
    assert "3. Other" in row["messages"][0]["content"]
    assert json.loads(row["messages"][1]["content"]) == {FIELD: ["Age ≥18", "BMI <30"]}
    assert all(e["page"] == 2 for e in row["evidence"])


@pytest.mark.parametrize("change", [dict(page=1), dict(sha256="bad"), dict(spans=[]),
                                    dict(spans=[[3, 10], [9, 21]]),
                                    dict(spans=[[3, 10], [14, 100]])])
def test_invalid_sources(change):
    with pytest.raises(ValueError):
        example(SPEC | change, CHUNKS)


def test_study_guards_and_review_priority():
    lock = dict(studies=[dict(nct_id=STUDY, sha256="abc")],
                split=dict(development=[STUDY], test=["NCT87654321"],
                           folds=[dict(train=[STUDY], validation=[])]))
    rows = [dict(study_id=STUDY, field=f, sha256="abc", chunks=CHUNKS) for f in FIELDS]
    audit = {(STUDY, FIELD): dict(status="human_reviewed")}
    assert build(lock, rows, audit, [SPEC]) == []
    audit[STUDY, FIELD]["status"] = "unreviewed"
    assert build(lock, rows, audit, [SPEC]) == [example(SPEC, CHUNKS)]
    for invalid in (rows[:-1], rows + rows, rows + [rows[0] | dict(study_id="NCT87654321")]):
        with pytest.raises(ValueError):
            build(lock, invalid, audit, [SPEC])
    with pytest.raises(ValueError):
        build(lock, rows, audit, [SPEC, SPEC])
