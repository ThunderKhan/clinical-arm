import pytest
from clinical_arm.explicit import recover

EMPTY = dict(value="unknown", status="unsupported", evidence=[])


@pytest.mark.parametrize("field, sentence, expected", [
    ("phase", "Clinical Phase: II", ["Clinical Phase: II"]),
    ("phase", "Phase II/III", ["Phase II/III"]),
    ("estimated_sample_size", "The study plans to enroll 1,500 participants.", 1500),
    ("estimated_sample_size", "A total of 90 subjects will be randomized.", 90),
    ("estimated_sample_size", "200 subjects (100 per arm)", 200),
])
def test_recover(field, sentence, expected):
    result = recover(field, ["Title", sentence], EMPTY)
    assert result["value"] == expected
    assert result["evidence"][0]["page"] == 2
    assert result["evidence"][0]["snippet"] in sentence
    assert recover(field, ["Phase I"], result) is result


@pytest.mark.parametrize("text", [
    "The study will enroll 50 participants per arm.",
    "The study will enroll 50 patients. The trial will enroll 75 patients.",
    "A total of 100 subjects were enrolled.",
    "The study will enroll 20 subjects at each site.",
    "The study will enroll 20.5 subjects.",
    "The previous study will enroll 5 patients.",
    "Target enrollment: 25 patients per cohort.",
])
def test_refuse_local_or_ambiguous_counts(text):
    assert recover("estimated_sample_size", [text], EMPTY) is EMPTY


def test_no_inference_from_phase_mentions():
    assert recover("phase", ["Previous phase II trial"], EMPTY) is EMPTY
    assert recover("phase", ["Phase III", "Phase I"], EMPTY) is EMPTY
    assert recover("phase", [""] * 5 + ["Phase II"], EMPTY) is EMPTY


def test_review_source():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient
    from clinical_arm.server import create_app
    with TestClient(create_app(None, None)) as client:
        assert client.post("/source", files={"file": ("a.txt", b"a  b\nc")}).json() == {"pages":["a b c"]}
        assert client.post("/source", files={"file": ("a.pdf", b"bad")}).status_code == 422
