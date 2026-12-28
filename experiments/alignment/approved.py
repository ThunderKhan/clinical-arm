"""Export native passage pairs after two matching reviews. Never export full lists."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

import fitz

ROOT = Path(__file__).resolve().parent
LABELS = {"positive", "negative", "hard_negative"}


def decisions(path, digest, candidates):
    result = {}
    for line in path.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        key = tuple(row["id"])
        if (row["queue"] != digest or row["review_only"] is not True
                or row["label"] not in LABELS or key not in candidates or key in result
                or any(type(n) is not int for n in key[2:])):
            raise ValueError("Invalid, duplicate or stale decision")
        result[key] = row["label"]
    return result


def export(queue, first, second, protocols, output):
    if first.samefile(second):
        raise ValueError("Use two separate reviews")
    raw = queue.read_bytes()
    digest = sha256(raw).hexdigest()
    lock = json.loads((ROOT.parent / "ocr/train-lock.json").read_text())
    candidates = {}
    for line in raw.decode().splitlines():
        group = json.loads(line)
        for item in group["items"]:
            if (item["study"] not in lock or item["train_overlap"] is not False
                    or item["study"] != group["study"] or item["field"] != group["field"]):
                raise ValueError("Invalid training group")
            for rank, hit in enumerate(item.get("hits", []), 1):
                key = item["study"], item["field"], item["ordinal"], rank
                if key in candidates:
                    raise ValueError("Duplicate candidate")
                candidates[key] = item["text"], hit
    a, b = [decisions(path, digest, candidates) for path in (first, second)]
    counts = Counter()
    pairs = []
    for key, (criterion, hit) in candidates.items():
        study = key[0]
        if hit["source"] != "native":
            counts["blocked_ocr"] += 1
        elif key not in a or key not in b:
            counts["awaiting_review"] += 1
        elif a[key] != b[key]:
            counts["disagreement"] += 1
        else:
            page = hit["page"]
            path = protocols / (study + ".pdf")
            if sha256(path.read_bytes()).hexdigest() != lock[study]:
                raise ValueError("PDF changed")
            with fitz.open(path) as doc:
                if type(page) is not int or not 1 <= page <= len(doc):
                    raise ValueError("Invalid page")
                passage = " ".join(hit["snippet"].split())
                if not passage or passage not in " ".join(doc[page-1].get_text().split()):
                    raise ValueError("Passage absent from native page")
            pairs.append(dict(queue=digest, id=key, criterion=criterion, passage=passage,
                              page=page, pdf_sha256=lock[study], label=a[key]))
            counts["approved"] += 1
    if pairs:
        with output.open("x", encoding="utf8") as f:
            for pair in pairs:
                print(json.dumps(pair), file=f)
    return dict(counts)


if __name__ == "__main__":
    print(export(*map(Path, sys.argv[1:])))
