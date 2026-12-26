import pytest
from clinical_arm.baseline import validate
from clinical_arm.batch import request

PAGES = [dict(page=3, text="The planned enrollment is 120. Phase II")]


@pytest.mark.parametrize("raw,status", [
    ('{"phase":["Phase II"]}', "matched"),
    ('{"phase":"unknown"}', "abstained"),
    ('{"phase":["Phase III"]}', "unsupported"),
    ('{"phase":["Phase II","Phase III"]}', "unsupported"),
    ('{"phase":"Phase II"}', "invalid_shape"),
    ('{"phase":[""]}', "invalid_shape"),
    ('{"phase":[]}', "invalid_shape"),
    ('{"phase":["Phase II"],"x":1}', "invalid_shape"),
    ('{"phase":null,"phase":["Phase II"]}', "invalid_json"),
    ('{"phase":', "invalid_json"),
])
def test_text(raw, status):
    actual, value, evidence = validate(raw, "phase", PAGES, [])
    assert actual == status
    if status == "matched":
        assert evidence == [dict(page=3, snippet="Phase II")]
    else:
        assert value == "unknown" and not evidence


def test_count():
    field = "estimated_sample_size"
    raw = '{"estimated_sample_size":120}'
    hit = dict(value=120, page=3, snippet="planned enrollment is 120")
    assert validate(raw, field, PAGES, [hit])[1] == 120
    assert validate(raw, field, PAGES, [hit, dict(hit, value=60)])[1] == "unknown"
    assert validate(raw, field, [], [hit])[1] == "unknown"
    assert validate(raw.replace("120", "true"), field, PAGES, [hit])[1] == "unknown"


def test_prompt_contract():
    assert '{"phase": ["exact excerpt"]}' in request("phase", [])
    assert '{"phase": "unknown"}' in request("phase", [])
    assert request("phase", []).endswith("[]")


def test_buffered_rejects_incomplete_checkpoint(tmp_path):
    from clinical_arm.baseline import checked_weights

    path = tmp_path / "model.safetensors"
    path.write_bytes(b"partial")
    with pytest.raises(ValueError, match="pinned checkpoint"):
        checked_weights(path)
