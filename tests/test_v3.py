from hashlib import sha256
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from step21_colab_v3 import combine, load_pinned, v3_notebook

BASE = [dict(study_id=s, field="title", messages=[], split=k)
        for s, k in [("A", "train"), ("B", "validation")]]
EXTRA = [dict(study_id=s, field="exclusion_criteria", messages=[],
              scope="first_two", status="partial_silver") for s in "AB"]


def test_study_isolation():
    groups, added = combine(BASE, EXTRA, set("AB"))
    assert groups["validation"] == BASE[1:]
    assert groups["train"] == BASE[:1] + added
    assert [r["study_id"] for r in added] == ["A"]


@pytest.mark.parametrize("change", [dict(study_id="C"), dict(scope="full"), dict(field="title")])
def test_invalid_addition(change):
    with pytest.raises(ValueError):
        combine(BASE, [EXTRA[0] | change], set("AB"))


def test_pinned_line_endings(tmp_path):
    path = tmp_path / "data"
    path.write_bytes(b"{}\n")
    digest = sha256(b"{}\r\n").hexdigest()
    assert load_pinned(path, digest, "\r\n") == [{}]
    path.write_bytes(b"[]\r\n")
    with pytest.raises(ValueError):
        load_pinned(path, digest, "\r\n")


def test_notebook():
    code = ["".join(c["source"]) for c in v3_notebook("pinned-input")["cells"]]
    for source in code[1:]:
        compile(source, "colab", "exec")
    assert "pinned-input" in code[1] and "fold0-v3.jsonl" in code[1]
    assert "clinical-arm-v3" in code[-1] and "clinical-arm-v2" not in code[-1]
