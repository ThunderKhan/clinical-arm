"""CPU baseline. Keep invalid generations observable and reject unsupported output."""
import json
import re
from time import perf_counter

from .batch import AREAS, model_input, request
from .passages import passages
from .ranking import SIZE

MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
REVISION = "7ae557604adf67be50417f59c2c2f167def9a775"


def unique_keys(pairs):
    obj = dict(pairs)
    if len(obj) != len(pairs):
        raise ValueError("duplicate key")
    return obj


def validate(raw, field, inputs, candidates, *, expanded=False):
    try:
        obj = json.loads(raw, object_pairs_hook=unique_keys)
    except (ValueError, RecursionError):
        return "invalid_json", "unknown", []
    if expanded and field == "therapeutic_area":
        if obj == {field: "unknown"}:
            return "abstained", "unknown", []
        if (not isinstance(obj, dict) or set(obj) != {field, "evidence"}
                or obj[field] not in AREAS or not isinstance(obj["evidence"], str)
                or not obj["evidence"].strip()):
            return "invalid_shape", "unknown", []
        quote = obj["evidence"]
        for item in inputs:
            if quote in item["text"]:
                return "derived", obj[field], [dict(page=item["page"], snippet=quote)]
        return "unsupported", "unknown", []
    if not isinstance(obj, dict) or set(obj) != {field}:
        return "invalid_shape", "unknown", []
    value = obj[field]
    if value == "unknown":
        return "abstained", value, []
    if field == SIZE:
        if type(value) is not int or value <= 0:
            return "invalid_shape", "unknown", []
        if {c["value"] for c in candidates} != {value}:
            return "unconfirmed_count", "unknown", []
        hits = [c for c in candidates if any(
            p["page"] == c["page"] and c["snippet"] in p["text"] for p in inputs)
            and re.search(rf"(?<![\d.]){value}(?!\d|\.\d)", c["snippet"].replace(",", ""))]
        if not hits:
            return "unsupported", "unknown", []
        return "matched", value, [dict(page=hits[0]["page"], snippet=hits[0]["snippet"])]
    if not isinstance(value, list) or not value or any(
            not isinstance(q, str) or not q.strip() for q in value):
        return "invalid_shape", "unknown", []
    evidence = []
    for quote in value:
        page = next((p["page"] for p in inputs if quote in p["text"]), None)
        if page is None:
            return "unsupported", "unknown", []
        evidence.append(dict(page=page, snippet=quote))
    return "matched", value, evidence


def checked_weights(path):
    from hashlib import sha256
    from pathlib import Path
    data = Path(path).read_bytes()
    if sha256(data).hexdigest() != "fdf756fa7fcbe7404d5c60e26bff1a0c8b8aa1f72ced49e7dd0210fe288fb7fe":
        raise ValueError("Cached Qwen weights differ from the pinned checkpoint")
    return data


def load_model(offline, threads, buffered=False):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer
    torch.set_num_threads(threads)
    options = dict(revision=REVISION, local_files_only=offline, trust_remote_code=False)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, **options)
    if buffered:
        from huggingface_hub import hf_hub_download
        from safetensors.torch import load
        from transformers import AutoConfig, GenerationConfig
        path = hf_hub_download(MODEL, "model.safetensors", revision=REVISION,
                               local_files_only=offline)
        print("Reading and checking checkpoint bytes", flush=True)
        weights = load(checked_weights(path))
        print("Loading BF16 tensors on CPU", flush=True)
        model = AutoModelForCausalLM.from_pretrained(
            None, config=AutoConfig.from_pretrained(MODEL, **options),
            state_dict=weights, torch_dtype=torch.bfloat16)
        model.generation_config = GenerationConfig.from_pretrained(
            MODEL, revision=REVISION, local_files_only=offline)
    else:
        model = AutoModelForCausalLM.from_pretrained(
            MODEL, torch_dtype=torch.float32, use_safetensors=True, **options)
    return tokenizer, model.eval()


def infer(pages, fields, tokenizer, model, budget, *, expanded=False, on_field=None, studio=False):
    import torch
    if studio:
        from .guards import guard, select_inputs
        from .sections import sections
        from .recovery import refine
        from .explicit import recover
        from .source_checks import enrollment
        from . import protocol
        pages = raw_pages = protocol.retrieval_pages(pages)
        index = protocol.blocks(pages)
        title = protocol.cover_title(pages[0]) if pages else None
        spans = sections(pages, studio=True)
    pages = [" ".join(t.split()) for t in pages]
    choices = passages(pages)
    result = {}
    for field in fields:
        inputs = model_input(pages, choices, field, expanded=expanded)
        if studio:
            inputs, focused, opposite = select_inputs(field, pages, spans, inputs)
            if field in index:
                parts = index[field].parts()
                if (sum(len(p["text"]) for p in parts) <= 6000
                        and all(protocol.safe(p["text"]) for p in parts)):
                    inputs, focused, opposite = parts, True, []
            elif field == "study_title" and title:
                inputs, focused, opposite = [dict(page=1, text=title)], True, []
        prompt = request(field, inputs, expanded=expanded)
        if studio and focused:
            instruction = ("Include every numbered item, one exact excerpt per item."
                           if field in ("primary_endpoints", "secondary_endpoints",
                                        "inclusion_criteria", "exclusion_criteria")
                           else "Quote the field value, excluding the section heading.")
            prompt = instruction + " " + prompt
        tokens = tokenizer.apply_chat_template(
            [dict(role="user", content=prompt)], add_generation_prompt=True,
            return_tensors="pt")
        length = tokens.shape[-1]
        if length + budget > model.config.max_position_embeddings:
            raise ValueError(f"{field} exceeds model context")
        start = perf_counter()
        with torch.inference_mode():
            output = model.generate(tokens, attention_mask=torch.ones_like(tokens),
                                    max_new_tokens=budget, do_sample=False,
                                    temperature=None, top_p=None, top_k=None)
        elapsed = perf_counter() - start
        answer = output[0, length:]
        raw = tokenizer.decode(answer, skip_special_tokens=True)
        status, value, evidence = validate(raw, field, inputs, choices[field], expanded=expanded)
        if studio:
            fixed = protocol.repair(raw, field, status, lambda text: validate(
                text, field, inputs, choices[field], expanded=expanded))
            if fixed:
                status, value, evidence = fixed
            status, value, evidence = guard(field, inputs, focused, opposite, status, value, evidence)
            status, value, evidence = refine(field, raw_pages, spans, status, value, evidence)
            recovered = recover(field, raw_pages, dict(status=status, value=value, evidence=evidence))
            if field == "estimated_sample_size":
                recovered = enrollment(raw_pages, recovered)
            recovered = protocol.resolve(field, index, title, recovered)
            if fixed and recovered["status"] == "matched":
                recovered["status"] = "repaired_json"
            status, value, evidence = recovered["status"], recovered["value"], recovered["evidence"]
        result[field] = dict(status=status, value=value, evidence=evidence, raw=raw,
                             input_tokens=length, output_tokens=len(answer),
                             seconds=round(elapsed, 3))
        if on_field is not None:
            on_field(field, result[field])
        print(field, status, round(elapsed, 2), "seconds", flush=True)
    return result
