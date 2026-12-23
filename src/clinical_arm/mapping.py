"""Map a ClinicalTrials.gov API v2 study record to the assignment JSON schema.

Source paths reference the modernized v2 record structure (verified live,
2026-12-23):

    protocolSection.identificationModule.{nctId,briefTitle,officialTitle}
    protocolSection.descriptionModule.{briefSummary,detailedDescription}
    protocolSection.conditionsModule.{conditions,keywords}
    protocolSection.designModule.{studyType,phases,designInfo,enrollmentInfo}
    protocolSection.outcomesModule.{primaryOutcomes,secondaryOutcomes}
    protocolSection.eligibilityModule.{eligibilityCriteria,sex,minimumAge,
                                      maximumAge,healthyVolunteers}
    protocolSection.statusModule.{startDateStruct,primaryCompletionDateStruct,
                                  completionDateStruct}
    derivedSection.conditionBrowseModule.{meshes,ancestors}   (MeSH browse)

Fields not directly present in the registry are derived and clearly
documented as such:
    therapeutic_area - derived from NLM MeSH condition browsing (+ keyword fallback)
    target_patient_population - composed from sex / age / healthy-volunteer / conditions
    study_duration - derived from registry start and completion dates
    objective - best-effort: registry brief summary
"""

from __future__ import annotations

import re

UNKNOWN = "unknown"

# MeSH disease categories mapped to therapeutic areas (fallback: keywords).
_THERAPEUTIC_AREA_BY_MESH = {
    "Neoplasms": "Oncology",
    "Nervous System Diseases": "Neurology",
    "Cardiovascular Diseases": "Cardiology",
    "Respiratory Tract Diseases": "Respiratory Medicine",
    "Digestive System Diseases": "Gastroenterology",
    "Nutritional and Metabolic Diseases": "Endocrinology & Metabolism",
    "Musculoskeletal Diseases": "Rheumatology & Musculoskeletal",
    "Immune System Diseases": "Immunology",
    "Urinary Tract Diseases": "Nephrology & Urology",
    "Eye Diseases": "Ophthalmology",
    "Skin and Connective Tissue Diseases": "Dermatology",
    "Hemic and Lymphatic Diseases": "Hematology",
    "Infections": "Infectious Diseases",
    "Mental Disorders": "Psychiatry",
    "Stomatognathic Diseases": "Dentistry & Oral Medicine",
    "Otorhinolaryngologic Diseases": "Otolaryngology",
    "Female Urogenital Diseases and Pregnancy Complications": "Obstetrics & Gynecology",
    "Male Urogenital Diseases": "Urology",
    "Congenital Hereditary and Neonatal Diseases": "Medical Genetics",
    "Substance-Related Disorders": "Addiction Medicine",
    "Wounds and Injuries": "Trauma Medicine",
}

# Matching priority: categories that are more specific are checked first, so
# e.g. Alzheimer's disease (Nervous System Diseases AND Mental Disorders in
# MeSH) resolves to Neurology rather than Psychiatry.
_MESH_PRIORITY = [
    "Neoplasms", "Nervous System Diseases", "Cardiovascular Diseases",
    "Respiratory Tract Diseases", "Digestive System Diseases",
    "Nutritional and Metabolic Diseases", "Musculoskeletal Diseases",
    "Immune System Diseases", "Urinary Tract Diseases", "Eye Diseases",
    "Skin and Connective Tissue Diseases", "Hemic and Lymphatic Diseases",
    "Infections", "Mental Disorders", "Stomatognathic Diseases",
    "Otorhinolaryngologic Diseases",
    "Female Urogenital Diseases and Pregnancy Complications",
    "Male Urogenital Diseases", "Congenital Hereditary and Neonatal Diseases",
    "Substance-Related Disorders", "Wounds and Injuries",
]

_THERAPEUTIC_AREA_KEYWORDS = [
    ("Oncology", ("cancer", "carcinoma", "tumor", "tumour", "lymphoma", "leukemia",
                  "leukaemia", "melanoma", "neoplasm", "myeloma", "oncolog")),
    ("Neurology", ("alzheimer", "parkinson", "epilepsy", "seizure", "multiple sclerosis",
                   "migraine", "stroke", "neuropath")),
    ("Psychiatry", ("depression", "schizophrenia", "anxiety", "bipolar", "mental")),
    ("Cardiology", ("heart failure", "myocardial", "cardiovascular", "coronary",
                    "atrial fibrillation", "arrhythm")),
    ("Endocrinology & Metabolism", ("diabetes", "obesity", "thyroid", "metabolic")),
    ("Respiratory Medicine", ("asthma", "copd", "pulmonary", "respiratory", "bronch")),
    ("Infectious Diseases", ("infection", "covid", "hiv", "hepatitis", "influenza",
                             "tuberculosis", "sepsis", "vaccine")),
    ("Immunology", ("rheumatoid", "psoriasis", "lupus", "immun", "crohn", "atopic")),
]

_AGE_RE = re.compile(r"(\d+)\s*(Years?|Months?|Weeks?|Days?|Hours?)", re.IGNORECASE)


def _title(value: str | None) -> str:
    """Humanize an enum value: 'RANDOMIZED' -> 'Randomized', 'SINGLE_GROUP' -> 'Single Group'."""
    if not value:
        return UNKNOWN
    if value.upper() in ("NA", "N/A"):
        return "Not Applicable"
    return value.replace("_", " ").title()


def _fmt_phase(phases: list[str] | None, study_type: str | None) -> str:
    if study_type == "OBSERVATIONAL":
        return "Not Applicable (Observational)"
    if not phases:
        return UNKNOWN
    real = [phase for phase in phases if phase.upper() not in ("NA", "N/A")]
    if not real:
        return "Not Applicable (N/A per registry)"
    parts = []
    for phase in real:
        if phase == "EARLY_PHASE1":
            parts.append("Early Phase 1")
        elif phase.startswith("PHASE"):
            parts.append(f"Phase {phase[-1]}")
        else:
            parts.append(phase.title())
    return "/".join(parts)


def _strip_criteria_header(text: str, header: str) -> str:
    lowered = text.lower()
    index = lowered.find(header)
    if index != -1:
        remainder = text[index + len(header):]
        remainder = remainder.lstrip()
        if remainder.startswith(":"):
            remainder = remainder[1:]
        return remainder.strip()
    return text.strip()


def _split_criteria(raw: str | None) -> tuple[str, str]:
    """Split the registry criteria blob into (inclusion, exclusion) text."""
    if not raw:
        return UNKNOWN, UNKNOWN
    lowered = raw.lower()
    index = lowered.find("exclusion criteria")
    if index >= 0:
        inclusion, exclusion = raw[:index], raw[index:]
    else:
        inclusion, exclusion = raw, UNKNOWN
    inclusion = _strip_criteria_header(inclusion, "inclusion criteria") or UNKNOWN
    if isinstance(exclusion, str):
        exclusion = _strip_criteria_header(exclusion, "exclusion criteria") or UNKNOWN
    return inclusion, exclusion


def _target_population(eligibility: dict, conditions: list[str]) -> str:
    """Compose a human-readable target population from registry fields."""
    bits: list[str] = []
    if conditions:
        bits.append("participants with " + "; ".join(conditions))
    minimum = eligibility.get("minimumAge")
    maximum = eligibility.get("maximumAge")
    if minimum and maximum and "n/a" not in minimum.lower() and "n/a" not in maximum.lower():
        bits.append(f"aged {minimum.lower()} to {maximum.lower()}")
    elif minimum and "n/a" not in minimum.lower():
        bits.append(f"aged {minimum.lower()} and older")
    elif maximum and "n/a" not in maximum.lower():
        bits.append(f"aged {maximum.lower()} and younger")
    sex = eligibility.get("sex")
    if sex:
        bits.append("sex: " + {"ALL": "all", "MALE": "male", "FEMALE": "female"}.get(sex, sex.lower()))
    healthy = eligibility.get("healthyVolunteers")
    if healthy is not None:
        bits.append("healthy volunteers: " + ("yes" if healthy else "no"))
    return "; ".join(bits) if bits else UNKNOWN


def _outcomes(outcomes_module: dict | None, key: str) -> list[dict] | str:
    items = (outcomes_module or {}).get(key)
    if items is None:
        return UNKNOWN
    return [
        {"measure": item.get("measure") or UNKNOWN, "time_frame": item.get("timeFrame") or UNKNOWN}
        for item in items
    ]


def _parse_date(value: str | None) -> tuple[int, int] | None:
    """Parse 'YYYY', 'YYYY-MM' or 'YYYY-MM-DD' into (year, month)."""
    if not value:
        return None
    parts = value.split("-")
    try:
        year = int(parts[0])
        month = int(parts[1]) if len(parts) > 1 else 1
    except (ValueError, IndexError):
        return None
    return year, month


def _study_duration(status_module: dict) -> dict | str:
    """Derive approximate duration in months from registry dates (documented estimate)."""
    start = _parse_date((status_module.get("startDateStruct") or {}).get("date"))
    end_struct = status_module.get("primaryCompletionDateStruct") or status_module.get("completionDateStruct") or {}
    end = _parse_date(end_struct.get("date"))
    if start is None or end is None:
        return UNKNOWN
    months = (end[0] - start[0]) * 12 + (end[1] - start[1])
    if months < 0:
        return UNKNOWN
    return {
        "approx_months": months,
        "start": (status_module.get("startDateStruct") or {}).get("date"),
        "end": end_struct.get("date"),
        "basis": "derived from registry start and completion dates (approximate)",
    }


def _therapeutic_area(study: dict, conditions: list[str], keywords: list[str]) -> str:
    """Derive a therapeutic area from NLM MeSH condition browsing (+ keyword fallback)."""
    browse = study.get("derivedSection", {}).get("conditionBrowseModule", {})
    mesh_terms = [item.get("term", "") for item in browse.get("meshes", []) or []]
    mesh_terms += [item.get("term", "") for item in browse.get("ancestors", []) or []]
    mesh_set = set(mesh_terms)
    for category in _MESH_PRIORITY:
        if category in mesh_set:
            return _THERAPEUTIC_AREA_BY_MESH[category]
    text = " ".join(conditions + keywords + mesh_terms).lower()
    for area, needles in _THERAPEUTIC_AREA_KEYWORDS:
        if any(needle in text for needle in needles):
            return area
    return UNKNOWN


def registry_to_pair(study: dict) -> dict:
    """Convert a full API v2 study record into an assignment-schema pair (the label)."""
    protocol = study.get("protocolSection", {})
    identification = protocol.get("identificationModule", {})
    description = protocol.get("descriptionModule", {})
    conditions_module = protocol.get("conditionsModule", {})
    design = protocol.get("designModule", {})
    outcomes = protocol.get("outcomesModule")
    eligibility = protocol.get("eligibilityModule", {})
    status = protocol.get("statusModule", {})

    conditions = conditions_module.get("conditions") or []
    keywords = conditions_module.get("keywords") or []
    design_info = design.get("designInfo") or {}
    masking_info = design_info.get("maskingInfo") or {}
    enrollment = design.get("enrollmentInfo") or {}
    criteria_raw = eligibility.get("eligibilityCriteria")

    inclusion, exclusion = _split_criteria(criteria_raw)

    study_design = {
        "study_type": _title(design.get("studyType")),
        "allocation": _title(design_info.get("allocation")),
        "intervention_model": _title(design_info.get("interventionModel")),
        "primary_purpose": _title(design_info.get("primaryPurpose")),
        "masking": _title(masking_info.get("masking")),
        "who_masked": [_title(w) for w in masking_info.get("whoMasked") or []] or UNKNOWN,
    }

    sample_size = (
        {"count": enrollment.get("count"), "type": _title(enrollment.get("type"))}
        if "count" in enrollment else UNKNOWN
    )

    return {
        "nct_id": identification.get("nctId") or UNKNOWN,
        "study_title": identification.get("officialTitle") or identification.get("briefTitle") or UNKNOWN,
        "objective": description.get("briefSummary") or UNKNOWN,
        "therapeutic_area": _therapeutic_area(study, conditions, keywords),
        "indication": "; ".join(conditions) if conditions else UNKNOWN,
        "phase": _fmt_phase(design.get("phases"), design.get("studyType")),
        "study_design": study_design,
        "target_patient_population": _target_population(eligibility, conditions),
        "inclusion_criteria": inclusion,
        "exclusion_criteria": exclusion,
        "primary_endpoints": _outcomes(outcomes, "primaryOutcomes"),
        "secondary_endpoints": _outcomes(outcomes, "secondaryOutcomes"),
        "estimated_sample_size": sample_size,
        "study_duration": _study_duration(status),
    }
