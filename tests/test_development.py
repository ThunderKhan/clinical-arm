import pytest

from clinical_arm.development import evaluate, prediction


def run(raw):
    return dict(raw=raw, seconds=1)


def test_paired_metrics_keep_failed_calls_and_merge_duplicates():
    inputs = [dict(page=1, text="Age ≥ 18")]
    cases = {"a": dict(field="inclusion_criteria", truth=["Age ≥ 18"], inputs=inputs,
                       candidates=[], groups=[inputs, inputs, inputs])}
    answer = run('{"inclusion_criteria":["Age ≥ 18"]}')
    results = {"a": answer, "a/0": answer, "a/1": answer, "a/2": run("invalid")}
    metrics = evaluate({"v2": results, "v3": results}, results, cases)["v2"]
    assert metrics["lists"]["exact_accuracy"] == 1
    chunks = metrics["chunked_lists"]
    assert chunks["excerpts"]["tp"] == 1 and chunks["excerpts"]["fp"] == 0
    assert chunks["median_seconds"] == 3
    assert chunks["json_valid_per_call"] == pytest.approx(2/3)
    assert "secondary_endpoints" in metrics["untested_lists"]


def test_unsupported_and_missing_input():
    bad = run('{"primary_endpoints":["invented"]}')
    cases = {"a": dict(field="primary_endpoints", truth=["real"], inputs=[],
                       candidates=[], groups=[])}
    results = {"a": bad}
    scores = evaluate({"v2": results, "v3": results}, results, cases)["v3"]
    assert scores["overall"]["statuses"] == {"unsupported": 1}
    assert scores["chunked_lists"]["fn"] == 1
    assert scores["chunked_lists"]["json_valid_per_call"] is None


@pytest.mark.parametrize("runs", [{"v2": {}}, {"v2": {}, "v3": {"extra": {}}}])
def test_reject_missing_or_extra_results(runs):
    with pytest.raises(ValueError):
        evaluate(runs, {"a": ""}, {})


@pytest.mark.parametrize("elapsed", [-1, float("nan"), float("inf"), True])
def test_invalid_seconds(elapsed):
    with pytest.raises(ValueError):
        prediction(dict(raw="{}", seconds=elapsed), "phase", [], [])
