import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.batch import run
from clinical_arm.config import DATA_DIR

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=66)
    args = parser.parse_args()
    print(json.dumps(run(DATA_DIR, args.limit), indent=2))
