"""Prepare blind review, freeze the key, then score identical GPU prompts."""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from clinical_arm.baseline import MODEL, REVISION, unique_keys, validate
from clinical_arm.batch import AREAS, model_input, request
from clinical_arm.evaluation import check_reference, score, excerpt_score
from clinical_arm.sections import FIELDS as LIST_FIELDS
from clinical_arm.passages import passages
from clinical_arm.pdf_extract import extract_pdf
from clinical_arm.review import save
from step16_holdout import ROOT, PIN, read

ADAPTERS = dict(v1="cab99c7da4de9105a6078f4000af45697a88e3842fd328c12331fea30e0c88a6",
                v2="de6335630b49b7232dea1d8829bfa9087ffd7f0bc6c079ba9d7051cfa2292d39")


def digest(data):
    return sha256(data).hexdigest()


def reference_pages(study, pages):
    """Apply visually checked PDF transcriptions to the answer key only."""
    changes = read(Path(__file__).resolve().parents[1] / "data/evaluation-transcriptions.json")
    result = pages.copy()
    for number, patch in changes.get(study, {}).items():
        index = int(number) - 1
        if not 0 <= index < len(pages) or digest(pages[index].encode()) != patch["sha256"]:
            raise ValueError(f"Reference text changed for {study} page {number}")
        text = pages[index]
        limit = len(text)
        for start, end, replacement in reversed(patch["edits"]):
            if not 0 <= start < end <= limit:
                raise ValueError("Invalid reference transcription offsets")
            text = text[:start] + replacement + text[end:]
            limit = start
        result[index] = text
    return result


def notebook(expected):
    settings = f"expected = {expected!r}\nmodel_id = {MODEL!r}\nrevision = {REVISION!r}\n"
    code = Path(__file__).with_name("eval_gpu.py").read_text(encoding="utf8")
    install = "%pip install -q transformers==4.51.3 peft==0.15.2 accelerate==1.6.0"
    cells = [dict(cell_type="code", metadata={}, execution_count=None, outputs=[],
                  source=s.splitlines(True)) for s in (install, settings + code)]
    return dict(nbformat=4, nbformat_minor=4, metadata={"accelerator": "GPU"}, cells=cells)


def review_suggestions(docs):
    spans = {k + "/study_title": v for k, v in
             read(PIN.with_name("evaluation-title-spans.json")).items()}
    spans.update(read(PIN.with_name("evaluation-excerpts.json")))
    suggestions = {}
    for key, spec in spans.items():
        pages = docs.get(key.split("/")[0], [])
        chunks = spec if isinstance(spec[0], list) else [spec]
        evidence = []
        for page, start, end, expected, *scalar in chunks:
            if not 1 <= page <= len(pages) or not 0 <= start < end <= len(pages[page-1]):
                break
            text = pages[page-1][start:end]
            if digest(text.encode()) != expected:
                break
            evidence.append(dict(page=page, snippet=text))
        if len(evidence) != len(chunks):
            continue
        value = spec[4] if len(chunks) == 1 and len(spec) == 5 else [e["snippet"] for e in evidence]
        ref = dict(value=value, evidence=evidence)
        check_reference(key.split("/")[1], ref, pages)
        suggestions[key] = ref
    return suggestions


def reference_limits(refs, context, tokenizer):
    """Replay reference JSON locally. No reference content enters GPU prompts."""
    results = {}
    for key, ref in refs.items():
        if ref["value"] is None:
            continue
        field, inputs, candidates = context[key]
        answer = {field: ref["value"]}
        if field == "therapeutic_area" and ref["value"] != "unknown":
            answer["evidence"] = ref["evidence"][0]["snippet"]
        raw = json.dumps(answer, ensure_ascii=False, separators=(",", ":"))
        status, _, _ = validate(raw, field, inputs, candidates, expanded=True)
        count = len(tokenizer.encode(raw, add_special_tokens=False).ids)
        results[key] = dict(reference_tokens=count, over_budget=count > 256,
                            replay_status=status)
    return results


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--resume", type=Path, help="Load a partial review without overwriting it")
    mode.add_argument("--freeze", action="store_true")
    mode.add_argument("--score", type=Path)
    args = parser.parse_args()
    cohort = read(ROOT / "lock.json")
    if cohort != read(PIN):
        raise ValueError("Wrong evaluation lock")
    keyfile = ROOT / "references.json"
    refs = json.loads(keyfile.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys) if keyfile.exists() else {}
    if args.resume:
        refs = json.loads(args.resume.read_text(encoding="utf-8-sig"), object_pairs_hook=unique_keys)
    docs = {}
    tasks, context, template = {}, {}, {}
    for row in cohort:
        study = row["nct_id"]
        path = ROOT / "pdf" / (study + ".pdf")
        if digest(path.read_bytes()) != row["sha256"]:
            raise ValueError(study)
        pdf = extract_pdf(path)
        if pdf["error"]:
            raise ValueError(study)
        pages = [" ".join(t.split()) for t in pdf["page_texts"]]
        reviewed_pages = reference_pages(study, pages)
        choices = passages(pages)
        for field, candidates in choices.items():
            key = study + "/" + field
            inputs = model_input(pages, choices, field, expanded=True)
            tasks[key] = request(field, inputs, expanded=True)
            context[key] = (field, inputs, candidates)
            template[key] = dict(value=None, evidence=[])
            if args.freeze or args.score or (args.resume and refs.get(key, {}).get("value") is not None):
                try:
                    check_reference(field, refs[key], reviewed_pages)
                except (ValueError, KeyError, TypeError) as exc:
                    raise ValueError("Check reference " + key) from exc
        if not args.score and not args.freeze:
            docs[study] = reviewed_pages
    if args.resume:
        if set(refs) != set(tasks):
            raise ValueError("Reference keys differ")
        from huggingface_hub import hf_hub_download
        from tokenizers import Tokenizer
        path = hf_hub_download(MODEL, "tokenizer.json", revision=REVISION, local_files_only=True)
        limits = reference_limits(refs, context, Tokenizer.from_file(path))
        save(ROOT / "reference-limits.json", json.dumps(limits, indent=2))
        print(len(limits), "reviewed,", sum(x["over_budget"] for x in limits.values()),
              "over budget,", sum(x["replay_status"] in ("unsupported", "unconfirmed_count")
                                  for x in limits.values()), "unsupported by current inputs or checks")
    if not keyfile.exists() and not args.resume:
        save(keyfile, json.dumps(template, indent=2))
    if not args.freeze and not args.score:
        html = Path(__file__).with_name("review_eval.html").read_text(encoding="utf8")
        suggestions = review_suggestions(docs)
        print(sum(refs.get(k, {}).get("value") is None for k in suggestions), "suggestions available for review")
        notes = read(Path(__file__).resolve().parents[1] / "data/evaluation-review-notes.json")
        payload = json.dumps([docs, AREAS, refs or template, suggestions, notes]).replace("<", r"\u003c")
        save(ROOT / "review.html", html.replace("PAYLOAD", payload))
        print(len(tasks), "reference slots in", keyfile)
        return
    if set(refs) != set(tasks):
        raise ValueError("Reference keys differ")
    prompts = json.dumps(tasks, sort_keys=True)
    expected = dict(ADAPTERS, prompts=digest(prompts.encode()))
    frozen = dict(inputs=expected, references=digest(json.dumps(refs, sort_keys=True).encode()))
    lock = ROOT / "frozen.json"
    if lock.exists() and read(lock) != frozen:
        raise ValueError("Frozen references or prompts changed")
    if args.freeze and not args.score:
        save(lock, json.dumps(frozen))
        (ROOT / "prompts.json").write_bytes(prompts.encode())
        save(ROOT / "Compare.ipynb", json.dumps(notebook(expected)))
        print("Ready for Colab", ROOT)
        return
    if not lock.exists():
        raise ValueError("Freeze before inference")
    report = json.loads(args.score.read_text(encoding="utf8"), object_pairs_hook=unique_keys)
    if (report["inputs"] != expected or report["revision"] != REVISION
            or set(report["runs"]) != {"base", "v1", "v2"}):
        raise ValueError("Wrong model run")
    summary, audit, partial = {}, {}, {}
    for variant, results in report["runs"].items():
        if set(results) != set(tasks):
            raise ValueError("Incomplete results")
        grouped = defaultdict(list)
        audit[variant] = {}
        for key, (field, inputs, candidates) in context.items():
            result = results[key]
            status, value, evidence = validate(result["raw"], field, inputs, candidates, expanded=True)
            pred = dict(result, status=status, value=value, evidence=evidence)
            audit[variant][key] = pred
            for group in ("overall", field):
                grouped[group].append((refs[key]["value"], pred))
        summary[variant] = {k: score(rows) for k, rows in grouped.items()}
        lists = {f: grouped[f] for f in LIST_FIELDS}
        partial[variant] = {f: excerpt_score(rows) for f, rows in lists.items()}
        partial[variant]["micro"] = excerpt_score(row for rows in lists.values() for row in rows)
        print(variant, "exact excerpt micro", partial[variant]["micro"])
        print(variant, summary[variant]["overall"])
    save(ROOT / "metrics.json", json.dumps(summary, indent=2))
    save(ROOT / "audit.json", json.dumps(audit, indent=2))
    save(ROOT / "excerpt-metrics.json", json.dumps(partial, indent=2))


if __name__ == "__main__":
    main()
