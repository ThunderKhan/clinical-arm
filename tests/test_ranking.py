import pytest
from clinical_arm.ranking import rank, SIZE

phrase = "Adults must be able to give informed consent"


@pytest.mark.parametrize("label", [phrase + ":", "Adults", "unknown", None])
def test_no_fragment(label):
    assert rank("inclusion_criteria", [{"page": 1, "snippet": phrase + ":"}], label)[3] is None


def test_order_and_exact_span():
    choices = [{"page": 1, "snippet": "Consent"}, {"page": 2, "snippet": phrase + "."}]
    level, _, ranked, item = rank("inclusion_criteria", choices, phrase)
    assert ranked[0]["page"] == 2 and level == "low"
    assert item == {"page": 2, "snippet": phrase}


def test_enrollment():
    candidates = [{"value": 25}]
    assert rank(SIZE, candidates, {"type": "Actual", "count": 25})[0] == "high"
    estimated = {"type": "Estimated", "count": 25}
    assert rank(SIZE, candidates, estimated)[0] == "normal"
    assert rank(SIZE, candidates + [{"value": 50}], estimated)[0] == "high"
    assert rank(SIZE, [], estimated)[0] == "high"
