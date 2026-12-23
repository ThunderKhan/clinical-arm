import json
import pytest
from clinical_arm import review


@pytest.mark.parametrize("page,quote,value", [
    (2, "100 subjects", 100), (1, "101 subjects", 101),
    (1, "", 100), (1, "100 subjects", 10),
])
def test_invalid_evidence(page, quote, value):
    with pytest.raises(ValueError):
        review.export_row("NCT00000001", "estimated_sample_size",
                          {"value": value, "evidence": [{"page": page, "snippet": quote}]},
                          {1: "Sample size 100 subjects"})


def test_review_roundtrip(tmp_path, monkeypatch):
    study = "NCT00000001"
    (tmp_path / "manifest.json").write_text(json.dumps({"trials": [{"nct_id": study}]}))
    pdf = tmp_path / "protocols" / f"{study}.pdf"
    pdf.parent.mkdir()
    pdf.write_bytes(b"fixture")
    monkeypatch.setattr(review, "extract_pdf", lambda path: {
        "page_texts": ["Study objective: Test feasibility.", "Planned enrollment: 100"],
        "text_based": True, "error": None})
    assert review.run(tmp_path) == {"pending": 6}
    root = tmp_path / "review"
    output = root / "approved.jsonl"
    assert not output.read_bytes()
    path = root / f"{study}.review.json"
    form = json.loads(path.read_text())
    form["fields"]["objective"] = {"status": "approved", "evidence": [
        {"page": 1, "snippet": "Test feasibility."}]}
    form["fields"]["estimated_sample_size"] = {"status": "approved", "value": 100,
        "evidence": [{"page": 2, "snippet": "Planned enrollment: 100"}]}
    form["fields"]["primary_endpoints"]["status"] = "absent"
    path.write_text(json.dumps(form))
    for _ in range(2):
        assert review.run(tmp_path) == {"pending": 3, "approved": 2, "absent": 1}
        rows = [json.loads(line) for line in output.read_text().splitlines()]
        assert [row["output"] for row in rows] == [
            {"objective": ["Test feasibility."]}, {"estimated_sample_size": 100}]
    pdf.write_bytes(b"replacement")
    with pytest.raises(ValueError, match="stale"):
        review.run(tmp_path)
    assert not output.exists()
