"""Studio-only protocol structure. Every returned quote must fit one original page."""
import json
import re
from collections import defaultdict
from dataclasses import dataclass, field

from .annotation import CONTACT, STAFF
from .guards import _DESIGN
from .sections import FIELDS, _STUDIO_HEADING
from .verify import is_toc

_HISTORY = re.compile(
    r"^(?:document history|(?:protocol )?amendment history|history of amendments|"
    r"(?:protocol )?(?:amendment \d+ )?summary of (?:protocol )?changes|"
    r"table of contents)(?:\s*[:(].*| continued)?$", re.I)
_CHANGE = re.compile(r"\b(?:added here|summary of changes|changed from|removed from|"
                     r"previously stated|revised to|deleted from)\b", re.I)
_PAGE = re.compile(r"page \d+(?: of \d+)?", re.I)
_NUMBERED = re.compile(r"^(\d+(?:\.\d+)+)\.?\s+([A-Z][^.!?]{0,100})$")
_MARKER = re.compile(r"^(?:(\d{1,3})[.)]|[•\uf0b7])\s+(.+)")
_NESTED = re.compile(r"^(?:[a-z][.)]|\([a-z0-9]+\)|\d+\.\d+\.?|[-–▪◦])\s+", re.I)
_LABEL = re.compile(r"(?:(?:official |full )?(?:study |protocol |trial )?title|"
                    r"(?:clinical (?:study )?|study )?protocol)\s*:?", re.I)
_META = re.compile(
    r"\b(?:drug name|institution(?:\s*/\s*site)?|document(?:\s*\([^)]{1,50}\))? date|"
    r"nct (?:number|id)|irb (?:number|no\.?)|coversheet created|sponsor|protocol number)\s*:",
    re.I)
_END = re.compile(r"^(?:compound|sponsor|protocol (?:no|number|id)|study (?:id|number)|"
                  r"phase|version|date|investigational product|short title)\b", re.I)


def unreadable(text):
    # A common PDF bullet is a private glyph, not a missing comparison operator.
    return "\ufffd" in text or re.search(r"[\ue000-\uf8ff]", text.replace("\uf0b7", ""))


def safe(text):
    return not (CONTACT.search(text) or STAFF.search(text) or _CHANGE.search(text)
                or unreadable(text) or "[contact]" in text)


def lines(page):
    return [" ".join(line.split()) for line in page.splitlines() if line.strip()]


def retrieval_pages(raw):
    """Keep page numbers fixed. Never use change logs as protocol statements."""
    return ["" if is_toc(" ".join(p.split())) or any(
        _HISTORY.fullmatch(line) for line in lines(p)[:12]) else p for p in raw]


def cover_title(page):
    rows = lines(page)[:35]
    candidates = set()
    for i, line in enumerate(rows):
        inline = re.fullmatch(r"(?:(?:official|study|protocol|trial) )?title:\s*(.+)", line, re.I)
        if not inline and not _LABEL.fullmatch(line):
            continue
        parts = [inline[1]] if inline else []
        for row in rows[i+1:i+10]:
            if _META.match(row) or _END.match(row) or _PAGE.fullmatch(row) or _STUDIO_HEADING.fullmatch(row):
                break
            if _LABEL.fullmatch(row):
                continue
            if not inline and "protocol" in line.lower() and not row.isupper():
                break
            parts.append(row)
        title = _META.split(" ".join(parts), 1)[0].strip()
        if 12 <= len(title) <= 500 and safe(title) and not re.search(r"\.{3}|https?://", title):
            if "title" in line.lower() or re.search(r"\b(study|trial|evaluation)\b", title, re.I):
                candidates.add(title)
    if not candidates:
        # An unlabeled, multiline cover title must have an explicit study lead.
        for i, line in enumerate(rows):
            if not re.match(r"^(?:A|AN|THE) ", line) or not line.isupper():
                continue
            parts = []
            for row in rows[i:i+8]:
                if _META.match(row) or _END.match(row) or not row.isupper() or _STUDIO_HEADING.fullmatch(row):
                    break
                parts.append(row)
            title = _META.split(" ".join(parts), 1)[0].strip()
            if (30 <= len(title) <= 500 and safe(title) and re.search(r"\b(STUDY|TRIAL)\b", title)
                    and not re.search(r"\.{3}|CONFIDENTIAL|COPYRIGHT", title)):
                candidates.add(title)
    return candidates.pop() if len(candidates) == 1 else None


@dataclass
class Block:
    name: str
    number: str
    start: int
    rows: list = field(default_factory=list)
    closed: bool = False

    def parts(self):
        by_page = defaultdict(list)
        for page, line in self.rows:
            by_page[page].append(line)
        return [dict(page=p, text=" ".join(rows)) for p, rows in by_page.items()]


def body_lines(page):
    rows = lines(page)
    # A running header often ends in a page number. Only strip this at the top.
    for i, line in enumerate(rows[:5]):
        if _PAGE.fullmatch(line) and not any(
                _MARKER.match(row) or _STUDIO_HEADING.fullmatch(row) for row in rows[:i]):
            rows = rows[i+1:]
            break
    if rows and _PAGE.fullmatch(rows[-1]):
        rows.pop()
    # PDF text layers may put a bullet and its text on separate lines.
    joined = []
    for row in rows:
        if (joined and re.fullmatch(r"(?:\d{1,3}[.)]|[•\uf0b7])", joined[-1])
                and not _MARKER.match(row) and not _STUDIO_HEADING.fullmatch(row)):
            joined[-1] += " " + row
        else:
            joined.append(row)
    return joined


def blocks(pages):
    """Index bounded sections. A bare Primary/Secondary inherits its numbered parent."""
    found = defaultdict(list)
    parents = {}
    current = None
    for page, raw in enumerate(pages, 1):
        rows = body_lines(raw)
        if not rows:
            current = None
            parents.clear()
            continue
        if current and page - current.start >= 8:
            current = None
        for row in rows:
            heading = _STUDIO_HEADING.fullmatch(row)
            numbered = _NUMBERED.fullmatch(row)
            name = heading.lastgroup if heading else None
            number = (heading["number"] or "") if heading else ""
            if numbered:
                number, label = numbered[1], numbered[2].lower().rstrip(":")
                parent = number.rpartition(".")[0]
                if label in ("endpoints", "end points", "objectives"):
                    parents[number] = "objective" if label == "objectives" else "endpoints"
                elif label in ("primary", "secondary") and parent in parents:
                    if parents[parent] == "endpoints":
                        name = label + "_endpoints"
                    elif label == "primary":
                        name = "objective"
                else:
                    parents.pop(number, None)
                name = name or "stop"
            if re.fullmatch(r"(?:\d+(?:\.\d+)*\.?\s+)?primary objectives?:?", row, re.I):
                name = "objective"
            if name:
                if current:
                    current.closed = not (number and current.number and
                                          number.startswith(current.number + "."))
                current = None
                if name in (*FIELDS, "objective", "study_design"):
                    current = Block(name, number, page)
                    found[name].append(current)
                    if heading and heading.lastgroup == name:
                        inline = row[heading.end(name):].strip(" :–—-")
                        if inline:
                            current.rows.append((page, inline))
            elif current:
                current.rows.append((page, row))
    result = {}
    for name, choices in found.items():
        numbered = [b for b in choices if b.number]
        choices = numbered or choices
        if len(choices) == 1 and choices[0].rows:
            result[name] = choices[0]
    return result


def complete_items(block, *, review=False):
    """Allow wrapped lines and new items across pages, never stitch a split item."""
    if not block.closed:
        return []
    items = []
    intro = []
    numbered = None
    for page, line in block.rows:
        if (not review and unreadable(line)) or CONTACT.search(line) or STAFF.search(line) or _CHANGE.search(line):
            return []
        if _NESTED.match(line) or re.search(r"\s\d+[.)]\s+[A-Z]", line):
            return []
        marker = _MARKER.match(line)
        if marker:
            if numbered is None:
                numbered = bool(marker[1])
            if numbered != bool(marker[1]) or (numbered and int(marker[1]) != len(items)+1):
                return []
            items.append(dict(page=page, snippet=line))
        elif not items:
            intro.append(line)
        elif page != items[-1]["page"] or items[-1]["snippet"].endswith((".", "!", "?")):
            return []
        else:
            items[-1]["snippet"] += " " + line
    if intro:
        preface = " ".join(intro)
        if not preface.endswith(":") or not re.search(r"\b(?:following|criteria)\b", preface, re.I):
            return []
        if re.search(r"\b(?:except|unless|only if|at least \d|either|subgroup)\b", preface, re.I):
            return []
    if not items or len(items) > 100 or any(
            len(i["snippet"]) > 1600 or not i["snippet"].endswith((".", "!", "?"))
            or CONTACT.search(i["snippet"]) or STAFF.search(i["snippet"]) for i in items):
        return []
    return items


def answer(status, evidence):
    return dict(status=status, value=[e["snippet"] for e in evidence], evidence=evidence)


def unknown(reason):
    return dict(status=reason, value="unknown", evidence=[])


def design_answer(block, duration):
    part = block.parts()[0]
    first = re.match(r"^(?:this|the) (?:is |study |trial )[^.!?]{10,550}[.!?](?= |$)", part["text"], re.I)
    if not first or not _DESIGN.search(first[0]) or not safe(first[0]):
        return None
    text = first[0]
    if re.search(r"\b(?:not|previous|prior|formerly|originally)\b", text, re.I):
        return None
    if duration:
        # Preserve the full sentence to expose scope. Never sum component periods.
        label = re.match(r"^(?:this is |(?:this|the) (?:study|trial) is )[^.;]{0,150}?\b"
                         r"(\d+[- ](?:week|month|day|year))\b[^.;]{0,120}?\b(?:study|trial)\b", text, re.I)
        if not label or re.search(r"\d+\s*(?:to|[-–/])\s*\d+", label[0]) or re.search(r"\b(?:treatment|follow.up|screening|run.in|washout|age|old|up to|period|phase)\b",
                                  label[0], re.I):
            return None
        return dict(status="design_duration", value=[label[1]],
                    evidence=[dict(page=part["page"], snippet=text)])
    return answer("source_design", [dict(page=part["page"], snippet=text)])


def resolve(field, index, title, item):
    if any(not safe(e["snippet"]) for e in item["evidence"]):
        item = unknown("unreliable_evidence")
    quotes = [e["snippet"] for e in item["evidence"]]
    if field == "study_title" and any(_META.search(q) for q in quotes):
        item = unknown("title_metadata")
    if field in ("primary_endpoints", "secondary_endpoints", "indication") and any(
            re.match(r"^(?:study |protocol |trial )?title\s*:", q, re.I)
            or (title and q.casefold() == title.casefold())
            or _META.search(q) for q in quotes):
        item = unknown("cover_metadata")
    if field == "indication" and title and any(
            q.casefold() in title.casefold() and re.search(
                r"\b(?:performance|response time|test scores?|reaction time)$", q.strip(), re.I)
            for q in quotes):
        item = unknown("unconfirmed_indication")
    if field in ("inclusion_criteria", "exclusion_criteria") and any(
            re.search(r"\b(?:criteria (?:listed |provided )?below|following (?:inclusion |exclusion )?criteria)\b", q, re.I)
            and not re.search(r"(?:^|\s)(?:1[.)]|[•\uf0b7])\s", q) for q in quotes):
        item = unknown("criteria_preamble")
    if field == "study_title" and title and (item["value"] == "unknown" or
            all(e["snippet"] in title for e in item["evidence"])):
        return answer("cover_title", [dict(page=1, snippet=title)])
    if field in ("study_design", "study_duration") and "study_design" in index:
        if item["value"] == "unknown" and item["status"] != "ambiguous_duration":
            return design_answer(index["study_design"], field == "study_duration") or item
    block = index.get(field)
    if block and field in (*FIELDS, "objective"):
        items = complete_items(block)
        if items:
            if items == item["evidence"]:
                return item
            return answer("section_items", items)
        if field in FIELDS and any(_MARKER.match(line) for _, line in block.rows):
            if any(unreadable(line) for _, line in block.rows):
                return unknown("check_source_symbols")
            return unknown("incomplete_list")
    return item


def repair(raw, field, status, validate):
    """Unwrap one fenced object or a singleton literal. Never guess missing tokens."""
    if status not in ("invalid_json", "invalid_shape"):
        return None
    fenced = re.fullmatch(r"\s*\x60{3}(?:json)?\s*(\{.*\})\s*\x60{3}\s*", raw, re.S | re.I)
    text = fenced[1] if fenced else raw
    from .baseline import unique_keys
    try:
        obj = json.loads(text, object_pairs_hook=unique_keys)
    except (ValueError, RecursionError):
        return None
    if (field == "therapeutic_area" and isinstance(obj, dict)
            and set(obj) == {field, "evidence"}):
        for key, value in obj.items():
            if isinstance(value, list) and len(value) == 1 and isinstance(value[0], str):
                obj[key] = value[0]
        text = json.dumps(obj)
    if (isinstance(obj, dict) and set(obj) == {field} and
            field not in ("therapeutic_area", "estimated_sample_size")
            and isinstance(obj[field], str) and obj[field] != "unknown"):
        text = json.dumps({field: [obj[field]]})
    return validate(text)
