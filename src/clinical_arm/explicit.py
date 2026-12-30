"""Conservative source-only recovery. Never use registry values or the answer key."""
import re

_PHASE = re.compile(
    r"(?:(?:clinical|study|trial) +)?phase(?: of development)? *:? *"
    r"((?:[0-4]|iv|iii?|i)[ab]?(?: */ *(?:[1-4]|iv|iii?|i)[ab]?)?)", re.I)
_COUNT = r"(?P<count>[1-9]\d{0,2}(?:,\d{3})+|[1-9]\d{0,6})"
_PEOPLE = r"(?:patients|subjects|participants|individuals|volunteers)\b"
_APPROX = r"(?:(?:a maximum of |up to )?(?:approximately |about )?)"
_PLANS = [
    re.compile(pattern, re.I) for pattern in (
        r"\b(?:the|this) (?:study|trial) (?:plans to|will|aims to) (?:enroll?|recruit) "
        + _APPROX + _COUNT + " " + _PEOPLE,
        r"\b(?:planned|target|estimated) (?:enrolment|enrollment|sample size) *:? *"
        + _APPROX + _COUNT + " " + _PEOPLE,
        r"\b(?:a total of |in total,? |a maximum of )" + _APPROX + _COUNT + " " + _PEOPLE
        + r"(?: [^.;:!?\d]{1,110}?)? (?:will be|are (?:planned|expected) to be) "
          r"(?:enrolled|recruited|randomi[sz]ed)\b",
        r"(?<![\w.,])" + _COUNT + " " + _PEOPLE + r" \(\d+ per (?:arm|group)\)",
    )
]
_LOCAL = re.compile(r"\b(?:per (?:site|center|centre|arm|group|cohort)|each|substudy|"
                    r"previous|prior|pilot|subgroup|cohort|part [a-z0-9]|at (?:this|our) site|"
                    r"not|instead|up from|reduced from)\b", re.I)


def recover(field, raw_pages, item):
    if item["value"] != "unknown" or field not in ("phase", "estimated_sample_size"):
        return item
    hits = {}
    for page, raw in enumerate(raw_pages, 1):
        if field == "phase":
            if page > 5:
                break
            rows = [" ".join(line.split()) for line in raw.splitlines() if line.strip()]
            for i, text in enumerate(rows):
                # A table cell may be emitted on the line after its label.
                if (i + 1 < len(rows) and re.fullmatch(
                        r"(?:(?:clinical|study|trial) )?phase(?: of development)? *:", text, re.I)):
                    text += " " + rows[i + 1]
                match = _PHASE.fullmatch(text)
                if match:
                    key = match[1].lower().replace(" ", "")
                    roman = {"i": "1", "ii": "2", "iii": "3", "iv": "4"}
                    key = re.sub(r"iv|i{1,3}", lambda m: roman[m[0]], key)
                    hits.setdefault(key, ([text], page, text))
            continue
        text = " ".join(raw.split())
        for pattern in _PLANS:
            for match in pattern.finditer(text):
                before = re.split(r"[.!?;]", text[max(0, match.start()-90):match.start()])[-1]
                after = re.split(r"[.!?;]", text[match.end():match.end()+120])[0]
                if _LOCAL.search(before + " " + after) or _LOCAL.search(match[0].split("(")[0]):
                    continue
                count = int(match["count"].replace(",", ""))
                hits.setdefault(count, (count, page, match[0]))
    if len(hits) != 1:
        return item
    value, page, snippet = next(iter(hits.values()))
    return dict(status="source_" + field, value=value, evidence=[dict(page=page, snippet=snippet)])
