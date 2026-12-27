"""Conservative checks for Studio. Never manufacture a replacement answer."""
import re

from .sections import FIELDS, extend_inputs

_OPPOSITE = {"primary_endpoints": "secondary_endpoints", "secondary_endpoints": "primary_endpoints",
             "inclusion_criteria": "exclusion_criteria", "exclusion_criteria": "inclusion_criteria"}

_PHASE = re.compile(r"\bphase\s*[-:]?\s*(?:0|[1-4]|iv|iii?|i)[ab]?\b", re.I)
_DESIGN = re.compile(
    r"\b(?:randomi[sz]\w*|non[- ]?randomi[sz]\w*|observational|interventional|open[- ]label|"
    r"parallel|cross[- ]?over|single[- ]arm|double[- ]blind|single[- ]blind|blinded|"
    r"prospective|retrospective|case[- ]control|cross[- ]sectional|cohort|factorial|"
    r"placebo[- ]controlled|cluster|quasi[- ]experimental)\b", re.I)
_DURATION = re.compile(r"\b\d+(?:\.\d+)?[ -]*(?:days?|weeks?|months?|years?|hours?)\b", re.I)
_AREA = {
    "Allergy & Immunology": r"allerg\w*|immunolog\w*|rheumatoid arthritis|lupus",
    "Cardiology": r"cardia\w*|cardio\w*|heart failure|coronary|atrial fibrillation",
    "Endocrinology & Metabolism": r"diabet\w*|obesity|thyroid|endocrin\w*|metabolic",
    "Infectious Diseases": r"infections?|infectious|hiv|covid|influenza|tuberculosis|hepatitis",
    "Nephrology": r"kidney|renal|nephro\w*|dialysis",
    "Neurology": r"neurolog\w*|epilepsy|migraine|stroke|alzheimer\w*|parkinson\w*",
    "Oncology": r"oncolog\w*|cancers?|carcinoma|tumou?rs?|lymphoma|leuka?emia|melanoma",
    "Psychiatry": r"psychiatr\w*|depressi\w*|schizophrenia|bipolar|anxiety",
    "Respiratory Medicine": r"asthma|copd|respiratory|pulmonary|bronch\w*",
    "Urology": r"urolog\w*|urinary|bladder|prostat\w*",
}


def select_inputs(field, pages, spans, original):
    """Use whole sections within budget. Keep broad retrieval for absent or long sections."""
    sections = extend_inputs(pages, [], spans.get(field, []))
    if sections and sum(len(p["text"]) for p in sections) <= 6000:
        return sections, True, []
    # A missing or oversized section must not silently borrow the paired section.
    paired = spans.get(_OPPOSITE.get(field), [])
    return original, False, extend_inputs(pages, [], paired)


def area_supported(area, quote):
    matches = {name for name, pattern in _AREA.items()
               if re.search(r"\b(?:" + pattern + r")\b", quote, re.I)}
    return matches == {area}


def incomplete(inputs, quotes):
    """Flag omissions in simple contiguous numbered lists, never infer missing items."""
    text = " ".join(p["text"] for p in inputs)
    markers = re.finditer(r"(?<!\S)(\d{1,3})[.)]\s+", text)
    preceding_unit = re.compile(r"\b(?:day|week|month|year|visit|time point|grade|group|arm|phase) $", re.I)
    # Ignore unrelated numbers such as "at week 12." between items.
    ordered = []
    for marker in markers:
        if preceding_unit.search(text[max(0, marker.start()-16):marker.start()]):
            continue
        if int(marker[1]) == len(ordered) + 1:
            ordered.append(marker)
    if len(ordered) < 2:
        return False
    ends = [m.start() for m in ordered[1:]] + [len(text)]
    answer = " ".join(quotes)
    for marker, end in zip(ordered, ends):
        item = text[marker.end():end].strip()
        if item and item not in answer:
            return True
    return False


def guard(field, inputs, focused, opposite, status, value, evidence):
    if value == "unknown":
        return status, value, evidence
    quotes = [ev["snippet"] for ev in evidence]
    reason = None
    if field == "phase" and not all(_PHASE.search(q) or (
            focused and re.fullmatch(r"(?:0|[1-4]|iv|iii?|i)[ab]?", q, re.I)) for q in quotes):
        reason = "invalid_phase"
    elif field == "study_design" and not all(_DESIGN.search(q) for q in quotes):
        reason = "unconfirmed_design"
    elif field == "study_duration" and not all(_DURATION.search(q) for q in quotes):
        reason = "unconfirmed_duration"
    elif field == "therapeutic_area" and not area_supported(value, quotes[0]):
        reason = "unconfirmed_area"
    elif opposite and any(ev["page"] == part["page"] and ev["snippet"] in part["text"]
                          for ev in evidence for part in opposite):
        reason = "wrong_section"
    elif field in FIELDS and focused and incomplete(inputs, quotes):
        reason = "incomplete_list"
    if reason:
        return reason, "unknown", []
    return status, value, evidence
