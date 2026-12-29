from io import BytesIO
import json
from zipfile import ZipFile

import pytest

from clinical_arm.adapter import MODEL, REVISION, inspect_adapter


def archive(revision=REVISION, smoke=False):
    buf = BytesIO()
    with ZipFile(buf, "w") as z:
        z.writestr("training.json", json.dumps(dict(model=MODEL, revision=revision, smoke=smoke)))
        z.writestr("adapter_config.json", json.dumps(dict(base_model_name_or_path=MODEL,
                                                          peft_type="LORA", task_type="CAUSAL_LM")))
        z.writestr("adapter_model.safetensors", b"test")
        z.writestr("../ignored", "ignored")
    return buf.getvalue()


def test_only_expected_files():
    assert set(inspect_adapter(archive())) == {"adapter_config.json", "adapter_model.safetensors"}


@pytest.mark.parametrize("data", [archive("other"), archive(smoke=True)])
def test_wrong_pilot(data):
    with pytest.raises(ValueError):
        inspect_adapter(data)
