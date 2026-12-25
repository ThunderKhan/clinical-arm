from clinical_arm.passages import passages


def test_contents_not_evidence():
    result = passages(["Table of contents: Study duration .... 12",
                       "Study duration: 24 weeks."])
    assert result["study_duration"][0]["page"] == 2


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
    assert not any(passages([""]).values())
