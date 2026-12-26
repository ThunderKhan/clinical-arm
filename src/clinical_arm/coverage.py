"""Separate Fold 0 evidence audit. Never rewrite pilot annotations or decisions."""
from collections import Counter
import json
import re

from .batch import AREAS, annotate, verify, model_input, request, SIZE, PATTERNS
from .cohort import training_ids, training_pages
from .dataset import read, save, encode, fingerprints
from .mapping import registry_to_pair
from .passages import passages
from .review import export_row

AREA = "therapeutic_area"


def extra_row(row, spec, pages, choices, registry):
    field = row["field"]
    if row["status"] == "human_reviewed":
        return row
    if row["status"] not in {"missing_passage", "unreviewed", "conflict"}:
        raise ValueError("cannot replace pilot evidence")
    ev = verify(pages, spec["span"])
    quote = ev["snippet"]
    result = dict(row, evidence=ev, source="v2")
    if field == AREA:
        area = spec["value"]
        result.update(category=area, registry_agrees=registry[field] == area, status="derived_review")
        if area not in AREAS or not result["registry_agrees"]:
            return result
        inputs = model_input(pages, choices, field, expanded=True)
        if not any(c["page"] == ev["page"] and quote in c["text"] for c in inputs):
            return dict(result, status="retrieval_miss")
        result.update(status="derived_silver", messages=[
            dict(role="user", content=request(field, inputs, expanded=True)),
            dict(role="assistant", content=encode({field: area, "evidence": quote}))])
        return result
    if field == SIZE:
        n = spec["value"]
        hits = choices[field]
        if type(n) is not int or n <= 0 or not any(
                c["value"] == n and c["page"] == ev["page"] and c["snippet"] == quote for c in hits):
            raise ValueError("selected count not in planned candidates")
        if row["status"] == "conflict" and not spec.get("reason", "").strip():
            raise ValueError("explain competing counts")
        label = registry[field]
        result["reason"] = spec.get("reason", "")
        if isinstance(label, dict) and label.get("type") == "Estimated" and label["count"] != n:
            return dict(result, status="registry_conflict")
        value = n
    else:
        value = [quote]
    inputs = model_input(pages, choices, field, expanded=True)
    evidence = [ev]
    if "continuation" in spec:
        following = verify(pages, spec["continuation"])
        if not field.endswith("_criteria") or following["page"] != ev["page"] + 1:
            raise ValueError("invalid continuation")
        evidence.append(following)
        result["continuation"] = following
        value.append(following["snippet"])
    if not all(any(c["page"] == part["page"] and part["snippet"] in c["text"]
                   for c in inputs) for part in evidence):
        return dict(result, status="retrieval_miss")
    return dict(result, status="silver", messages=[
        dict(role="user", content=request(field, inputs)),
        dict(role="assistant", content=encode({field: value}))])


def review_windows(pages, field):
    """Cross-page context for reviewers only. Never used as a label."""
    patterns = {
        "study_duration": r"(?:duration of (?:the )?(?:trial|study)|study duration|total duration)",
        "estimated_sample_size": r"(?:planned enrollment|sample size|number of (?:subjects|patients))",
        "objective": r"(?:primary aim|primary objective|purpose of (?:the |this )?study)",
        "target_patient_population": r"(?:study|target|patient) population",
    }
    pattern = re.compile(patterns.get(field, field.replace("_", " ").removesuffix("s") + "s?"), re.I)
    results = []
    for i, text in enumerate(pages):
        for match in pattern.finditer(text):
            if "..." in text[match.end():match.end()+60]:
                continue
            parts = [dict(page=i+1, snippet=text[max(0, match.start()-60):match.start()+1200])]
            if match.start()+1200 > len(text) and i+1 < len(pages) and pages[i+1]:
                parts.append(dict(page=i+2, snippet=pages[i+1][:1000]))
            results.append(parts)
            if len(results) == 2:
                return results
            break
    return results


def audit(data):
    lock = read(data / "cohort-v1.json")
    ids = training_ids(lock, 0)
    hashes = fingerprints(lock)
    pilot = read(data / "fold0-spans.json")
    extra = read(data / "fold0-extra.json")
    root = data / "expanded/fold-0"
    out = root / "v2"
    out.mkdir(exist_ok=True, parents=True)
    for name in ("report.json", "silver.jsonl", "derived.jsonl", "audit.jsonl"):
        (out / name).unlink(missing_ok=True)
    if set(ids) != set(pilot) or set(ids) != set(extra):
        raise ValueError("annotation cohort mismatch")
    records = []
    for study in ids:
        form = read(root / f"{study}.review.json")
        if (form["study_id"], form["fold"], form["sha256"]) != (study, 0, hashes[study]):
            raise ValueError("review fingerprint mismatch")
        if set(form["fields"]) != set(PATTERNS) or not extra[study].keys() <= PATTERNS.keys():
            raise ValueError("unexpected field set")
        registry = registry_to_pair(read(data / "records" / f"{study}.json"))
        if registry["nct_id"] != study:
            raise ValueError("registry ID mismatch")
        pages = [" ".join(t.split()) for t in training_pages(lock, 0, study, data / "protocols")]
        choices = passages(pages)
        approved = set()
        for field, decision in form["fields"].items():
            if decision["status"] == "approved":
                export_row(study, field, decision, dict(enumerate(pages, 1)))
                approved.add(field)
            elif decision["status"] != "pending":
                raise ValueError("unknown review status")
        for row in annotate(study, pages, pilot[study], approved, choices=choices, expanded=True):
            spec = extra[study].get(row["field"])
            if spec:
                if row["field"] == AREA and spec["span"] != pilot[study].get("study_title"):
                    raise ValueError("category evidence must be the indexed study title")
                row = extra_row(row, spec, pages, choices, registry)
            if row["status"] in {"unreviewed", "missing_passage", "conflict"}:
                row["review_windows"] = review_windows(pages, row["field"])
            records.append(row)
    silver = [r for r in records if r["status"] == "silver"]
    derived = [r for r in records if r["status"] == "derived_silver"]
    report = dict(derived_examples=len(derived), studies=len(ids), total=len(records), statuses=dict(Counter(r["status"] for r in records)),
                  silver_by_field={f:sum(r["field"] == f for r in silver) for f in PATTERNS})
    for name, rows in (("silver", silver), ("derived", derived), ("audit", records)):
        save(out / f"{name}.jsonl", "".join(encode(r)+"\n" for r in rows))
    save(out / "report.json", json.dumps(report, indent=2))
    return report
