import pytest

from clinical_arm.chunks import pack, prompt_bytes

FIELD = "inclusion_criteria"


def split(raw, limit):
    spans = [dict(page=i, start=0, end=len(" ".join(page.split())))
             for i, page in enumerate(raw, 1)]
    return pack(FIELD, raw, [], spans, limit)


def size(text):
    return prompt_bytes(FIELD, [dict(page=1, text=text)])


@pytest.mark.parametrize("marker", ["2.", "b)", "(2)", "•", "▪", "●"])
def test_thresholds_remain_whole(marker):
    first = "1. HbA1c ≥ 6.5% and ≤ 8.0%"
    second = marker + " BMI < 30 kg/m²"
    raw = [first.replace("≥ ", "≥\n") + "\n" + second]
    limit = max(size(first), size(second))
    groups, overflow = split(raw, limit)
    assert not overflow
    assert groups == [[dict(page=1, text=t)] for t in (first, second)]
    assert all(prompt_bytes(FIELD, group) <= limit for group in groups)


def test_exact_byte_boundary_and_unmarked_overflow():
    text = 'A "quoted" threshold ≥ 20.5 mg per day'
    assert split([text], size(text)) == ([[dict(page=1, text=text)]], [])
    assert split([text], size(text) - 1) == ([], [dict(page=1, text=text)])


def test_overflow_preserves_both_neighbours():
    middle = "2. " + "long " * 100 + "≥ 20"
    groups, overflow = split(["1. first\n" + middle + "\n3. last"], size("1. first"))
    assert overflow == [dict(page=1, text=middle)]
    assert [p["text"] for g in groups for p in g] == ["1. first", "3. last"]


def test_multi_page_and_contact_mask():
    pages = ["1. Age ≥", "18 years. test@example.org"]
    result = split(pages, 3072)
    assert result == ([[dict(page=1, text="1. Age ≥"),
                        dict(page=2, text="18 years. [contact]")]], [])
    assert result == split(pages, 3072)


def test_duplicate_and_partial_span():
    original = [dict(page=1, text="visible")]
    spans = [dict(page=i, start=2, end=9) for i in (1, 2)]
    groups, overflow = pack(FIELD, ["a visible end"] * 2, original, spans)
    assert groups == [original, [dict(page=2, text="visible")]]
    assert not overflow


@pytest.mark.parametrize("page,start,end", [(0, 0, 1), (2, 0, 1), (1, 0, 4), (1, 1, 1)])
def test_invalid_spans(page, start, end):
    with pytest.raises(ValueError):
        pack(FIELD, ["abc"], [], [dict(page=page, start=start, end=end)])


def test_move_page_tail_to_next_group_if_continuation_fits():
    parts = [dict(page=2, text="a" * 100), dict(page=2, text="age ≥"),
             dict(page=3, text="18 years")]
    limit = prompt_bytes(FIELD, parts[:2])
    groups, overflow = pack(FIELD, [], parts, [], limit)
    assert groups == [parts[:1], parts[1:]]
    assert not overflow
