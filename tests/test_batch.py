from hashlib import sha256

import pytest

from clinical_arm import batch


def span(page, quote):
    return [page, 0, len(quote), sha256(quote.encode()).hexdigest()[:16]]


@pytest.mark.parametrize("page,start,end", [(0,0,1), (1,-1,1), (1,0,2), (1,0,0), (True,0,1)])
def test_boundaries(page, start, end):
    with pytest.raises(ValueError):
        batch.verify(["a"], [page,start,end,""])


def test_changed_quote():
    with pytest.raises(ValueError, match="changed"):
        batch.verify(["b"], span(1,"a"))


def test_approval_and_unseen_answer():
    pages = ["title", "", "Bipolar Disorder"]
    labels = {"study_title":span(1,"title"), "indication":span(3,pages[2])}
    rows = batch.annotate("study", pages, labels, {"study_title"})
    fields = {r["field"]:r for r in rows}
    assert fields["study_title"]["status"] == "human_reviewed"
    assert fields["indication"]["status"] == "retrieval_miss"
    assert len(rows) == 13
    assert all("messages" not in r for r in rows)


def test_ambiguous_count(monkeypatch):
    quote = "Approximately 800 subjects will be enrolled in this study"
    choices = {batch.SIZE:[dict(page=1,snippet=quote,value=v) for v in (800,200)]}
    monkeypatch.setattr(batch,"passages",lambda pages:choices)
    row, = batch.annotate("study",[quote],{batch.SIZE:span(1,quote)},set())
    assert row["status"] == "conflict" and "messages" not in row


def test_visible_only():
    quote = "Bipolar Disorder"
    rows = batch.annotate("study",[quote+" me@example.com"],{"indication":span(1,quote)},set())
    silver, = [r for r in rows if "messages" in r]
    assert silver["status"] == "silver"
    assert "@" not in silver["messages"][0]["content"]
    assert quote in silver["messages"][1]["content"]


def test_long_section_visible_without_answer_offsets():
    field = "inclusion_criteria"
    quote = "1. Adults " + "with documented history " * 35 + "2. Consent required."
    pages = ["Cover", "", "Inclusion Criteria: " + quote + " Exclusion Criteria"]
    row = next(r for r in batch.annotate("study", pages, {field: [3, 20, 20 + len(quote), span(3, quote)[3]]}, set())
               if r["field"] == field)
    assert row["status"] == "silver"
    assert quote in row["messages"][0]["content"]


def test_section_windows_skip_contents_and_keep_stable_cap():
    pages = ["Primary endpoint ......." + " 10" * 40] + [
        "Primary endpoint: The outcome is " + str(i) * 70 for i in range(5)]
    assert [p for p, _ in batch.section_windows(pages, "primary_endpoints")] == [2, 3, 4]
    assert not batch.section_windows(pages, "study_title")
