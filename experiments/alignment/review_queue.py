"""Build private, ordered registry lists for comparison against PDF pages."""

import json, re, sys, hashlib
from collections import Counter, defaultdict
from pathlib import Path
from align import norm


def signature(text):
    text = re.sub(r"^\s*\d{1,2}[.)]\s+", "", norm(text))
    return re.findall(
        r"[<>!=]=?|[+−-]?\d+(?:[.,]\d+)*|[%/]|\b(?:mg|g|kg|ug|μg|mcg|mmol|ml|l|dl|mmhg|cm|m|years?|months?|days?|weeks?|hours?|minutes?|no|never|not|without|except|unless|negative|positive|absence|more|less|least|most|above|below|under|over|within|before|after|and|or)\b",
        text,
    )


def classify(text, hit):
    raw = hit["snippet"]
    if signature(text) != signature(raw):
        return "quarantine"
    if norm(text) in norm(raw):
        return "normalized_substring"
    if hit["ratio"] >= 80:
        return "near_text"
    if hit["cosine"] >= 0.75:
        return "semantic_candidate"
    return "weak"


def key(r):
    return r["study"], r["field"], r["ordinal"]


def read(path):
    return [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]


def build(train, hits, out):
    rows = read(train)
    digest = hashlib.sha256(train.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
    if digest != "03ccd83c3e4ecc373df19deeea68092d757cf400490cfa9dd2b33b30c1b51ab9":
        raise ValueError("Pilot training snapshot changed")
    index = {}
    for r in read(hits):
        if key(r) in index:
            raise ValueError("Duplicate retrieval")
        index[key(r)] = r
    groups = defaultdict(list)
    counts = Counter()
    for row in rows:
        if row["pages"]:
            tag = "literal_page"
        else:
            result = index.pop(key(row))
            if result["text"] != row["text"]:
                raise ValueError("Criterion changed")
            row["hits"] = result["hits"]
            for hit in row["hits"]:
                hit["review"] = classify(row["text"], hit)
            tag = row["hits"][0]["review"]
        counts[tag] += 1
        row.update(priority=tag, decision=None)
        groups[key(row)[:2]].append(row)
    if index:
        raise ValueError("Unexpected extra retrieval")
    with out.open("x", encoding="utf8") as f:
        for (study, field), items in groups.items():
            print(
                json.dumps(
                    dict(study=study, field=field, items=items, complete_verified=False)
                ),
                file=f,
            )
    print(
        json.dumps(dict(lists=len(groups), criteria=len(rows), counts=counts), indent=2)
    )


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
