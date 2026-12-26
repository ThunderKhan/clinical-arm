import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from step15_colab_v2 import partition, v2_notebook
from train_v2 import split_rows, answer_loss


def test_partition():
    ids = ["NCT%08d" % i for i in range(6)]
    split = dict(test=[], development=ids, pilot_train_only=ids[:1],
                 folds=[dict(train=ids, validation=[])])
    rows = [dict(study_id=s, field=f, messages=[], status="silver")
            for s in ids for f in ("phase", "study_title")]
    groups = partition(rows, {"split": split}, 2)
    train, dev = ({r["study_id"] for r in group} for group in groups.values())
    assert ids[0] in train and not train & dev and len(dev) == 2
    assert dev == {r["study_id"] for r in partition(rows[::-1], {"split":split},2)["validation"]}
    rows[0]["study_id"] = "NCT99999999"
    with pytest.raises(ValueError):
        partition(rows, {"split":split}, 2)


def test_overlap_duplicate_rejected():
    row = dict(study_id="a", field="phase", split="train")
    with pytest.raises(ValueError, match="overlapping"):
        split_rows([row, dict(row, split="validation", field="other")])
    with pytest.raises(ValueError, match="duplicate"):
        split_rows([row, row])


def test_v2_cells():
    cells = v2_notebook("digest")["cells"]
    assert "fold0-v2.jsonl" in "".join(cells[1]["source"])
    assert "train_v2(" in "".join(cells[-1]["source"])
    for cell in cells[1:]:
        compile("".join(cell["source"]), "cell", "exec")


def test_suffix_loss():
    torch = pytest.importorskip("torch")
    class Model:
        def __call__(self, input_ids, logits_to_keep):
            assert input_ids.tolist() == [[1, 0, 2]]
            assert logits_to_keep == 2
            self.logits = torch.tensor([[[0., 0., 9.], [0., 9., 0.]]])
            return self
    assert answer_loss(Model(), ([1,0,2,1], [-100,-100,2,1]), "cpu").item() < .001
