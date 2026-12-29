"""Paired development-only comparison of V2 and V3, with a separate chunk arm."""
import argparse
from collections import Counter, defaultdict
import json
from pathlib import Path

from step17_evaluate import ADAPTERS, REVISION, digest, notebook, unique_keys
from step21_colab_v3 import DATA_DIR, load_pinned, read, save, split_rows
from clinical_arm.development import evaluate
from clinical_arm.baseline import validate
from clinical_arm.batch import model_input, request
from clinical_arm.chunks import pack
from clinical_arm.cohort import training_pages
from clinical_arm.passages import passages
from clinical_arm.sections import FIELDS, sections

DATA_HASH = "47887deb42d226f92de4d269cefec8c0329733fdd1428299d7ffd739dd9928b7"
V3 = "7c57de8b3e4b22036bf09264d0d5d78982cebb441b9983d4d12e8b29d2bb402b"


def prepare(data):
    root = data / "expanded/fold-0/v3"
    rows = load_pinned(root / "colab/fold0-v3.jsonl", DATA_HASH, "\n")
    lock = read(data / "cohort-v1.json")
    studies = defaultdict(list)
    for row in split_rows(rows)["validation"]:
        studies[row["study_id"]].append(row)
    tasks, cases = {}, {}
    for study, records in sorted(studies.items()):
        raw = training_pages(lock, 0, study, data / "protocols")
        pages = [" ".join(t.split()) for t in raw]
        choices, spans = passages(pages), sections(raw)
        for row in records:
            field = row["field"]
            key = study + "/" + field
            inputs = model_input(pages, choices, field, expanded=True)
            prompt = request(field, inputs, expanded=True)
            if prompt != row["messages"][0]["content"]:
                raise ValueError("Development prompt changed: " + key)
            tasks[key] = prompt
            truth = json.loads(row["messages"][1]["content"])[field]
            status, _, _ = validate(row["messages"][1]["content"], field, inputs,
                                    choices[field], expanded=True)
            case = dict(replay=status, field=field, truth=truth, inputs=inputs, candidates=choices[field])
            if field in FIELDS:
                groups, overflow = pack(field, raw, inputs, spans[field])
                case.update(groups=groups, overflow=len(overflow))
                for i, group in enumerate(groups):
                    tasks[f"{key}/{i}"] = request(field, group, expanded=True)
            cases[key] = case
    return tasks, cases


def run(data, predictions=None):
    tasks, cases = prepare(data)
    payload = json.dumps(tasks, sort_keys=True).encode()
    expected = dict(prompts=digest(payload), v2=ADAPTERS["v2"], v3=V3)
    out = data / "expanded/fold-0/v3/compare"
    out.mkdir(exist_ok=True)
    if predictions is None:
        (out / "dev-prompts.json").write_bytes(payload)
        save(out / "Compare_V2_V3.ipynb", json.dumps(notebook(expected), indent=1))
        print(len(cases), "validation cases,", len(tasks)-len(cases), "additional chunk prompts per adapter")
        print(dict(Counter(c["field"] for c in cases.values())))
        print("Reference replay:", dict(Counter(c["replay"] for c in cases.values())))
        print("Overflow excerpts:", sum(c.get("overflow", 0) for c in cases.values()))
    else:
        report = json.loads(predictions.read_text(encoding="utf8"), object_pairs_hook=unique_keys)
        if report["inputs"] != expected or report["revision"] != REVISION:
            raise ValueError("Unexpected inputs or revision")
        metrics = evaluate(report["runs"], tasks, cases)
        save(out / "dev-metrics.json", json.dumps(metrics, indent=2))
        for variant, arms in metrics.items():
            for name in ("overall", "lists", "chunked_lists"):
                print(variant, name, arms[name])
    print(out)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--score", type=Path)
    run(DATA_DIR, parser.parse_args().score)
