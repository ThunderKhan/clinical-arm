import runpy
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
tokens = runpy.run_path(str(SCRIPTS / "train_lora.py"))["tokens"]
notebook = runpy.run_path(str(SCRIPTS / "step13_colab.py"))["notebook"]


class Chat:
    def apply_chat_template(self, messages, add_generation_prompt=False):
        return [1, 2] if add_generation_prompt else [1, 2, 3, 4]


def test_only_answer_contributes_to_loss():
    assert tokens(Chat(), [{}, {}]) == ([1, 2, 3, 4], [-100, -100, 3, 4])


def test_misaligned_template():
    class Broken(Chat):
        def apply_chat_template(self, messages, add_generation_prompt=False):
            return [1] if add_generation_prompt else [2, 3]
    with pytest.raises(ValueError):
        tokens(Broken(), [{}, {}])


def test_notebook_cells_compile():
    cells = notebook("example-digest")["cells"]
    assert "example-digest" in "".join(cells[1]["source"])
    for i, cell in enumerate(cells):
        source = "".join(cell["source"])
        compile(source.partition("\n")[2] if i == 0 else source, "cell", "exec")
