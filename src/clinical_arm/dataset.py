"""Training-only review and export. Never promote a registry match automatically."""
from collections import Counter
from hashlib import sha256
from itertools import combinations
import json

from .annotation import context, hint
from .cohort import related, training_ids, training_pages
from .mapping import registry_to_pair
from .passages import passages
from .ranking import rank, SIZE
from .review import export_row, save


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def encode(obj):
    return json.dumps(obj, ensure_ascii=False)


def fingerprints(cohort):
    result = {s["nct_id"]: s["sha256"] for s in cohort["studies"]}
    if len(result) != len(cohort["studies"]):
        raise ValueError("duplicate study ID")
    return result


def example(key, decision, pages, conflict):
    field = key["field"]
    if conflict and not str(decision.get("reason") or "").strip():
        raise ValueError("explain which planned total applies")
    row = export_row(key["study_id"], field, decision, pages)
    rule = ("Return the positive integer planned study-wide enrollment."
            if field == SIZE else "Return a list of verbatim supporting excerpts.")
    prompt = f"Extract {field} from these protocol pages. {rule} Use JSON with key {field}.\n"
    return dict(key, evidence=row["evidence"], messages=[
        dict(role="user", content=prompt + encode(context(row))),
        dict(role="assistant", content=encode(row["output"])),
    ])


def build(data, fold):
    root = data / "expanded"
    out = root / f"fold-{fold}"
    out.mkdir(parents=True, exist_ok=True)
    # A failed rebuild must not leave a previous export looking current.
    for name in ("quality.json", "train.jsonl", "silver.jsonl", "queue.jsonl"):
        (out / name).unlink(missing_ok=True)
    cohort = read(root / "cohort.json")
    locked = read(data / "cohort-v1.json")
    if cohort["split"] != locked["split"] or fingerprints(cohort) != fingerprints(locked):
        raise ValueError("cohort differs from pinned split or PDFs")
    ids = training_ids(cohort, fold)
    studies = {s["nct_id"]: s for s in cohort["studies"]}
    stats = []
    for study in ids:
        info = read(root / f"{study}.stats.json")
        if any(info[k] != studies[study][k] for k in ("nct_id", "sha256", "record_sha256")):
            raise ValueError(f"stale fingerprint for {study}")
        stats.append(info)
    for a, b in combinations(stats, 2):
        reason = related(a, b)
        if reason:
            raise ValueError(f"review {a['nct_id']} and {b['nct_id']} for {reason}")

    queue, silver, train, conflicts = [], [], [], []
    for study in ids:
        meta = studies[study]
        raw = read(data / "records" / f"{study}.json")
        labels = registry_to_pair(raw)
        digest = sha256(json.dumps(raw, sort_keys=True).encode()).hexdigest()
        if labels["nct_id"] != study or digest != meta["record_sha256"]:
            raise ValueError(f"registry mismatch for {study}")
        texts = training_pages(cohort, fold, study, data / "protocols")
        pages = {i: " ".join(t.split()) for i, t in enumerate(texts, 1)}
        choices = passages(texts)
        identity = dict(study_id=study, sha256=meta["sha256"], fold=fold)
        path = out / f"{study}.review.json"
        if not path.exists():
            fields = {f: dict(status="pending", evidence=[]) for f in choices}
            fields[SIZE].update(value=None, reason="")
            save(path, json.dumps(dict(identity, fields=fields), indent=2))
        form = read(path)
        if any(form[k] != v for k, v in identity.items()) or form["fields"].keys() != choices.keys():
            raise ValueError(f"stale review for {study}")
        for field, items in choices.items():
            key = dict(identity, field=field)
            for c in items:
                start, end = c["start"], c["end"]
                page = pages[c["page"]]
                if not 0 <= start < end <= len(page) or page[start:end] != c["snippet"]:
                    raise ValueError(f"invalid passage for {study} {field}")
            conflict = field == SIZE and len({c["value"] for c in items}) > 1
            if conflict:
                conflicts.append(study)
            decision = form["fields"][field]
            if decision["status"] == "approved":
                train.append(example(key, decision, pages, conflict))
                continue
            if decision["status"] != "pending":
                raise ValueError(f"invalid status for {study} {field}")
            priority, reason, ranked, suggestion = rank(field, items, labels[field])
            tier, value = hint(field, ranked, suggestion)
            queue.append(dict(key, priority=priority, reason=reason, candidates=ranked,
                              tier=tier, suggestion=value))
            if suggestion:
                silver.append(dict(key, scope="item", source="machine", evidence=[suggestion]))
    queue.sort(key=lambda r: ("high", "normal", "low").index(r["priority"]))
    report = dict(studies=len(ids), family_pairs_checked=len(ids)*(len(ids)-1)//2,
                  review_types=dict(Counter(r["tier"] for r in queue)),
                  pending=len(queue), machine_items=len(silver), approved=len(train),
                  approved_studies=len({r["study_id"] for r in train}),
                  competing_counts=conflicts,
                  missing_candidates=dict(Counter(r["field"] for r in queue if not r["candidates"])))
    for name, rows in (("queue", queue), ("silver", silver), ("train", train)):
        save(out / f"{name}.jsonl", "".join(encode(r) + "\n" for r in rows))
    save(out / "quality.json", json.dumps(report, indent=2))
    return report


def review_titles(data, fold):
    """Review single-answer title matches. Multi-item fields need full-list review."""
    root = data / "expanded"
    out = root / f"fold-{fold}"
    locked = read(data / "cohort-v1.json")
    allowed = set(training_ids(locked, fold))
    hashes = fingerprints(locked)
    read(out / "quality.json")  # require a completed build
    saved = 0
    for line in (out / "silver.jsonl").read_text(encoding="utf-8").splitlines():
        item = json.loads(line)
        if item["field"] != "study_title":
            continue
        study = item["study_id"]
        if study not in allowed or item["fold"] != fold or item["sha256"] != hashes[study]:
            raise ValueError("stale or out-of-fold suggestion")
        path = out / f"{study}.review.json"
        form = read(path)
        if any(form[k] != item[k] for k in ("study_id", "sha256", "fold")):
            raise ValueError("review identity mismatch")
        decision = form["fields"]["study_title"]
        if decision["status"] != "pending" or decision["evidence"]:
            continue
        texts = training_pages(locked, fold, study, data / "protocols")
        pages = {i: " ".join(t.split()) for i, t in enumerate(texts, 1)}
        export_row(study, "study_title", item, pages)
        span, = item["evidence"]
        page, title = span["page"], span["snippet"]
        print(f"\n{study} PDF page {page}\n{pages[page]}\n\nProposed title: {title}")
        answer = input("Is this the complete title of this study? [y] approve, [q] quit, Enter skip: ").strip().lower()
        if answer == "q":
            break
        if answer == "y":
            decision.update(status="approved", evidence=[span])
            save(path, json.dumps(form, indent=2))
            saved += 1
    print(f"Saved {saved} approvals. Rebuild without --review-titles to refresh exports.")
