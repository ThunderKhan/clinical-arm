"""Rank pending protocol fields offline after step 3."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.config import DATA_DIR
from clinical_arm.ranking import build

if __name__ == "__main__":
    print(build(DATA_DIR))
    print(DATA_DIR / "review")
