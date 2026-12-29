"""Build local review batches from native evidence, one occurrence per criterion."""
from hashlib import sha256
from pathlib import Path
import json
import random
import argparse
import re
import pymupdf


def select(rows):
    pool = []
    for row in rows:
        hits = [h for h in row["hits"] if h["source"] == "native" and not h["issues"]]
        if row["status"] == "native" and hits:
            pool.append(dict(requested=row["requested"], row=row["row"], field=row["field"],
                             corpus=row["corpus"], text=row["text"], hit=hits[0], occurrences=len(hits)))
    random.Random(42).shuffle(pool)
    return pool


def risk(task):
    text = " ".join(task["text"].split())
    hit = task["hit"]
    if len(text.split()) < 2:
        return "single word"
    if re.match(r"notes?\s*:", text, re.I):
        return "note"
    start = min(100, hit["offset"])
    context = hit.get("context", "")
    if not context.startswith(text, start):
        return "check context"
    tail = context[start + len(text):].lstrip(". ")
    if re.match(r"if\b", tail, re.I):
        return "following condition"
    if re.search(r"\b(?:is|are) defined as\b", tail, re.I):
        return "following definition"
    return None


def boundary_risk(task):
    """Check previously screened matches for missing surrounding clauses."""
    hit = task["hit"]
    start = min(100, hit["offset"])
    text = " ".join(task["text"].split())
    context = hit["context"]
    before = context[:start].strip().lower()
    after = context[start + len(text):].strip().lower()
    if re.search(r"\bas follows\b", text, re.I) and re.match(r"[·•\uf0b7-]", after):
        return "list heading"
    if re.match(r"(or|and|unless|except|provided|including)\b", after):
        return "continued clause"
    if re.search(r":\s*(?:[a-z]|[ivx]+)[.)]$", before):
        return "nested condition"
    if re.search(r"following[^:]*:.*[•·\uf0b7]$", before):
        return "parent list"
    if re.search(r"\b(?:controls?|cohort|group|arm)\b[^•]*[-–—:]$", before):
        return "subgroup"
    return None


def fresh(pool):
    # Reconstruct the original batch and screened batches 1 and 2.
    screened = [t for t in pool[20:] if not risk(t)]
    from collections import Counter
    print("Remaining screened rows by reason", dict(Counter(
        boundary_risk(t) or "unflagged" for t in screened[40:])))
    seen = {t["hit"]["study"] for t in pool[:20] + screened[:40]}
    result = []
    for task in screened[40:]:
        study = task["hit"]["study"]
        if study not in seen and not boundary_risk(task):
            result.append(task)
            seen.add(study)
    return result


def build(root, batch=1, queue="original"):
    raw = (root/"page-audit/matches.jsonl").read_bytes()
    pool = select(map(json.loads, raw.splitlines()))
    prefix = ""
    if queue == "fresh":
        pool = fresh(pool)
        prefix = "fresh-"
    elif queue != "original":
        # Keep the first 20 original decisions separate from both new queues.
        pool = [t for t in pool[20:] if bool(risk(t)) == (queue == "context")]
        for task in pool:
            task["reason"] = risk(task)
        prefix = queue + "-"
    if batch < 1 or (batch-1)*20 >= len(pool):
        raise ValueError("Batch outside available range")
    tasks = pool[(batch-1)*20:batch*20]
    folder = root / "evidence-review"
    folder.mkdir(exist_ok=True)
    for task in tasks:
        hit = task["hit"]
        path = (root/"protocols"/hit["study"]/hit["filename"]).resolve()
        if not path.is_relative_to((root/"protocols").resolve()) or sha256(path.read_bytes()).hexdigest() != hit["sha256"]:
            raise ValueError("PDF mismatch")
        with pymupdf.open(path) as doc:
            n = hit["page"]
            if not 1 <= n <= len(doc):
                raise ValueError("Invalid page")
            text = " ".join(doc[n-1].get_text().split())
            if not text.startswith(" ".join(task["text"].split()), hit["offset"]):
                raise ValueError("Evidence mismatch")
            task["pdf"] = path.as_uri() + "#page=" + str(n)
            task["images"] = {}
            for j in range(max(1,n-1), min(n+1,len(doc))+1):
                name = f"{hit['sha256']}-{j}.jpg"
                page = doc[j-1]
                scale = min(2, 2400/max(page.rect.width,page.rect.height))
                page.get_pixmap(matrix=pymupdf.Matrix(scale,scale)).save(str(folder/name))
                task["images"][j] = name
    data = json.dumps(dict(prefix=prefix, tasks=tasks, batch=batch, digest=sha256(raw).hexdigest()))
    template = Path(__file__).with_name("review_external.html").read_text(encoding="utf8")
    dest = folder / f"{prefix}batch-{batch}.html"
    dest.write_text(template.replace("__DATA__",data.replace("<",r"\u003c")),encoding="utf8")
    print(len(pool), "native candidates,", len(tasks), "in this batch")
    print(dest)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("batch", type=int, nargs="?", default=1)
    parser.add_argument("--queue", choices=["original", "screened", "context", "fresh"], default="original")
    args = parser.parse_args()
    build(args.root, args.batch, args.queue)
