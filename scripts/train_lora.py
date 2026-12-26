"""One-epoch Fold 0 silver-label pilot. No held-out evaluation."""
import json
from pathlib import Path
import random

MODEL = "Qwen/Qwen2.5-0.5B-Instruct"
REVISION = "7ae557604adf67be50417f59c2c2f167def9a775"


def tokens(tokenizer, messages):
    prefix = tokenizer.apply_chat_template(messages[:1], add_generation_prompt=True)
    full = tokenizer.apply_chat_template(messages)
    if full[:len(prefix)] != prefix or len(full) <= len(prefix):
        raise ValueError("chat template prefix mismatch")
    return full, [-100] * len(prefix) + full[len(prefix):]


def train(source, destination, smoke=False):
    import torch
    from transformers import AutoTokenizer, AutoModelForCausalLM, set_seed
    from peft import get_peft_model, LoraConfig
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu" and not smoke:
        raise RuntimeError("Select a GPU runtime before training")
    set_seed(42)
    tokenizer = AutoTokenizer.from_pretrained(MODEL, revision=REVISION)
    rows = [json.loads(line) for line in Path(source).read_text(encoding="utf8").splitlines()]
    examples = [tokens(tokenizer, row["messages"]) for row in rows]
    if not examples or max(len(x) for x,_ in examples) > 4096:
        raise ValueError("Empty data or context over 4096 tokens. No answers truncated.")
    random.Random(42).shuffle(examples)
    if smoke:
        examples = [min(examples, key=lambda pair: len(pair[0]))]
    base = AutoModelForCausalLM.from_pretrained(
        MODEL, revision=REVISION, use_safetensors=True, torch_dtype=torch.float32)
    base.config.use_cache = False
    model = get_peft_model(base, LoraConfig(task_type="CAUSAL_LM", r=8, lora_alpha=16,
                           lora_dropout=0.05, target_modules=["q_proj", "v_proj"]))
    model.to(device).train()
    model.print_trainable_parameters()
    params = [p for p in model.parameters() if p.requires_grad]
    optimizer = torch.optim.AdamW(params, lr=1e-4)
    losses = []
    for start in range(0, len(examples), 4):
        group = examples[start:start+4]
        optimizer.zero_grad(set_to_none=True)
        total = 0
        for ids, labels in group:
            loss = model(input_ids=torch.tensor([ids], device=device),
                         labels=torch.tensor([labels], device=device)).loss / len(group)
            if not torch.isfinite(loss):
                raise ValueError("Non-finite training loss")
            loss.backward()
            total += loss.item()
        torch.nn.utils.clip_grad_norm_(params, 1.0, error_if_nonfinite=True)
        optimizer.step()
        losses.append(total)
        print("step", len(losses), "loss", round(total, 4), flush=True)
    if not any(torch.count_nonzero(p).item() for name,p in model.named_parameters() if "lora_B" in name):
        raise RuntimeError("Adapter did not update")
    model.save_pretrained(destination, safe_serialization=True, save_embedding_layers=False)
    report = dict(model=MODEL, revision=REVISION, device=device, smoke=smoke, seed=42,
                  examples=len(examples), losses=losses, torch=str(torch.__version__))
    Path(destination, "training.json").write_text(json.dumps(report, indent=2))
