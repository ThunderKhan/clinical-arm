"""Export partial examples separately from full-field supervision."""
from collections import Counter
import json

from step18_sections import DATA_DIR, audit_rows, read, save, training_ids
from clinical_arm.list_labels import build


def main():
    root = DATA_DIR / "expanded/fold-0"
    lock = read(DATA_DIR / "cohort-v1.json")
    audit = audit_rows(root, training_ids(lock, 0))
    specs = read(DATA_DIR / "fold0-list-spans.json")
    with (root / "v3/chunks.jsonl").open(encoding="utf-8") as stream:
        examples = build(lock, map(json.loads, stream), audit, specs)
    out = root / "v3/list-examples.jsonl"
    save(out, "".join(json.dumps(row) + "\n" for row in examples))
    print(json.dumps(dict(studies=len({x["study_id"] for x in examples}),
                          partial_examples=len(examples), items=2 * len(examples),
                          by_field=Counter(x["field"] for x in examples)), indent=2))
    print(out)


if __name__ == "__main__":
    main()
