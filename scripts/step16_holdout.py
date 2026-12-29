"""Select fresh protocols without touching the development PDF directory."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import step7_expand as source
from clinical_arm.cohort import related
from clinical_arm.config import DATA_DIR, PROTOCOLS_DIR, RECORDS_DIR
from clinical_arm.review import save

ROOT = DATA_DIR / "expanded" / "evaluation"
PIN = DATA_DIR / "evaluation-v1.json"
read = source.read


def prior_rows():
    rows = []
    for study in read(DATA_DIR / "cohort-v1.json")["studies"]:
        key = study["nct_id"]
        row = read(DATA_DIR / "expanded" / f"{key}.stats.json")
        if row["nct_id"] != key or row["sha256"] != study["sha256"]:
            raise ValueError("Prior fingerprint mismatch")
        rows.append(row)
    return rows


def eligible(row, rows):
    return not any(related(row, other) for other in rows)


def main():
    prior = prior_rows()
    excluded = {r["nct_id"] for r in prior}
    excluded.update(p.stem for folder in (PROTOCOLS_DIR, RECORDS_DIR) for p in folder.glob("NCT*"))
    lock = ROOT / "lock.json"
    frozen = read(PIN)
    if lock.exists() and read(lock) != frozen:
        raise ValueError("Local evaluation cohort differs from reference")
    protocols = ROOT / "pdf"
    records = ROOT / "records"
    for folder in (protocols, records):
        folder.mkdir(exist_ok=True, parents=True)
    if len(frozen) != 10:
        raise ValueError("Incomplete holdout")
    for i, expected in enumerate(frozen, 1):
        study, bucket = expected["nct_id"], expected["bucket"]
        if study in excluded:
            raise ValueError("Previously seen study " + study)
        result = source.fetch((study, bucket), records=records, protocols=protocols)
        if not result:
            raise ValueError("No protocol for " + study)
        row = source.inspect_pdf(result, root=ROOT)
        if row["sha256"] != expected["sha256"] or not eligible(row, prior):
            raise ValueError("Changed or related study " + study)
        prior.append(row)
        print(i, study, flush=True)
    if not lock.exists():
        save(lock, json.dumps(frozen, indent=2))
    print(lock)


if __name__ == "__main__":
    main()
