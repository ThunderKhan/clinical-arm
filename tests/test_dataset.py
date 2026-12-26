import json
from hashlib import sha256

import pytest

from clinical_arm import dataset as ds


@pytest.fixture
def case(tmp_path, monkeypatch):
    study = "NCT00000001"
    root = tmp_path / "expanded"
    root.mkdir()
    records = tmp_path / "records"
    records.mkdir()
    raw = {"protocolSection": {"identificationModule": {"nctId": study}}}
    (records / f"{study}.json").write_text(json.dumps(raw))
    row = dict(nct_id=study, sha256="pdf", record_sha256=sha256(json.dumps(raw).encode()).hexdigest())
    (root / f"{study}.stats.json").write_text(json.dumps(row))
    split = dict(test=[], development=[study], folds=[dict(train=[study], validation=[])])
    for path in (root / "cohort.json", tmp_path / "cohort-v1.json"):
        path.write_text(json.dumps(dict(studies=[row], split=split)))
    quote = "Planned enrollment 120 or 150 patients"
    monkeypatch.setattr(ds, "training_pages", lambda *args: [quote + " across sites"])
    monkeypatch.setattr(ds, "passages", lambda texts: {ds.SIZE: [
        dict(page=1, snippet=quote, start=0, end=len(quote), value=n) for n in (120, 150)]})
    out = root / "fold-0"
    return tmp_path, out, out / f"{study}.review.json", quote


def test_review_roundtrip(case):
    data, out, path, quote = case
    report = ds.build(data, 0)
    assert report["pending"] == 1 and report["approved"] == 0
    assert (out / "train.jsonl").read_bytes() == b""
    form = ds.read(path)
    decision = form["fields"][ds.SIZE]
    decision.update(status="approved", evidence=[dict(page=1, snippet=quote)], value=120)
    path.write_text(json.dumps(form))
    with pytest.raises(ValueError, match="explain"):
        ds.build(data, 0)
    decision["reason"] = "Confirmed in the protocol amendment"
    path.write_text(json.dumps(form))
    assert ds.build(data, 0)["approved"] == 1
    result = (out / "train.jsonl").read_bytes()
    messages = json.loads(result)["messages"]
    assert "across sites" in messages[0]["content"]
    assert json.loads(messages[1]["content"]) == {ds.SIZE: 120}
    ds.build(data, 0)
    assert result == (out / "train.jsonl").read_bytes()
    decision["evidence"][0]["snippet"] = "invented 120"
    path.write_text(json.dumps(form))
    with pytest.raises(ValueError, match="quote absent"):
        ds.build(data, 0)
    assert not (out / "train.jsonl").exists()


def test_split_drift(case):
    data, *_ = case
    path = data / "expanded/cohort.json"
    cohort = ds.read(path)
    cohort["split"]["test"].append("NCT00000001")
    path.write_text(json.dumps(cohort))
    with pytest.raises(ValueError, match="pinned"):
        ds.build(data, 0)


def test_stale_form(case):
    data, _, path, _ = case
    ds.build(data, 0)
    form = ds.read(path)
    form["sha256"] = "different"
    path.write_text(json.dumps(form))
    with pytest.raises(ValueError, match="stale review"):
        ds.build(data, 0)


def test_title_review_requires_consent(case, monkeypatch):
    data, out, path, quote = case
    ds.build(data, 0)
    form = ds.read(path)
    form["fields"]["study_title"] = dict(status="pending", evidence=[])
    path.write_text(json.dumps(form))
    row = dict(study_id=form["study_id"], sha256="pdf", fold=0, field="study_title",
               evidence=[dict(page=1, snippet=quote)])
    (out / "silver.jsonl").write_text(json.dumps(row))
    answers = iter(["", "y"])
    monkeypatch.setattr("builtins.input", lambda prompt: next(answers))
    ds.review_titles(data, 0)
    assert ds.read(path) == form
    ds.review_titles(data, 0)
    assert ds.read(path)["fields"]["study_title"]["status"] == "approved"
    ds.review_titles(data, 0)
    row["study_id"] = "NCT00000002"
    (out / "silver.jsonl").write_text(json.dumps(row))
    with pytest.raises(ValueError, match="out-of-fold"):
        ds.review_titles(data, 0)
