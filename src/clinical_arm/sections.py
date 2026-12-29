"""Find page-local spans of long sections. No registry or answer access."""
import re

from .annotation import STAFF, clean
from .verify import is_toc

FIELDS = ("inclusion_criteria", "exclusion_criteria", "primary_endpoints", "secondary_endpoints")
_NAMES = {
    "inclusion_criteria": r"inclusion criteria|criteria for inclusion",
    "exclusion_criteria": r"exclusion criteria|criteria for exclusion",
    "primary_endpoints": r"primary (?:efficacy |safety )?(?:end ?points?|outcomes?)(?: measures?)?",
    "secondary_endpoints": r"secondary (?:efficacy |safety )?(?:end ?points?|outcomes?)(?: measures?)?",
    "stop": (r"(?:exploratory|tertiary|safety) (?:end ?points?|outcomes?)|"
             r"(?:(?:primary|secondary|exploratory|study) )?objectives?|"
             r"study (?:design|procedures|intervention|treatment|assessments)|"
             r"statistical (?:analysis|methods|considerations)|sample size|"
             r"lifestyle (?:guidelines|considerations)|references|bibliography|"
             r"withdrawal criteria|screen failures|randomi[sz]ation|contraception"),
}
_NUMBER = r"(?P<number>\d+(?:\.\d+)*)[.)]?\s+"
_HEADING = re.compile(r"^(?:" + _NUMBER + ")?(?:" +
                      "|".join(f"(?P<{k}>{v})" for k, v in _NAMES.items()) +
                      r")\s*(?:[:–—-].*|\(.*\))?$", re.I)
_SECTION = re.compile(_NUMBER + r"[A-Z]")
_TOC = re.compile(r"\.{3,}|…")
_NUMBER_LINE = re.compile(r"\d+(?:\.\d+)*\.?")
_MAJOR = re.compile(r"\d+\.?\s+[A-Z][A-Z ]{6,}$")
MAX_PAGES = 5
MAX_SECTIONS = 2


_STUDIO_NAMES = {
    **_NAMES,
    "study_design": r"(?:study|trial) design|design of the (?:study|trial)",
    "study_duration": r"(?:study|trial) duration|duration of (?:the )?(?:study|trial)",
    "phase": r"(?:(?:study|trial) )?phase",
    "population_context": r"target (?:patient )?population|study population",
    "stop": _NAMES["stop"] + r"|study title|target (?:patient )?population|interventions?|"
                            r"eligibility criteria|background|introduction|methods|study population",
}
# Prefer extractable headings over overlapping stop rules.
_STUDIO_FIELDS = tuple(k for k in _STUDIO_NAMES if k != "stop")
_STUDIO_HEADING = re.compile(
    r"^(?:" + _NUMBER + ")?(?:" +
    "|".join(f"(?P<{k}>{_STUDIO_NAMES[k]})" for k in (*_STUDIO_FIELDS, "stop")) +
    r")\s*(?:[:–—-].*|\(.*\))?$", re.I)


def sections(raw_pages, *, studio=False):
    """Offsets use the same whitespace-normalized per-page text as V2."""
    pattern = _STUDIO_HEADING if studio else _HEADING
    result = {field: [] for field in (_STUDIO_FIELDS if studio else FIELDS)}
    min_chars = 1 if studio else 50
    active = None
    for page, raw in enumerate(raw_pages, 1):
        lines = [" ".join(line.split()) for line in raw.splitlines() if line.strip()]
        text = " ".join(lines)
        if not text or is_toc(text):
            active = None
            continue
        if active and page - active["first"] >= MAX_PAGES:
            active = None
        offset = 0
        for i, line in enumerate(lines):
            if _NUMBER_LINE.fullmatch(line) and i + 1 < len(lines):
                # A wrapped sentence can end with "12." before "3.2 Secondary outcomes".
                following = pattern.fullmatch(lines[i + 1])
                if not studio or (following and not following["number"] and
                                  (not active or not line.endswith("."))):
                    lines[i + 1] = line + " " + lines[i + 1]
                    continue
            heading = pattern.fullmatch(line)
            staff = STAFF.search(line)
            if _TOC.search(line) or (staff and not line[staff.end():].startswith(("'s", "’s"))):
                active = None
            elif heading:
                field = heading.lastgroup
                if field == "stop":
                    active = None
                elif not active or active["field"] != field:
                    active = dict(field=field, first=page, number=heading["number"], spans=[])
                    result[field].append(active)
            elif studio and re.fullmatch(r"Page \d+(?: of \d+)?", line, re.I):
                offset += len(line) + 1
                if active and active["field"] not in FIELDS:
                    active = None
                continue
            elif _MAJOR.fullmatch(line):
                active = None
            elif active and active["number"]:
                peer = _SECTION.match(line)
                if peer and "." in peer["number"] and not peer["number"].startswith(active["number"] + "."):
                    active = None
            if active:
                spans = active["spans"]
                if not spans or spans[-1]["page"] != page:
                    spans.append(dict(page=page, start=offset))
                spans[-1]["end"] = offset + len(line)
            offset += len(line) + 1

    selected = {}
    for field, groups in result.items():
        usable = [g for g in groups if sum(s["end"] - s["start"] for s in g["spans"]) >= min_chars]
        # Prefer a numbered body section to an unnumbered synopsis.
        usable.sort(key=lambda g: g["number"] is None)
        chosen = sorted(usable[:MAX_SECTIONS], key=lambda g: g["first"])
        selected[field] = [s for g in chosen for s in g["spans"]]
    return selected


def extend_inputs(pages, original, spans):
    """Keep V2 inputs intact. Append only new sanitized, page-attributed text."""
    result = list(original)
    for span in spans:
        page = span["page"]
        text = pages[page - 1][span["start"]:span["end"]]
        text = clean(text)
        if text and not any(p["page"] == page and text in p["text"] for p in result):
            result.append(dict(page=page, text=text))
    return result
