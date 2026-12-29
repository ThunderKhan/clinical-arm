"""CPU comparison on preselected registry criteria only."""
import json
import sys
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, f1_score
from sklearn.model_selection import GroupKFold, cross_val_score
from sklearn.pipeline import make_pipeline, make_union

ROOT = Path(__file__).parent


def classifier(combined):
    words = TfidfVectorizer(ngram_range=(1, 2))
    features = make_union(words, TfidfVectorizer(
        analyzer="char_wb", ngram_range=(3, 5), min_df=2)) if combined else words
    return make_pipeline(features, LogisticRegression(class_weight="balanced", random_state=42))


def compare(folder):
    split = json.loads((ROOT / "split.json").read_text())["studies"]
    blocked = {r["nct_id"] for r in json.loads((ROOT / "evaluation-v1.json").read_text())}
    train_ids, val_ids = map(set, (split["train"], split["validation"]))
    if train_ids & val_ids or (train_ids | val_ids) & blocked:
        raise ValueError("Study leakage")
    seen = set()

    def load(name):
        x, y, groups = [], [], []
        for line in (folder / (name + ".jsonl")).read_text(encoding="utf8").splitlines():
            row = json.loads(line)
            if row["study"] not in split[name] or row["field"] not in ("inclusion", "exclusion"):
                raise ValueError("Unexpected row")
            key = " ".join(row["text"].casefold().split())
            if name == "train":
                seen.add(key)
            elif key in seen or row["train_overlap"]:
                continue
            x.append(row["text"])
            y.append(row["field"])
            groups.append(row["study"])
        return x, y, groups

    x, y, groups = load("train")
    vx, vy, studies = load("validation")
    results = dict(train=len(x), validation=len(vx), validation_studies=len(set(studies)))
    for name in ("words", "words_and_characters"):
        model = classifier(name != "words")
        scores = cross_val_score(model, x, y, groups=groups, cv=GroupKFold(5), scoring="f1_macro")
        pred = model.fit(x, y).predict(vx)
        results[name] = dict(train_group_cv_macro_f1=round(float(scores.mean()), 4),
                             validation_macro_f1=round(f1_score(vy, pred, average="macro"), 4),
                             validation_accuracy=round(accuracy_score(vy, pred), 4),
                             correct=int((pred == vy).sum()))
    return results


if __name__ == "__main__":
    print(json.dumps(compare(Path(sys.argv[1])), indent=2))
