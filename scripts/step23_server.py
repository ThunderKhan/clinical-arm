"""Launch the local Clinical ARM application with the verified V3 adapter."""
import argparse
from pathlib import Path
import sys

import uvicorn

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.server import create_app, local_app


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--docker", action="store_true", help="Use the Compose model mount")
    mode.add_argument("--adapter", type=Path)
    mode.add_argument("--preview", action="store_true", help="View documents without loading a model")
    parser.add_argument("--threads", type=int, default=2)
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("Use at least one CPU thread")
    if args.docker:
        from clinical_arm.server import docker_app
        app = docker_app(Path("/models/clinical-arm-v3.zip"), args.threads)
    else:
        app = create_app(None, None) if args.preview else local_app(args.adapter, args.threads)
    uvicorn.run(app, host="0.0.0.0" if args.docker else "127.0.0.1", port=3000)
