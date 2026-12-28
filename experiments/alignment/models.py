"""Download public model assets only. Run from this directory."""

import hashlib
from pathlib import Path
from urllib.request import urlretrieve

for line in Path("models.sha256").read_text().splitlines():
    digest, name = line.split()
    path = Path(name)
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        remote = ("onnx/" if path.suffix == ".onnx" else "") + path.name
        urlretrieve(
            f"https://huggingface.co/{path.parent.as_posix()}/resolve/main/{remote}",
            path,
        )
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected asset {path}")
