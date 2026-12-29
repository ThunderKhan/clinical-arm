"""Review one field at a time, using exact PDF excerpts."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.config import DATA_DIR
from clinical_arm.dataset import read, save, example, training_ids, training_pages, fingerprints
from clinical_arm.passages import PATTERNS
from clinical_arm.ranking import SIZE


def decide(row):
    field = row["field"]
    print(f"\n{row['study_id']} / {field} / {row['tier']}")
    for i, c in enumerate(row["candidates"], 1):
        print(f"[{i}] page {c['page']}  {c.get('value', '')}\n{c['snippet']}")
    suggested = row["suggestion"]
    if row["tier"] == "title_match":
        print("Type y to select the proposed title.")
    if suggested:
        print("Hint:", suggested)
    evidence = []
    while True:
        command = input("Page number then exact quote, Enter to finish/skip, q to quit: ").strip()
        if command == "q":
            raise SystemExit("Stopped. Earlier approvals are saved.")
        if command == "y" and row["tier"] == "title_match":
            evidence = [suggested]
            break
        if not command:
            break
        page, _, quote = command.partition(" ")
        if not page.isdecimal() or not quote.strip():
            print("Example: 5 Exact text copied from page five")
            continue
        span = dict(page=int(page), snippet=" ".join(quote.split()))
        if span not in evidence:
            evidence.append(span)
        if field == SIZE:
            break
    if not evidence:
        return None
    decision = dict(status="approved", evidence=evidence)
    if field == SIZE:
        decision["value"] = int(input("Planned whole-study total: "))
        if row["tier"] == "conflict":
            decision["reason"] = input("How did you resolve the conflict? ").strip()
    return decision


def review(data, fold, field):
    locked = read(data / "cohort-v1.json")
    ids = set(training_ids(locked, fold))
    hashes = fingerprints(locked)
    out = data / "expanded" / f"fold-{fold}"
    report = read(out / "quality.json")
    if "review_types" not in report:
        raise ValueError("Rebuild with step9_dataset.py first")
    rows = [json.loads(line) for line in (out / "queue.jsonl").read_text(encoding="utf-8").splitlines()]
    rows.sort(key=lambda r: (not bool(r["candidates"]), r["suggestion"] is None))
    for row in rows:
        if row["field"] != field:
            continue
        study = row["study_id"]
        if study not in ids or row["fold"] != fold or row["sha256"] != hashes[study]:
            raise ValueError("out-of-fold or stale queue")
        path = out / f"{study}.review.json"
        form = read(path)
        key = {k: row[k] for k in ("study_id", "sha256", "fold")}
        if any(form[k] != v for k, v in key.items()):
            raise ValueError("review identity mismatch")
        old = form["fields"][field]
        if old["status"] != "pending" or old["evidence"]:
            continue
        texts = training_pages(locked, fold, study, data / "protocols")
        pages = {i: " ".join(t.split()) for i, t in enumerate(texts, 1)}
        if any(c["snippet"] not in pages[c["page"]] for c in row["candidates"]):
            raise ValueError("stale passage")
        while True:
            try:
                decision = decide(row)
                if decision is None:
                    break
                result = example(dict(key, field=field), decision, pages, row["tier"] == "conflict")
            except ValueError as error:
                print("Not saved:", error)
                continue
            print(result["messages"][1]["content"])
            if input("Complete and correct for this protocol? y to save: ").strip().lower() == "y":
                form["fields"][field] = decision
                save(path, json.dumps(form, indent=2))
                print("Saved.")
            break


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fold", type=int, choices=range(5), required=True)
    parser.add_argument("--field", choices=sorted(PATTERNS), required=True)
    args = parser.parse_args()
    review(DATA_DIR, args.fold, args.field)
