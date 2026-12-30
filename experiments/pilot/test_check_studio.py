from hashlib import sha256
import json

import httpx
import pytest

from check_studio import ADAPTER, FIELDS, PIPELINE, run_pair, select_pair, summarize


def rows():
    for i in range(4):
        study = f"NCT{i:08}"
        yield dict(study=study, requested=study, filename="test.pdf",
                   sha256=sha256(study.encode()).hexdigest())


def test_selection_excludes_known_and_duplicates():
    a, b, c, d = rows()
    blocked = {a["study"]}
    assert select_pair([a, b, c, d], blocked) == select_pair([d, c, b, a], blocked)
    with pytest.raises(ValueError):
        select_pair([a, b, b, dict(c, sha256=b["sha256"]), dict(d, requested="other")], blocked)


def fake_run():
    return dict(pipeline=PIPELINE, adapter_sha256=ADAPTER, inference_seconds=1,
                extraction=dict.fromkeys(FIELDS, "unknown"), unknown_fields=list(FIELDS),
                details={k: dict(value="unknown", evidence=[]) for k in FIELDS})


def test_resume_and_hash(tmp_path):
    pair = select_pair(rows(), set())
    for row in pair:
        path = tmp_path / "protocols" / row["study"] / row["filename"]
        path.parent.mkdir(parents=True)
        path.write_bytes(row["study"].encode())
    calls = []
    def extract(request):
        calls.append(request.url.path)
        assert b"NCT" not in request.content.split(b"application/pdf")[0]
        if len(calls) == 2:
            return httpx.Response(409)
        return httpx.Response(200, json={"runs": {"v3": fake_run()}})
    with httpx.Client(transport=httpx.MockTransport(extract), base_url="http://test") as client:
        with pytest.raises(httpx.HTTPStatusError):
            run_pair(tmp_path, pair, client)
        run_pair(tmp_path, pair, client)
        assert calls == ["/extract"] * 3
        summary = json.loads((tmp_path / "studio-v6-check/summary.json").read_text())
        assert len(summary) == 2 and summary[row["study"]]["filled"] == 0
        path.write_bytes(b"changed")
        with pytest.raises(ValueError, match="hash mismatch"):
            run_pair(tmp_path, pair, client)


def test_reject_other_pipeline_and_uncited_values():
    with pytest.raises(ValueError):
        summarize(dict(fake_run(), pipeline="old"))
    run = fake_run()
    run["extraction"]["phase"] = run["details"]["phase"]["value"] = ["Phase IV"]
    run["unknown_fields"].remove("phase")
    with pytest.raises(ValueError):
        summarize(run)
