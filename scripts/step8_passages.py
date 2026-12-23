"""Generate PDF-only candidates for one training fold, never its validation or test IDs."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.config import DATA_DIR, PROTOCOLS_DIR
from clinical_arm.passages import passages
from clinical_arm.pdf_extract import extract_pdf
from clinical_arm.review import save


def prepare(cohort, fold):
    split = cohort["split"]
    selection = split["folds"][fold]
    train = set(selection["train"])
    blocked = set(selection["validation"]) | set(split["test"])
    if train & blocked or not train <= set(split["development"]):
        raise ValueError("unsafe training selection")
    fingerprints = {row["nct_id"]: row["sha256"] for row in cohort["studies"]}
    counts = Counter()
    for study in sorted(train):
        pdf = PROTOCOLS_DIR / f"{study}.pdf"
        if hashlib.sha256(pdf.read_bytes()).hexdigest() != fingerprints[study]:
            raise ValueError(f"PDF changed for {study}")
        extraction = extract_pdf(pdf)
        if extraction["error"]:
            raise ValueError(study)
        choices = passages(extraction["page_texts"])
        counts.update({k: int(bool(v)) for k, v in choices.items()})
        yield dict(study_id=study, candidates=choices)
    print(len(train), "training studies. Passage availability:", dict(counts))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fold", type=int, required=True, choices=range(5))
    fold = parser.parse_args().fold
    root = DATA_DIR / "expanded"
    cohort = json.loads((root / "cohort.json").read_text(encoding="utf-8"))
    output = root / f"train-{fold}.jsonl"
    save(output, "".join(json.dumps(row) + "\n" for row in prepare(cohort, fold)))
