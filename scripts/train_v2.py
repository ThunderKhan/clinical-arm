"""Standalone V2 training cell, appended to the original trainer definitions."""
from hashlib import sha256
from pathlib import Path
import json
import random


def split_rows(rows):
    groups = {"train": [], "validation": []}
    owners = {}
    seen = set()
    for row in rows:
        study, field, split = row["study_id"], row["field"], row["split"]
        if split not in groups or owners.setdefault(study, split) != split:
            raise ValueError("invalid or overlapping study split")
        if (study, field) in seen:
            raise ValueError("duplicate field")
        seen.add((study, field))
        groups[split].append(row)
    if not all(groups.values()):
        raise ValueError("empty partition")
    return groups


def answer_loss(model, pair, device):
    import torch
    ids, labels = pair
    count = len(labels) - labels.count(-100)
    if not 0 < count < len(ids) or labels[-count:] != ids[-count:]:
        raise ValueError("expected a nonempty answer suffix")
    # Predict the first answer token from the final prompt position.
    # Avoid materializing vocabulary logits for the entire protocol.
    x = torch.tensor([ids[:-1]], device=device)
    logits = model(input_ids=x, logits_to_keep=count).logits[0]
    loss = torch.nn.functional.cross_entropy(logits.float(), torch.tensor(ids[-count:], device=device))
    if not torch.isfinite(loss):
        raise ValueError("non-finite loss")
    return loss


def train_v2(source, destination, smoke=False, field_weights=None):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed
    from peft import get_peft_model, LoraConfig
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if not smoke and device != "cuda":
        raise RuntimeError("Select a GPU runtime")
    set_seed(42)
    payload = Path(source).read_bytes()
    groups = split_rows([json.loads(line) for line in payload.splitlines()])
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION)
    encoded = {}
    for name, rows in groups.items():
        pairs = [tokens(tokenizer, r["messages"]) for r in rows]
        if max(len(x) for x, _ in pairs) > 4096:
            raise ValueError("Context exceeds 4096 tokens. No truncation.")
        encoded[name] = [min(pairs, key=lambda p: len(p[0]))] if smoke else pairs
    from time import perf_counter
    if torch.cuda.is_available():
        torch.cuda.reset_peak_memory_stats()
    started = perf_counter()
    train_set, dev = encoded["train"], encoded["validation"]
    weights = field_weights or {}
    if weights:
        if smoke or set(weights) != {r["field"] for r in groups["train"]}:
            raise ValueError("Weights must cover training fields in a full run")
        train_set = [(pair, weights[r["field"]]) for pair, r in zip(train_set, groups["train"])]
    else:
        train_set = [(pair, 1.0) for pair in train_set]
    base = AutoModelForCausalLM.from_pretrained(MODEL, revision=REVISION,
                                               use_safetensors=True, torch_dtype=torch.float32)
    base.config.use_cache = False
    model = get_peft_model(base, LoraConfig(task_type="CAUSAL_LM", r=8, lora_alpha=16,
                           lora_dropout=0.05, target_modules=["q_proj", "v_proj"])).to(device)
    if not smoke:
        model.gradient_checkpointing_enable(gradient_checkpointing_kwargs={"use_reentrant": False})
    model.print_trainable_parameters()
    params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(params, lr=1e-4)
    rng = random.Random(42)
    report = dict(model=MODEL, revision=REVISION, device=device, smoke=smoke, seed=42,
                  examples=len(train_set), validation_examples=len(dev), epochs=[],
                  data_sha256=sha256(payload).hexdigest(), torch=str(torch.__version__),
                  expanded=True, learning_rate=1e-4, accumulation=4, patience=1)
    if weights:
        report["field_weights"] = weights
    best = float("inf")
    for epoch in range(1, 2 if smoke else 4):
        model.train()
        rng.shuffle(train_set)
        total = 0.0
        for start in range(0, len(train_set), 4):
            group = train_set[start:start+4]
            optimizer.zero_grad(set_to_none=True)
            for pair, weight in group:
                loss = answer_loss(model, pair, device) * weight
                total += loss.item()
                (loss / len(group)).backward()
            torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
            optimizer.step()
            if start % 40 == 0:
                print("epoch", epoch, "examples", start + len(group), "/", len(train_set), flush=True)
        model.eval()
        with torch.inference_mode():
            score = sum(answer_loss(model, pair, device).item() for pair in dev) / len(dev)
        metrics = dict(epoch=epoch, train_loss=total/len(train_set), validation_loss=score)
        print(metrics, flush=True)
        report["epochs"].append(metrics)
        if score < best:
            if not any(torch.count_nonzero(p).item() for n,p in model.named_parameters() if "lora_B" in n):
                raise RuntimeError("No adapter update")
            best = score
            report["best_epoch"] = epoch
            model.save_pretrained(destination, safe_serialization=True, save_embedding_layers=False)
        report["elapsed_seconds"] = perf_counter() - started
        if torch.cuda.is_available():
            report["gpu"] = torch.cuda.get_device_name()
            report["peak_allocated_bytes"] = torch.cuda.max_memory_allocated()
        Path(destination, "training.json").write_text(json.dumps(report, indent=2))
        if report["best_epoch"] != epoch:
            break
    return report

