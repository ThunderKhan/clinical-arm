"""Audit long-section retrieval on Fold 0 training protocols only."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.batch import model_input
from clinical_arm.cohort import training_ids, training_pages
from clinical_arm.config import DATA_DIR
from clinical_arm.dataset import fingerprints, read, save
from clinical_arm.passages import passages
from clinical_arm.sections import FIELDS, extend_inputs, sections


def covers(inputs, row):
    parts = [row["evidence"]]
    if "continuation" in row:
        parts.append(row["continuation"])
    return all(any(p["page"] == e["page"] and e["snippet"] in p["text"]
                   for p in inputs) for e in parts)


def audit_rows(root, ids):
    rows = {}
    with (root / "v2/audit.jsonl").open(encoding="utf-8") as stream:
        for row in map(json.loads, stream):
            key = row["study_id"], row["field"]
            if key[0] not in ids or key in rows:
                raise ValueError("Unexpected or duplicate Fold 0 audit entry")
            rows[key] = row
    if any((s, f) not in rows for s in ids for f in FIELDS):
        raise ValueError("Incomplete audit. Run step14_coverage.py first")
    return rows


def main(data=DATA_DIR):
    lock = read(data / "cohort-v1.json")
    ids = sorted(training_ids(lock, 0))
    hashes = fingerprints(lock)
    root = data / "expanded/fold-0"
    rows = audit_rows(root, ids)
    report = {f: dict(added_studies=0, multi_page=0, v2_chars=0, added_chars=0,
                      labeled=0, v2_hits=0, extended_hits=0) for f in FIELDS}
    records = []
    for study in ids:
        raw = training_pages(lock, 0, study, data / "protocols")
        pages = [" ".join(t.split()) for t in raw]
        choices = passages(pages)
        spans = sections(raw)
        for field in FIELDS:
            before = model_input(pages, choices, field, expanded=True)
            after = extend_inputs(pages, before, spans[field])
            added = after[len(before):]
            stats = report[field]
            stats["added_studies"] += bool(added)
            stats["multi_page"] += len({p["page"] for p in added}) > 1
            stats["v2_chars"] += sum(len(p["text"]) for p in before)
            stats["added_chars"] += sum(len(p["text"]) for p in added)
            row = rows[study, field]
            if row["status"] in ("silver", "retrieval_miss"):
                stats["labeled"] += 1
                stats["v2_hits"] += covers(before, row)
                stats["extended_hits"] += covers(after, row)
        records.append(json.dumps(dict(study_id=study, sha256=hashes[study], spans=spans)))
    out = root / "v3"
    out.mkdir(exist_ok=True)
    save(out / "sections.jsonl", "\n".join(records) + "\n")
    save(out / "report.json", json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
