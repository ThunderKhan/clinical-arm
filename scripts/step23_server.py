"""Launch the local Clinical ARM application with the verified V3 adapter."""
import argparse
from pathlib import Path
import sys

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.server import local_app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--adapter", type=Path, required=True)
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("Use at least one CPU thread")
    uvicorn.run(local_app(args.adapter, args.threads), host="127.0.0.1", port=8000)
