import json
import sys
from contextlib import nullcontext
from types import SimpleNamespace

import pytest

from clinical_arm.baseline import infer, validate
from clinical_arm.guards import area_supported, guard, incomplete, select_inputs
from clinical_arm.sections import sections


def check(raw, field, value):
    pages = [" ".join(p.split()) for p in raw]
    original = [dict(page=i, text=p) for i, p in enumerate(pages, 1)]
    inputs, focused, opposite = select_inputs(field, pages, sections(raw, studio=True), original)
    row = validate(json.dumps({field: value}), field, inputs, [], expanded=True)
    return guard(field, inputs, focused, opposite, *row)


def test_wrapped_number_does_not_swallow_next_heading():
    raw = ["4.1 Primary efficacy endpoint\nScore at month\n18.\n4.2 Secondary outcomes\n"
           "1. Weight change at month 18.\n2. Waist circumference.\nSample size\n80"]
    assert check(raw, "primary_endpoints", ["Score at month 18."])[0] == "matched"
    assert check(raw, "secondary_endpoints", ["Score at month 18."])[1] == "unknown"
    assert check(raw, "primary_endpoints", ["Waist circumference."])[1] == "unknown"
    assert check(raw, "secondary_endpoints", ["Weight change at month 18."])[0] == "incomplete_list"
    assert check(raw, "secondary_endpoints", ["Weight change at month 18.", "Waist circumference."])[0] == "matched"


def test_no_secondary_heading():
    raw = ["Primary outcome measures:\nTime to recovery."]
    assert check(raw, "secondary_endpoints", ["Time to recovery."]) == ("wrong_section", "unknown", [])


def test_list_across_pages_preserves_thresholds():
    raw = ["Criteria for exclusion\n1) Age < 18 years.\n2) BMI ≥ 30.", "3) More than 2 prior trials.\nStudy Design"]
    items = ["Age < 18 years.", "BMI ≥ 30.", "More than 2 prior trials."]
    assert check(raw, "exclusion_criteria", items[:2]) == ("incomplete_list", "unknown", [])
    assert check(raw, "exclusion_criteria", items)[2][-1]["page"] == 2
    assert check(raw, "exclusion_criteria", ["BMI > 30."])[1] == "unknown"


@pytest.mark.parametrize("field,quote,ok", [
    ("phase", "CLINICAL STUDIES", False),
    ("phase", "Phase IIIb", True),
    ("phase", "Phase 10", False),
    ("phase", "Phase 1/2", True),
    ("study_design", "Clinical trial protocol", False),
    ("study_design", "Randomised double-blind trial", True),
    ("study_duration", "12 weeks per participant", True),
    ("study_duration", "Annual study", False),
])
def test_guard_without_headings(field, quote, ok):
    assert (check([quote], field, [quote])[0] == "matched") == ok


def test_short_sections_and_inline_values():
    raw = ["Study phase: II\nTrial design\nCrossover\nTrial duration: 6 months\nStudy procedures"]
    for f, q in [("phase", "II"), ("study_design", "Crossover"), ("study_duration", "6 months")]:
        assert check(raw, f, [q])[0] == "matched"
    assert check(raw, "study_design", ["Trial design"])[1] == "unknown"


def test_area_needs_unambiguous_support():
    assert area_supported("Respiratory Medicine", "Exercise and asthma symptoms")
    assert not area_supported("Respiratory Medicine", "Exercise and sleep")
    assert not area_supported("Respiratory Medicine", "Asthma and diabetes")
    assert area_supported("Nephrology", "Trial of kidney dialysis")


def test_long_sections_keep_prior_context():
    raw = ["Exclusion criteria\n" + "item " * 1300]
    old = [dict(page=1, text="Original window")]
    assert select_inputs("exclusion_criteria", raw, sections(raw, studio=True), old) == (old, False, [])


def test_studio_generation_uses_focused_prompt_and_streams_checked_result(monkeypatch):
    # Exercise the actual inference loop while replacing only tensor operations and generation.
    fake = SimpleNamespace(inference_mode=nullcontext, ones_like=lambda t: t)
    monkeypatch.setitem(sys.modules, "torch", fake)
    prompts = []
    def tokenize(messages, **kwargs):
        prompts.append(messages[0]["content"])
        return SimpleNamespace(shape=(1, 10))
    class Output:
        def __getitem__(self, key):
            return [1]
    model = SimpleNamespace(config=SimpleNamespace(max_position_embeddings=4096),
                            generate=lambda *a, **kw: Output())
    tokenizer = SimpleNamespace(apply_chat_template=tokenize,
                                decode=lambda *a, **kw: '{"secondary_endpoints":["Pain score."]}')
    raw = ["Primary endpoint\nPain score.\nSecondary endpoint\nWalking speed."]
    emitted = {}
    row = infer(raw, ["secondary_endpoints"], tokenizer, model, 256, expanded=True,
                studio=True, on_field=emitted.__setitem__)
    assert row == emitted
    assert "Walking speed." in prompts[0] and "Pain score." not in prompts[0]
    assert row["secondary_endpoints"]["value"] == "unknown"
    infer(raw, ["secondary_endpoints"], tokenizer, model, 256, expanded=True)
    assert "Pain score." in prompts[1]


def test_timepoints_are_not_list_numbers():
    text = "Change at week 1. Repeat at week 2. Review at week 3."
    assert not incomplete([{"text": text}], ["Change at week 1."])


def test_page_footer_does_not_cut_numbered_continuation():
    raw = ["Inclusion criteria\n1. Signed consent.\nPage 1 of 2",
           "2. Age ≥ 21.\nExclusion criteria\nPregnancy."]
    assert check(raw, "inclusion_criteria", ["Signed consent."])[0] == "incomplete_list"
    assert check(raw, "inclusion_criteria", ["Signed consent.", "Age ≥ 21."])[0] == "matched"
