"""Generate review candidates and export validated approvals."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.config import DATA_DIR
from clinical_arm.review import run

if __name__ == "__main__":
    print(run(DATA_DIR))
    print(DATA_DIR / "review")
