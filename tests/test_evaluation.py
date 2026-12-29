import pytest
from clinical_arm.evaluation import check_reference, score


def test_wrong_answer_and_invalid_do_not_disappear():
    result = score([
        (["one"], dict(status="matched", value=["ONE"], seconds=1)),
        (["two"], dict(status="matched", value=["three"], seconds=2)),
        (["two"], dict(status="invalid_json", value="unknown", seconds=3)),
        ("unknown", dict(status="abstained", value="unknown", seconds=4)),
        ("unknown", dict(status="invalid_shape", value="unknown", seconds=5)),
    ])
    assert (result["tp"], result["fp"], result["fn"]) == (1, 1, 2)
    assert result["f1"] == .4
    assert result["json_valid"] == .8 and result["schema_valid"] == .6
    assert result["missing"] == 2 and result["correct_abstentions"] == 1


def test_no_positives():
    result = score([("unknown", dict(status="abstained", value="unknown", seconds=1))])
    assert result["f1"] is None


@pytest.mark.parametrize("page", [0, -1, 2, True])
def test_bad_page(page):
    with pytest.raises(ValueError):
        check_reference("objective", dict(value=["test"], evidence=[
            dict(page=page, snippet="test")]), ["test"])


def test_reference():
    check_reference("study_title", dict(value=["test"], evidence=[
        dict(page=1, snippet="test")]), ["a test"])
    check_reference("phase", dict(value="unknown", evidence=[]), ["a test"])
    with pytest.raises(ValueError):
        check_reference("phase", dict(value=None, evidence=[]), ["a test"])


def test_blind_workflow(tmp_path, monkeypatch):
    import json
    import sys
    from pathlib import Path
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import step17_evaluate as ev
    monkeypatch.setattr(ev, "ROOT", tmp_path)
    monkeypatch.setattr(ev, "PIN", tmp_path / "pin.json")
    (tmp_path / "evaluation-excerpts.json").write_text("{}")
    (tmp_path / "evaluation-title-spans.json").write_text("{}")
    monkeypatch.setattr(ev, "extract_pdf", lambda p: dict(error=None, page_texts=["Protocol Title: Example Original"]))
    monkeypatch.setattr(ev, "reference_pages", lambda study, pages: ["Protocol Title: Example Corrected"])
    (tmp_path / "pdf").mkdir()
    (tmp_path / "pdf" / "demo.pdf").write_bytes(b"example")
    cohort = json.dumps([dict(nct_id="demo", sha256=ev.digest(b"example"))])
    for f in ("pin.json", "lock.json"):
        (tmp_path / f).write_text(cohort)
    monkeypatch.setattr(sys, "argv", ["eval"])
    ev.main()
    refs = tmp_path / "references.json"
    answers = ev.read(refs)
    assert len(answers) == 13
    monkeypatch.setattr(sys, "argv", ["eval", "--freeze"])
    with pytest.raises(ValueError, match="Check reference"):
        ev.main()
    for ref in answers.values():
        ref["value"] = "unknown"
    answers["demo/study_title"] = dict(value=["Example"], evidence=[dict(page=1, snippet="Example")])
    refs.write_text(json.dumps(answers))
    ev.main()
    prompts = ev.read(tmp_path / "prompts.json")
    assert "Original" in prompts["demo/study_title"] and "Corrected" not in prompts["demo/study_title"]
    compile("".join(ev.read(tmp_path / "Compare.ipynb")["cells"][1]["source"]), "eval", "exec")
    results = {k: dict(raw=json.dumps({k.split("/")[1]: v["value"]}), seconds=1)
               for k, v in answers.items()}
    path = tmp_path / "report.json"
    path.write_text(json.dumps(dict(inputs=ev.read(tmp_path / "frozen.json")["inputs"],
        revision=ev.REVISION, runs=dict(base=results, v1=results, v2=results))))
    monkeypatch.setattr(sys, "argv", ["eval", "--score", str(path)])
    ev.main()
    assert ev.read(tmp_path / "metrics.json")["base"]["overall"]["f1"] == 1
    refs.write_text(json.dumps({k: dict(value="unknown", evidence=[]) for k in answers}))
    with pytest.raises(ValueError, match="Frozen"):
        ev.main()


def test_review_scalar_and_excerpt(tmp_path, monkeypatch):
    import sys
    from pathlib import Path
    import json
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import step17_evaluate as ev
    monkeypatch.setattr(ev, "PIN", tmp_path / "pin.json")
    span = [1, 0, 8, ev.digest(b"Trial 40")]
    (tmp_path / "evaluation-title-spans.json").write_text(json.dumps({"demo": span}))
    (tmp_path / "evaluation-excerpts.json").write_text(json.dumps({
        "demo/estimated_sample_size": span + [40],
        "demo/therapeutic_area": span + ["Oncology"]}))
    result = ev.review_suggestions({"demo": ["Trial 40"]})
    assert result["demo/study_title"]["value"] == ["Trial 40"]
    assert result["demo/estimated_sample_size"]["value"] == 40
    assert result["demo/therapeutic_area"]["value"] == "Oncology"
    assert ev.review_suggestions({"demo": ["Trial 41"]}) == {}


def test_multi_page_review_requires_every_span(tmp_path, monkeypatch):
    import sys
    from pathlib import Path
    import json
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import step17_evaluate as ev
    monkeypatch.setattr(ev, "PIN", tmp_path / "pin.json")
    (tmp_path / "evaluation-title-spans.json").write_text("{}")
    key = "demo/inclusion_criteria"
    spans = [[1, 0, 3, ev.digest(b"one")], [2, 0, 3, ev.digest(b"two")]]
    (tmp_path / "evaluation-excerpts.json").write_text(json.dumps({key: spans}))
    assert ev.review_suggestions({"demo": ["one", "two"]})[key]["value"] == ["one", "two"]
    assert not ev.review_suggestions({"demo": ["one", "bad"]})
    assert not ev.review_suggestions({"demo": ["one"]})


@pytest.mark.parametrize("count,over", [(256, False), (257, True)])
def test_reference_limits(monkeypatch, count, over):
    import sys
    from pathlib import Path
    from types import SimpleNamespace
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import step17_evaluate as ev
    tokenizer = SimpleNamespace(encode=lambda raw, add_special_tokens: SimpleNamespace(ids=range(count)))
    refs = {"a": {"value": ["missing"]}, "b": {"value": None}}
    context = {"a": ("study_title", [{"page": 1, "text": "Other"}], [])}
    assert ev.reference_limits(refs, context, tokenizer) == {
        "a": dict(reference_tokens=count, over_budget=over, replay_status="unsupported")}


def test_review_guidance_stays_within_pinned_studies():
    from pathlib import Path
    import json
    from clinical_arm.passages import PATTERNS
    data = Path(__file__).resolve().parents[1] / "data"
    def load(name):
        return json.loads((data / name).read_text(encoding="utf8"))
    studies = {row["nct_id"] for row in load("evaluation-v1.json")}
    keys = {s + "/" + f for s in studies for f in PATTERNS}
    notes = load("evaluation-review-notes.json")
    suggestions = set(load("evaluation-excerpts.json"))
    suggestions.update(s + "/study_title" for s in load("evaluation-title-spans.json"))
    assert suggestions | set(notes) == keys
    for pages, text in notes.values():
        assert pages and all(type(p) is int and p > 0 for p in pages)
        assert text.strip()


def test_reference_transcription_is_separate_and_fails_closed(monkeypatch):
    import sys
    from pathlib import Path
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    import step17_evaluate as ev
    raw = ["A \uf0b3 10 and 109/L"]
    edits = [[2, 3, "≥"], [11, 14, "10⁹"]]
    patch = {"sha256": ev.digest(raw[0].encode()), "edits": edits}
    monkeypatch.setattr(ev, "read", lambda path: {"trial": {"1": patch}})
    assert ev.reference_pages("trial", raw) == ["A ≥ 10 and 10⁹/L"]
    assert raw == ["A \uf0b3 10 and 109/L"]
    assert ev.reference_pages("other", raw) == raw
    with pytest.raises(ValueError, match="text changed"):
        ev.reference_pages("trial", ["altered"])
    edits[1][0] = 2
    with pytest.raises(ValueError, match="offsets"):
        ev.reference_pages("trial", raw)
