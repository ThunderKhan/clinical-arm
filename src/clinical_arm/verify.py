"""Page-local screening of registry candidates. Never exports training targets."""
from collections import Counter
import re

from .schema import ASSIGNMENT_FIELDS

HEADINGS = {
    "objective": r"(?:study |primary )?objectives?|purpose",
    "inclusion_criteria": "inclusion criteria",
    "exclusion_criteria": "exclusion criteria",
    "primary_endpoints": r"primary (?:efficacy |safety )?(?:endpoints?|outcomes?)",
    "secondary_endpoints": r"secondary (?:efficacy |safety )?(?:endpoints?|outcomes?)",
    "target_patient_population": r"(?:study|patient|target) population",
    "design": r"(?:study|trial) design|protocol synopsis|study title|protocol title",
}
STOP = re.compile(r"\b(?:" + "|".join(HEADINGS.values()) +
                  r"|references|background|bibliography|sample size)\b", re.I)
PHASE = re.compile(r"\bphase\s*[:\-]?\s*(iv|iii|ii|i|[1-4])[ab]?"
                   r"(?:\s*/\s*(?:phase\s*)?(iv|iii|ii|i|[1-4])[ab]?)?\b", re.I)
ROMAN = dict(zip(("i", "ii", "iii", "iv"), "1234"))
COUNT_NUMBER = r"\d{1,3}(?:,\d{3})+|\d+"
COUNT = re.compile(
    r"\b(?:planned (?:enrollment|enrolment|sample size)|target (?:enrollment|sample size)|"
    r"sample size|will (?:enroll|enrol|recruit|randomize))"
    r"[\s:=-]*(?:(?:is|of|approximately|up to|about|a total of)\s+)*"
    rf"(?P<count>{COUNT_NUMBER})\b"
    r"(?![.,]\d|\s*(?:%|percent\b|sites?\b|cent(?:er|re)s?\b|investigators?\b|"
    r"(?:treatment\s+|study\s+|dose\s+)?(?:arms?|groups?|cohorts?|events?|parts?|"
    r"countries?|visits?|cycles?|levels?|strata?|stratum)\b|"
    r"(?:[-–—]|and|or|to)\s*\d))|"
    rf"\b(?P<future>{COUNT_NUMBER}) (?:patients|participants|subjects) will be "
    r"(?:enrolled|recruited|randomized)\b", re.I)
# A snippet is a TOC artifact when it starts with a contents heading, has two
# or more dot-leader page references, or is a numbered contents entry. A lone
# ellipsis or a prose mention of the contents stays eligible as evidence.
TOC_HEADING = re.compile(r"^\s*table of contents\b", re.I)
TOC_REFERENCE = re.compile(r"(?:\.{3,}|…)\s*\d{1,4}\b")
# A contents entry ends with its page number: the number is followed by dot
# leaders, another section number, or the end of the snippet. A genuine
# numbered body heading ("2.1 STUDY DURATION 24 WEEKS") continues with body
# text, so it is not a contents entry.
_TERMINAL = r"(?=\s*(?:\.{2,}|\d+(?:\.\d+)?|$))"
TOC_SECTION = re.compile(
    r"^\s*(?:\d+(?:\.\d+)+\.?\s+[A-Z][A-Z0-9 ,&./()'-]{2,}\s+\d{1,4}\b" + _TERMINAL +
    r"|[A-Z][A-Z0-9 ,&./()'-]{2,}\s+\d{1,4}\s+\d+(?:\.\d+)(?:\.\d+)*(?=\s*(?:\.|,|;|$)))")
# Dotless tables of contents still repeat section/page pairs
# ("objectives 40 2.1 primary objectives 40 2.3").
_SECTION_PAGE = re.compile(r"\b\d{1,4}\s+\d+(?:\.\d+)+\b")
PAST_ACTUAL = re.compile(
    r"^[^\d]{0,60}?\b(?:was|were)\s+(?:enrolled|recruited|randomi[sz]ed|treated|"
    r"observed|reported|dosed|completed|included|analy[sz]ed)\b", re.I)
_UNIT = (r"(?:arms?|groups?|sites?|cent(?:er|re)s?|strata?|stratum|cohorts?|"
         r"lots?|batches?|dose[- ]levels?|sub-?stud(?:y|ies))")
PER_UNIT_BEFORE = re.compile(
    r"\b(?:per|each|every)\s+(?:\w+\s+){0,3}" + _UNIT + r"\b[^.;]{0,30}$", re.I)
PER_UNIT_AFTER = re.compile(
    r"^\s*(?:(?:patients|participants|subjects)\s+)?"
    r"(?:(?:in|for|at)\s+)?(?:per|each)\s+(?:\w+\s+){0,3}" + _UNIT + r"\b|"
    r"^\s*(?:(?:patients|participants|subjects)\s*)?/\s*" + _UNIT + r"\b", re.I)
# Exclusion terms disqualify a count only when they qualify the matched
# count itself, not when they appear anywhere in the surrounding passage.
# Rationale words (previous study, prior trials, published data) explain why
# a count was chosen and only matter before the matched number.
RATIONALE_VETO = re.compile(
    r"\b(?:previous|prior|earlier|historical|published|original(?:ly)?)\b", re.I)
# Population-scope words describe who was counted and disqualify the count
# when they sit next to the matched number. "actual" and "cohort" are
# deliberately excluded: "(actual enrollment 100)" enumerates a different
# count next to a planned total, and "expansion cohort" can describe the
# whole study.
SCOPE_VETO = re.compile(
    r"\b(?:subgroup|evaluable|sub-?stud(?:y|ies)|stratum\s+\d|"
    r"effective\s+sample\s+size)\b", re.I)
_VETO_CHARS = 25  # how far a scope term may sit before the matched number
_VETO_TAIL_CHARS = 60  # post-number window; parenthesized enumerations skipped


def _veto_disqualifies(text, hit):
    """True when an exclusion term qualifies this matched count."""
    before = text[max(0, hit.start() - _VETO_CHARS):hit.end()]
    if RATIONALE_VETO.search(before) or SCOPE_VETO.search(before):
        return True
    tail = text[hit.end():hit.end() + _VETO_TAIL_CHARS]
    # A veto inside parentheses describes a different enumeration, for
    # example "(actual enrollment 100)" next to "planned enrollment: 120".
    tail = re.sub(r"\([^)]*\)", "", tail)
    return bool(SCOPE_VETO.search(tail))


# A count scoped to a single treatment or control arm/group is not a
# study-wide total. These patterns catch scoped subjects ("the treatment arm
# will enroll") and scoped objects ("120 patients in Arm A").
_PARTIAL_BEFORE = re.compile(
    r"\b(?:treatment|control|experimental|placebo|active)\s+(?:arm|group)s?\b",
    re.I)
_PARTIAL_AFTER = re.compile(
    r"\b(?:in|for|at|within)\s+(?:the\s+)?"
    r"(?:treatment|control|experimental|placebo|active)\s+(?:arm|group)s?\b|"
    r"\b(?:in|for|at|within)\s+(?:arm|group)\s+[a-z0-9]\b",
    re.I)
DOSE_COHORT = re.compile(
    r"\b(?:starting\s+(?:with|at)\s+(?:a\s+)?dose[- ]level|"
    r"(?:each|per|every)\s+DL|sequentially\b[^;]{0,80}\bdose[- ]levels?)\b",
    re.I)


def _per_unit(text, hit):
    """True when this count is introduced or followed as a per-unit count."""
    before = text[max(0, hit.start() - 100):hit.start()]
    after = text[hit.end():hit.end() + 100]
    return bool(PER_UNIT_BEFORE.search(before) or PER_UNIT_AFTER.search(after))


def is_toc(snippet):
    references = len(TOC_REFERENCE.findall(snippet))
    section_pages = len(_SECTION_PAGE.findall(snippet))
    return bool(TOC_HEADING.match(snippet) or TOC_SECTION.match(snippet)
                or references >= 2 or section_pages >= 2)


def normalize(value):
    return " ".join(value.split()).casefold()


def _trim_span(text, start, end):
    """Return a trimmed (start, end, snippet) whose offsets match text."""
    raw = text[start:end]
    snippet = raw.strip()
    start += len(raw) - len(raw.lstrip())
    return start, start + len(snippet), snippet


def window_spans(pages, field):
    """Yield (page, start, end, snippet) with offsets in normalized page text."""
    pattern = re.compile(r"\b(?:" + HEADINGS[field] + r")\b", re.I)
    for page, text in pages:
        for hit in pattern.finditer(text):
            stop = STOP.search(text, hit.end())
            end = min(hit.end() + 1500, stop.start() if stop else len(text))
            span = _trim_span(text, hit.start(), end)
            if not is_toc(span[2]):
                yield page, *span


def windows(pages, field):
    for page, _start, _end, snippet in window_spans(pages, field):
        yield page, snippet


def design_windows(pages):
    yield from windows(pages, "design")
    for page, text in pages[:2]:
        yield page, re.split(r"\b(?:background|references|previous studies)\b", text[:1200],
                             flags=re.I)[0]


def planned_count_spans(pages):
    """Yield (count, page, start, end, snippet) for candidate planned totals."""
    for page, text in pages:
        for hit in COUNT.finditer(text):
            start = max(0, text.rfind(". ", 0, hit.start()) + 1, hit.start()-100)
            end = text.find(". ", hit.end())
            stop = min(hit.end()+120, end if end >= 0 else len(text))
            start, stop, snippet = _trim_span(text, start, stop)
            if (is_toc(snippet)
                    or _veto_disqualifies(text, hit)
                    or DOSE_COHORT.search(snippet)
                    or _per_unit(text, hit)
                    or PAST_ACTUAL.search(text[hit.end():stop])
                    or re.match(r"\s+\d+(?:\.\d+)+", text[hit.end():stop])
                    or (hit["future"] and re.search(
                        r"\d[\d,]*\s*(?:[-–—]|and|or|to)\s*$",
                        text[max(0, hit.start()-30):hit.start()], re.I))):
                continue
            before = text[max(0, hit.start() - 80):hit.start()]
            if _PARTIAL_BEFORE.search(before):
                continue
            after = text[hit.end():hit.end() + 80]
            partial = _PARTIAL_AFTER.search(after)
            if partial and not re.search(r"\d", after[:partial.start()]):
                continue
            count = int((hit["count"] or hit["future"]).replace(",", ""))
            if count > 0:
                yield count, page, start, stop, snippet


def planned_counts(pages):
    for count, page, _start, _end, snippet in planned_count_spans(pages):
        yield count, {"page": page, "snippet": snippet}


def screen(field, value, pages):
    def result(status, evidence=None, notes=""):
        return dict(field=field, status=status, evidence=evidence or [], notes=notes)

    if value in (None, "", "unknown", [], {}):
        return result("label_unknown")
    if field in ("study_duration", "therapeutic_area"):
        return result("derived", notes="Registry metadata only")
    if field == "estimated_sample_size":
        candidates = list(planned_counts(pages))
        evidence = [item for _, item in candidates]
        numbers = sorted({n for n, _ in candidates})
        note = f"Possible planned totals {numbers}"
        if str(value.get("type")).lower() != "estimated":
            return result("unsupported", evidence, "Registry count is not planned. " + note)
        if not numbers:
            return result("not_found")
        if len(numbers) > 1:
            return result("partial", evidence, note)
        return result("supported" if value.get("count") == numbers[0] else "discrepancy",
                      evidence, note)

    if field == "phase":
        if value.startswith("Not Applicable"):
            return result("not_applicable")
        expected = set(re.findall("[1-4]", value))
        found, evidence = set(), []
        for page, text in design_windows(pages):
            for hit in PHASE.finditer(text):
                if re.search(r"\b(previous|prior|earlier|historical)\b",
                             text[max(0, hit.start()-70):hit.start()], re.I):
                    continue
                found.update(ROMAN.get(x.lower(), x) for x in hit.groups() if x)
                evidence.append(dict(page=page, snippet=text[max(0, hit.start()-60):hit.end()+80]))
        if not found:
            return result("not_found")
        if found == expected:
            return result("supported", evidence)
        return result("partial" if found & expected else "discrepancy", evidence)

    if field == "study_design":
        terms = {"None": "open label", "Single Group": "single arm"}
        parts = [terms.get(v, v).lower() for k, v in value.items()
                 if k in ("study_type", "allocation", "masking", "intervention_model")
                 and v not in ("unknown", "Not Applicable", None)]
        best = 0
        evidence = []
        for page, text in design_windows(pages):
            local = re.sub(r"[-‐‑–]", " ", normalize(text)).replace("randomised", "randomized")
            local = re.sub(r"\bnon randomized\b", "nonrandomized", local)
            hits = sum(bool(re.search(r"\b"+re.escape(p.replace("non randomized", "nonrandomized"))
                                      +r"\b", local)) for p in parts)
            if hits > best:
                best = hits
                evidence = [dict(page=page, snippet=text)]
        # Purpose and masking roles require separate adjudication.
        return result("partial" if best else "not_found", evidence,
                      f"{best}/{len(parts)} core terms. Review full design manually.")

    sources = list(windows(pages, field)) if field in HEADINGS else pages
    if field in ("study_title", "indication"):
        sources = pages[:2]
    if isinstance(value, list):
        targets = [item.get("measure", "") for item in value]
    else:
        targets = [value]
    evidence = []
    for target in targets:
        if not target:
            continue
        for page, text in sources:
            match = re.search(r"(?<!\w)" + re.escape(target.strip()) + r"(?!\w)", text, re.I)
            if match:
                evidence.append(dict(page=page, snippet=text[max(0, match.start()-40):match.end()+40]))
                break
    if not evidence and sources and field in HEADINGS:
        # Rank passages for human review only. Shared words cannot prove a claim.
        words = set(re.findall(r"\w{4,}", normalize(" ".join(targets))))
        def overlap(source):
            return len(words.intersection(re.findall(r"\w{4,}", normalize(source[1]))))
        best = max(sources, key=overlap)
        if overlap(best) >= 3:
            return result("partial", [dict(page=best[0], snippet=best[1])],
                          "Review passage only. Shared terms do not establish agreement.")
    if not evidence:
        return result("unsupported" if sources else "not_found", notes="No exact local match")
    if isinstance(value, list) or field in ("objective", "target_patient_population"):
        return result("partial", evidence, "Review proxy labels, endpoint timing and scope")
    return result("supported", evidence)


def verify_pair(pair, page_texts, text):
    """Keep the step 4 interface. Page boundaries are authoritative."""
    pages = [(i, " ".join(page.split())) for i, page in enumerate(page_texts, 1)]
    fields = [screen(key, pair.get(key), pages) for key in ASSIGNMENT_FIELDS]
    return {"nct_id": pair.get("nct_id"), "registry_candidates": pair,
            "fields": fields, "status_counts": dict(Counter(f["status"] for f in fields))}
