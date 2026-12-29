import json
import pytest

from clinical_arm.annotation import hint, context
from clinical_arm.ranking import SIZE
from clinical_arm import dataset


def test_contacts_and_personnel():
    text = "Phone: 555-123-4567 me@example.org Protocol Title: Trial X Study Personnel Doctor A"
    row = dict(input=[dict(page=1, text=text)], evidence=[dict(page=1, snippet="Trial X")])
    result = context(row)[0]["text"]
    assert "Protocol Title: Trial X" in result
    assert not any(word in result for word in ("555", "@", "Doctor A"))
    row["evidence"][0]["snippet"] = "me@example.org"
    with pytest.raises(ValueError, match="contact"):
        context(row)


def test_hint_types():
    a, b = dict(value=100), dict(value=200)
    assert hint(SIZE, [a, b], None) == ("conflict", None)
    assert hint(SIZE, [a], None) == ("check_total", 100)
    assert hint("objective", [], None) == ("missing", None)
    assert hint("objective", [a], None) == ("passage_only", None)
    assert hint("primary_endpoints", [a], a) == ("partial_item", a)
    assert hint("study_title", [a], a) == ("title_match", a)


def test_review_save_and_resume(tmp_path, monkeypatch):
    import runpy
    from pathlib import Path
    review = runpy.run_path(str(Path(__file__).parents[1]/"scripts/step10_review.py"))["review"]
    study = "NCT00000001"
    out = tmp_path/"expanded/fold-0"
    out.mkdir(parents=True)
    row = dict(study_id=study, fold=0, sha256="pdf")
    cohort = dict(studies=[dict(nct_id=study, sha256="pdf")], split=dict(
        development=[study], test=[], folds=[dict(train=[study], validation=[])]))
    (tmp_path/"cohort-v1.json").write_text(json.dumps(cohort))
    (out/"quality.json").write_text('{"review_types": {}}')
    path = out/f"{study}.review.json"
    path.write_text(json.dumps(dict(row, fields={"phase":dict(status="pending", evidence=[])})))
    (out/"queue.jsonl").write_text(json.dumps(dict(row, field="phase", tier="passage_only",
        suggestion=None, candidates=[dict(page=1, snippet="Phase II")])))
    monkeypatch.setitem(review.__globals__, "training_pages", lambda *args: ["Trial Phase II"])
    answers = iter(["1 Phase IIX", "", "1 Phase II", "", "y"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    review(tmp_path, 0, "phase")
    assert dataset.read(path)["fields"]["phase"]["status"] == "approved"
    review(tmp_path, 0, "phase")
