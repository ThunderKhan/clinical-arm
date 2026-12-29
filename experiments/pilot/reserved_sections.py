"""Measure first native registry match coverage on reserved trials, without labels."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
from statistics import mean

from review_external import select
from section_pilot import run


def candidates(pilot, raw):
    digest = sha256(raw).hexdigest()
    reviews = pilot["evidence"]
    if not reviews or any(r["digest"] != digest for r in reviews):
        raise ValueError("Wrong matches inventory")
    used = {r[k] for r in reviews for k in ("requested", "study")}
    hashes = {r["sha256"] for r in reviews}
    reserved = set(pilot["reserved"])
    if not reserved or used & reserved or len(reserved) != len(pilot["reserved"]):
        raise ValueError("Invalid reserved studies")
    rows = []
    seen = set()
    for t in select(map(json.loads, raw.splitlines())):
        h = t["hit"]
        if h["study"] not in reserved:
            continue
        key = t["requested"], t["row"]
        if key in seen or key[0] in used or h["sha256"] in hashes:
            raise ValueError("Duplicate or overlapping evidence")
        seen.add(key)
        rows.append(dict(**h, requested=key[0], row=key[1], field=t["field"],
                         text=t["text"], choice="unreviewed"))
    if {r["study"] for r in rows} != reserved:
        raise ValueError("Missing reserved trials")
    return rows, used


def benchmark(pilot, raw, resolve):
    rows, used = candidates(pilot, raw)
    report = run(rows, used, resolve)
    studies = {(r["requested"], r["row"]): r["study"] for r in rows}
    rates = defaultdict(list)
    fields = defaultdict(Counter)
    details = []
    for digest, doc in report["documents"].items():
        for item in doc["results"]:
            study = studies[item["requested"], item["row"]]
            covered = bool(item["sections"])
            rates[study].append(covered)
            counts = fields[item["field"]]
            counts["total"] += 1
            counts["covered"] += int(covered)
            counts["same_page"] += int(item["same_page"])
            details.append(dict(**item, study=study, sha256=digest))
    summary = dict(report["summary"], studies=len(rates), native_rows=len(rows),
                   studies_without_coverage=sum(not any(v) for v in rates.values()),
                   mean_study_coverage=round(mean(mean(v) for v in rates.values()), 4),
                   by_field=dict(fields))
    return dict(summary=summary, review_only=True, matches_sha256=sha256(raw).hexdigest(),
                extractor_sha256=sha256(Path(__file__).with_name("section_pilot.py").read_bytes()).hexdigest(),
                results=details)


def main(root):
    folder = root / "evidence-review"
    pilot = json.loads((folder / "context-pilot.json").read_text(encoding="utf8"))
    raw = (root / "page-audit/matches.jsonl").read_bytes()
    base = (root / "protocols").resolve()

    def resolve(row):
        path = (base / row["study"] / row["filename"]).resolve()
        if not path.is_relative_to(base):
            raise ValueError("Invalid protocol path")
        return path

    report = benchmark(pilot, raw, resolve)
    tmp = folder / "reserved-sections.tmp"
    tmp.write_text(json.dumps(report, indent=2), encoding="utf8")
    tmp.replace(folder / "reserved-sections.json")
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
