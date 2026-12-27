"""Build local Fold 0 prompt groups. No labels in the exported inputs."""
import json

from step18_sections import (DATA_DIR, FIELDS, audit_rows, covers, fingerprints,
                             model_input, passages, read, save, sections,
                             training_ids, training_pages)
from clinical_arm.chunks import MAX_BYTES, pack, prompt_bytes
from clinical_arm.sections import extend_inputs


def main(data=DATA_DIR):
    lock = read(data / "cohort-v1.json")
    ids = sorted(training_ids(lock, 0))
    hashes = fingerprints(lock)
    root = data / "expanded/fold-0"
    rows = audit_rows(root, ids)
    out = root / "v3"
    records = []
    stats = {f: dict(chunks=0, overflow=0, labeled=0, before=0, retained=0,
                     together=0, max_bytes=0) for f in FIELDS}
    for study in ids:
        raw = training_pages(lock, 0, study, data / "protocols")
        pages = [" ".join(p.split()) for p in raw]
        choices = passages(pages)
        spans = sections(raw)
        for field in FIELDS:
            original = model_input(pages, choices, field, expanded=True)
            groups, overflow = pack(field, raw, original, spans[field])
            result = stats[field]
            result["chunks"] += len(groups)
            result["overflow"] += len(overflow)
            for group in groups:
                size = prompt_bytes(field, group)
                if size > MAX_BYTES:
                    raise ValueError("Prompt exceeds byte budget")
                result["max_bytes"] = max(result["max_bytes"], size)
            row = rows[study, field]
            if row["status"] in ("silver", "retrieval_miss"):
                before = extend_inputs(pages, original, spans[field])
                result["labeled"] += 1
                result["before"] += covers(before, row)
                result["retained"] += covers([p for g in groups for p in g], row)
                result["together"] += any(covers(g, row) for g in groups)
            records.append(json.dumps(dict(study_id=study, sha256=hashes[study],
                                           field=field, chunks=groups, overflow=overflow)))
    out.mkdir(exist_ok=True)
    save(out / "chunks.jsonl", "\n".join(records) + "\n")
    save(out / "chunk-report.json", json.dumps(stats, indent=2) + "\n")
    print(json.dumps(stats, indent=2))


if __name__ == "__main__":
    main()
