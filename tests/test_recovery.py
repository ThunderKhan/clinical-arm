import pytest

from clinical_arm.recovery import refine
from clinical_arm.sections import sections


def recover(text, field="inclusion_criteria", status="incomplete_list", value="unknown"):
    raw = text.split("|")
    result = refine(field, raw, sections(raw, studio=True), status, value, [])
    for item in result[2]:
        assert item["snippet"] in " ".join(raw[item["page"] - 1].split())
    return result


def test_numbered_recovery_preserves_thresholds_and_pages():
    status, value, evidence = recover(
        "Summary|2.1 Criteria for inclusion\n1) BMI < 27.5.\n2) Age ≥ 18.\n2.2 Exclusion criteria")
    assert status == "source_list"
    assert value == ["1) BMI < 27.5.", "2) Age ≥ 18."]
    assert all(e["page"] == 2 for e in evidence)


@pytest.mark.parametrize("body", [
    "1. Age > 40\n3. Available", "1. Age > 40\n1. Available",
    "1. Age > 40\nexcept during screening\n2. Available",
    "1. Age > 40\n2. Contact a@example.org",
    "1. Age > 40\n2. Available|3. Extra criterion",
    "1. Age > 40\n2. Available\nOther notes",
])
def test_no_automatic_completion_on_uncertain_boundaries(body):
    assert recover("Inclusion criteria\n" + body + "\nStudy design") == ("incomplete_list", "unknown", [])


def test_no_completion_at_page_end_or_for_valid_answer():
    raw = "Exclusion criteria\n1. Recent surgery.\n2. Prior medication."
    assert recover(raw, "exclusion_criteria")[1] == "unknown"
    assert recover(raw + "\nStudy design", "exclusion_criteria", "matched", ["ok"])[0] == "matched"


def test_duration_scope():
    def duration(text):
        return recover(text, "study_duration", "unsupported")
    assert duration("Trial duration: 4 months")[0:2] == ("source_duration", ["4 months"])
    assert duration("Study duration\n6 weeks per subject, with weekly visits.")[0:2] == (
        "participant_duration", ["6 weeks per subject"])
    assert duration("Study duration\n6 weeks per subject, 9 months overall.")[0] == "ambiguous_duration"
    assert duration("Study duration\n6 weeks of treatment")[1] == "unknown"
    assert duration("Primary endpoint\nImprovement at 16 weeks")[1] == "unknown"


def test_population_qualifier_needs_positive_unique_support():
    def condition(words):
        return recover("Study population\n" + words, "indication", "matched", ["Pain"])
    assert condition("People with chronic pain.")[0:2] == ("population_quote", ["chronic pain"])
    for text in ("People without chronic pain.", "Those with chronic pain are excluded.",
                 "Adults with severe pain or with chronic pain.", "Pain intensity"):
        assert condition(text)[0] == "matched"
