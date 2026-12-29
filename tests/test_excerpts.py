import pytest

from clinical_arm.evaluation import excerpt_score


def matched(items):
    return dict(status="matched", value=items)


def test_partial_list_credit():
    truth = [f"Criterion {i}" for i in range(10)]
    result = excerpt_score([(truth, matched(truth[:-1]))])
    assert result["precision"] == 1 and result["recall"] == .9
    assert result["f1"] == pytest.approx(18/19)


def test_duplicates_and_cross_study_matches():
    result = excerpt_score([(["A", "B"], matched([" a ", "A"])),
                            (["A"], matched(["B"]))])
    assert (result["tp"], result["fp"], result["fn"]) == (1, 2, 2)


@pytest.mark.parametrize("wrong", ["Age > 18", "Age ≥ 19", "Age ≥ 18 months", "Age"])
def test_incomplete_or_changed_threshold(wrong):
    assert excerpt_score([(["Age ≥ 18"], matched([wrong]))])["f1"] == 0


@pytest.mark.parametrize("status", ["invalid_json", "invalid_shape", "unsupported", "abstained"])
def test_failed_outputs_still_count(status):
    result = excerpt_score([(["A", "B"], dict(status=status))])
    assert result["fn"] == 2 and result["f1"] == 0 and result["precision"] is None


def test_unknown_and_unanswered():
    rows = [("unknown", dict(status="abstained"))]
    assert excerpt_score(rows)["f1"] is None
    assert excerpt_score(rows + [("unknown", matched(["A"]))])["fp"] == 1
