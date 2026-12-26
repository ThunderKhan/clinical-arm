"""Keep reviewer hints separate from approved answers and model context."""
import re

from .ranking import SIZE

CONTACT = re.compile(
    r"\S+@\S+|\b(?:tel(?:ephone)?|phone|fax|mobile|cell)\b\s*[:.]?\s*\+?\(?\d[\d(). -]{5,}\d"
    r"|(?<!\d)(?:\+?\d{1,3}[ .-]?)?\(?\d{3}\)?[ .-]?\d{3}[ .-]?\d{4}(?!\d)", re.I)
STAFF = re.compile(r"\b(?:study personnel|principal investigator|co-investigators?|"
                   r"senior investigator|contact information|sponsor contact)\b", re.I)


def clean(text):
    return CONTACT.sub("[contact]", text)


def context(row):
    """Bound the context around each verified quote without changing its text."""
    pages = {p["page"]: p["text"] for p in row["input"]}
    result = []
    for span in row["evidence"]:
        page = span["page"]
        quote = " ".join(span["snippet"].split())
        if CONTACT.search(quote) or STAFF.search(quote):
            raise ValueError("narrow evidence to exclude contact or staff details")
        text = pages[page]
        start = text.index(quote)
        end = start + len(quote)
        left = text[max(0, start-240):start]
        right = text[end:end+240]
        if STAFF.search(left):
            left = ""
        right = STAFF.split(right, maxsplit=1)[0]
        # Drop partial tokens at the outer boundaries.
        if start > 240:
            left = left.partition(" ")[2]
        if end + 240 < len(text):
            right = right.rpartition(" ")[0]
        result.append(dict(page=page, text=clean(left) + quote + clean(right)))
    return result


def hint(field, candidates, literal):
    if not candidates:
        return "missing", None
    if field == SIZE:
        if len({c["value"] for c in candidates}) > 1:
            return "conflict", None
        return "check_total", candidates[0]["value"]
    if literal:
        return ("title_match" if field == "study_title" else "partial_item"), literal
    return "passage_only", None
