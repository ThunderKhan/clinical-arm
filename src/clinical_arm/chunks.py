"""Pack protocol inputs without using labels or changing the V2 prompt."""
import re

from .annotation import clean
from .batch import request
from .sections import FIELDS, extend_inputs

# Conservative pre-tokenization limit for the serialized user message.
MAX_BYTES = 3072
_ITEM = re.compile(r"^(?:[•▪●]|(?:\d{1,3}|[a-zA-Z])[.)]|\((?:\d{1,3}|[a-zA-Z])\))(?=\s|$)")


def prompt_bytes(field, parts):
    return len(request(field, parts, expanded=True).encode("utf-8"))


def _items(raw, start, end):
    """Find list starts in original lines, retaining normalized source offsets."""
    cuts = [start]
    offset = 0
    for line in raw.splitlines():
        line = " ".join(line.split())
        if not line:
            continue
        if start < offset < end and _ITEM.match(line):
            cuts.append(offset)
        offset += len(line) + 1
    return zip(cuts, cuts[1:] + [end])


def pack(field, raw, original, spans, limit=MAX_BYTES):
    """Return ordered groups of page excerpts and any unsplittable overflow."""
    if field not in FIELDS or limit <= 0:
        raise ValueError("Invalid field or byte limit")
    pages = [" ".join(p.split()) for p in raw]
    chunks, overflow = [], []
    current = []

    def append(part):
        nonlocal current
        if current and prompt_bytes(field, current + [part]) > limit:
            # Keep possible page continuations together when both excerpts fit.
            if (len(current) > 1 and current[-1]["page"] + 1 == part["page"]
                    and prompt_bytes(field, [current[-1], part]) <= limit):
                chunks.append(current[:-1])
                current = current[-1:]
            else:
                chunks.append(current)
                current = []
        if prompt_bytes(field, [part]) > limit:
            overflow.append(part)
        else:
            current.append(part)

    for part in original:
        if part["text"]:
            append(part)
    if current:
        chunks.append(current)
        current = []

    seen = list(original)
    for span in spans:
        page, start, end = span["page"], span["start"], span["end"]
        if not 1 <= page <= len(pages) or not 0 <= start < end <= len(pages[page - 1]):
            raise ValueError("Invalid section span")
        extended = extend_inputs(pages, seen, [span])
        if len(extended) == len(seen):
            continue
        seen = extended
        part = seen[-1]
        if prompt_bytes(field, [part]) <= limit:
            append(part)
            continue
        # Keep consecutive items in a single verbatim page excerpt when they fit.
        left = start
        for a, b in _items(raw[page - 1], start, end):
            candidate = dict(page=page, text=clean(pages[page - 1][left:b].strip()))
            if a > left and prompt_bytes(field, [candidate]) > limit:
                append(dict(page=page, text=clean(pages[page - 1][left:a].strip())))
                left = a
        append(dict(page=page, text=clean(pages[page - 1][left:end].strip())))
    if current:
        chunks.append(current)
    return chunks, overflow
