"""Colab cell. No reference labels or registry data sent to the model."""
import hashlib
import json
import time
from pathlib import Path
from zipfile import ZipFile

import torch
from google.colab import files
from peft import PeftModel
from transformers import AutoModelForCausalLM, AutoTokenizer

assert torch.cuda.is_available(), "Select a GPU runtime"
development = "v3" in expected
uploads = {}
while set(uploads) != set(expected.values()):
    missing = [key for key, digest in expected.items() if digest not in uploads]
    print("Select files for", ", ".join(missing))
    incoming = files.upload()
    previous = len(uploads)
    for content in incoming.values():
        digest = hashlib.sha256(content).hexdigest()
        if digest not in expected.values():
            raise ValueError("File does not match the pinned inputs")
        uploads[digest] = content
    if len(uploads) == previous:
        raise ValueError("No new input selected")
tasks = json.loads(uploads[expected["prompts"]])
tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
report = dict(inputs=expected, revision=revision, gpu=torch.cuda.get_device_name(), runs={})
variants = ("v2", "v3") if development else ("base", "v1", "v2")
for variant in variants:
    model = AutoModelForCausalLM.from_pretrained(
        model_id, revision=revision, torch_dtype=torch.float32, use_safetensors=True).cuda()
    if variant != "base":
        path = Path(variant + ".zip")
        path.write_bytes(uploads[expected[variant]])
        with ZipFile(path) as archive:
            for name in ("adapter_config.json", "adapter_model.safetensors"):
                archive.extract(name, variant)
        model = PeftModel.from_pretrained(model, variant, local_files_only=True)
    model.eval()
    rows = {}
    for key, prompt in tasks.items():
        x = tokenizer.apply_chat_template([dict(role="user", content=prompt)],
            add_generation_prompt=True, return_tensors="pt").cuda()
        if x.size(1) + 256 > model.config.max_position_embeddings:
            raise ValueError(key)
        torch.cuda.synchronize()
        start = time.perf_counter()
        with torch.inference_mode():
            y = model.generate(x, attention_mask=torch.ones_like(x), do_sample=False,
                temperature=None, top_p=None, top_k=None, max_new_tokens=256)
        torch.cuda.synchronize()
        elapsed = time.perf_counter() - start
        answer = y[0, x.size(1):]
        rows[key] = dict(raw=tokenizer.decode(answer, skip_special_tokens=True),
                         seconds=elapsed, tokens=len(answer))
        if len(rows) % 13 == 0:
            print(variant, len(rows), "/", len(tasks), flush=True)
    report["runs"][variant] = rows
    del model
    torch.cuda.empty_cache()
output = "dev-predictions.json" if development else "predictions.json"
Path(output).write_text(json.dumps(report))
files.download(output)
