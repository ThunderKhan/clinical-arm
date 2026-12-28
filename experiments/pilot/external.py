"""Registry classification experiment. No protocol labels or production writes."""
from collections import defaultdict
from pathlib import Path
import json
import re
import sys

from sklearn.metrics import f1_score
from challenger import classifier, ROOT


def key(text):
    return " ".join(text.casefold().split())


def leaf_rows(text):
    parts = re.split(r"(?im)^[ \t]*(inclusion|exclusion) criteria:[ \t]*$", text)
    if len(parts) != 5 or parts[0].strip() or [parts[i].lower() for i in (1,3)] != ["inclusion","exclusion"]:
        return []
    rows = []
    for field, block in zip(("inclusion","exclusion"), parts[2::2]):
        lines = [s.strip() for s in block.splitlines() if s.strip()]
        if not lines:
            return []
        for line in lines:
            m = re.fullmatch(r"(?:[-*•]|\d+[.)])\s+(.+)", line)
            if not m:
                return []
            rows.append((field, m[1]))
    return rows


def extract(folder, name):
    trials = set()
    rows = []
    for p in sorted(folder.rglob("NCT*.txt")):
        study = p.stem.split("_")[0]
        if not re.fullmatch(r"NCT\d{8}", study):
            raise ValueError(p)
        trials.add(study)
        if not p.with_suffix(".ann").stat().st_size:
            continue
        text = p.read_text(encoding="utf-8-sig")
        if name == "leaf":
            items = leaf_rows(text)
        else:
            field = {"inc":"inclusion","exc":"exclusion"}[p.stem.split("_")[1]]
            items = [(field, s.strip()) for s in text.splitlines() if s.strip()]
        for field, value in items:
            if key(value).strip(" .:") not in ("none","n/a","not applicable"):
                rows.append((study, field, value))
    return trials, rows


def evaluate(chia, leaf, protocols, pilot):
    ids = json.loads((ROOT/"split.json").read_text())["studies"]
    held = {r["nct_id"] for r in json.loads((ROOT/"evaluation-v1.json").read_text())}
    local = {p.stem for p in protocols.glob("NCT*.pdf")}
    if not local:
        raise ValueError("Missing protocol directory")
    blocked = held | local | set(ids["train"]) | set(ids["validation"])
    base, val = [], []
    for part, target in (("train",base),("validation",val)):
        for line in (pilot/(part+".jsonl")).read_text(encoding="utf8").splitlines():
            row = json.loads(line)
            if row["study"] in held or row["study"] not in ids[part]:
                raise ValueError("Study leakage")
            if not row["train_overlap"]:
                target.append((row["text"],row["field"]))
    if set(ids["train"]) & set(ids["validation"]):
        raise ValueError("Overlapping partitions")
    reserved = {key(t) for t,_ in base+val}
    stats = dict(local_pdfs=len(local), base=len(base), validation=len(val))
    pools = {}
    previous = set()
    for name, folder in (("chia",chia),("leaf",leaf)):
        trials, rows = extract(folder,name)
        if len(trials) != {"chia":1000,"leaf":1006}[name]:
            raise ValueError("Unexpected corpus size")
        pool = defaultdict(set)
        for study, field, text in rows:
            if study not in blocked | previous and key(text) not in reserved:
                pool[key(text)].add(field)
        pools[name] = pool
        stats[name] = dict(trials=len(trials), pdf_overlap=len(trials & local),
                           held_overlap=len(trials & held), prior_overlap=len(trials & previous),
                           parsed_rows=len(rows), unique_unambiguous=sum(len(v)==1 for v in pool.values()))
        previous.update(trials)
    tests = {}
    for names in ((), ("chia",), ("leaf",), ("chia","leaf")):
        merged = defaultdict(set)
        for name in names:
            for text, labels in pools[name].items():
                merged[text].update(labels)
        data = base + [(t,next(iter(v))) for t,v in merged.items() if len(v)==1]
        x,y = zip(*data)
        vx,vy = zip(*val)
        pred = classifier(False).fit(x,y).predict(vx)
        tests["+".join(("pilot",)+names)] = dict(train=len(data), correct=int((pred==vy).sum()),
                                                  macro_f1=round(f1_score(vy,pred,average="macro"),4))
    return dict(audit=stats, comparisons=tests)


if __name__ == "__main__":
    print(json.dumps(evaluate(*map(Path,sys.argv[1:])),indent=2))
