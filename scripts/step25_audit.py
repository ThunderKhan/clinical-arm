"""Offline error audit. Replay only new deterministic fallbacks on frozen predictions."""
import argparse
from collections import Counter
from pathlib import Path
import json
from step24_benchmark import ARMS, FIELDS, ROOT, detail, digest, prepare, read, summarize
from clinical_arm.evaluation import normalize
from clinical_arm.explicit import recover
from clinical_arm.passages import passages
from clinical_arm.batch import model_input
from clinical_arm.sections import sections, FIELDS as LISTS
from clinical_arm.guards import select_inputs


def classify(ref, item):
    truth, value = ref["value"], item["value"]
    if truth == "unknown":
        return "withheld" if value == "unknown" else "answer_on_unknown"
    if value == "unknown":
        return "no_answer"
    if normalize(value) == normalize(truth):
        return "exact"
    if isinstance(value, list) and isinstance(truth, list):
        joined = " ".join(f"{i}. {line}" for i, line in enumerate(value, 1))
        if len(value) > 1 and normalize([joined]) == normalize(truth):
            return "numbering_only"
        if set(normalize(value)) & set(normalize(truth)):
            return "partial_exact_items"
    return "other_mismatch"


def audit(docs, refs, folder):
    rows, replay, counts, config = [], {}, {a: Counter() for a in ARMS}, None
    for study, raw in docs.items():
        pages = [" ".join(p.split()) for p in raw]
        spans = sections(raw, studio=True)
        choices = passages(pages)
        for arm in ARMS:
            record = read(folder / f"{study}-{arm}.json")
            result = record["result"]
            config = config or record["identity"]["config"]
            if (record["identity"] != dict(study=study, arm=arm, config=config)
                    or digest(result) != record["digest"] or set(result["fields"]) != set(FIELDS)
                    or config["references"] != digest(refs)):
                raise ValueError("Inconsistent run")
            for f, item in result["fields"].items():
                ref = refs[study + "/" + f]
                inputs = model_input(pages, choices, f, expanded=True)
                if arm == "studio":
                    inputs = select_inputs(f, pages, spans, inputs)[0]
                available = [any(p["page"] == e["page"] and e["snippet"] in p["text"]
                                 for p in inputs) for e in ref["evidence"]]
                category = classify(ref, item)
                counts[arm][category] += 1
                row = dict(study=study, field=f, variant=arm, status=item["status"],
                           outcome=category, available=sum(available), expected=len(available))
                if arm == "studio":
                    new = recover(f, raw, item)
                    if new is not item:
                        result["fields"][f] = detail(new, pages)
                        row["recovery"] = new
                        row["after"] = classify(ref, new)
                rows.append(row)
            if arm == "studio":
                replay[study] = result
    metrics = summarize(docs, refs, replay)
    for name in ("seconds", "median_document_seconds"):
        del metrics["overall"][name]
    return dict(original=counts, deterministic_replay=metrics, rows=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--references", type=Path, default=ROOT / "references.json")
    parser.add_argument("--adapter", type=Path, default=Path("models/clinical-arm-v3.zip"))
    parser.add_argument("--folder", type=Path, default=ROOT / "benchmark")
    args = parser.parse_args()
    report = audit(*prepare(args.references, args.adapter), args.folder)
    (args.folder / "audit.json").write_text(json.dumps(report, indent=2), encoding="utf8")
    print(report["original"], report["deterministic_replay"]["overall"])
