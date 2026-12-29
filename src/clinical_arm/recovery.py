"""Studio-only refinements. Every returned string must be a literal page excerpt."""
import re

from .annotation import CONTACT, STAFF
from .guards import _DURATION
from .sections import _STUDIO_HEADING

_ITEM = re.compile(r"(\d{1,3})[.)] +(.+)")
_PERSON = re.compile(r"\bper (?:participant|subject|patient)\b", re.I)
_QUALIFIER = r"(?:poor|impaired|reduced|elevated|low|high|persistent|chronic|recurrent|severe)"


def source_section(raw_pages, spans, field):
    """Keep line boundaries while using the parser's normalized character offsets."""
    if len(spans.get(field, [])) != 1:
        return None
    span = spans[field][0]
    page = span["page"]
    lines = [" ".join(line.split()) for line in raw_pages[page - 1].splitlines() if line.strip()]
    text = "\n".join(lines)
    block = text[span["start"]:span["end"]]
    if len(block) > 6000 or CONTACT.search(block) or STAFF.search(block):
        return None
    header, _, body = block.partition("\n")
    heading = _STUDIO_HEADING.fullmatch(header)
    if not heading or heading.lastgroup != field:
        return None
    inline = header[heading.end(field):].strip(" :–—-")
    if inline:
        body = inline + "\n" + body
    next_line = text[span["end"] + 1:].partition("\n")[0]
    return page, body.strip().splitlines(), next_line


def numbered_list(lines, next_line):
    # A page break, sublist or wrapped line could hide a qualifier. Fail closed.
    if len(lines) < 2 or not _STUDIO_HEADING.fullmatch(next_line):
        return []
    items = []
    for number, line in enumerate(lines, 1):
        match = _ITEM.fullmatch(line)
        if not match or int(match[1]) != number or re.search(r"\s\d+[.)] ", match[2]):
            return []
        items.append(line)
    return items


def refine(field, raw_pages, spans, status, value, evidence):
    original = status, value, evidence
    if field in ("inclusion_criteria", "exclusion_criteria"):
        if status != "incomplete_list":
            return original
        key = field
    elif field == "study_duration":
        key = field
    elif field == "indication" and status == "matched" and len(value) == 1:
        key = "population_context"
    else:
        return original

    section = source_section(raw_pages, spans, key)
    if not section:
        if key == "study_duration" and len(spans.get(key, [])) > 1:
            return "ambiguous_duration", "unknown", []
        return original
    page, lines, next_line = section
    if not lines:
        return original

    if key == "population_context":
        # Only extend a model quote with an adjacent modifier in an affirmative clause.
        pattern = r"\bwith (?:self[- ]reported )?(" + _QUALIFIER + " " + re.escape(value[0]) + r")\b"
        population = " ".join(lines)
        if re.search(r"\b(?:not|without|excluding|excluded|except|no)\b", population, re.I):
            return original
        matches = list(re.finditer(pattern, population, re.I))
        if len(matches) != 1:
            return original
        quotes = [matches[0][1]]
        source = "population_quote"
    elif key == "study_duration":
        durations = _DURATION.findall(" ".join(lines))
        if len(durations) > 1:
            return "ambiguous_duration", "unknown", []
        line = lines[0]
        unit = _DURATION.match(line)
        if len(durations) != 1 or not unit or len(line) > 200:
            return original
        person = _PERSON.match(line, unit.end() + 1) if line[unit.end():].startswith(" ") else None
        if person:
            if line[person.end():].strip() and not line[person.end():].startswith((",", ".", ";")):
                return original
            line = line[:person.end()]
            source = "participant_duration"
        elif _DURATION.fullmatch(line.rstrip(".")) and value == "unknown":
            source = "source_duration"
        else:
            return original
        quotes = [line]
    else:
        quotes = numbered_list(lines, next_line)
        if not quotes:
            return original
        source = "source_list"
    return source, quotes, [dict(page=page, snippet=q) for q in quotes]
