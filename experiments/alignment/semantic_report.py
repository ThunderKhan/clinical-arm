"""Check screening coverage against the original queue before reporting."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

from semantic import screen


def report(queue, scores):
    raw = queue.read_bytes()
    digest = sha256(raw).hexdigest()
    index = {}
    for line in scores.read_text(encoding="utf8").splitlines():
        row = json.loads(line)
        key = tuple(row["id"])
        if key in index or row["queue"] != digest or row["review_only"] is not True:
            raise ValueError("Duplicate or stale screening result")
        index[key] = row
    counts = Counter()
    criteria = Counter()
    for line in raw.decode().splitlines():
        for item in json.loads(line)["items"]:
            if item["pages"]:
                criteria["literal_only_not_scored"] += 1
                continue
            hints = set()
            for rank, hit in enumerate(item["hits"], 1):
                key = item["study"], item["field"], item["ordinal"], rank
                row = index.pop(key, None)
                if not row or row["hint"] != screen(item["text"], hit, row["scores"]):
                    raise ValueError("Missing or inconsistent candidate")
                counts[row["hint"]] += 1
                hints.add(row["hint"])
            criteria["has_possible_equivalent" if "possible_equivalent" in hints
                     else "no_possible_equivalent"] += 1
    if index:
        raise ValueError("Unexpected candidate")
    return dict(candidates=counts, criteria=criteria)


if __name__ == "__main__":
    print(json.dumps(report(*map(Path, sys.argv[1:])), indent=2))
