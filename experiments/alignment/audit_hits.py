"""Compare flagged first candidates to native text on the indicated PDF page."""
import json
import sys
from collections import Counter
from pathlib import Path
import fitz


def audit(queue, protocols):
    counts = Counter()
    for line in queue.read_text(encoding="utf8").splitlines():
        group = json.loads(line)
        study = group["study"]
        with fitz.open(protocols / (study + ".pdf")) as pdf:
            for row in group["items"]:
                if row["priority"] != "quarantine":
                    continue
                hit = row["hits"][0]
                text = pdf[hit["page"] - 1].get_text()
                found = " ".join(hit["snippet"].split()) in " ".join(text.split())
                counts[hit["source"] + ("_found" if found else "_absent")] += 1
                if any(h["review"] != "quarantine" for h in row["hits"][1:]):
                    counts["has_unflagged_alternative"] += 1
    return counts


if __name__ == "__main__":
    print(json.dumps(audit(*map(Path, sys.argv[1:])), indent=2))
