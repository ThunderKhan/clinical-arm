"""Source-only checks for Studio. No change to the training or benchmark prompts."""
import re
from .annotation import CONTACT, STAFF
from .sections import FIELDS, sections

LOCAL = re.compile(r"\b(?:per (?:treatment )?(?:group|arm|site|centre|center|cohort)|in each|revised|previously|instead of)\b", re.I)
SCREEN = re.compile(r"\bscreened to achieve (?:approximately )?([1-9]\d{0,5}) enrolled (?:subjects|patients|participants|to study intervention)\b", re.I)


def enrollment(raw, item):
    hits = {}
    if item["value"] != "unknown":
        if item['status'] == 'matched' and any(LOCAL.search(e['snippet']) for e in item['evidence']):
            return dict(value='unknown', status='ambiguous_count', evidence=[])
        hits[item['value']] = item
    label = re.compile(
        r"(?:total (?:planned )?(?:sample size|enrollment|enrolment)|planned total enrollment)"
        r"\s*:\s*(?:approximately )?([1-9]\d{0,5})(?: (?:participants|patients|subjects))?\.?", re.I)
    for page, text in enumerate(raw, 1):
        lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
        for i, line in enumerate(lines):
            match = label.fullmatch(line)
            if not match or (i + 1 < len(lines) and re.match(
                    r"^(?:(?:per|in each|for|each|at|to)\b|[-–/]|\()", lines[i+1], re.I)):
                continue
            count = int(match[1])
            hits.setdefault(count, dict(status="source_estimated_sample_size", value=count,
                                         evidence=[dict(page=page, snippet=line)]))
        for sentence in re.split(r"(?<=[.!?;]) ", " ".join(text.split())):
            if len(sentence)>500 or LOCAL.search(sentence) or re.search(
                    r"\b(?:not|prior|pilot|previous|cohort|substudy|each|subgroup|part [a-z0-9])\b",sentence,re.I):
                continue
            for m in SCREEN.finditer(sentence):
                if m.start() and sentence[m.start()-1] in '.,-0123456789':
                    continue
                if re.search(r"\d[.,]? $",sentence[:m.start()]):
                    continue
                count = int(m[1])
                hits.setdefault(count, dict(status="source_estimated_sample_size", value=count,
                                  evidence=[dict(page=page,snippet=m[0])]))
    if len(hits)>1:
        return dict(value="unknown",status="ambiguous_count",evidence=[])
    return next(iter(hits.values()),item)


def suggestions(raw):
    """Return fragments for manual selection only. Never assume a page ends a list."""
    result = {}
    spans = sections(raw, studio=True)
    for field in FIELDS:
        items = []
        for span in spans[field]:
            page = span['page']
            text = '\n'.join(' '.join(s.split()) for s in raw[page-1].splitlines() if s.strip())
            block = text[span['start']:span['end']]
            for chunk in re.split(r'(?m)(?=^(?:\d{1,3}[.)]|[•\uf0b7])\s)',block):
                quote = ' '.join(chunk.split())
                if (re.match(r'^(?:\d{1,3}[.)]|[•\uf0b7]) ',quote) and 8<=len(quote)<=1500
                        and not CONTACT.search(quote) and not STAFF.search(quote)
                        and not re.search(r'[\x00-\x1f\ufffd]',quote)):
                    items.append(dict(page=page,snippet=quote))
        if items:
            result[field]=items[:100]
    return result
