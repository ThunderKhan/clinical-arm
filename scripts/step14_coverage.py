"""Audit every field in Fold 0 and export additional silver labels separately."""
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.config import DATA_DIR
from clinical_arm.coverage import audit

if __name__ == "__main__":
    print(json.dumps(audit(DATA_DIR), indent=2))
