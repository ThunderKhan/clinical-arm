"""Development diagnostics only. Keep chunk failures visible even after merging."""
from collections import Counter, defaultdict
from math import isfinite

from .baseline import validate
from .evaluation import score, excerpt_score, normalize
from .sections import FIELDS


def prediction(result, field, inputs, candidates):
    elapsed = result["seconds"]
    if (not isinstance(result["raw"], str) or type(elapsed) not in (int, float)
            or not isfinite(elapsed) or elapsed < 0):
        raise ValueError("Invalid generation")
    status, value, _ = validate(result["raw"], field, inputs, candidates, expanded=True)
    return dict(status=status, value=value, seconds=elapsed)


def merge(parts):
    quotes = {}
    for part in parts:
        if part["status"] == "matched":
            for text in part["value"]:
                quotes.setdefault(normalize([text])[0], text)
    return dict(status="matched" if quotes else "unanswered",
                value=list(quotes.values()) if quotes else "unknown",
                seconds=sum(p["seconds"] for p in parts))


def summarize(rows, calls, lists=False):
    metrics = score(rows)
    for key in ("json_valid", "schema_valid", "unsupported"):
        del metrics[key]
    metrics["exact_accuracy"] = metrics["tp"] / len(rows)
    statuses = Counter(p["status"] for p in calls)
    metrics["calls"] = len(calls)
    metrics["statuses"] = dict(statuses)
    metrics["json_valid_per_call"] = 1 - statuses["invalid_json"] / len(calls) if calls else None
    if lists:
        metrics["excerpts"] = excerpt_score(rows)
    return metrics


def evaluate(runs, tasks, cases):
    if set(runs) != {"v2", "v3"} or any(set(r) != set(tasks) for r in runs.values()):
        raise ValueError("Incomplete or unexpected development run")
    output = {}
    for variant, results in runs.items():
        overall, lists, chunked, calls = [], [], [], []
        fields = defaultdict(list)
        for key, case in cases.items():
            field, truth = case["field"], case["truth"]
            if truth == "unknown":
                raise ValueError("Expected known development targets")
            pred = prediction(results[key], field, case["inputs"], case["candidates"])
            overall.append((truth, pred))
            fields[field].append((truth, pred))
            if field in FIELDS:
                lists.append((truth, pred))
                parts = [prediction(results[f"{key}/{i}"], field, group, [])
                         for i, group in enumerate(case["groups"])]
                calls.extend(parts)
                chunked.append((truth, merge(parts)))
        output[variant] = dict(
            overall=summarize(overall, [p for _, p in overall]),
            lists=summarize(lists, [p for _, p in lists], True),
            chunked_lists=summarize(chunked, calls, True),
            by_field={f: summarize(rows, [p for _, p in rows], f in FIELDS)
                      for f, rows in fields.items()},
            untested_lists=sorted(set(FIELDS) - fields.keys()),
            overflow=sum(c.get("overflow", 0) for c in cases.values()))
    return output
