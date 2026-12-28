"""Development diagnostic only. Never supply reference evidence to production inference."""
import argparse
from collections import Counter
from pathlib import Path
import json
from time import perf_counter

import step24_benchmark as bench
from clinical_arm.baseline import validate
from clinical_arm.batch import request, model_input
from clinical_arm.passages import passages
from step17_evaluate import reference_limits
from clinical_arm.evaluation import normalize, score, excerpt_score

BUDGET = 256


def windows(pages, evidence, margin):
    spans = []
    for e in evidence:
        n, quote = e["page"], e["snippet"]
        page = pages[n-1]
        start = page.index(quote)
        spans.append((n, max(0, start-margin), min(len(page), start+len(quote)+margin)))
    merged = []
    for n, a, b in sorted(spans):
        if merged and merged[-1][0] == n and a <= merged[-1][2]:
            merged[-1][2] = max(merged[-1][2], b)
        else:
            merged.append([n, a, b])
    return [dict(page=n, text=pages[n-1][a:b]) for n, a, b in merged]


def tasks(docs, refs, archive):
    config = bench.read(archive / "report.json")["config"]
    for name, value in dict(model=bench.MODEL, revision=bench.REVISION, adapter=bench.V3,
                            references=bench.KEY, budget=BUDGET, cohort=bench.digest(bench.read(bench.PIN))).items():
        if config[name] != value:
            raise ValueError("Incompatible control " + name)
    for study, raw in docs.items():
        saved = bench.read(archive / (study + "-v3.json"))
        if (saved["identity"] != dict(config=config, study=study, arm="v3")
                or saved["digest"] != bench.digest(saved["result"])):
            raise ValueError("Invalid v3 checkpoint")
        pages = [" ".join(p.split()) for p in raw]
        fixed = bench.reference_pages(study, pages)
        choices = passages(pages)
        for field in bench.FIELDS:
            key = study + "/" + field
            reference = refs[key]
            ev = reference["evidence"]
            if not ev:
                continue
            normal = model_input(pages, choices, field, expanded=True)
            present = all(any(i["page"] == e["page"] and e["snippet"] in i["text"]
                              for i in normal) for e in ev)
            quotes = [dict(page=e["page"], text=e["snippet"]) for e in ev]
            yield dict(key=key, field=field, truth=reference["value"], present=present,
                       evidence=ev,
                       patched=any(e["snippet"] not in pages[e["page"]-1] for e in ev),
                       original=saved["result"]["fields"][field], candidates=choices[field],
                       normal=normal, quotes=quotes, context=windows(fixed, ev, 180))


def generate(rows, mode, tokenizer, model, batch, out):
    import torch
    jobs = []
    for row in rows:
        prompt = request(row["field"], row[mode], expanded=True)
        tokens = tokenizer.apply_chat_template([dict(role="user", content=prompt)],
                                               add_generation_prompt=True)
        if len(tokens) + BUDGET > model.config.max_position_embeddings:
            raise ValueError(row["key"])
        jobs.append((tokens, row))
    jobs.sort(key=lambda pair: len(pair[0]))
    tokenizer.padding_side = "left"
    answers = {}
    start = perf_counter()
    while jobs:
        size = min(batch, len(jobs))
        limit = 16384 if mode == "normal" else 8192
        while size > 1 and size * len(jobs[size-1][0]) > limit:
            size -= 1
        group, jobs = jobs[:size], jobs[size:]
        path = out / f"{mode}-{len(answers):03}.json"
        identity = bench.digest([(r["key"], t) for t, r in group])
        if path.exists():
            data = bench.read(path)
            if data["id"] != identity or data["digest"] != bench.digest(data["items"]):
                raise ValueError("Mismatched checkpoint, use a clean output directory")
            answers.update(data["items"])
            continue
        encoded = tokenizer.pad([{"input_ids": t} for t, _ in group], padding=True,
                                return_tensors="pt", return_attention_mask=True)
        with torch.inference_mode():
            sequences = model.generate(**encoded, max_new_tokens=BUDGET, do_sample=False,
                                       temperature=None, top_k=None, top_p=None)
        items = {}
        for (tokens, row), seq in zip(group, sequences[:, encoded.input_ids.shape[1]:], strict=True):
            ids = seq.tolist()
            stop = next((j for j, v in enumerate(ids) if v in model.generation_config.eos_token_id), len(ids))
            raw = tokenizer.decode(ids[:stop], skip_special_tokens=True)
            status, value, _ = validate(raw, row["field"], row[mode], row["candidates"], expanded=True)
            items[row["key"]] = dict(status=status, value=value, raw=raw, tokens=len(tokens),
                                     capped=stop == BUDGET)
        bench.save(path, json.dumps(dict(id=identity, digest=bench.digest(items), items=items)))
        answers.update(items)
        print(mode, len(answers), round(perf_counter()-start, 1), Counter(i['status'] for i in items.values()), flush=True)
    return answers


def exact(row, mode):
    return normalize(row[mode]["value"]) == normalize(row["truth"])


def paired(rows, mode):
    def metrics(label):
        pairs = [(r["truth"], dict(r[label], seconds=0)) for r in rows]
        result = score(pairs)
        return {k: result[k] for k in ("n", "tp", "fp", "fn", "precision", "recall", "f1")}
    return dict(original=metrics("original"), reviewed=metrics(mode),
                gained=sum(exact(r, mode) and not exact(r, "original") for r in rows),
                lost=sum(exact(r, "original") and not exact(r, mode) for r in rows),
                capped=sum(r[mode]["capped"] for r in rows),
                statuses=dict(Counter(r[mode]["status"] for r in rows)))


def raw_count_matches(row, mode):
    try:
        obj = json.loads(row[mode]["raw"], object_pairs_hook=bench.unique_keys)
    except (ValueError, RecursionError):
        return False
    field = row["field"]
    return (isinstance(obj, dict) and set(obj) == {field} and
            type(obj[field]) is int and obj[field] == row["truth"])


def report(rows, mode):
    lists = [r for r in rows if r["field"] in bench.LISTS]
    sizes = [r for r in rows if r["field"] == "estimated_sample_size"]
    fits = [r for r in rows if not r["long"]]
    return dict(mode=mode, overall=paired(rows, mode),
                control="archived v3" if mode == "normal" else "batched v3",
                raw_count_matches=sum(raw_count_matches(r, mode) for r in sizes),
                within_budget=paired(fits, mode),
                over_budget=paired([r for r in rows if r["long"]], mode),
                fits_complete=paired([r for r in fits if r["present"]], mode),
                fits_incomplete=paired([r for r in fits if not r["present"]], mode),
                fits_lists=paired([r for r in lists if not r["long"]], mode),
                by_field={f: paired([r for r in rows if r["field"] == f], mode) for f in bench.FIELDS},
                by_study={s: paired([r for r in rows if r["key"].startswith(s+"/")], mode)
                          for s in sorted({r["key"].split("/")[0] for r in rows})},
                complete=paired([r for r in rows if r["present"]], mode),
                incomplete=paired([r for r in rows if not r["present"]], mode),
                unpatched=paired([r for r in rows if not r["patched"]], mode),
                lists=paired(lists, mode),
                nonlists=paired([r for r in rows if r["field"] not in bench.LISTS], mode),
                list_items={arm: excerpt_score((r["truth"], r[arm]) for r in lists)
                            for arm in ("original", mode)})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--references", type=Path, default=bench.ROOT / "references.json")
    parser.add_argument("--adapter", type=Path, default=bench.PROJECT / "models/clinical-arm-v3.zip")
    parser.add_argument("--archive", type=Path, default=bench.ROOT / "benchmark")
    parser.add_argument("--output", type=Path, default=bench.ROOT / "oracle")
    parser.add_argument("--threads", type=int, default=6)
    parser.add_argument("--batch", type=int, default=12)
    args = parser.parse_args()
    if min(args.threads, args.batch) < 1:
        parser.error("Expected positive threads and batch size")
    docs, refs = bench.prepare(args.references, args.adapter)
    rows = list(tasks(docs, refs, args.archive))
    args.output.mkdir(parents=True, exist_ok=True)
    print(len(rows), 'known fields', sum(r['present'] for r in rows), 'with full quote coverage', flush=True)
    tokenizer, base = bench.load_model(True, args.threads, buffered=True)
    model, checksum = bench.attach(base, args.adapter)
    if checksum != bench.V3:
        raise ValueError("Wrong adapter")
    limits = reference_limits(
        {r["key"]: dict(value=r["truth"], evidence=r["evidence"]) for r in rows},
        {r["key"]: (r["field"], r["normal"], r["candidates"]) for r in rows},
        tokenizer.backend_tokenizer)
    for row in rows:
        row["long"] = limits[row["key"]]["over_budget"]
    for mode in ("normal", "quotes", "context"):
        results = generate(rows, mode, tokenizer, model, args.batch, args.output)
        for row in rows:
            row[mode] = results[row["key"]]
        bench.save(args.output / (mode + "-summary.json"), json.dumps(report(rows, mode), indent=2))
        if mode == "normal":
            for row in rows:
                row["original"] = row["normal"]


if __name__ == "__main__":
    main()
