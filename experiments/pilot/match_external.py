"""Locate literal registry text on audited pages for review only."""
from collections import Counter, defaultdict
from pathlib import Path
import json
import re
import sys

from audit_external import flags, save
from external import extract

ROOT = Path(__file__).parent


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def locate(text, pages):
    query = " ".join(text.split())
    if not query:
        raise ValueError("Empty criterion")
    hits = []
    for meta, passage in pages:
        start = passage.find(query)
        while start >= 0:
            end = start + len(query)
            before = passage[:start]
            after = passage[end:]
            if not (before[-1:].isalnum() or after[:1].isalnum()
                    or (query[-1].isdigit() and re.match(r"[.,]\d", after))
                    or (query[0].isdigit() and re.search(r"\d[.,]$", before))):
                hits.append(dict(**meta, offset=start, context=passage[max(0,start-100):end+100]))
            start = passage.find(query, start + 1)
    return hits


def classify(hits):
    if any(h["source"] == "native" and not h["issues"] for h in hits):
        return "native"
    if any(h["source"] == "native" for h in hits):
        return "flagged_native"
    if hits:
        return "ocr_only"
    return "unmatched"


def sources(folder, row):
    digest = row["sha256"]
    if not re.fullmatch("[0-9a-f]{64}", digest):
        raise ValueError("Invalid digest")
    cache = read(folder / (digest + ".json"))
    if cache["sha256"] != digest or len(cache["pages"]) != row["pages"]:
        raise ValueError("Page cache mismatch")
    for n, page in enumerate(cache["pages"], 1):
        if page["page"] != n:
            raise ValueError("Unexpected page order")
        for source in ("native", "ocr"):
            text = page.get(source)
            if text:
                meta = dict(study=row["study"], filename=row["filename"], sha256=digest,
                            page=n, source=source, issues=flags(text))
                yield meta, " ".join(text.split())


def run(root):
    folder = root / "page-audit"
    if read(folder / "summary.json")["ocr_pending"]:
        raise ValueError("Finish OCR before matching")
    blocked = {s["nct_id"] for s in read(ROOT / "evaluation-v1.json")}
    blocked.update(read(ROOT / "split.json")["studies"]["validation"])
    documents = defaultdict(list)
    for row in read(root / "download-report.json"):
        if {row["study"],row["requested"]} & blocked:
            raise ValueError("Protected study in inventory")
        documents[row["requested"]].append(row)
    labels = defaultdict(list)
    leaf, = (root / "leaf").rglob("leaf_clinical_trials")
    for name, path, expected in (("chia",root/"chia",1000), ("leaf",leaf,1006)):
        trials, rows = extract(path, name)
        if len(trials) != expected:
            raise ValueError("Unexpected corpus size " + name)
        for study, field, text in rows:
            if study in documents:
                labels[study].append((name,field,text))
    counts = Counter()
    matched = set()
    tmp = folder / "matches.tmp"
    with tmp.open("w", encoding="utf8") as out:
        for study, items in sorted(labels.items()):
            pages = [p for doc in documents[study] for p in sources(folder,doc)]
            for ordinal, (name, field, text) in enumerate(items,1):
                hits = locate(text, pages)
                status = classify(hits)
                counts[status] += 1
                if hits:
                    matched.add(study)
                record = dict(requested=study, corpus=name, field=field, row=ordinal,
                              text=text, status=status, hits=hits, review_only=True)
                print(json.dumps(record), file=out)
    summary = dict(studies=len(documents), studies_with_parsed_criteria=len(labels),
                   studies_without_parsed_criteria=len(documents)-len(labels),
                   studies_with_hits=len(matched), criteria=sum(counts.values()),
                   counts=dict(counts))
    tmp.replace(folder / "matches.jsonl")
    save(folder / "match-summary.json", summary)
    return summary


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2))
