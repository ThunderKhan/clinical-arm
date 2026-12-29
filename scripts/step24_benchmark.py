"""Paired CPU regression benchmark of the frozen base, adapter and Studio."""
import argparse
from collections import Counter
from contextlib import nullcontext
from hashlib import sha256
import json
from pathlib import Path
from statistics import median
import sys
from time import perf_counter

PROJECT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT / "src"))
from clinical_arm.adapter import attach
from clinical_arm.baseline import MODEL, REVISION, infer, load_model, unique_keys
from clinical_arm.evaluation import check_reference, excerpt_score, score
from clinical_arm.review import save
from clinical_arm.sections import FIELDS as LISTS
from clinical_arm.server import FIELDS, V3, detail, extract, pdf_pages
from step17_evaluate import ROOT, PIN, reference_pages

KEY = "7eb73e70535d26d073f0d04d1e76d01d65a0f0ca08c2ce8ca2288c8c96af2f88"
ARMS = ("base", "v3", "studio")


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)


def digest(obj):
    return sha256(json.dumps(obj, sort_keys=True).encode()).hexdigest()


def prepare(key, adapter):
    refs = read(key)
    if digest(refs) != KEY:
        raise ValueError("Expected the original frozen 130 reviewed references")
    if sha256(adapter.read_bytes()).hexdigest() != V3:
        raise ValueError("Expected the original v3 adapter ZIP")
    cohort = read(PIN)
    if len(cohort) != 10 or cohort != read(ROOT / "lock.json"):
        raise ValueError("Wrong cohort lock")
    docs = {}
    for row in cohort:
        study = row["nct_id"]
        data = (ROOT / "pdf" / (study + ".pdf")).read_bytes()
        if sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("PDF changed for " + study)
        pages = pdf_pages(data)
        reviewed = reference_pages(study, [" ".join(p.split()) for p in pages])
        for field in FIELDS:
            check_reference(field, refs[study + "/" + field], reviewed)
        docs[study] = pages
    if len(docs) != 10 or len(refs) != 130:
        raise ValueError("Incomplete cohort")
    return docs, refs


def predict(arm, pages, tokenizer, model, fields=FIELDS):
    if arm == "studio":
        result = extract(pages, fields, "v3", tokenizer, model)
        return dict(seconds=result["inference_seconds"],
                    fields={f: result["details"][f] for f in fields})
    normalized = [" ".join(p.split()) for p in pages]
    start = perf_counter()
    with model.disable_adapter() if arm == "base" else nullcontext():
        items = infer(pages, fields, tokenizer, model, 256, expanded=True)
    return dict(seconds=round(perf_counter() - start, 3),
                fields={f: detail(items[f], normalized) for f in fields})


def run(docs, output, config, factory, arms=ARMS):
    output.mkdir(parents=True, exist_ok=True)
    runs = {arm: {} for arm in arms}
    engine = None
    for study, pages in docs.items():
        for arm in arms:
            path = output / f"{study}-{arm}.json"
            identity = dict(config=config, study=study, arm=arm)
            if path.exists():
                record = read(path)
                if (record["identity"] != identity or record["digest"] != digest(record["result"])
                        or set(record["result"]["fields"]) != set(FIELDS)):
                    raise ValueError(f"Incompatible checkpoint {path}. Use a new output folder.")
                result = record["result"]
            else:
                if engine is None:
                    engine = factory()
                print(study, arm, flush=True)
                result = predict(arm, pages, *engine)
                save(path, json.dumps(dict(identity=identity, result=result, digest=digest(result))))
            runs[arm][study] = result
    return runs


def citations(evidence, pages):
    for ev in evidence:
        number, quote = ev["page"], ev["snippet"]
        if type(number) is not int or not 1 <= number <= len(pages) or not quote:
            continue
        page = pages[number - 1]
        start, end = ev["start"], ev["end"]
        if start is None and end is None:
            if quote in page:
                yield number, quote
        elif (type(start) is int and type(end) is int and
              0 <= start < end <= len(page) and page[start:end] == quote):
            yield number, quote


def summarize(docs, refs, results):
    rows = {field: [] for field in FIELDS}
    statuses = Counter()
    cited = verified = aligned = uncited = 0
    times = []
    for study, raw in docs.items():
        pages = [" ".join(p.split()) for p in raw]
        result = results[study]
        times.append(result["seconds"])
        for field in FIELDS:
            ref = refs[study + "/" + field]
            item = result["fields"][field]
            statuses[item["status"]] += 1
            evidence = item["evidence"]
            valid = Counter(citations(evidence, pages))
            expected = Counter((e["page"], e["snippet"]) for e in ref["evidence"])
            cited += len(evidence)
            verified += valid.total()
            aligned += (valid & expected).total()
            answered = item["value"] != "unknown"
            uncited += answered and (not evidence or valid.total() != len(evidence))
            # Step 17 recognizes only "matched" and "derived" as answers.
            # Count every returned value, including rule-based recoveries.
            status = "matched" if answered else item["status"]
            rows[field].append((ref["value"], dict(item, status=status, seconds=0)))

    def metrics(group):
        values = score(group)
        # Studio exposes document timing and final statuses, not raw JSON validity.
        for name in ("median_seconds", "json_valid", "schema_valid"):
            del values[name]
        return values

    overall = metrics([pair for group in rows.values() for pair in group])
    overall.update(seconds=sum(times), median_document_seconds=median(times),
                   citations=cited, verified_quotes=verified, exact_reference_quotes=aligned,
                   source_rate=verified / cited if cited else None,
                   reference_rate=aligned / cited if cited else None,
                   answers_without_full_evidence=uncited)
    return dict(overall=overall, statuses=dict(statuses),
                by_field={f: metrics(rows[f]) for f in FIELDS},
                list_items=excerpt_score(pair for f in LISTS for pair in rows[f]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--references", type=Path, default=ROOT / "references.json")
    parser.add_argument("--adapter", type=Path, default=PROJECT / "models/clinical-arm-v3.zip")
    parser.add_argument("--output", type=Path, default=ROOT / "benchmark")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.threads < 1:
        parser.error("Expected positive thread count")
    docs, refs = prepare(args.references, args.adapter)
    print("Verified 10 PDFs, 130 references and v3 adapter", flush=True)
    if args.check:
        return

    def factory():
        tokenizer, base = load_model(offline=True, threads=args.threads, buffered=True)
        model, checksum = attach(base, args.adapter)
        if checksum != V3:
            raise ValueError("Adapter changed")
        return tokenizer, model

    sources = sorted((PROJECT / "src/clinical_arm").glob("*.py"))
    config = dict(model=MODEL, revision=REVISION, adapter=V3, references=KEY,
                  threads=args.threads, budget=256, cohort=digest(read(PIN)),
                  source=digest([p.read_text(encoding="utf8") for p in sources]))
    runs = run(docs, args.output, config, factory)
    report = {arm: summarize(docs, refs, results) for arm, results in runs.items()}
    save(args.output / "report.json", json.dumps(dict(config=config, arms=report), indent=2))
    for arm, result in report.items():
        print(arm, result["overall"])
    print(args.output / "report.json")


if __name__ == "__main__":
    main()

