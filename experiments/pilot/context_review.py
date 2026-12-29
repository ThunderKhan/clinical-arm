"""Local review evidence and exploratory rejection detection. No production writes."""
import argparse
import json
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

import pymupdf
from sklearn.feature_extraction import DictVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix, average_precision_score
from sklearn.model_selection import GroupKFold, cross_val_predict
from sklearn.pipeline import make_pipeline

from review_external import select


def join(raw, exports):
    digest = sha256(raw).hexdigest()
    tasks = select(map(json.loads, raw.splitlines()))
    index = {(t["requested"], t["row"]): t for t in tasks}
    if len(index) != len(tasks):
        raise ValueError("Duplicate candidate")
    seen = set()
    rows = []
    for export in exports:
        if export["digest"] != digest or export.get("review_only") is not True:
            raise ValueError("Review does not match this inventory")
        for d in export["decisions"]:
            key = d["requested"], d["row"]
            if key in seen or key not in index or d["choice"] not in ("accept", "reject", "unsure"):
                raise ValueError(f"Invalid or repeated decision {key}")
            seen.add(key)
            t = index[key]
            h = t["hit"]
            if any(d[k] != h[k] for k in ("study", "sha256", "page", "offset")):
                raise ValueError(f"Evidence mismatch {key}")
            rows.append(dict(**d, field=t["field"], text=t["text"], filename=h["filename"],
                             digest=digest, review_only=True))
    used = {r[k] for r in rows for k in ("study", "requested")}
    reserved = sorted({t["hit"]["study"] for t in tasks
                       if not used.intersection((t["requested"], t["hit"]["study"]))})
    return rows, reserved


def enrich(row, path):
    data = path.read_bytes()
    if sha256(data).hexdigest() != row["sha256"]:
        raise ValueError("Changed PDF")
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        if not 1 <= row["page"] <= len(doc):
            raise ValueError("Invalid page")
        page = " ".join(doc[row["page"] - 1].get_text().split())
    i = row["offset"]
    text = " ".join(row["text"].split())
    if i < 0 or not text or not page.startswith(text, i):
        raise ValueError(f"Cannot verify {row['study']} row {row['row']}")
    end = i + len(text)
    return dict(row, before=page[max(0, i-600):i], after=page[end:end+600])


def features(r, context):
    value = r["text"].strip()
    f = {"short": len(value.split()) < 6, "sentence": value.endswith("."),
         "lower": value[0].islower(), "numeric": bool(re.search(r"\d", value))}
    if context:
        left, right = r["before"].rstrip(), r["after"].lstrip()
        f.update(embedded=bool(left and left[-1].isalpha()),
                 continuation=bool(right and right[0].islower()),
                 parent=bool(re.search(r":.{0,120}$", left)),
                 conjunction=bool(re.search(r"\b(and|or)$", value, re.I)),
                 definition=bool(re.search(r"defined as|defined by", right[:90], re.I)))
    return f


def evaluate(rows):
    items = [r for r in rows if r["choice"] != "unsure"]
    items.sort(key=lambda r: (r["study"], r.get("row", 0), r["text"]))
    y = [int(r["choice"] == "reject") for r in items]
    groups = [r["study"] for r in items]
    folds = list(GroupKFold(5).split(items, y, groups))
    report = {"studies": len(set(groups)), "decisions": dict(Counter(r["choice"] for r in rows))}
    for mode in ("text", "context"):
        x = [features(r, mode == "context") for r in items]
        model = make_pipeline(DictVectorizer(), LogisticRegression(class_weight="balanced"))
        scores = cross_val_predict(model, x, y, cv=folds, method="predict_proba")[:, 1]
        tn, fp, fn, tp = confusion_matrix(y, scores >= .5, labels=[0, 1]).ravel().tolist()
        report[mode] = dict(rejections_found=tp, missed=fn, false_flags=fp, accepted_kept=tn,
                            rejection_AP=round(float(average_precision_score(y, scores)), 3))
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("reviews", type=Path)
    args = parser.parse_args()
    names = ["review-1", "review-screened-1", "review-screened-2", "review-fresh-1"]
    exports = [json.loads((args.reviews / (name+".json")).read_text(encoding="utf8")) for name in names]
    raw = (args.root / "page-audit/matches.jsonl").read_bytes()
    rows, reserved = join(raw, exports)
    if any(len(e["decisions"]) != 20 for e in exports):
        raise ValueError("Expected four complete pilot batches")
    base = (args.root / "protocols").resolve()
    evidence = []
    for row in rows:
        path = (base / row["study"] / row["filename"]).resolve()
        if not path.is_relative_to(base):
            raise ValueError("Invalid protocol path")
        evidence.append(enrich(row, path))
    report = evaluate(evidence)
    report["reserved_native_studies"] = len(reserved)
    out = args.root / "evidence-review" / "context-pilot.json"
    out.parent.mkdir(exist_ok=True, parents=True)
    payload = dict(report=report, reserved=reserved, evidence=evidence)
    tmp = out.with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf8")
    tmp.replace(out)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
