"""Training-only smoke run with pinned open weights."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.baseline import infer, load_model, MODEL, REVISION
from clinical_arm.cohort import training_pages
from clinical_arm.config import DATA_DIR
from clinical_arm.dataset import read, save
from clinical_arm.passages import PATTERNS


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--study", default="NCT01736124")
    parser.add_argument("--fields", nargs="+", choices=sorted(PATTERNS), default=["study_title"])
    parser.add_argument("--all-fields", action="store_true")
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--max-new-tokens", type=int, default=192)
    parser.add_argument("--buffered", action="store_true",
                        help="Bypass memory-mapped checkpoint slices and use BF16 weights")
    parser.add_argument("--adapter", type=Path, help="Trusted ZIP from the Colab pilot")
    parser.add_argument("--expanded", action="store_true", help="Use step 14 retrieval")
    args = parser.parse_args()
    if args.threads < 1 or not 1 <= args.max_new_tokens <= 2048:
        parser.error("Use positive threads and a token budget between 1 and 2048")
    cohort = read(DATA_DIR / "cohort-v1.json")
    pages = training_pages(cohort, 0, args.study, DATA_DIR / "protocols")
    tokenizer, model = load_model(args.offline, args.threads, args.buffered)
    digest = None
    if args.adapter:
        from clinical_arm.adapter import attach
        model, digest = attach(model, args.adapter)
        print("LoRA adapter loaded", digest, flush=True)
    print("Model loaded", model.dtype, flush=True)
    fields = list(PATTERNS) if args.all_fields else list(dict.fromkeys(args.fields))
    predictions = infer(pages, fields, tokenizer, model, args.max_new_tokens, expanded=args.expanded)
    report = dict(model=MODEL, revision=REVISION, adapted=bool(digest), adapter_sha256=digest, study=args.study,
                  partition="fold-0-train", expanded=args.expanded, buffered=args.buffered, dtype=str(model.dtype), threads=args.threads,
                  max_new_tokens=args.max_new_tokens, predictions=predictions)
    out = DATA_DIR / "expanded/fold-0" / ("adapted" if digest else "baseline")
    if args.expanded:
        out = out / "expanded"
    out.mkdir(exist_ok=True, parents=True)
    path = out / (args.study + ".json")
    save(path, json.dumps(report, indent=2, ensure_ascii=False))
    print(path)


if __name__ == "__main__":
    main()
