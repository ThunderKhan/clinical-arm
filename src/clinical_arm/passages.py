"""Rank PDF-only evidence candidates; scores are heuristics, not labels."""
import re
from .review import propose
from .verify import PHASE, is_toc, window_spans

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
# Sample-size candidates come only from parsed planned_counts() proposals, which
# carry an integer value. The pattern remains available as a scoring cue.
PARSED_ONLY = {"estimated_sample_size"}
NUMBER = re.compile(r"\b\d[\d,]*\b")
DURATION = re.compile(r"\b\d+\s*(?:days?|weeks?|months?|years?)\b", re.I)
HISTORICAL = re.compile(r"\b(?:previous|prior|historical|published)\s+(?:study|trial|studies)\b", re.I)
# Regex candidate windows are roughly 550 characters. Two spans on the same
# page are treated as the same source region when at least 30% of the shorter
# span is shared (overlap coefficient = shared / shorter). Shifted windows
# around the same passage can share 35-47% (e.g. NCT07781579) or more; 0.3
# removes those duplicates while retaining adjacent, non-overlapping evidence.
OVERLAP_THRESHOLD = 0.3


def overlap_ratio(first, second):
    """Overlap length / shorter span; 0 for different pages or disjoint spans."""
    if first["page"] != second["page"]:
        return 0.0
    shared = min(first["end"], second["end"]) - max(first["start"], second["start"])
    if shared <= 0:
        return 0.0
    shorter = min(first["end"] - first["start"], second["end"] - second["start"])
    return shared / shorter if shorter > 0 else 0.0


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
    if HISTORICAL.search(snippet):
        result -= 4
    return result


def _candidate(page, text, start, stop):
    """Build a trimmed candidate whose [start, end) offsets match text."""
    start = max(0, min(start, len(text)))
    stop = max(start, min(stop, len(text)))
    raw = text[start:stop]
    snippet = raw.strip()
    start += len(raw) - len(raw.lstrip())
    return {"page": page, "start": start, "end": start + len(snippet), "snippet": snippet}


def passages(page_texts):
    pages = [(i, " ".join(page.split())) for i, page in enumerate(page_texts, 1)]
    choices = propose(pages, with_spans=True)
    choices["target_patient_population"] = [
        {"page": page, "start": start, "end": end, "snippet": snippet}
        for page, start, end, snippet in window_spans(pages, "target_patient_population")
    ]
    for field, pattern in PATTERNS.items():
        candidates = list(choices.get(field, []))
        if field not in PARSED_ONLY:
            for page, text in pages:
                for hit in re.finditer(pattern, text, re.I):
                    candidates.append(_candidate(page, text, hit.start() - 70, hit.end() + 480))
        ranked = []
        seen = set()
        for item in candidates:
            snippet = item["snippet"]
            # TOC policy is defined once in verify.is_toc and applied before scoring.
            if not snippet or is_toc(snippet):
                continue
            key = (item["page"], item["start"], item["end"])
            if key in seen:
                continue
            seen.add(key)
            ranked.append(dict(item, score=score(field, snippet)))
        ranked.sort(key=lambda item: (
            -item["score"], item["page"], item["start"], item["end"], item["snippet"]))
        selected = []
        for item in ranked:
            if any(overlap_ratio(item, old) >= OVERLAP_THRESHOLD for old in selected):
                continue
            selected.append(item)
            if len(selected) == 3:
                break
        choices[field] = selected
    return choices
