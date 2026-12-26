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
print("Upload prompts.json and both adapter ZIPs together")
uploads = {hashlib.sha256(v).hexdigest(): v for v in files.upload().values()}
if set(uploads) != set(expected.values()):
    raise ValueError("Inputs differ from the pinned evaluation files")
tasks = json.loads(uploads[expected["prompts"]])
tokenizer = AutoTokenizer.from_pretrained(model_id, revision=revision)
report = dict(inputs=expected, revision=revision, gpu=torch.cuda.get_device_name(), runs={})
for variant in ("base", "v1", "v2"):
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
Path("predictions.json").write_text(json.dumps(report))
files.download("predictions.json")
