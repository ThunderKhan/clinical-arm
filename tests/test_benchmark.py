import json
from contextlib import contextmanager
from pathlib import Path
import sys

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import step24_benchmark as bench


def test_studio_recovery_and_invalid_outputs_stay_in_score():
    ref = dict(value=["a"], evidence=[dict(page=1, snippet="a")])
    refs = {"trial/" + f: ref for f in bench.FIELDS}
    fields = {f: dict(value="unknown", status="invalid_json", evidence=[]) for f in bench.FIELDS}
    fields["inclusion_criteria"] = dict(value=["a"], status="source_list",
                                        evidence=[dict(page=1, snippet="a", start=0, end=1)])
    fields["objective"] = dict(value=["b"], status="matched",
                               evidence=[dict(page=1, snippet="b", start=2, end=3)])
    fields["study_duration"] = dict(value="unknown", status="unsupported", evidence=[])
    report = bench.summarize({"trial": ["a b"]}, refs, {"trial": dict(seconds=9, fields=fields)})
    m = report["overall"]
    assert (m["n"], m["tp"], m["fp"], m["fn"]) == (13, 1, 1, 12)
    assert m["unsupported"] == 1 and m["median_document_seconds"] == 9
    assert m["source_rate"] == 1 and m["reference_rate"] == .5
    assert report["list_items"]["tp"] == 1


def test_wrong_offsets_and_pages():
    ev = dict(page=1, snippet="a", start=0, end=1)
    bad = [dict(ev, page=0), dict(ev, start=-1), dict(ev, end=2)]
    assert list(bench.citations(bad, ["a"])) == []
    assert list(bench.citations([dict(ev, start=None, end=None)], ["a a"])) == [(1, "a")]


def test_arms_and_resume(monkeypatch, tmp_path):
    calls = []

    class Model:
        active = True

        @contextmanager
        def disable_adapter(self):
            self.active = False
            try:
                yield
            finally:
                self.active = True

    def fake(pages, fields, tokenizer, model, budget, **opts):
        calls.append((model.active, opts.get("studio", False), budget))
        return {f: dict(value="unknown", status="abstained", evidence=[]) for f in fields}

    monkeypatch.setattr(bench, "infer", fake)
    monkeypatch.setattr("clinical_arm.server.infer", fake)
    docs = {"trial": ["text"]}
    runs = bench.run(docs, tmp_path, {}, lambda: (None, Model()))
    assert calls == [(False, False, 256), (True, False, 256), (True, True, 256)]
    assert bench.run(docs, tmp_path, {}, pytest.fail) == runs
    with pytest.raises(ValueError, match="Incompatible"):
        bench.run(docs, tmp_path, {"threads": 4}, pytest.fail)
    path = tmp_path / "trial-base.json"
    record = json.loads(path.read_text())
    record["result"]["fields"].pop("objective")
    path.write_text(json.dumps(record))
    with pytest.raises(ValueError, match="Incompatible"):
        bench.run(docs, tmp_path, {}, pytest.fail)


def test_reject_blank_key(tmp_path):
    path = tmp_path / "references.json"
    path.write_text("{}")
    with pytest.raises(ValueError, match="frozen"):
        bench.prepare(path, None)
