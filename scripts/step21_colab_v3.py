"""Controlled V3 auxiliary experiment using the original V2 development split."""
from collections import Counter
from hashlib import sha256
import json

from step15_colab_v2 import DATA_DIR, cell, read, save, split_rows, training_ids, v2_notebook

V2 = "5e73d71c53f756fb486fd914bd40ad6753c0e3da382f2f4732f446f67c888de1"
LISTS = "30af313fdd99483361211c5d9b93d1a68ccbda2785586c415bb0c2101b8ca1c5"


def load_pinned(path, digest, newline):
    text = path.read_text(encoding="utf-8")
    # The newer extraction adds one pilot title. Only recognize that exact export.
    if digest == V2 and sha256(text.encode()).hexdigest() == (
            "cbf6328057b6d30e2293680d741cd4e3deb7837f20899f7f014b666c05a395a0"):
        text = "".join(line for line in text.splitlines(keepends=True)
                       if (json.loads(line)["study_id"], json.loads(line)["field"])
                       != ("NCT01736124", "study_title"))
    if sha256(text.replace("\n", newline).encode()).hexdigest() != digest:
        raise ValueError(f"Changed experiment input: {path}. Check the original export.")
    return [json.loads(line) for line in text.splitlines()]


def combine(base, extra, allowed):
    groups = split_rows(base)
    dev = {r["study_id"] for r in groups["validation"]}
    if any(r["study_id"] not in allowed for r in base + extra):
        raise ValueError("Outside Fold 0 training cohort")
    additions = []
    for row in extra:
        if row["status"] != "partial_silver" or row["scope"] != "first_two":
            raise ValueError("Unexpected auxiliary task")
        if row["study_id"] not in dev:
            additions.append(dict(study_id=row["study_id"], field=row["field"],
                                  messages=row["messages"], split="train", scope=row["scope"]))
    return split_rows(groups["train"] + additions + groups["validation"]), additions


def v3_notebook(digest):
    nb = v2_notebook(digest)
    cells = nb["cells"]
    cells[1]["source"] = [s.replace("fold0-v2.jsonl", "fold0-v3.jsonl")
                          for s in cells[1]["source"]]
    cells[-1] = cell('''import shutil
if Path("clinical-arm-v3").exists():
    raise RuntimeError("Use a fresh runtime to avoid mixing checkpoints")
report = train_v2("training.jsonl", "clinical-arm-v3")
best = min(e["validation_loss"] for e in report["epochs"])
print("Selected epoch", report["best_epoch"], "V3 validation loss", best)
print("Archived V2 validation loss", 0.10560424055308174)
files.download(shutil.make_archive("clinical-arm-v3", "zip", "clinical-arm-v3"))''')
    return nb


def prepare(data):
    root = data / "expanded/fold-0"
    base = load_pinned(root / "v2/colab/fold0-v2.jsonl", V2, "\r\n")
    extra = load_pinned(root / "v3/list-examples.jsonl", LISTS, "\n")
    allowed = set(training_ids(read(data / "cohort-v1.json"), 0))
    groups, additions = combine(base, extra, allowed)
    out = root / "v3/colab"
    out.mkdir(exist_ok=True)
    path = out / "fold0-v3.jsonl"
    payload = "".join(json.dumps(r) + "\n" for group in groups.values() for r in group)
    path.write_bytes(payload.encode())
    digest = sha256(path.read_bytes()).hexdigest()
    summary = dict(sha256=digest, base_sha256=V2, auxiliary_sha256=LISTS,
                   train=len(groups["train"]), validation=len(groups["validation"]),
                   added=len(additions), excluded_validation=len(extra) - len(additions),
                   added_fields=Counter(r["field"] for r in additions))
    print(json.dumps(summary, indent=2))
    summary["studies"] = {k: sorted({r["study_id"] for r in v}) for k, v in groups.items()}
    save(out / "split.json", json.dumps(summary, indent=2))
    save(out / "Clinical_ARM_v3.ipynb", json.dumps(v3_notebook(digest), indent=1))
    print(out)


if __name__ == "__main__":
    prepare(DATA_DIR)
