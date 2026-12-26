"""Strict field-level scoring. Keep failed generations in the denominator."""
from statistics import median

from .batch import AREAS
from .ranking import SIZE


def normalize(value):
    if isinstance(value, list):
        return sorted(" ".join(v.casefold().split()) for v in value)
    return value


def check_reference(field, ref, pages):
    value = ref["value"]
    evidence = ref["evidence"]
    if value == "unknown" and evidence == []:
        return
    if not isinstance(evidence, list) or not evidence:
        raise ValueError("Reference needs evidence")
    for item in evidence:
        p, text = item["page"], item["snippet"]
        if (type(p) is not int or not 1 <= p <= len(pages) or not isinstance(text, str)
                or not text.strip() or text not in pages[p-1]):
            raise ValueError("Invalid page or excerpt")
    if field == SIZE:
        valid = type(value) is int and value > 0
    elif field == "therapeutic_area":
        valid = value in AREAS
    else:
        valid = value == [item["snippet"] for item in evidence]
    if not valid:
        raise ValueError("Invalid reference value")


def score(rows):
    tp = fp = fn = missing = abstained = valid = schema = unsupported = filled = 0
    times = []
    for truth, pred in rows:
        status = pred["status"]
        known = truth != "unknown"
        answered = status in ("matched", "derived")
        correct = answered and normalize(truth) == normalize(pred["value"])
        tp += correct
        fp += answered and not correct
        fn += known and not correct
        missing += not known
        abstained += not known and status == "abstained"
        valid += status != "invalid_json"
        schema += status not in ("invalid_json", "invalid_shape")
        unsupported += status == "unsupported"
        filled += answered
        times.append(pred["seconds"])
    n = len(times)
    return dict(n=n, tp=tp, fp=fp, fn=fn,
                precision=tp/(tp+fp) if tp+fp else None,
                recall=tp/(tp+fn) if tp+fn else None,
                f1=2*tp/(2*tp+fp+fn) if tp+fp+fn else None,
                json_valid=valid/n, schema_valid=schema/n, filled=filled/n,
                missing=missing, correct_abstentions=abstained, unsupported=unsupported,
                median_seconds=median(times))
