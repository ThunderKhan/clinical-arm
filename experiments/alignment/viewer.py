"""Render local PDF evidence and adjacent pages for candidate review."""
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import fitz
from triage import proposal

ROOT = Path(__file__).resolve().parent


def build(queue, protocols, destination):
    raw = queue.read_bytes()
    lock = json.loads((ROOT.parent / "ocr/train-lock.json").read_text())
    tasks = []
    pages = defaultdict(set)
    for line in raw.decode().splitlines():
        for item in json.loads(line)["items"]:
            study = item["study"]
            if study not in lock:
                raise ValueError("Outside training split")
            for rank, hit in enumerate(item.get("hits", []), 1):
                page = hit["page"]
                if type(page) is not int or page < 1:
                    raise ValueError("Invalid page")
                pages[study].add(page)
                tasks.append(dict(id=[study, item["field"], item["ordinal"], rank],
                                  text=item["text"], hit=hit,
                                  edit=proposal(item, hit, rank)))
    if not tasks:
        raise ValueError("No candidates")
    destination.mkdir(exist_ok=True)
    for study, requested in pages.items():
        pdf = protocols / (study + ".pdf")
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != lock[study]:
            raise ValueError("Changed PDF " + study)
        with fitz.open(pdf) as doc:
            if max(requested) > len(doc):
                raise ValueError("Page outside PDF")
            for n in sorted({p + d for p in requested for d in (-1, 0, 1)}):
                if 1 <= n <= len(doc):
                    pix = doc[n - 1].get_pixmap(dpi=130)
                    pix.save(str(destination / f"{study}-{n}.jpg"), jpg_quality=91)
    tasks.sort(key=lambda t: (t["id"][3], t["hit"]["review"] != "quarantine"))
    payload = json.dumps(dict(queue=hashlib.sha256(raw).hexdigest(), tasks=tasks))
    template = (ROOT / "viewer.html").read_text(encoding="utf8")
    (destination / "index.html").write_text(
        template.replace("__DATA__", payload.replace("<", r"\u003c")), encoding="utf8"
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), ROOT / "private-review")
