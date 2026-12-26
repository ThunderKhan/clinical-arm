"""Build the review queue and validated training examples for one fold."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.config import DATA_DIR
from clinical_arm.dataset import build, review_titles

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--fold", type=int, choices=range(5), required=True)
    parser.add_argument("--review-titles", action="store_true")
    args = parser.parse_args()
    if args.review_titles:
        review_titles(DATA_DIR, args.fold)
    else:
        print(json.dumps(build(DATA_DIR, args.fold), indent=2))
