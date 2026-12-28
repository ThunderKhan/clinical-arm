"""Print high-scoring pairs for local inspection, without writing decisions."""
import json
import sys
from pathlib import Path

from semantic_report import report


def show(queue, scores):
    report(queue, scores)
    chosen = {}
    for line in scores.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        if row["hint"] in ("possible_equivalent", "possible_conflict"):
            chosen[tuple(row["id"])] = row["hint"]
    for line in queue.read_text(encoding="utf8").splitlines():
        for item in json.loads(line)["items"]:
            for rank, hit in enumerate(item.get("hits", []), 1):
                key = item["study"], item["field"], item["ordinal"], rank
                if key in chosen:
                    print(*key, chosen[key], "PDF page", hit["page"])
                    print(item["text"], hit["snippet"], "", sep="\n")


if __name__ == "__main__":
    show(*map(Path, sys.argv[1:]))
