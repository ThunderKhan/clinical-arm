"""Generate PDF-only candidates for one training fold, never its validation or test IDs."""
import argparse
from collections import Counter
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.config import DATA_DIR, PROTOCOLS_DIR
from clinical_arm.passages import passages
from clinical_arm.cohort import training_ids, training_pages
from clinical_arm.review import save


def prepare(cohort, fold):
    train = training_ids(cohort, fold)
    counts = Counter()
    for study in train:
        choices = passages(training_pages(cohort, fold, study, PROTOCOLS_DIR))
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
