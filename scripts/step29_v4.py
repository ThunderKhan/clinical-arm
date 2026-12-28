"""Generate a private standalone GPU notebook from the pinned v3 export."""
import argparse
import base64
from collections import Counter
import hashlib
import json
from pathlib import Path
import shutil
import zlib

from train_v2 import split_rows

HERE = Path(__file__).resolve().parent
PROJECT = HERE.parent
FOLD = PROJECT / "data/expanded/fold-0"
SOURCE = FOLD / "v3/colab/fold0-v3.jsonl"
SHA = "47887deb42d226f92de4d269cefec8c0329733fdd1428299d7ffd739dd9928b7"


def balance(rows):
    groups = split_rows(rows)
    counts = Counter(r["field"] for r in groups["train"])
    # Square-root weighting tempers the influence of very rare fields.
    norm = sum(n**0.5 for n in counts.values()) / sum(counts.values())
    return {f: 1 / (norm * n**0.5) for f, n in sorted(counts.items())}


def notebook(payload, weights):
    encoded = base64.b64encode(zlib.compress(payload)).decode()
    setup = """%pip install -q transformers==4.51.3 peft==0.15.2 accelerate==1.6.0
import torch
if not torch.cuda.is_available():
    raise RuntimeError("Choose a GPU runtime")
print(torch.cuda.get_device_name())"""
    train = f'''import base64, shutil, hashlib, transformers, peft, zlib
from google.colab import files
payload = zlib.decompress(base64.b64decode("{encoded}"))
if hashlib.sha256(payload).hexdigest() != "{SHA}":
    raise ValueError("Training data changed")
out = Path("clinical-arm-v4")
if out.exists() or out.with_suffix(".zip").exists():
    raise RuntimeError("Start a fresh runtime")
Path("v4.jsonl").write_bytes(payload)
weights = {weights!r}
print("Training weights", weights)
report = train_v2("v4.jsonl", str(out), field_weights=weights)
report.update(experiment="v4-sqrt", transformers=transformers.__version__, peft=peft.__version__)
(out/"training.json").write_text(json.dumps(report, indent=2))
print(report)
archive = shutil.make_archive(str(out), "zip", out)
print("Candidate SHA256", hashlib.sha256(Path(archive).read_bytes()).hexdigest())
files.download(archive)'''
    cells = [setup, *(HERE / name for name in ("train_lora.py", "train_v2.py")), train]
    return dict(nbformat=4, nbformat_minor=0, metadata=dict(accelerator="GPU",
                kernelspec=dict(name="python3", display_name="Python 3")),
                cells=[dict(cell_type="code", metadata={}, outputs=[], execution_count=None,
                            source=(s.read_text(encoding="utf8") if isinstance(s, Path) else s).splitlines(True))
                       for s in cells])


def prepare(source, out):
    payload = source.read_bytes()
    if hashlib.sha256(payload).hexdigest() != SHA:
        raise ValueError("Expected the original fold0-v3.jsonl bytes. Do not edit the checksum.")
    rows = [json.loads(line) for line in payload.splitlines()]
    groups = split_rows(rows)
    weights = balance(rows)
    if [len(groups[k]) for k in ("train", "validation")] != [354, 67]:
        raise ValueError("Wrong partition sizes")
    out.mkdir(parents=True, exist_ok=True)
    (out / "training.jsonl").write_bytes(payload)
    path = out / "Clinical_ARM_v4_PRIVATE.ipynb"
    path.write_text(json.dumps(notebook(payload, weights)), encoding="utf8")
    print("354 training / 67 unchanged validation. Private notebook includes training passages.")
    print(path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=SOURCE)
    args = parser.parse_args()
    if not args.source.exists() and args.source == SOURCE:
        from step21_colab_v3 import prepare as rebuild
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            data = Path(tmp)
            for rel in ("cohort-v1.json", "expanded/fold-0/v2/colab/fold0-v2.jsonl",
                        "expanded/fold-0/v3/list-examples.jsonl"):
                (data/rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(PROJECT/"data"/rel, data/rel)
            rebuild(data)
            prepare(data / SOURCE.relative_to(PROJECT/"data"), FOLD/"v4")
    else:
        prepare(args.source, FOLD/"v4")
