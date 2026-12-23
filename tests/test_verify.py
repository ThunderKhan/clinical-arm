import pytest

from clinical_arm.verify import screen, verify_pair


@pytest.mark.parametrize("trial,actual,passage", [
    ("NCT05696444", 144, "Will enroll up to 141 subjects."),
    ("NCT05433584", 794, "Sample size of approximately 780 participants."),
    ("NCT02112526", 21, "ABC subgroup (N=29) versus GCB (N=20)."),
    ("NCT03044249", 81, "100 patients will be enrolled to obtain 80 evaluable patients."),
])
def test_actual_is_never_planned(trial, actual, passage):
    pair = {"nct_id": trial, "estimated_sample_size": {"count": actual, "type": "Actual"}}
    report = verify_pair(pair, [passage], passage)
    finding = next(f for f in report["fields"] if f["field"] == "estimated_sample_size")
    assert finding["status"] == "unsupported"
    assert report["registry_candidates"] == pair


@pytest.mark.parametrize("text,status", [
    ("Planned enrollment: 100", "supported"),
    ("Sample size of 101 patients", "discrepancy"),
    ("Will enroll 100 per arm", "not_found"),
    ("Sample size 100. Target enrollment 120.", "partial"),
    ("Previous study sample size 100", "not_found"),
    ("100 evaluable subjects", "not_found"),
])
def test_counts(text, status):
    label = {"count": 100, "type": "Estimated"}
    assert screen("estimated_sample_size", label, [(1, text)])["status"] == status


def test_phase_and_page():
    result = screen("phase", "Phase 2", [(1, "Previous Phase I trial"),
                                         (2, "Study design: Phase II study")])
    assert result["status"] == "supported"
    assert result["evidence"][0]["page"] == 2
    assert screen("phase", "Not Applicable (Observational)", [])["status"] == "not_applicable"


def test_sections_do_not_mix():
    pages = [(3, "Inclusion criteria: Adults. Exclusion criteria: Severe renal disease.")]
    assert screen("inclusion_criteria", "Severe renal disease", pages)["status"] == "unsupported"
    assert screen("exclusion_criteria", "Severe renal disease", pages)["status"] == "supported"


def test_design_negation():
    assert screen("study_design", {"allocation": "Randomized"},
                  [(1, "Non-randomized trial")])["status"] == "not_found"
