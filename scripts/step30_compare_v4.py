"""Paired adapter regression run. Never changes Studio or the original benchmark."""
import argparse
import gc
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

from step29_v4 import SHA, SOURCE, balance, FOLD


def verify(candidate, source):
    if source == SOURCE and not source.exists():
        source = FOLD / "v4" / "training.jsonl"
    payload = source.read_bytes()
    if sha256(payload).hexdigest() != SHA:
        raise ValueError("Wrong training file")
    weights = balance([json.loads(line) for line in payload.splitlines()])
    with ZipFile(candidate) as z:
        log = json.loads(z.read("training.json"))
    if (log.get("experiment") != "v4-sqrt" or log.get("data_sha256") != SHA
            or log.get("field_weights") != weights or log.get("examples") != 354
            or log.get("validation_examples") != 67 or not log.get("epochs")
            or log.get("best_epoch") not in [e["epoch"] for e in log["epochs"]]):
        raise ValueError("Expected a completed weighted v4 run")


def compare(b, args):
    docs, refs = b.prepare(args.references, args.adapter)
    data = args.candidate.read_bytes()
    from clinical_arm.adapter import inspect_adapter
    inspect_adapter(data)
    verify(args.candidate, args.source)
    checksum = sha256(data).hexdigest()
    print("Verified paired evaluation inputs", checksum, flush=True)
    if args.check:
        return
    sources = sorted((b.PROJECT/"src/clinical_arm").glob("*.py")) + [Path(b.__file__), Path(__file__)]
    config = dict(model=b.MODEL, revision=b.REVISION, references=b.KEY,
                  threads=args.threads, budget=256, cohort=b.digest(b.read(b.PIN)),
                  source=b.digest([p.read_text(encoding="utf8") for p in sources]),
                  v3=b.V3, v4=checksum)
    output = b.ROOT / "v4-comparison" / checksum
    reports = {}
    for path, expected, arms in [(args.adapter, b.V3, ("base", "v3")),
                                 (args.candidate, checksum, ("v4",))]:
        def factory():
            tokenizer, base = b.load_model(offline=True, threads=args.threads, buffered=True)
            model, actual = b.attach(base, path)
            if actual != expected:
                raise ValueError("Adapter changed during evaluation")
            return tokenizer, model

        runs = b.run(docs, output, config, factory, arms=arms)
        for arm, results in runs.items():
            reports[arm] = b.summarize(docs, refs, results)
            print(arm, reports[arm]["overall"], flush=True)
        gc.collect()
    report = dict(config=config, arms=reports, promoted=False)
    b.save(output/"report.json", json.dumps(report, indent=2))
    print(output/"report.json")


if __name__ == "__main__":
    import step24_benchmark as bench
    parser = argparse.ArgumentParser()
    parser.add_argument("candidate", type=Path)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--references", type=Path, default=bench.ROOT/"references.json")
    parser.add_argument("--adapter", type=Path, default=bench.PROJECT/"models/clinical-arm-v3.zip")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("Expected positive thread count")
    compare(bench, args)
