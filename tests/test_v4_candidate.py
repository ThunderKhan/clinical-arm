import hashlib
import json
from pathlib import Path
import sys
from zipfile import ZipFile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import step29_v4 as v4
import step30_compare_v4 as check
import step24_benchmark as bench


def sample():
    return [dict(study_id=str(i), split="train", field="title") for i in range(4)] + [
        dict(study_id="0", split="train", field="phase"),
        dict(study_id="dev", split="validation", field="other")]


def test_balance():
    rows = sample()
    weights = v4.balance(rows)
    assert set(weights) == {"title", "phase"}
    assert weights["phase"] == pytest.approx(2*weights["title"])
    assert sum(weights[r["field"]] for r in rows[:-1]) == pytest.approx(5)
    rows[-1]["study_id"] = "0"
    with pytest.raises(ValueError):
        v4.balance(rows)


def test_private_notebook(tmp_path, monkeypatch):
    source = tmp_path/"source"
    source.write_bytes(b"changed")
    with pytest.raises(ValueError):
        v4.prepare(source, tmp_path)
    rows = [dict(study_id=str(i), split="train" if i<354 else "validation", field="title")
            for i in range(421)]
    payload = b"".join(json.dumps(r).encode()+b"\n" for r in rows)
    source.write_bytes(payload)
    monkeypatch.setattr(v4, "SHA", hashlib.sha256(payload).hexdigest())
    v4.prepare(source, tmp_path)
    cells = json.loads((tmp_path/"Clinical_ARM_v4_PRIVATE.ipynb").read_text())["cells"]
    for cell in cells[1:]:
        compile("".join(cell["source"]), "cell", "exec")
    code = "".join(cells[-1]["source"])
    assert "clinical-arm-v3" not in code
    scope = {}
    exec("import zlib,base64,hashlib\n"+code[code.index("payload ="):code.index("out = Path")], scope)
    assert scope["payload"] == payload


def test_candidate_provenance(tmp_path, monkeypatch):
    p = tmp_path/"data"
    p.write_text("".join(json.dumps(r)+"\n" for r in sample()))
    monkeypatch.setattr(check, "SHA", hashlib.sha256(p.read_bytes()).hexdigest())
    archive = tmp_path/"weights.zip"
    log = dict(experiment="v4-sqrt", data_sha256=check.SHA, field_weights=v4.balance(sample()),
               examples=354, validation_examples=67, best_epoch=1, epochs=[dict(epoch=1)])
    with ZipFile(archive, "w") as z:
        z.writestr("training.json", json.dumps(log))
    check.verify(archive, p)
    with ZipFile(archive, "w") as z:
        z.writestr("training.json", "{}")
    with pytest.raises(ValueError):
        check.verify(archive, p)


def test_candidate_resume(tmp_path, monkeypatch):
    def predict(arm, pages, tokenizer, model):
        assert arm == "v4"
        return dict(fields=dict.fromkeys(bench.FIELDS))
    monkeypatch.setattr(bench, "predict", predict)
    args = ({"A": ["hello"]}, tmp_path, {"adapter": "new"})
    result = bench.run(*args, lambda: (None, None), arms=("v4",))
    assert set(result) == {"v4"}
    assert bench.run(*args, pytest.fail, arms=("v4",)) == result
