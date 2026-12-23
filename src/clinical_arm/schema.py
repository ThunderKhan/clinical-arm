"""Output JSON schema required by the assessment (Section 2, bullet list).

The fine-tuning target for later tasks is one JSON object per protocol
with exactly these fields. Missing/ambiguous information is represented
by the literal string "unknown" (or an "unknown" sub-value), never by
invented content.
"""

ASSIGNMENT_FIELDS = [
    "nct_id",
    "study_title",
    "objective",
    "therapeutic_area",
    "indication",
    "phase",
    "study_design",
    "target_patient_population",
    "inclusion_criteria",
    "exclusion_criteria",
    "primary_endpoints",
    "secondary_endpoints",
    "estimated_sample_size",
    "study_duration",
]


def validate_pair(pair: dict) -> list[str]:
    """Return a list of schema issues (missing / null / unexpected keys)."""
    issues: list[str] = []
    for field in ASSIGNMENT_FIELDS:
        if field not in pair:
            issues.append(f"missing field: {field}")
        elif pair[field] is None:
            issues.append(f"null field: {field}")
    unexpected = set(pair) - set(ASSIGNMENT_FIELDS)
    if unexpected:
        issues.append(f"unexpected fields: {sorted(unexpected)}")
    return issues
