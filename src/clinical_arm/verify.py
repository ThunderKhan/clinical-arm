"""Verify registry-derived labels against the actual protocol PDF text.

For every assignment field we try to find supporting evidence in the
protocol text and classify the result:

    supported     - clear textual evidence found, consistent with the label
    partial       - weaker/incomplete overlap
    not_found     - no usable evidence in the protocol text
    discrepancy   - protocol text contains conflicting information
    derived       - label is derived (not directly stated) and only indirectly checkable
    label_unknown - the registry label itself is "unknown"/"not applicable"; nothing to verify

Verification is intentionally lexical (token coverage + a few targeted
regexes over a whitespace-flattened copy of the text, so that PDF
line-wraps like "single-\\narm" do not hide matches). It is a
feasibility check for Task 001, not a clinical-grade evaluation.
"""

from __future__ import annotations

import re

UNKNOWN = "unknown"

_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "in", "on", "for", "with", "by",
    "at", "from", "as", "is", "are", "be", "been", "was", "were", "will", "shall",
    "may", "can", "must", "should", "this", "that", "these", "those", "it", "its",
    "their", "his", "her", "any", "all", "each", "other", "than", "then", "when",
    "who", "whom", "which", "what", "where", "not", "no", "yes", "if", "into",
    "over", "under", "between", "during", "after", "before", "above", "below",
    "up", "down", "out", "off", "again", "further", "once", "here", "there",
    "also", "such", "some", "more", "most", "less", "least", "very", "own",
    "same", "so", "too", "s", "t", "u", "within", "per", "via", "etc",
}

_WORD_RE = re.compile(r"[a-z0-9]+")

# Coverage thresholds (fraction of distinctive label tokens found in protocol text).
_SUPPORTED_COVERAGE = 0.75
_PARTIAL_COVERAGE = 0.40

# Phase words in protocol text (arabic and roman numerals).
_PHASE_RE = re.compile(r"phase\s*(?:[-]?\s*)?([1-4]|i{1,3}|iv)\b", re.IGNORECASE)
_ROMAN = {"i": 1, "ii": 2, "iii": 3, "iv": 4}

# Sample-size statements in protocol text.
_SIZE_PATTERNS = [
    re.compile(r"\bn\s*=\s*(\d{2,6})", re.IGNORECASE),
    re.compile(
        r"(\d[\d,]{1,8})\s*(?:participants|subjects|patients|individuals|women|men|adults|children)\b",
        re.IGNORECASE),
    re.compile(
        r"(?:enroll(?:ing|ment)?|randomiz(?:e|ing|ed)|recruit(?:e|ing|ed)?)\s*"
        r"(?:of|approximately|approx\.?|about)?\s*(\d[\d,]{1,8})",
        re.IGNORECASE),
    re.compile(
        r"(\d+(?:\.\d+)?)\s*(million|thousand)\s*"
        r"(?:participants|subjects|patients|individuals|adults|children|men|women)\b",
        re.IGNORECASE),
]
_SIZE_MULTIPLIER = {"million": 1_000_000, "thousand": 1_000}
_SIZE_TOLERANCE = 0.10  # +-10% counts as agreement
_SIZE_DISCREPANCY_WINDOW = 0.25  # beyond +-25% is a real conflict if numbers exist

# Design keyword checks per registry enum value.
_DESIGN_KEYWORDS = {
    "allocation": {
        "Randomized": [r"\brandomi[sz]", r"randomly\s+(?:assign|allocat)"],
        "Non-Randomized": [r"non[- ]?randomi[sz]", r"\bsingle[- ]arm\b"],
        "Unknown": [],
    },
    "intervention_model": {
        "Parallel": [r"\bparallel\b"],
        "Crossover": [r"cross[- ]?over\b"],
        "Single Group": [r"single[- ](?:group|arm)", r"\bsingle[- ]arm\b"],
        "Sequential": [r"\bsequential\b"],
        "Factorial": [r"\bfactorial\b"],
        "Unknown": [],
    },
    "masking": {
        "Single": [r"\bsingle[- ]blind\b", r"\bsingle[- ]mask"],
        "Double": [r"double[- ]blind", r"double[- ]mask", r"observer[- ]blind"],
        "Triple": [r"\btriple[- ]blind\b", r"\btriple[- ]mask"],
        "Quadruple": [r"\bquadruple[- ]blind\b", r"\bquadruple[- ]mask"],
        "None": [r"open[- ]label", r"\bunblind", r"\bunmask"],
        "Unknown": [],
    },
}

_OBSERVATIONAL_RE = re.compile(r"\bobservational\b", re.IGNORECASE)
_INTERVENTIONAL_RE = re.compile(r"\binterventional\b", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Text utilities
# ---------------------------------------------------------------------------

def _flatten(text: str) -> str:
    """Join hyphenated line breaks and collapse all whitespace to single spaces."""
    text = re.sub(r"-\s*\n\s*", "", text)
    return re.sub(r"\s+", " ", text).strip()


def content_tokens(text: str) -> list[str]:
    """Lower-cased word tokens without stopwords and short fragments."""
    return [t for t in _WORD_RE.findall(text.lower()) if t not in _STOPWORDS and len(t) > 2]


def coverage(value: str, protocol_tokens: set) -> float | None:
    """Fraction of distinctive value tokens present anywhere in the protocol."""
    tokens = content_tokens(value)
    if not tokens:
        return None
    hits = sum(1 for token in tokens if token in protocol_tokens)
    return hits / len(tokens)


_SENTENCE_RE = re.compile(r"(?<=[.!?])\s+|\n+")


def best_evidence(value: str, text: str, max_snippet: int = 220) -> tuple[str | None, float]:
    """Find the protocol sentence best matching the label value."""
    tokens = content_tokens(value)
    if not tokens or not text:
        return None, 0.0
    token_set = set(tokens)
    best, best_score = None, 0.0
    for sentence in _SENTENCE_RE.split(text):
        sentence = sentence.strip()
        if len(sentence) < 15:
            continue
        sentence_tokens = set(content_tokens(sentence))
        if not sentence_tokens:
            continue
        overlap = token_set & sentence_tokens
        score = len(overlap) / len(token_set)
        if score > best_score:
            best, best_score = sentence, score
    if best is None:
        return None, 0.0
    snippet = best if len(best) <= max_snippet else best[:max_snippet] + "..."
    return snippet, round(best_score, 3)


def _status_from_coverage(score: float | None) -> str:
    if score is None:
        return "label_unknown"
    if score >= _SUPPORTED_COVERAGE:
        return "supported"
    if score >= _PARTIAL_COVERAGE:
        return "partial"
    return "not_found"


# ---------------------------------------------------------------------------
# Field-level checks
# ---------------------------------------------------------------------------

def _short(value, limit: int = 140) -> str:
    text = str(value)
    return text if len(text) <= limit else text[:limit] + "..."


def _finding(field, status, registry_value, evidence=None, score=None, notes="") -> dict:
    return {
        "field": field,
        "status": status,
        "registry_value": _short(registry_value),
        "evidence": evidence or [],
        "score": score,
        "notes": notes,
    }


class _Context:
    """Flattened protocol text plus approximate page attribution."""

    def __init__(self, page_texts: list[str], text: str) -> None:
        self.raw_text = text
        self.flat = _flatten(text)
        self.flat_pages = [_flatten(page) for page in page_texts]

    def evidence(self, snippet: str | None) -> dict | None:
        """Attach an approximate page number to a snippet of the flat text."""
        if not snippet:
            return None
        offset = self.flat.find(snippet[:60])
        if offset < 0:
            return {"snippet": snippet, "page": None}
        boundary = 0
        page = None
        for index, page_text in enumerate(self.flat_pages, start=1):
            boundary += len(page_text) + 1
            if offset < boundary:
                page = index
                break
        return {"snippet": snippet, "page": page or len(self.flat_pages)}


def _check_nct_id(pair, ctx: _Context) -> dict:
    nct = pair.get("nct_id", UNKNOWN)
    if nct == UNKNOWN:
        return _finding("nct_id", "label_unknown", nct)
    match = re.search(rf"\b{re.escape(nct)}\b", ctx.flat)
    if match:
        snippet = ctx.flat[max(0, match.start() - 60):match.end() + 60]
        return _finding("nct_id", "supported", nct, [ctx.evidence(snippet)])
    return _finding("nct_id", "not_found", nct,
                    notes="NCT ID not printed in the protocol (registry-assigned identifier)")


def _protocol_phase_digits(ctx: _Context) -> set[int]:
    digits: set[int] = set()
    for match in _PHASE_RE.finditer(ctx.flat):
        token = match.group(1).lower()
        digits.add(_ROMAN.get(token, int(token) if token.isdigit() else 0) or 0)
    digits.discard(0)
    return digits


def _check_phase(pair, ctx: _Context) -> dict:
    phase = pair.get("phase", UNKNOWN)
    if phase == "Not Applicable (Observational)":
        hit = _OBSERVATIONAL_RE.search(ctx.flat)
        return _finding(
            "phase", "supported" if hit else "partial", phase,
            [ctx.evidence(hit.group(0))] if hit else None,
            notes="registry: observational study, phase not applicable")
    if phase in (UNKNOWN, "Not Applicable (N/A per registry)"):
        if phase == "Not Applicable (N/A per registry)":
            digits = _protocol_phase_digits(ctx)
            notes = "registry phase: N/A" + (
                f"; protocol text mentions phases {sorted(digits)} (likely cross-references)"
                if digits else "; no phase statement found either")
            return _finding("phase", "label_unknown", phase, notes=notes)
        return _finding("phase", "label_unknown", phase)

    label_digits = {int(ch) for ch in re.findall(r"[1-4]", phase) if ch.isdigit()}
    protocol_digits = _protocol_phase_digits(ctx)
    if not protocol_digits:
        return _finding("phase", "not_found", phase,
                        notes="no phase statement found in protocol text")
    status = ("supported" if label_digits == protocol_digits else
              "partial" if label_digits & protocol_digits else "discrepancy")
    first = _PHASE_RE.search(ctx.flat)
    snippet = ctx.flat[max(0, first.start() - 60):first.end() + 60] if first else None
    notes = f"registry {sorted(label_digits)} vs protocol {sorted(protocol_digits)} " \
            "(protocol may cite phases of other trials)"
    return _finding("phase", status, phase, [ctx.evidence(snippet)] if snippet else None, notes=notes)


def _size_candidates(ctx: _Context) -> list[tuple[int, re.Match]]:
    candidates: list[tuple[int, re.Match]] = []
    for pattern in _SIZE_PATTERNS:
        for match in pattern.finditer(ctx.flat):
            try:
                if len(match.groups()) >= 2 and match.group(2):  # million/thousand form
                    value = int(float(match.group(1)) * _SIZE_MULTIPLIER[match.group(2).lower()])
                else:
                    value = int(match.group(1).replace(",", ""))
            except (ValueError, KeyError):
                continue
            candidates.append((value, match))
    return candidates


def _check_sample_size(pair, ctx: _Context) -> dict:
    value = pair.get("estimated_sample_size")
    if value == UNKNOWN or not isinstance(value, dict) or value.get("count") is None:
        return _finding("estimated_sample_size", "label_unknown", value)
    count = value["count"]
    candidates = _size_candidates(ctx)
    if not candidates:
        return _finding("estimated_sample_size", "not_found", value,
                        notes="no participant-count statement found in protocol text")
    best = min(candidates, key=lambda item: abs(item[0] - count))
    delta = abs(best[0] - count) / max(count, 1)
    snippet = ctx.flat[max(0, best[1].start() - 70):best[1].end() + 70]
    evidence = [ctx.evidence(snippet)]
    if delta <= _SIZE_TOLERANCE:
        status = "supported"
        notes = f"protocol mentions {best[0]:,} vs registry count {count:,}"
    elif delta <= _SIZE_DISCREPANCY_WINDOW:
        status = "partial"
        notes = f"protocol mentions {best[0]:,} vs registry count {count:,} (different enrollment basis?)"
    else:
        status = "discrepancy"
        notes = f"protocol mentions {best[0]:,} but registry count is {count:,}"
    return _finding("estimated_sample_size", status, value, evidence, notes=notes)


def _check_design(pair, ctx: _Context) -> dict:
    design = pair.get("study_design", {})
    if design == UNKNOWN:
        return _finding("study_design", "label_unknown", design)
    component_findings = []
    for component in ("study_type", "allocation", "intervention_model", "masking"):
        value = design.get(component, UNKNOWN)
        if value in (UNKNOWN, "Not Applicable"):
            component_findings.append((component, "label_unknown", None))
            continue
        if component == "study_type":
            pattern = _OBSERVATIONAL_RE if value == "Observational" else _INTERVENTIONAL_RE
            hit = pattern.search(ctx.flat)
            component_findings.append((
                component, "supported" if hit else "not_found",
                hit.group(0) if hit else None))
            continue
        keywords = _DESIGN_KEYWORDS.get(component, {}).get(value, [])
        hit = None
        for pattern in keywords:
            hit = re.search(pattern, ctx.flat, re.IGNORECASE)
            if hit:
                break
        component_findings.append((
            component, "supported" if hit else "not_found",
            hit.group(0) if hit else None))
    checked = [f for f in component_findings if f[1] not in ("label_unknown",)]
    if not checked:
        status = "label_unknown"
    else:
        hits = sum(1 for f in checked if f[1] == "supported")
        status = "supported" if hits == len(checked) else ("partial" if hits else "not_found")
    evidence = [ctx.evidence(matched) for _, _, matched in component_findings if matched]
    notes = "; ".join(f"{c}: {st}" for c, st, _ in component_findings)
    notes += " (primary_purpose and who_masked are not keyword-verifiable)"
    return _finding("study_design", status, design, evidence, notes=notes)


def _check_coverage_field(field, value, ctx: _Context, protocol_tokens: set, notes_extra="") -> dict:
    if value == UNKNOWN or value is None or value == []:
        return _finding(field, "label_unknown", value)
    if isinstance(value, list):
        text_values = [item.get("measure", "") for item in value if isinstance(item, dict)]
        if not text_values:
            return _finding(field, "label_unknown", value)
        scores = [coverage(measure, protocol_tokens) for measure in text_values]
        scores = [s for s in scores if s is not None]
        if not scores:
            return _finding(field, "label_unknown", value)
        mean_score = round(sum(scores) / len(scores), 3)
        status = _status_from_coverage(mean_score)
        best_measure = max(text_values, key=lambda m: coverage(m, protocol_tokens) or 0)
        snippet, _ = best_evidence(best_measure, ctx.raw_text)
        return _finding(field, status, value,
                        [ctx.evidence(snippet)] if snippet else None,
                        mean_score,
                        notes=f"mean token coverage over {len(text_values)} endpoints {notes_extra}".strip())
    cov = coverage(str(value), protocol_tokens)
    snippet, _ = best_evidence(str(value), ctx.raw_text)
    status = _status_from_coverage(cov)
    return _finding(field, status, value,
                    [ctx.evidence(snippet)] if snippet else None,
                    round(cov, 3) if cov is not None else None, notes=notes_extra)


def _check_title(pair, ctx: _Context, protocol_tokens) -> dict:
    title = pair.get("study_title", UNKNOWN)
    if title == UNKNOWN:
        return _finding("study_title", "label_unknown", title)
    collapsed_title = _flatten(title).lower()
    if collapsed_title in ctx.flat.lower():
        index = ctx.flat.lower().find(collapsed_title)
        snippet = ctx.flat[max(0, index - 60):index + len(collapsed_title) + 60]
        return _finding("study_title", "supported", title, [ctx.evidence(snippet)], 1.0,
                        notes="full title text found (case/whitespace-insensitive)")
    return _check_coverage_field("study_title", title, ctx, protocol_tokens)


def _check_derived(field, label, ctx: _Context, corroboration_regex=None) -> dict:
    notes = "label derived from registry metadata; not directly stated as such in the protocol"
    evidence = []
    if corroboration_regex:
        hit = re.search(corroboration_regex, ctx.flat, re.IGNORECASE)
        if hit:
            snippet = ctx.flat[max(0, hit.start() - 60):hit.end() + 60]
            evidence.append(ctx.evidence(snippet))
            notes += "; corroborating language found in protocol text"
    return _finding(field, "derived", label, evidence, notes=notes)


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def verify_pair(pair: dict, page_texts: list[str], text: str) -> dict:
    """Verify all assignment fields of one pair against the protocol text."""
    ctx = _Context(page_texts, text)
    protocol_tokens = set(content_tokens(ctx.flat))
    findings = [
        _check_nct_id(pair, ctx),
        _check_title(pair, ctx, protocol_tokens),
        _check_coverage_field("objective", pair.get("objective"), ctx, protocol_tokens,
                              notes_extra="(objective label = registry brief summary)"),
        _check_derived("therapeutic_area", pair.get("therapeutic_area"), ctx,
                       corroboration_regex=r"\b(cancer|tumor|tumour|oncolog|vaccine|infection|diabet|heart)"),
        _check_coverage_field("indication", pair.get("indication"), ctx, protocol_tokens),
        _check_phase(pair, ctx),
        _check_design(pair, ctx),
        _check_coverage_field("target_patient_population", pair.get("target_patient_population"),
                              ctx, protocol_tokens,
                              notes_extra="(composed from registry sex/age/conditions)"),
        _check_coverage_field("inclusion_criteria", pair.get("inclusion_criteria"), ctx,
                              protocol_tokens),
        _check_coverage_field("exclusion_criteria", pair.get("exclusion_criteria"), ctx,
                              protocol_tokens),
        _check_coverage_field("primary_endpoints", pair.get("primary_endpoints"), ctx,
                              protocol_tokens),
        _check_coverage_field("secondary_endpoints", pair.get("secondary_endpoints"), ctx,
                              protocol_tokens),
        _check_sample_size(pair, ctx),
        _check_derived("study_duration", pair.get("study_duration"), ctx),
    ]
    counts: dict[str, int] = {}
    for finding in findings:
        counts[finding["status"]] = counts.get(finding["status"], 0) + 1
    return {"nct_id": pair.get("nct_id"), "fields": findings, "status_counts": counts}
