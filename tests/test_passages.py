import pytest

from clinical_arm import ranking, review
from clinical_arm.passages import passages, score, is_toc
from clinical_arm.verify import planned_counts, screen


SAMPLE_TEXT = (
    "The planned enrollment is 120 participants across 12 sites. "
    "Sample size was calculated assuming 10% dropout."
)


def test_contents_not_evidence():
    result = passages(["Table of contents: Study duration .... 12",
                       "Study duration: 24 weeks."])
    assert result["study_duration"][0]["page"] == 2
    assert {item["page"] for item in result["study_duration"]} == {2}


def test_late_numeric_evidence():
    result = passages(["Study duration: unspecified."] * 4 +
                      ["Study duration: 24 weeks."])
    assert result["study_duration"][0]["page"] == 5


def test_specialty_candidate():
    result = passages(["This oncology study investigates a new treatment."])
    assert result["therapeutic_area"][0]["page"] == 1


def test_deterministic_and_bounded():
    pages = ["Study duration: 24 weeks."] * 8
    result = passages(pages)
    assert result == passages(pages)
    for candidates in result.values():
        assert len(candidates) <= 3
        for item in candidates:
            assert item["snippet"] in " ".join(pages[item["page"] - 1].split())


def test_empty_document():
    result = passages([""])
    assert set(result) == {
        "study_title", "phase", "study_design", "indication",
        "therapeutic_area", "study_duration", "objective",
        "inclusion_criteria", "exclusion_criteria", "primary_endpoints",
        "secondary_endpoints", "estimated_sample_size",
        "target_patient_population",
    }
    assert all(candidates == [] for candidates in result.values())


def test_overlap_metric_boundaries_and_adjacent_spans():
    from clinical_arm.passages import overlap_ratio

    first = {"page": 1, "start": 0, "end": 100}
    assert overlap_ratio(first, {"page": 1, "start": 0, "end": 100}) == 1.0
    assert overlap_ratio(first, {"page": 1, "start": 25, "end": 75}) == 1.0
    assert overlap_ratio(first, {"page": 1, "start": 70, "end": 170}) == 0.3
    assert overlap_ratio(first, {"page": 1, "start": 50, "end": 150}) == 0.5
    assert overlap_ratio(first, {"page": 1, "start": 71, "end": 171}) == 0.29
    assert overlap_ratio(first, {"page": 1, "start": 100, "end": 200}) == 0.0
    assert overlap_ratio(first, {"page": 2, "start": 0, "end": 100}) == 0.0


def test_distinct_indications_survive_context_overlap():
    from clinical_arm.passages import overlap_ratio

    page = ("patients with migraine " + "filler " * 50 +
            "patients with epilepsy " + "filler " * 80)
    first = page.index("patients with migraine")
    second = page.index("patients with epilepsy")
    raw_a = {"page": 1, "start": max(0, first - 70),
             "end": first + len("patients with migraine") + 480}
    raw_b = {"page": 1, "start": max(0, second - 70),
             "end": second + len("patients with epilepsy") + 480}
    # The context windows overlap, but the matched anchors are distinct
    # clinical facts, so both must survive deduplication.
    assert 0.3 <= overlap_ratio(raw_a, raw_b) < 0.5
    result = passages([page])["indication"]
    assert len(result) == 2
    snippets = [item["snippet"] for item in result]
    assert any("patients with migraine" in snippet for snippet in snippets)
    assert any("patients with epilepsy" in snippet for snippet in snippets)


def test_adjacent_distinct_evidence_preserved():
    page = ("Inclusion Criteria: Adults aged 18 years or older. " +
            "clinical detail " * 45 +
            "Inclusion Criteria: Written informed consent required.")
    result = passages([page])["inclusion_criteria"]
    assert len(result) == 2
    snippets = [item["snippet"] for item in result]
    assert any("Adults aged 18" in snippet for snippet in snippets)
    assert any("Written informed consent" in snippet for snippet in snippets)
    spans = sorted((item["start"], item["end"]) for item in result)
    assert spans[0][1] <= spans[1][0]


def test_low_overlap_distinct_windows_below_threshold_preserved():
    from clinical_arm.passages import overlap_ratio

    page = ("patients with migraine " + "padding " * 54 +
            "patients with epilepsy. " + "padding " * 80)
    result = passages([page])["indication"]
    assert len(result) == 2
    assert overlap_ratio(result[0], result[1]) < 0.3


def test_contained_and_duplicate_spans_collapse():
    page = ("Study objective: Evaluate safety and tolerability. " +
            "Additional clinical detail. " * 25)
    result = passages([page])["objective"]
    assert len(result) == 1
    assert result[0]["snippet"].startswith("Study objective:")
    for item in result:
        assert page[item["start"]:item["end"]] == item["snippet"]


def test_dedup_prefers_higher_score_span():
    page = ("Previous study report. Study objective: Evaluate safety. " +
            "Additional detail. " * 20)
    result = passages([page])["objective"]
    assert len(result) == 1
    assert result[0]["snippet"].startswith("Study objective:")
    assert "Previous study" not in result[0]["snippet"]
    assert result[0]["score"] == 6


def test_cap_is_applied_after_overlap_dedup():
    crowded = "patients with migraine. " * 8 + "padding detail " * 25
    pages = [
        crowded,
        "patients with asthma. " + "padding detail " * 10,
        "patients with epilepsy. " + "padding detail " * 10,
        "patients with diabetes. " + "padding detail " * 10,
    ]
    result = passages(pages)["indication"]
    assert len(result) == 3
    assert [item["page"] for item in result] == [1, 2, 3]


def test_normalized_span_offsets_and_trimming():
    page = "  \n Study\t duration:\n24   weeks.  \n"
    original = [page]
    item = passages(original)["study_duration"][0]
    normalized = " ".join(page.split())
    assert normalized == "Study duration: 24 weeks."
    assert item["snippet"] == normalized
    assert (item["start"], item["end"]) == (0, len(normalized))
    assert original == [page]


def test_every_candidate_has_valid_source_span():
    pages = [
        "Protocol title: Example Study. Phase II randomized study design for patients with migraine.",
        "Study duration: 24 weeks. Study objective: Evaluate safety. Inclusion criteria: "
        "Adults aged 18 years or older and willing to consent.",
        "Exclusion criteria: Severe renal disease. Primary endpoint: Change in seizure frequency. "
        "Secondary endpoints: Quality of life and overall survival.",
        "Sample size: 120 participants. Target population: Adults with migraine. "
        "Therapeutic area: Neurology.",
    ]
    result = passages(pages)
    seen = 0
    for candidates in result.values():
        for item in candidates:
            text = " ".join(pages[item["page"] - 1].split())
            assert type(item["page"]) is int and 1 <= item["page"] <= len(pages)
            assert type(item["start"]) is int and type(item["end"]) is int
            assert 0 <= item["start"] < item["end"] <= len(text)
            assert text[item["start"]:item["end"]] == item["snippet"]
            seen += 1
    assert seen >= 5


def test_score_has_no_toc_penalty():
    from clinical_arm.passages import is_toc

    plain = "Study duration: 24 weeks follow-up visits for all participants"
    ellipsis = "Study duration: 24 weeks ... follow-up visits for all participants"
    assert len(plain) >= 60 and len(ellipsis) >= 60
    assert is_toc("Table of contents: Study duration .... 12")
    assert not is_toc(ellipsis)
    assert score("study_duration", ellipsis) == score("study_duration", plain)


def test_incidental_contents_like_text_is_evidence():
    pages = [
        "Study duration: 24 weeks ... follow-up per protocol.",
        "Study duration: 24 weeks. The table of contents is described separately.",
        "STUDY DURATION 24 WEEKS",
    ]
    result = passages(pages)["study_duration"]
    assert {item["page"] for item in result} == {1, 2, 3}


def test_numbered_contents_entries_not_evidence():
    from clinical_arm.passages import is_toc

    assert is_toc("2.6. SAMPLE SIZE 22 2.7. SCREENING")
    assert is_toc("SAMPLE SIZE 22 2.7")
    assert not is_toc("STUDY DURATION 24 WEEKS")
    assert not is_toc("2.1 Study duration: 24 weeks.")
    assert not is_toc("Study duration: 24 weeks ... 12 visits")
    assert not passages(["2.6. SAMPLE SIZE 22 2.7. SCREENING"])["estimated_sample_size"]


def test_numbered_section_evidence_is_not_toc():
    page = "2.1 Study duration: 24 weeks."
    result = passages([page])["study_duration"]
    assert len(result) == 1
    assert result[0]["snippet"] == "2.1 Study duration: 24 weeks."
    assert page[result[0]["start"]:result[0]["end"]] == result[0]["snippet"]


def test_is_toc_preserves_numbered_body_headings():
    assert not is_toc("2.1 STUDY DURATION 24 WEEKS")
    assert not is_toc("2.1 STUDY DURATION 24 WEEKS AND FOLLOW-UP")
    assert not is_toc("2.1 PLANNED ENROLLMENT 120 PATIENTS")
    assert is_toc("2.6. SAMPLE SIZE 22 2.7. SCREENING")
    assert is_toc("SAMPLE SIZE 22 2.7")
    assert is_toc("Table of contents: Study duration .... 12")


def test_numbered_body_heading_is_evidence():
    result = passages(["2.1 STUDY DURATION 24 WEEKS"])["study_duration"]
    assert len(result) == 1
    assert result[0]["snippet"] == "2.1 STUDY DURATION 24 WEEKS"


def test_dotless_contents_entries_are_rejected():
    page = ("Rationale for a phase Ib/II study 40 2. STUDY OBJECTIVES 40 "
            "2.1 Primary objectives 40 2.2 Secondary objectives 41")
    assert is_toc(page)
    assert passages([page])["study_duration"] == []


@pytest.mark.parametrize("text,values", [
    ("A sample size of 120 participants was calculated based on previous study results.", [120]),
    ("The planned enrollment is 120 participants, consistent with prior trials.", [120]),
    ("The study will enroll 120 patients in the expansion cohort.", [120]),
    ("Planned enrollment: 120 participants (actual enrollment 100).", [120]),
    ("The study will enroll 120 patients to evaluate the actual effect of treatment.", [120]),
    ("Sample size of 120 participants was selected based on published literature.", [120]),
    ("A sample size of 120 participants was calculated using prior data.", [120]),
    ("The study will enroll 120 patients, and previous data support this.", [120]),
])
def test_sample_size_exclusion_terms_must_qualify_the_count(text, values):
    assert [item["value"] for item in passages([text])["estimated_sample_size"]] == values


@pytest.mark.parametrize("text", [
    "The study will enroll 120 patients in the treatment arm and 60 patients in the control arm.",
    "The treatment arm will enroll 120 patients.",
    "The study will enroll 120 patients in Arm A.",
    "The control group will enroll 60 participants.",
    "The study will enroll 120 patients in the treatment group.",
])
def test_arm_or_group_scoped_counts_are_not_study_totals(text):
    assert passages([text])["estimated_sample_size"] == []
    assert list(planned_counts([(1, " ".join(text.split()))])) == []


def test_sample_size_planned_total_survives_dropout_and_sites():
    result = passages([SAMPLE_TEXT])["estimated_sample_size"]
    assert len(result) == 1
    item = result[0]
    assert type(item["value"]) is int and item["value"] == 120
    assert item["page"] == 1
    assert SAMPLE_TEXT[item["start"]:item["end"]] == item["snippet"]
    assert "120 participants" in item["snippet"]
    assert "12 sites" in item["snippet"]
    assert "10%" not in item["snippet"] and "dropout" not in item["snippet"]


def test_generic_sample_size_regex_cannot_displace_parsed_candidate():
    text = ("Planned enrollment: 120 participants. "
            "Sample size was calculated assuming 10% dropout.")
    result = passages([text])["estimated_sample_size"]
    assert [item["value"] for item in result] == [120]
    assert all(type(item["value"]) is int for item in result)


def test_sample_size_candidates_always_have_integer_values():
    pages = [
        "Sample size will be determined by power analysis.",
        SAMPLE_TEXT,
        "The study will enroll 2 treatment groups.",
        "SAMPLE SIZE 22 2.7",
    ]
    result = passages(pages)["estimated_sample_size"]
    assert [item["page"] for item in result] == [2]
    assert all(type(item["value"]) is int and item["value"] > 0 for item in result)


def test_multiple_planned_totals_keep_both_candidates():
    text = "Planned sample size: 100 participants. Target enrollment: 120 participants."
    result = passages([text])["estimated_sample_size"]
    assert [item["value"] for item in result] == [100, 120]


@pytest.mark.parametrize("text,values", [
    ("Planned enrollment: 100 participants.", [100]),
    ("The study will enroll 120 patients across 12 sites.", [120]),
    ("120 patients will be enrolled.", [120]),
    ("A sample size of 100 participants will provide 90% power.", [100]),
    ("Planned enrollment: 120 participants, assuming 10% dropout.", [120]),
    ("Sample size of 120 participants was calculated assuming 10% dropout.", [120]),
    ("The planned enrollment is 120 participants, and 80 were enrolled.", [120]),
    ("The study will randomize 120 patients (60 per arm).", [120]),
    ("Planned enrollment: 120 participants (60 per arm).", [120]),
    ("The study will enroll 120 patients, 60 in each arm.", [120]),
    ("A total of 120 participants will be randomized: 60 per arm.", [120]),
    ("Approximately 120 participants will be enrolled (60 in each group).", [120]),
    ("Following the safety run-in, approximately 70 subjects will be enrolled "
     "at the dose level determined during run-in.", [70]),
])
def test_planned_totals_accepted(text, values):
    result = passages([text])["estimated_sample_size"]
    assert [item["value"] for item in result] == values


@pytest.mark.parametrize("text", [
    "Planned enrollment: 10% of screened patients.",
    "Sample size of 90% power was used.",
    "Planned enrollment: 12 sites.",
    "Planned enrollment: 120 participants per arm.",
    "Planned enrollment: 120 participants per site.",
    "Planned enrollment: 120 participants per dose level.",
    "In each arm, 60 patients will be enrolled.",
    "Each site will enroll 10 participants.",
    "10 participants will be enrolled at each site.",
    "Each dose level will enroll 3 patients.",
    "Starting with dose level D0, 3 patients will be enrolled, treated, and monitored.",
    "3 participants will be enrolled sequentially in the 0.6 mg and 1 mg dose levels.",
    "Each DL of TAK-500 following the BOIN dose escalation will enroll 3 patients initially.",
    "A sample size of 50 events is required.",
    "The sample size is 80-95 participants.",
    "Approximately 80 to 95 subjects will be enrolled.",
    "Approximately 750 and 250 subjects will be enrolled.",
    "1, subjects will be randomized.",
    "A sample size of 50 subjects/group was used.",
    "A sample size of 80 participants in stratum 1 will provide precision.",
    "A sample size of 400 subjects per lot was used.",
    "A sample size of 16 for a sub-study will provide precision.",
    "An effective sample size of 370 cases was used.",
    "The study will enroll 2 treatment groups.",
    "Planned enrollment: 0 participants.",
    "Previous study sample size 100.",
    "Original sample size of 50 subjects was adjusted.",
    "Originally proposed sample size of 50 subjects was adjusted.",
    "Sample size 100 was observed.",
    "Sample size will be determined by power analysis.",
    "Sample size was calculated using a formula.",
    "SAMPLE SIZE 22 2.7",
])
def test_rejects_unsupported_or_ambiguous_sample_size(text):
    assert passages([text])["estimated_sample_size"] == []
    assert list(planned_counts([(1, " ".join(text.split()))])) == []


def test_sample_size_proposal_and_consumers_keep_contract():
    proposals = review.propose([(1, SAMPLE_TEXT)])["estimated_sample_size"]
    assert len(proposals) == 1
    item = proposals[0]
    assert set(item) == {"page", "snippet", "value"}
    assert type(item["value"]) is int and item["value"] == 120
    row = review.export_row(
        "NCT00000001",
        "estimated_sample_size",
        {"value": item["value"],
         "evidence": [{"page": item["page"], "snippet": item["snippet"]}]},
        {1: SAMPLE_TEXT},
    )
    assert row["output"] == {"estimated_sample_size": 120}
    result = passages([SAMPLE_TEXT])["estimated_sample_size"]
    assert ranking.rank("estimated_sample_size", result,
                        {"type": "Estimated", "count": 120})[0] == "normal"
    assert ranking.rank("estimated_sample_size", result,
                        {"type": "Estimated", "count": 99})[0] == "high"
    assert ranking.rank("estimated_sample_size", result,
                        {"type": "Actual", "count": 120})[0] == "high"
    assert list(planned_counts([(1, SAMPLE_TEXT)])) == [
        (120, {"page": 1,
               "snippet": "The planned enrollment is 120 participants across 12 sites"})
    ]
    finding = screen("estimated_sample_size",
                     {"type": "Estimated", "count": 120},
                     [(1, " ".join(SAMPLE_TEXT.split()))])
    assert finding["status"] == "supported"
    assert finding["evidence"] == [{
        "page": 1,
        "snippet": "The planned enrollment is 120 participants across 12 sites",
    }]


@pytest.mark.parametrize("text,expected", [
    ("Approximately 100 patients will be enrolled to enable approximately 80 evaluable patients.", [100]),
    ("9.8.1 Original sample size planning A sample size of 4650 patients", []),
    ("Cohort B1 will enroll up to approximately 20 patients with TNBC.", []),
    ("Cohort E1: Up to approximately 20 patients will be enrolled.", []),
    ("The sample size of 40 subjects in the MM cohort", []),
    ("30 subjects will be enrolled into Part 1, Schedule 1.", []),
    ("The study will enroll 10, 20 or 40 patients.", []),
    ("The study will enroll 1,200 patients.", [1200]),
])
def test_count_scope(text, expected):
    assert [c["value"] for c in passages([text])["estimated_sample_size"]] == expected


def test_revised_count_survives_repeated_initial_count():
    pages = ["Sample size of 4,650 patients."] * 4 + ["Sample size of 5,650 patients."]
    assert {c["value"] for c in passages(pages)["estimated_sample_size"]} == {4650, 5650}


def test_anchor_coordinates_and_cluster():
    from clinical_arm.passages import _anchor_overlap
    assert _anchor_overlap((10, 20), (15, 30)) == .5
    assert _anchor_overlap((10, 20), (20, 30)) == 0
    pages = ["Study design: randomized " + "detail " * 100, "Observational study"]
    assert [c["page"] for c in passages(pages)["study_design"]] == [1, 2]
