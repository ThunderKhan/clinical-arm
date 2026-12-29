from pathlib import Path
import sys
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import step27_oracle as oracle


def test_context_keeps_page_order_and_merges_overlaps():
    pages = ["0123456789", "AB", "0123456789abcde"]
    ev = [dict(page=3, snippet="cd"), dict(page=1, snippet="567"),
          dict(page=2, snippet="AB"), dict(page=1, snippet="23"),
          dict(page=3, snippet="1")]
    assert oracle.windows(pages, ev, 1) == [
        dict(page=1, text="12345678"), dict(page=2, text="AB"),
        dict(page=3, text="012"), dict(page=3, text="bcde")]


def test_quote_must_be_on_reviewed_page():
    with pytest.raises(ValueError):
        oracle.windows(["abc", "def"], [dict(page=2, snippet="abc")], 180)


def test_swapped_successes_and_capped_failures_are_counted():
    correct = dict(status="matched", value=["OK"], capped=False)
    wrong = dict(status="matched", value=["No"], capped=False)
    invalid = dict(status="invalid_json", value="unknown", capped=True)
    rows = [dict(truth=["ok"], original=correct, quotes=invalid),
            dict(truth=["ok"], original=wrong, quotes=correct)]
    r = oracle.paired(rows, "quotes")
    assert r["gained"] == r["lost"] == r["capped"] == 1
    assert r["original"]["fp"] == 1 and r["reviewed"]["fp"] == 0
    assert r["reviewed"]["fn"] == r["reviewed"]["tp"] == 1


@pytest.mark.parametrize("raw,expected", [
    ('{"estimated_sample_size": 50}', True),
    ('{"estimated_sample_size": "50"}', False),
    ('{"estimated_sample_size": 51, "estimated_sample_size": 50}', False),
    ('{"estimated_sample_size": 50, "misc": 4}', False),
    ('{"estimated_sample_size": 50', False),
])
def test_count_diagnostic_is_strict(raw, expected):
    row = dict(field="estimated_sample_size", truth=50, normal=dict(raw=raw))
    assert oracle.raw_count_matches(row, "normal") == expected
