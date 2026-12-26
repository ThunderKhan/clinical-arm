from hashlib import sha256
import pytest
from clinical_arm.coverage import AREA, SIZE, extra_row


def spec(text, **values):
    return dict(span=[1, 0, len(text), sha256(text.encode()).hexdigest()[:16]], **values)


def test_category_stays_separate():
    text = "Dialysis"
    row = dict(field=AREA, status="unreviewed")
    result = extra_row(row, spec(text, value="Nephrology"), [text], {}, {AREA:"Other"})
    assert result["status"] == "derived_review"
    assert "messages" not in result


def test_preserve_decisions():
    row = dict(field=SIZE, status="human_reviewed")
    assert extra_row(row, {}, [], {}, {}) == row
    with pytest.raises(ValueError):
        extra_row(dict(row, status="silver"), {}, [], {}, {})


def test_conflict_requires_reason_and_checks_registry():
    text = "A total of 100 subjects will be enrolled"
    row = dict(field=SIZE, status="conflict")
    choices = {SIZE:[dict(value=n, page=1, snippet=text) for n in (100, 50)]}
    decision = spec(text, value=100)
    with pytest.raises(ValueError, match="explain"):
        extra_row(row, decision, [text], choices, {})
    decision["reason"] = "50 per group"
    for kind, expected in [("Actual", "silver"), ("Estimated", "registry_conflict")]:
        registry = {SIZE:dict(count=90, type=kind)}
        result = extra_row(row, decision, [text], choices, registry)
        assert result["status"] == expected
        assert ("messages" in result) == (kind == "Actual")


def test_cross_page_context():
    from clinical_arm.coverage import review_windows
    result = review_windows(["Primary endpoint ..... 2", "Primary endpoint", "continuation"], "primary_endpoints")
    assert [x["page"] for x in result[0]] == [2, 3]
    assert result[0][1]["snippet"] == "continuation"
