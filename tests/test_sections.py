from clinical_arm.sections import MAX_PAGES, extend_inputs, sections


def texts(raw, field):
    pages = [" ".join(page.split()) for page in raw]
    return [pages[s["page"] - 1][s["start"]:s["end"]] for s in sections(raw)[field]]


def test_split_number_offsets_and_continuation():
    raw = ["Header\n 5.2. \n Inclusion Criteria\n1. Age >= 18 years and signed consent",
           "2. Suitable in the Principal Investigator's judgment.\n5.3.\nExclusion Criteria\n"
           "1. Prior therapy within 30 days of enrollment.\n6.\nOTHER PROCEDURES\nUnrelated"]
    assert texts(raw, "inclusion_criteria") == [
        "5.2. Inclusion Criteria 1. Age >= 18 years and signed consent",
        "2. Suitable in the Principal Investigator's judgment."]
    assert texts(raw, "exclusion_criteria") == [
        "5.3. Exclusion Criteria 1. Prior therapy within 30 days of enrollment."]


def test_peer_stops_but_nested_heading_survives():
    raw = ["3.1 Primary Endpoints: Change in score\n3.1.1 Assessment at week 12\n"
           "3.2 Other measurements\nIgnore\nSecondary outcome measures\n"
           "Number of participants with a response at week 8\nStudy Design\nIgnore"]
    assert texts(raw, "primary_endpoints") == [
        "3.1 Primary Endpoints: Change in score 3.1.1 Assessment at week 12"]
    assert texts(raw, "secondary_endpoints") == [
        "Secondary outcome measures Number of participants with a response at week 8"]


def test_contents_prose_and_blank_pages():
    raw = ["Table of Contents\nInclusion Criteria\n" + "x" * 60,
           "See inclusion criteria for a full description of the study population.",
           "Exclusion criteria\n" + "a" * 50, "", "b" * 60]
    assert not texts(raw, "inclusion_criteria")
    assert len(texts(raw, "exclusion_criteria")) == 1


def test_contact_cleaning_and_idempotence():
    raw = ["Primary endpoint\nTotal number of events at week 12. test@example.org\n"
           "Principal Investigator: Jane Example\nDo not include"]
    spans = sections(raw)["primary_endpoints"]
    pages = [" ".join(raw[0].split())]
    original = [{"page": 2, "text": "prior"}]
    result = extend_inputs(pages, original, spans)
    assert len(original) == 1
    assert result == original + [dict(page=1, text="Primary endpoint Total number of events at week 12. [contact]")]
    assert extend_inputs(pages, result, spans) == result


def test_bounded_continuation_and_repeated_heading():
    raw = ["Inclusion Criteria\n" + "x" * 60] * (MAX_PAGES + 1)
    assert len(texts(raw, "inclusion_criteria")) == MAX_PAGES + 1
    raw = raw[:1] + ["more information"] * MAX_PAGES
    assert len(texts(raw, "inclusion_criteria")) == MAX_PAGES


def test_page_specific_dedup_and_source_preservation():
    raw = ["Primary Endpoints\n" + "a" * 70, "b" * 85]
    pages = [" ".join(p.split()) for p in raw]
    original = [dict(page=1, text=pages[0] + " " + pages[1])]
    spans = sections(raw)["primary_endpoints"]
    assert extend_inputs(pages, original, spans) == original + [dict(page=2, text=pages[1])]


def test_no_cutoff_inside_long_criteria():
    raw = ["Inclusion Criteria\n" + "item " * 450 + "Age ≥ 18 years",
           "HbA1c ≤ 8.5%\nExclusion Criteria\n" + "item " * 25]
    parts = texts(raw, "inclusion_criteria")
    assert parts[0].endswith("Age ≥ 18 years")
    assert parts[1] == "HbA1c ≤ 8.5%"
