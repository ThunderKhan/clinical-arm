"""Load trusted Clinical ARM pilot ZIPs without extracting arbitrary paths."""
from hashlib import sha256
from io import BytesIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from .baseline import MODEL, REVISION


def inspect_adapter(data):
    with ZipFile(BytesIO(data)) as z:
        for name in ("training.json", "adapter_config.json", "adapter_model.safetensors"):
            if z.namelist().count(name) != 1 or z.getinfo(name).file_size > 32 * 1024**2:
                raise ValueError(f"Invalid adapter archive entry: {name}")
        log = json.loads(z.read("training.json"))
        config = json.loads(z.read("adapter_config.json"))
        if (log["model"] != MODEL or log["revision"] != REVISION or log["smoke"]
                or config["base_model_name_or_path"] != MODEL or config["peft_type"] != "LORA"
                or config["task_type"] != "CAUSAL_LM"):
            raise ValueError("Expected a completed LoRA pilot for the pinned Qwen model")
        return {name: z.read(name) for name in ("adapter_config.json", "adapter_model.safetensors")}


def attach(model, path):
    from peft import PeftModel
    data = Path(path).read_bytes()
    with TemporaryDirectory() as folder:
        for name, body in inspect_adapter(data).items():
            Path(folder, name).write_bytes(body)
        adapted = PeftModel.from_pretrained(model, folder, local_files_only=True)
    return adapted.eval(), sha256(data).hexdigest()
