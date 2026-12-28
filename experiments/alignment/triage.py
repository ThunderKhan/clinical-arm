"""Read-only screening of all ranked passages. Never generates approvals."""
import json
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

import fitz

# Visual transcriptions from the four affected top passages only.
# The original OCR remains in the queue. These edits are not general OCR rules.
EDITS = {
    ("NCT03808948", 38, 4): (
        "e79714b8365f61e9d92f008ac63987c335039acbaee242eb794fe34d231ae692",
        [("Subject: 2 18", "Subject: ≥ 18")]),
    ("NCT06232408", 8, 2): (
        "4545241cf85e83ea5e17c5ea4449c259873f9c70ad6afe2c1f753f13bad82a60",
        [("> 18 years", "≥ 18 years"), ("> 12 years", "≥ 12 years")]),
    ("NCT06232408", 8, 3): (
        "a4976de1c62187a66ed1ccab8aa10483e434424da9364c15d50fb0c6643c85c3",
        [("> 4 months", "≥ 4 months")]),
    ("NCT06232408", 8, 4): (
        "d23fca35f2378e46380d2f54d2addebd93023a359459f3385cdf55e3e8a3c6db",
        [("> 60%", "≥ 60%")]),
}


def proposal(item, hit, rank):
    key = item["study"], hit["page"], item["ordinal"]
    if (rank != 1 or item["field"] != "inclusion" or hit["source"] != "ocr"
            or key not in EDITS):
        return None
    digest, changes = EDITS[key]
    text = hit["snippet"]
    if sha256(text.encode()).hexdigest() != digest:
        return None
    for before, after in changes:
        if text.count(before) != 1:
            raise ValueError("Ambiguous correction")
        text = text.replace(before, after)
    return text


def screen(queue, protocols, output):
    lock = json.loads((Path(__file__).parent.parent / "ocr/train-lock.json").read_text())
    counts = Counter()
    rows = []
    for line in queue.read_text(encoding="utf8").splitlines():
        group = json.loads(line)
        study = group["study"]
        if study not in lock:
            raise ValueError("Outside training split")
        path = protocols / (study + ".pdf")
        if sha256(path.read_bytes()).hexdigest() != lock[study]:
            raise ValueError("Changed PDF")
        with fitz.open(path) as doc:
            pages = {}
            for item in group["items"]:
                if item["study"] != study or item["field"] != group["field"]:
                    raise ValueError("Mismatched group")
                for rank, hit in enumerate(item.get("hits", []), 1):
                    n = hit["page"]
                    if type(n) is not int or not 1 <= n <= len(doc):
                        raise ValueError("Invalid page")
                    if n not in pages:
                        pages[n] = " ".join(doc[n-1].get_text().split())
                    text = " ".join(hit["snippet"].split())
                    if hit["source"] != "native":
                        status = "blocked_ocr"
                    elif not text or text not in pages[n]:
                        status = "absent"
                    elif hit["review"] == "quarantine":
                        status = "context_or_token_difference"
                    else:
                        status = "needs_meaning_check"
                    counts[status] += 1
                    edit = proposal(item, hit, rank)
                    if edit:
                        counts["ocr_proposals"] += 1
                    rows.append(dict(id=[study, item["field"], item["ordinal"], rank],
                                     page=n, status=status, proposed_text=edit,
                                     original=hit["snippet"], review_only=True))
    with output.open("x", encoding="utf8") as f:
        for row in rows:
            print(json.dumps(row), file=f)
    return counts


if __name__ == "__main__":
    print(json.dumps(screen(*map(Path, sys.argv[1:])), indent=2))
