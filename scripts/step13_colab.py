"""Generate a standalone notebook and separate Fold 0 input. No uploads."""
import hashlib
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.config import DATA_DIR
from clinical_arm.batch import run
from clinical_arm.dataset import save


def cell(code):
    return dict(cell_type="code", execution_count=None, metadata={}, outputs=[],
                source=code.splitlines(keepends=True))


def notebook(digest):
    trainer = Path(__file__).with_name("train_lora.py").read_text(encoding="utf-8")
    setup = """%pip install -q transformers==4.51.3 peft==0.15.2 accelerate==1.6.0
import torch
assert torch.cuda.is_available(), "Choose Runtime > Change runtime type > GPU"
print(torch.cuda.get_device_name())"""
    upload = f"""from google.colab import files
import hashlib
from pathlib import Path
print("Select fold0.jsonl")
uploaded = files.upload()
assert len(uploaded) == 1
data = next(iter(uploaded.values()))
if hashlib.sha256(data).hexdigest() != "{digest}":
    raise ValueError("Select the JSONL generated with this notebook")
Path("training.jsonl").write_bytes(data)"""
    finish = """import shutil
train("training.jsonl", "clinical-arm-adapter")
files.download(shutil.make_archive("clinical-arm-adapter", "zip", "clinical-arm-adapter"))"""
    return dict(nbformat=4, nbformat_minor=0, metadata=dict(accelerator="GPU",
                kernelspec=dict(name="python3", display_name="Python 3")),
                cells=[cell(code) for code in (setup, upload, trainer, finish)])


def prepare(data):
    root = data / "expanded/fold-0"
    out = root / "colab"
    out.mkdir(exist_ok=True, parents=True)
    report = run(data, 66)
    source = root / "batch-66/silver.jsonl"
    rows = [json.loads(line) for line in source.read_text(encoding="utf-8").splitlines()]
    if not rows or any(r["status"] != "silver" for r in rows):
        raise ValueError("Expected verified silver export")
    payload = "".join(json.dumps({"messages": r["messages"]})+"\n" for r in rows)
    path = out / "fold0.jsonl"
    save(path, payload)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    save(out / "Clinical_ARM.ipynb", json.dumps(notebook(digest), indent=1))
    print(len(rows), "silver examples from", report["silver_studies"], "studies")
    print(out)


if __name__ == "__main__":
    prepare(DATA_DIR)
