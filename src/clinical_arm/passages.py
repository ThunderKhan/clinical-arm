"""Rank PDF-only evidence candidates; scores are heuristics, not labels."""
import re
from .review import propose
from .verify import PHASE, windows

PATTERNS = {
    "study_title": r"\b(?:protocol title|study title|official title|full title)\b",
    "phase": PHASE.pattern,
    "study_design": r"\b(?:study design|trial design|randomi[sz]ed|observational study)\b",
    "indication": r"\b(?:indication|disease under study|patients with|participants with)\b",
    "therapeutic_area": r"\b(?:therapeutic area|medical specialty|oncology|cardiology|neurology|immunology|endocrinology|infectious diseases|dermatology)\b",
    "study_duration": r"\b(?:(?:study|trial|participation|treatment|follow.up) duration|duration of (?:the )?(?:study|trial|participation))\b",
    "objective": r"\b(?:study objectives?|primary objectives?|secondary objectives?|aims? of (?:the |this )?study)\b",
    "inclusion_criteria": r"\b(?:inclusion criteria|eligible participants|eligibility criteria)\b",
    "exclusion_criteria": r"\b(?:exclusion criteria|ineligible|excluded if)\b",
    "primary_endpoints": r"\b(?:primary (?:endpoints?|outcomes?|efficacy measures?))\b",
    "secondary_endpoints": r"\b(?:secondary (?:endpoints?|outcomes?|efficacy measures?))\b",
    "estimated_sample_size": r"\b(?:sample size|planned enrollment|target enrolment|(?:enroll|enrol|recruit|randomize)\s+(?:approximately\s+)?[\d,]+\s+(?:patients|participants|subjects))\b",
    "target_patient_population": r"\b(?:study population|patient population|target population|patients with|participants with)\b",
}
NUMBER = re.compile(r"\b\d[\d,]*\b")
DURATION = re.compile(r"\b\d+\s*(?:days?|weeks?|months?|years?)\b", re.I)
TOC = re.compile(r"\.{3,}|table of contents", re.I)
HISTORICAL = re.compile(r"\b(?:previous|prior|historical|published)\s+(?:study|trial|studies)\b", re.I)


def score(field, snippet):
    """Prefer explicit field cues and nearby values; never infer an answer."""
    hits = len(list(re.finditer(PATTERNS[field], snippet, re.I)))
    result = 3 + min(hits, 3) * 2
    if len(snippet) >= 60:
        result += 1
    if field == "estimated_sample_size" and NUMBER.search(snippet):
        result += 4
    if field == "study_duration" and DURATION.search(snippet):
        result += 4
    if TOC.search(snippet):
        result -= 8
    if HISTORICAL.search(snippet):
        result -= 4
    return result


def passages(page_texts):
    pages = [(i, " ".join(page.split())) for i, page in enumerate(page_texts, 1)]
    choices = propose(pages)
    choices["target_patient_population"] = [
        dict(page=i, snippet=text) for i, text in windows(pages, "target_patient_population")
    ]
    for field, pattern in PATTERNS.items():
        candidates = list(choices.get(field, []))
        for page, text in pages:
            for hit in re.finditer(pattern, text, re.I):
                snippet = text[max(0, hit.start()-70):hit.end()+480].strip()
                candidates.append(dict(page=page, snippet=snippet))
        ranked = []
        seen = set()
        for item in candidates:
            snippet = item["snippet"].strip()
            if not snippet or TOC.search(snippet):
                continue
            key = (item["page"], snippet)
            if key in seen:
                continue
            seen.add(key)
            ranked.append(dict(item, snippet=snippet, score=score(field, snippet)))
        ranked.sort(key=lambda item: (-item["score"], item["page"], item["snippet"]))
        selected = []
        for item in ranked:
            if any(item["page"] == old["page"] and
                   (item["snippet"] in old["snippet"] or old["snippet"] in item["snippet"])
                   for old in selected):
                continue
            selected.append(item)
            if len(selected) == 3:
                break
        choices[field] = selected
    return choices
