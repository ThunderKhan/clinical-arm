"""Synthetic layouts only. The tests require no PDF downloads or model weights."""
from types import SimpleNamespace

import pytest

from clinical_arm import baseline, protocol

EMPTY = dict(status="invalid_json", value="unknown", evidence=[])


def test_title_wrap_and_history_preserve_source_numbers():
    raw = ["Clinical Protocol\nA STUDY OF SLEEP\nIN HEALTHY ADULTS\nCompound: ABC",
           "Document History\nStudy design\nThis is an open-label study.",
           "2. Study Design\nThis is a randomized, double-blind trial of sleep.\n3. Methods"]
    pages = protocol.retrieval_pages(raw)
    assert pages[1] == "" and raw[1]
    assert protocol.cover_title(raw[0]) == "A STUDY OF SLEEP IN HEALTHY ADULTS"
    assert protocol.blocks(pages)["study_design"].start == 3


@pytest.mark.parametrize("text", [
    "Study Title: A study of water\nStudy Title: A study of wind",
    "Clinical Protocol\nDOCUMENT HISTORY\nNew title",
    "Trial Title: Contact team@example.org",
    "Study Title: Important trial ......... 2",
])
def test_unsafe_or_ambiguous_title(text):
    assert protocol.cover_title(text) is None


def test_hierarchical_headings_and_wrapped_bullets():
    pages = ["2.1. Objectives\n2.1.1. Primary\n• Assess sleep.\n• Measure fatigue.\n"
             "2.1.2. Secondary\n• Compare groups.\n2.2. Endpoints\n2.2.1. Primary\n"
             "• Change in sleep\nat week 4.",
             "Protocol V1\nPage 2\n2.2.2. Secondary\n• Mean step count.\n3. Study design"]
    index = protocol.blocks(pages)
    assert len(protocol.complete_items(index["objective"])) == 2
    assert protocol.complete_items(index["primary_endpoints"]) == [
        dict(page=1, snippet="• Change in sleep at week 4.")]
    assert protocol.complete_items(index["secondary_endpoints"]) == [
        dict(page=2, snippet="• Mean step count.")]


def test_list_wrap_and_page_citations():
    raw = ["3.1 Inclusion criteria\nMust meet all of the following:\n1) Age ≥ 21 years\nat screening.",
           "Protocol draft\nPage 2 of 8\n2) Able to walk.\n3.2 Exclusion criteria"]
    result = protocol.resolve("inclusion_criteria", protocol.blocks(raw), None, EMPTY)
    assert result["value"] == ["1) Age ≥ 21 years at screening.", "2) Able to walk."]
    assert [e["page"] for e in result["evidence"]] == [1, 2]


@pytest.mark.parametrize("body", [
    "1. First.\n3. Third.", "1. First.\n1. Again.", "1. First.\na) Exception.",
    "1. First.\n2. Second.\nOther notes.", "1. Email a@example.org.",
    "1. One\n|continued.", "1. Age \ufffd 60.", "1. First.\n2. Second:",
    "1. Test.\n2. Result.\n||", "Only if one of the following:\n1. First.",
])
def test_no_false_completion(body):
    raw = ("Exclusion criteria\n" + body + "\nStudy design").split("|")
    block = protocol.blocks(raw)["exclusion_criteria"]
    assert not protocol.complete_items(block)


def test_unbounded_list_does_not_pass_partial_model_answer():
    index = protocol.blocks(["Inclusion criteria\n1. First.\n2. Second."])
    partial = protocol.answer("matched", [dict(page=1, snippet="1. First.")])
    assert protocol.resolve("inclusion_criteria", index, None, partial)["value"] == "unknown"


def test_design_duration_requires_design_scope():
    for sentence, expected in [
        ("This is a 12-week, open-label study of activity.", ["12-week"]),
        ("This is an open-label study with a 6-week follow-up.", "unknown"),
        ("This is a 6-week treatment period within a randomized trial.", "unknown"),
        ("This was a previous 2-week open-label study.", "unknown"),
    ]:
        index = protocol.blocks(["Study design\n" + sentence + "\nMethods"])
        assert protocol.resolve("study_duration", index, None, EMPTY)["value"] == expected


def test_repair_does_not_bypass_quote_or_schema_validation():
    key = "objective"
    def check(raw):
        return baseline.validate(raw, key, [{"page": 1, "text": "Measure change."}], [])
    assert protocol.repair('\x60\x60\x60json\n{"objective":"Measure change."}\n\x60\x60\x60',
                           key, "invalid_json", check)[0] == "matched"
    assert protocol.repair('{"objective":"Invented."}', key, "invalid_shape", check)[0] == "unsupported"
    for raw in ('{"objective":"A","objective":"B"}', '{"objective":', 'text {"objective":"A"}'):
        assert protocol.repair(raw, key, "invalid_json", check) is None


def test_studio_inference_preserves_raw_output_and_source_numbers():
    torch = pytest.importorskip("torch")
    class Tokenizer:
        def apply_chat_template(self, messages, **kwargs):
            assert "Dropped change" not in messages[0]["content"]
            return torch.ones((1, 2), dtype=torch.long)

        def decode(self, *args, **kwargs):
            return '{"secondary_endpoints":['

    model = SimpleNamespace(config=SimpleNamespace(max_position_embeddings=1024),
                            generate=lambda tokens, **kwargs: tokens)
    pages = ["Document History\nDropped change", "Secondary endpoints\n• Daily count.\nStudy design"]
    key = "secondary_endpoints"
    item = baseline.infer(pages, [key], Tokenizer(), model, 64, expanded=True, studio=True)[key]
    assert item["raw"] == '{"secondary_endpoints":['
    assert item["status"] == "section_items"
    assert item["evidence"] == [dict(page=2, snippet="• Daily count.")]


def test_unlabeled_title_and_split_markers():
    title = "A RANDOMIZED STUDY OF\nWALKING AND SLEEP"
    assert protocol.cover_title(title + "\nSponsor: Example") == title.replace("\n", " ")
    raw = ["Primary outcomes\n•\nScore at week 4.\n•\nDaily steps.\nSecondary outcomes"]
    assert len(protocol.complete_items(protocol.blocks(raw)["primary_endpoints"])) == 2


def test_unknown_symbol_in_threshold_needs_review():
    block = protocol.blocks(["Inclusion criteria\n1. Age \uf0b3 18.\nExclusion criteria"])["inclusion_criteria"]
    assert not protocol.complete_items(block)


def test_amendment_snippet_cannot_be_returned():
    bad = protocol.answer("matched", [dict(page=2, snippet="A new outcome was added here.")])
    assert protocol.resolve("secondary_endpoints", {}, None, bad)["value"] == "unknown"


def test_review_candidates_remain_separate_from_machine_values():
    from fastapi.testclient import TestClient
    from clinical_arm.server import create_app
    text = "Inclusion criteria\n1. Age \uf0b3 18.\n2. Can walk.\nExclusion criteria"
    result = protocol.resolve("inclusion_criteria", protocol.blocks([text]), None, EMPTY)
    assert result["status"] == "check_source_symbols"
    assert result["value"] == "unknown"
    with TestClient(create_app(None, None)) as client:
        data = client.post("/source", files={"file": ("sample.txt", text.encode())}).json()
    assert data["encoding_warning_pages"] == [1]
    assert len(data["suggestions"]["inclusion_criteria"]) == 2


def test_phase_split_and_conflicts():
    from clinical_arm.explicit import recover
    from clinical_arm.server import detail
    pages = ["Protocol number: X\nPhase:\n  4\nSponsor: Example", "Phase IV"]
    item = recover("phase", pages, EMPTY)
    assert item["status"] == "source_phase"
    assert item["value"] == ["Phase: 4"]
    assert detail(item, [" ".join(p.split()) for p in pages])["evidence"][0]["page"] == 1
    for bad in (pages + ["Phase: II"], ["Phase:", "4"], ["Phase:\n4 patients"],
                ["Previous Phase:\n4"], ["Phase:\n5"]):
        assert recover("phase", bad, EMPTY) == EMPTY


def test_symbol_decode_only_with_matching_font_and_aligned_page():
    from clinical_arm.server import decode_symbols, text_quality
    def page(font):
        spans = [dict(font="Arial", text="Age "), dict(font=font, text="\uf0b3"),
                 dict(font="Arial", text=" 18"), dict(font=font, text="\uf0a3 70")]
        return SimpleNamespace(get_text=lambda *a, **kw: dict(blocks=[dict(lines=[dict(spans=spans)])]))
    raw = "Age \uf0b3 18\n\uf0a3 70\n"
    decoded = decode_symbols(page("ABCDEF+SymbolMT"), raw)
    assert decoded == "Age ≥ 18\n≤ 70\n"
    assert decode_symbols(page("Symbol"), raw) == decoded
    assert decode_symbols(page("Wingdings"), raw) == raw
    assert decode_symbols(page("Symbol"), raw + "x") == raw + "x"
    assert text_quality([decoded, raw]) == {"encoding_warning_pages": [2]}


def test_area_singleton_keeps_vocabulary_and_evidence_checks():
    from clinical_arm.guards import guard
    import json
    field = "therapeutic_area"
    inputs = [dict(page=1, text="Study of asthma and pain")]
    def check(raw):
        return baseline.validate(raw, field, inputs, [], expanded=True)
    for area, quote, status in [
        ("Respiratory Medicine", "asthma", "derived"),
        ("Respiratory Medicine", "COPD", "unsupported"),
        ("Neurology", "pain", "unconfirmed_area"),
        ("Pain Management", "pain", "invalid_shape"),
    ]:
        raw = json.dumps({field: [area], "evidence": [quote]})
        repaired = protocol.repair(raw, field, "invalid_shape", check)
        assert guard(field, inputs, False, [], *repaired)[0] == status


def test_cover_metadata_boundaries():
    title = "A STUDY OF A NEW ACTIVITY PROGRAM"
    for page in (title+"\nDRUG NAME:\nExample", "Study Title: "+title+"\nInstitution/Site: Campus",
                 "Study Title: "+title+" Document (Approval/Update) Date: 2025"):
        assert protocol.cover_title(page) == title


def test_preamble_and_cover_are_not_answers():
    for key, text in [("exclusion_criteria", "Any patient meeting the exclusion criteria listed below is excluded."),
                      ("secondary_endpoints", "Study Title: Study of exercise")]:
        item = protocol.answer("matched", [dict(page=1, snippet=text)])
        assert protocol.resolve(key, {}, None, item)["value"] == "unknown"


def test_total_enrollment_label_scope():
    from clinical_arm.source_checks import enrollment
    label = "Total planned sample size: 125 participants"
    assert enrollment([label], EMPTY)["value"] == 125
    for suffix in (" per arm", "\nper site", "\nTotal enrollment: 100", " to 150"):
        assert enrollment([label + suffix], EMPTY)["value"] == "unknown"
    assert enrollment(["Screening 72 people to complete 24 volunteers."], EMPTY)["value"] == "unknown"


def test_title_performance_measure_is_not_a_diagnosis():
    item = protocol.answer("matched", [dict(page=1, snippet="Memory Performance")])
    assert protocol.resolve("indication", {}, "Sleep and Memory Performance", item)["value"] == "unknown"
