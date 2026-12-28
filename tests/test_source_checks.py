from clinical_arm.source_checks import enrollment, suggestions

empty = dict(value="unknown",status="unsupported",evidence=[])


def test_screening_count_is_distinct():
    text = "200 subjects will be screened to achieve approximately 140 enrolled participants."
    assert enrollment([text],empty)["value"] == 140
    assert enrollment([text.replace("participants","participants per arm")],empty) == empty
    assert enrollment([text,text.replace("140","130")],empty)["value"]=="unknown"
    assert enrollment(["70 participants will be enrolled."],empty)==empty


def test_reject_local_count():
    old = dict(value=60,status="matched",evidence=[dict(page=1,snippet="60 per group")])
    assert enrollment(["60 per group"],old)["value"]=="unknown"


def test_fragment_preserves_operator_and_wrap():
    text = "Inclusion criteria\n1. Age ≥ 18\nat screening\n2. BMI < 30\nExclusion criteria\n1. Previous surgery"
    items=suggestions([text])
    assert [e["snippet"] for e in items["inclusion_criteria"]]==["1. Age ≥ 18 at screening","2. BMI < 30"]
    assert items["exclusion_criteria"][0]["page"]==1
