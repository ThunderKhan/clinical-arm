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


def test_continuation_requires_both_pages(monkeypatch):
    from clinical_arm import coverage
    import json
    field = "exclusion_criteria"
    first, second = "1. First exclusion", "2. Next exclusion"
    decision = spec(first)
    decision["continuation"] = [2, *spec(second)["span"][1:]]
    pages = [first, second]
    inputs = [dict(page=1, text=first)]
    monkeypatch.setattr(coverage, "model_input", lambda *a, **kw: inputs)
    row = dict(field=field, status="unreviewed")
    assert extra_row(row, decision, pages, {}, {})["status"] == "retrieval_miss"
    inputs.append(dict(page=2, text=second))
    result = extra_row(row, decision, pages, {}, {})
    assert json.loads(result["messages"][1]["content"])[field] == pages
    decision["continuation"] = spec(first)["span"]
    with pytest.raises(ValueError, match="continuation"):
        extra_row(row, decision, pages, {}, {})


def test_expanded_retrieval_preserves_pilot():
    from clinical_arm.batch import model_input
    field = "study_duration"
    pages = ["", "", "Trial duration will be approximately 43 months"]
    choices = {field: []}
    assert model_input(pages, choices, field) == []
    assert model_input(pages, choices, field, expanded=True)[0]["page"] == 3


def test_inclusion_does_not_repeat_long_pilot_context():
    from clinical_arm.batch import model_input
    field = "inclusion_criteria"
    pages = ["", "", "Inclusion criteria 1. " + "example " * 120]
    choices = {field: []}
    assert model_input(pages, choices, field, expanded=True) == model_input(pages, choices, field)


def test_derived_area_roundtrip():
    from clinical_arm.baseline import validate
    title = "Trial in Heart Failure"
    row = dict(field=AREA, status="unreviewed")
    choices = {AREA: []}
    result = extra_row(row, spec(title, value="Cardiology"), [title], choices,
                       {AREA: "Cardiology"})
    assert result["status"] == "derived_silver"
    text = result["messages"][1]["content"]
    inputs = [dict(page=1, text=title)]
    assert validate(text, AREA, inputs, [], expanded=True)[:2] == ("derived", "Cardiology")
    assert validate(text, AREA, [], [], expanded=True)[0] == "unsupported"
    assert validate(text, AREA, inputs, [])[0] == "invalid_shape"
    assert validate(text.replace("Cardiology", "fake"), AREA, inputs, [], expanded=True)[0] == "invalid_shape"


def test_derived_invisible_title_excluded():
    title = "Trial in Heart Failure"
    decision = spec(title, value="Cardiology")
    decision["span"][0] = 3
    result = extra_row(dict(field=AREA, status="missing_passage"), decision,
                       ["", "", title], {AREA: []}, {AREA: "Cardiology"})
    assert result["status"] == "retrieval_miss" and "messages" not in result
