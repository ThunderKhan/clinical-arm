"""Triage pending fields. Machine suggestions never change reviewer decisions."""
from collections import Counter
import json
import re

from .review import FIELDS, run, save

SIZE = "estimated_sample_size"


def terms(text):
    return set(re.findall(r"\b\w{4,}\b|\b\d+\b", text.casefold()))


def references(field, label):
    if isinstance(label, list):
        return [item["measure"] for item in label if item.get("measure")]
    if not isinstance(label, str) or label == "unknown":
        return []
    if field.endswith("_criteria"):
        return [line.strip(" *-") for line in label.splitlines() if line.strip()]
    return [label]


def rank(field, choices, label):
    """Return priority, rationale, ranked passages and optional weak item."""
    if not choices:
        return "high", "no passage", [], None
    if field == SIZE:
        totals = {c["value"] for c in choices}
        if len(totals) != 1:
            return "high", "multiple possible counts", choices, None
        if not isinstance(label, dict) or str(label.get("type")).lower() != "estimated":
            return "high", "no comparable registry estimate", choices, None
        if label.get("count") not in totals:
            return "high", "different planned totals", choices, None
        return "normal", "matching count requires scope check", choices, None

    refs = references(field, label)
    vocab = terms(" ".join(refs))
    ranked = []
    for c in choices:
        text = c["snippet"]
        overlap = len(terms(text) & vocab)
        score = overlap / max(1, len(vocab))
        ranked.append(dict(c, coverage=round(score, 4)))
    ranked.sort(key=lambda c: (-c["coverage"], c["page"]))
    # Only suggest a literal item, never infer an entire list from a single match.
    for candidate in ranked:
        for ref in refs:
            phrase = " ".join(ref.split())
            if len(terms(phrase)) < 5 or phrase.endswith((":", ",", " and", " or")):
                continue
            match = re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)",
                              candidate["snippet"], re.I)
            if match:
                item = {"page": candidate["page"], "snippet": match.group()}
                return "low", "literal registry item, check context", ranked, item
    if ranked[0]["coverage"] < 0.2:
        return "high", "limited registry overlap", ranked, None
    return "normal", "word overlap only", ranked, None


def build(data):
    root = data / "review"
    queue, silver = [], []
    for name in ("queue.jsonl", "silver.jsonl"):
        (root / name).unlink(missing_ok=True)
    run(data)  # refresh PDF evidence and validate review fingerprints
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    for trial in manifest["trials"]:
        study = trial["nct_id"]
        pair = json.loads((data / "pairs" / f"{study}_output.json").read_text(encoding="utf-8"))
        if pair["nct_id"] != study:
            raise ValueError(f"registry ID mismatch for {study}")
        form = json.loads((root / f"{study}.review.json").read_text(encoding="utf-8-sig"))
        choices = json.loads((root / f"{study}.candidates.json").read_text(encoding="utf-8"))
        for field in FIELDS:
            if form["fields"][field]["status"] != "pending":
                continue
            level, reason, ranked, item = rank(field, choices[field], pair.get(field))
            key = dict(study_id=study, field=field, sha256=form["sha256"])
            queue.append(dict(key, priority=level, reason=reason, candidates=ranked[:3]))
            if item:
                silver.append(dict(key, source="machine", scope="item", evidence=[item]))
    queue.sort(key=lambda row: ("high", "normal", "low").index(row["priority"]))
    for name, rows in (("queue", queue), ("silver", silver)):
        save(root / f"{name}.jsonl", "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows))
    return {"pending": len(queue), "silver_items": len(silver),
            "priority": dict(Counter(r["priority"] for r in queue))}
