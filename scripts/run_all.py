"""Run the full Task 001 pipeline (steps 1-4).

By default step 1 reads data/manifest.json when it exists (reproducible);
run `python scripts\\step1_fetch_records.py --discover` first to build a
new manifest against the live API, or pass --discover here.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main() -> None:
    steps = [
        "step1_fetch_records.py",
        "step2_download_protocols.py",
        "step3_build_pairs.py",
        "step4_verify_labels.py",
    ]
    for step in steps:
        print(f"\n===== {step} =====", flush=True)
        result = subprocess.run([sys.executable, str(HERE / step)])
        if result.returncode != 0:
            print(f"pipeline stopped: {step} exited with code {result.returncode}")
            sys.exit(result.returncode)
    print("\nTask 001 pipeline finished.")


if __name__ == "__main__":
    main()
