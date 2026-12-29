"""Package silver field examples for an internal training-only development split."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.cohort import training_ids
from clinical_arm.coverage import audit
from clinical_arm.dataset import read, save
from clinical_arm.config import DATA_DIR
from step13_colab import notebook, cell
from train_v2 import split_rows


def partition(rows, cohort, validation_size=10):
    allowed = set(training_ids(cohort, 0))
    studies = {r["study_id"] for r in rows}
    if not studies <= allowed or any(r["status"] not in ("silver", "derived_silver") for r in rows):
        raise ValueError("out-of-fold or unapproved source")
    eligible = studies - set(cohort["split"]["pilot_train_only"])
    if not 0 < validation_size < len(eligible):
        raise ValueError("insufficient nonpilot studies")
    def key(study):
        return sha256(("clinical-arm-v2-42-" + study).encode()).hexdigest()
    dev = set(sorted(eligible, key=key)[:validation_size])
    result = [dict(study_id=r["study_id"], field=r["field"], messages=r["messages"],
                   split="validation" if r["study_id"] in dev else "train") for r in rows]
    return split_rows(result)


def v2_notebook(digest):
    nb = notebook(digest)
    cells = nb["cells"]
    cells[1]["source"] = [line.replace("fold0.jsonl", "fold0-v2.jsonl") for line in cells[1]["source"]]
    cells.insert(3, cell(Path(__file__).with_name("train_v2.py").read_text(encoding="utf8")))
    cells[-1] = cell('''import shutil
report = train_v2("training.jsonl", "clinical-arm-v2")
print("Selected epoch", report["best_epoch"])
files.download(shutil.make_archive("clinical-arm-v2", "zip", "clinical-arm-v2"))''')
    return nb


def prepare(data):
    root = data / "expanded/fold-0/v2"
    stats = audit(data)
    rows = [json.loads(line) for name in ("silver", "derived")
            for line in (root / f"{name}.jsonl").read_text(encoding="utf8").splitlines()]
    if len(rows) != stats["statuses"]["silver"] + stats["derived_examples"]:
        raise ValueError("audit totals differ")
    groups = partition(rows, read(data / "cohort-v1.json"))
    out = root / "colab"
    out.mkdir(exist_ok=True)
    payload = "".join(json.dumps(r)+"\n" for group in groups.values() for r in group)
    path = out / "fold0-v2.jsonl"
    save(path, payload)
    digest = sha256(path.read_bytes()).hexdigest()
    summary = {}
    for name, group in groups.items():
        studies = sorted({r["study_id"] for r in group})
        print(name, len(studies), "studies,", len(group), "examples")
        summary[name] = dict(studies=studies, examples=len(group), fields=Counter(r["field"] for r in group))
    save(out / "split.json", json.dumps(dict(sha256=digest, partitions=summary), indent=2))
    save(out / "Clinical_ARM_v2.ipynb", json.dumps(v2_notebook(digest), indent=1))
    print(out)


if __name__ == "__main__":
    prepare(DATA_DIR)
