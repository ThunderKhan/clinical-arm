"""Retrieve candidate passages using only protocol text. No model targets."""
import re
from .review import propose
from .verify import PHASE, windows

PATTERNS = {
    "study_title": r"\b(?:protocol title|study title|official title)\b",
    "phase": PHASE.pattern,
    "study_design": r"\b(?:study design|trial design|randomi[sz]ed|observational study)\b",
    "indication": r"\b(?:indication|disease under study|patients with)\b",
    "therapeutic_area": r"\b(?:therapeutic area|medical specialty)\b",
    "study_duration": r"\b(?:(?:study|trial|participation) duration|duration of (?:the )?(?:study|trial|participation))\b",
}


def passages(page_texts):
    pages = [(i, " ".join(page.split())) for i, page in enumerate(page_texts, 1)]
    choices = propose(pages)
    choices["target_patient_population"] = [
        dict(page=i, snippet=text) for i, text in windows(pages, "target_patient_population")
    ]
    for field, pattern in PATTERNS.items():
        matches = []
        for page, text in pages:
            hit = re.search(pattern, text, re.I)
            if hit:
                matches.append(dict(page=page, snippet=text[max(0, hit.start()-70):hit.end()+480]))
            if len(matches) == 3:
                break
        choices[field] = matches
    return {field: values[:3] for field, values in choices.items()}
