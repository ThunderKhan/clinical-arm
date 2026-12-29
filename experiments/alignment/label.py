"""Resume human review without modifying the source queue."""

import hashlib, json, sys
from pathlib import Path


def review(queue, log):
    digest = hashlib.sha256(queue.read_bytes()).hexdigest()
    done = set()
    if log.exists():
        for line in log.read_text(encoding="utf8").splitlines():
            entry = json.loads(line)
            if entry["queue"] != digest:
                raise ValueError("Use a separate log for each queue")
            done.add(tuple(entry["id"]))
    with log.open("a", encoding="utf8") as f:
        for line in queue.read_text(encoding="utf8").splitlines():
            for item in json.loads(line)["items"]:
                for rank, hit in enumerate(item.get("hits", []), 1):
                    key = (item["study"], item["field"], item["ordinal"], rank)
                    if key in done:
                        continue
                    print(
                        key,
                        item["text"],
                        hit["page"],
                        hit["source"],
                        hit["review"],
                        hit["snippet"],
                        sep="\n",
                    )
                    labels = {"p": "positive", "n": "negative", "h": "hard_negative"}
                    while True:
                        answer = input(
                            "Check PDF first. [p] equivalent [n] unrelated [h] misleading [s] skip [q] quit > "
                        ).strip()
                        if answer in labels or answer in ("s", "q"):
                            break
                    if answer == "q":
                        return
                    if answer == "s":
                        continue
                    print(
                        json.dumps(
                            dict(
                                queue=digest,
                                id=key,
                                label=labels[answer],
                                review_only=True,
                            )
                        ),
                        file=f,
                        flush=True,
                    )


if __name__ == "__main__":
    review(*map(Path, sys.argv[1:]))
