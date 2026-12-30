"""Two reserved native-text protocols. Local smoke test, not accuracy scoring."""
import argparse
import json
import re
from hashlib import sha256
from pathlib import Path

import httpx

from reserved_sections import candidates

HERE = Path(__file__).resolve().parent
PIPELINE = "studio-sections-v7"
ADAPTER = "7c57de8b3e4b22036bf09264d0d5d78982cebb441b9983d4d12e8b29d2bb402b"
FIELDS = set(("nct_id study_title objective therapeutic_area indication phase study_design "
              "target_patient_population inclusion_criteria exclusion_criteria primary_endpoints "
              "secondary_endpoints estimated_sample_size study_duration").split())


def select_pair(rows, blocked):
    pool = {}
    for row in rows:
        study = row["study"]
        if study in blocked or row["requested"] != study or not re.fullmatch(r"NCT\d{8}", study):
            continue
        key = study, row["sha256"], row["filename"]
        pool[key] = dict(study=study, sha256=key[1], filename=key[2])
    selected = []
    for key in sorted(pool, key=lambda k: sha256(("studio-v6:" + k[0]).encode()).digest() + k[1].encode()):
        if any(x["study"] == key[0] or x["sha256"] == key[1] for x in selected):
            continue
        selected.append(pool[key])
        if len(selected) == 2:
            return selected
    raise ValueError("Need two distinct reserved trials and PDF hashes")


def save(path, obj):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=2), encoding="utf8")
    tmp.replace(path)


def summarize(run):
    values = run["extraction"]
    if (run["pipeline"] != PIPELINE or run["adapter_sha256"] != ADAPTER
            or set(values) != FIELDS or set(run["details"]) != FIELDS):
        raise ValueError("Unexpected pipeline, adapter or incomplete output. Rebuild Studio.")
    missing = sorted(k for k, v in values.items() if v == "unknown")
    if sorted(run["unknown_fields"]) != missing:
        raise ValueError("Inconsistent missing fields")
    for key, value in values.items():
        item = run["details"][key]
        if value != item["value"] or (value != "unknown" and (not value or not item["evidence"])):
            raise ValueError("Inconsistent or uncited field: " + key)
    return dict(filled=len(values)-len(missing), total=len(values), unknown=missing,
                warning_pages=len(run.get("encoding_warning_pages", [])),
                seconds=run["inference_seconds"])


def run_pair(root, pair, client):
    out = root / "studio-v7-check"
    out.mkdir(exist_ok=True)
    plan = out / "selection.json"
    if plan.exists() and json.loads(plan.read_text()) != pair:
        raise ValueError("Selection changed. Preserve and inspect the previous selection.")
    save(plan, pair)
    report = {}
    base = (root / "protocols").resolve()
    for row in pair:
        study = row["study"]
        path = (base / study / row["filename"]).resolve()
        if path.parent != base / study or path.suffix.lower() != ".pdf":
            raise ValueError("Invalid PDF path")
        data = path.read_bytes()
        if sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("PDF hash mismatch: " + study)
        dest = out / (study + ".json")
        if dest.exists():
            result = json.loads(dest.read_text(encoding="utf8"))
            if result["source"] != row:
                raise ValueError("Cached source mismatch")
        else:
            print("Extracting", path, flush=True)
            response = client.post("/extract", data={"variant": "v3"},
                                   files={"file": ("protocol.pdf", data, "application/pdf")})
            response.raise_for_status()
            result = dict(source=row, **response.json())
        report[study] = summarize(result["runs"]["v3"])
        if not dest.exists():
            save(dest, result)
        print(study, report[study], flush=True)
    save(out / "summary.json", report)
    print("Coverage only. Review citations against both PDFs.", out)


def main(root):
    pilot = json.loads((root / "evidence-review/context-pilot.json").read_text(encoding="utf8"))
    rows, used = candidates(pilot, (root / "page-audit/matches.jsonl").read_bytes())
    blocked = used | {"NCT02101554"}
    for path in [HERE / "split.json", HERE / "evaluation-v1.json",
                 *(HERE.parents[1] / "data").glob("*.json")]:
        blocked.update(re.findall(r"NCT\d{8}", path.read_text(encoding="utf8")))
    pair = select_pair(rows, blocked)
    print("Selected", [r["study"] for r in pair], flush=True)
    with httpx.Client(base_url="http://127.0.0.1:3000", trust_env=False, timeout=3600) as client:
        health = client.get("/health").raise_for_status().json()
        if not health["ready"] or health["busy"] or health["adapter_sha256"] != ADAPTER:
            raise RuntimeError("Studio must be idle with the v3 adapter loaded")
        run_pair(root, pair, client)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    main(parser.parse_args().root)
