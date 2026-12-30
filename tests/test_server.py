from contextlib import contextmanager

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("python_multipart")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient
from clinical_arm import server
from clinical_arm.baseline import validate
from clinical_arm.batch import model_input
from clinical_arm.passages import passages


class Model:
    adapted = True

    @contextmanager
    def disable_adapter(self):
        self.adapted = False
        try:
            yield
        finally:
            self.adapted = True


@pytest.fixture
def client(monkeypatch):
    def predict(pages, fields, tokenizer, model, budget, *, expanded, studio, on_field=None):
        assert studio and expanded and budget == 256
        pages = [" ".join(p.split()) for p in pages]
        choices = passages(pages)
        rows = {}
        for field in fields:
            raw = '{"study_title":["Example protocol"]}' if model.adapted else 'bad'
            inputs = model_input(pages, choices, field, expanded=True)
            status, value, evidence = validate(raw, field, inputs, choices[field], expanded=True)
            rows[field] = dict(status=status, value=value, evidence=evidence, raw=raw)
            if on_field:
                on_field(field, rows[field])
        return rows
    monkeypatch.setattr(server, "infer", predict)
    with TestClient(server.create_app(None, Model())) as test:
        yield test


def test_paste_and_compare(client):
    assert client.get("/health").json()["busy"] is False
    data = dict(text="NCT12345678 Study Title: Example protocol", variant="both")
    runs = client.post("/extract", data=data).json()["runs"]
    v3 = runs["v3"]
    assert list(v3["extraction"]) == server.ASSIGNMENT_FIELDS
    assert v3["extraction"]["nct_id"] == "NCT12345678"
    assert "Example protocol" in v3["summary"]
    assert v3["adapter_sha256"] == server.V3
    assert v3["inference_seconds"] >= 0
    assert runs["base"]["extraction"]["study_title"] == "unknown"
    assert "raw" not in runs["base"]["details"]["study_title"]
    assert "phase" in v3["unknown_fields"]
    assert client.post("/extract", data=data).json()["runs"]["v3"]["extraction"] == v3["extraction"]


def test_pdf_page(client):
    with server.pymupdf.open() as pdf:
        pdf.new_page()
        pdf.new_page().insert_text((60, 100), "Study title: Example protocol")
        data = pdf.tobytes()
    response = client.post("/extract", files={"file": ("study.PDF", data)},
                           data={"field": "study_title"})
    result = response.json()["runs"]["v3"]
    assert result["details"]["study_title"]["evidence"] == [dict(page=2, snippet="Example protocol", start=13, end=29)]
    assert set(result["extraction"]) == {"nct_id", "study_title"}


def test_text_upload(client):
    response = client.post("/extract", files={"file": ("study.txt", b"NCT12345678 NCT87654321")})
    assert response.json()["runs"]["v3"]["details"]["nct_id"]["status"] == "ambiguous"


@pytest.mark.parametrize("args,code", [
    ({}, 422), (dict(data={"text": "   "}), 422),
    (dict(data={"text": "a", "field": "bad"}), 422),
    (dict(data={"text": "a", "variant": "bad"}), 422),
    (dict(files={"file": ("a.txt", b"abc")}, data={"text": "a"}), 422),
    (dict(files={"file": ("a.doc", b"abc")}), 415),
    (dict(files={"file": ("a.txt", b"\xff")}), 422),
    (dict(files={"file": ("a.pdf", b"invalid")}), 422)])
def test_bad_requests(client, args, code):
    assert client.post("/extract", **args).status_code == code
    assert not client.get("/health").json()["busy"]


def test_wrong_adapter(tmp_path):
    path = tmp_path / "wrong.zip"
    path.write_bytes(b"not the pinned weights")
    with pytest.raises(ValueError, match="original"):
        server.local_app(path, 2)


def test_empty_scan_and_limits(client, monkeypatch):
    with server.pymupdf.open() as pdf:
        pdf.new_page()
        data = pdf.tobytes()
    assert client.post("/extract", files={"file": ("blank.pdf", data)}).status_code == 422
    monkeypatch.setattr(server, "MAX_BYTES", 2)
    assert client.post("/extract", files={"file": ("a.txt", b"abc")}).status_code == 413


def test_busy_and_cleanup(client, monkeypatch):
    def check(*args, **kwargs):
        assert client.get("/health").json()["busy"]
        assert client.post("/extract", data={"text": "another"}).status_code == 409
        raise RuntimeError("inference failed")
    monkeypatch.setattr(server, "infer", check)
    with pytest.raises(RuntimeError, match="inference failed"):
        client.post("/extract", data={"text": "protocol"})
    assert not client.get("/health").json()["busy"]


def test_stream_and_json_agree(client):
    import json
    data = dict(text="Study Title:  Example\n protocol", variant="both")
    response = client.post("/extract?stream=true", data=data)
    assert response.headers["content-type"].startswith("application/x-ndjson")
    events = [json.loads(line) for line in response.iter_lines()]
    assert events[0] == dict(event="start", total=26, pages=1)
    assert events[-1]["event"] == "complete"
    fields = [e for e in events if e["event"] == "field"]
    assert [(e["variant"], e["field"]) for e in fields] == [
        (variant, f) for variant in ("v3", "base") for f in server.FIELDS]
    expected = client.post("/extract", data=data).json()["runs"]
    for event in fields:
        row = event["result"]
        assert "raw" not in row
        assert row == expected[event["variant"]]["details"][event["field"]]
    for v in ("v3", "base"):
        assert events[-1]["runs"][v]["details"] == expected[v]["details"]


def test_stream_error_unlocks_and_restores(client, monkeypatch):
    import json
    original = server.infer
    def fail(*args, **kwargs):
        raise RuntimeError("private input")
    monkeypatch.setattr(server, "infer", fail)
    response = client.post("/extract?stream=true", data=dict(text="abc", variant="base"))
    assert "private input" not in response.text
    assert json.loads(response.text.splitlines()[-1])["event"] == "error"
    assert not client.get("/health").json()["busy"]
    monkeypatch.setattr(server, "infer", original)
    response = client.post("/extract", data=dict(text="Study title: Example protocol"))
    assert response.json()["runs"]["v3"]["extraction"]["study_title"] == ["Example protocol"]


def test_repeated_and_missing_evidence():
    row = dict(status="matched", value=["item"], evidence=[dict(page=1, snippet="item")])
    assert server.detail(row, ["item item"])["evidence"][0]["start"] is None
    assert server.detail(row, ["other"])["value"] == "unknown"


def test_pdf_null_glyphs_preserve_pages_and_warn(client, monkeypatch):
    import json
    from contextlib import nullcontext
    from unittest.mock import Mock

    def page(text):
        item = Mock()
        item.get_text.return_value = text
        return item

    pages = [page("Study Title: Example protocol")] + [page("Page text") for _ in range(103)]
    pages[1] = page("NCT1234\x005678")
    pages[35] = page("1\x0020 participants")
    pages[103] = page("\x00")
    class Document(list):
        is_pdf = True
        needs_pass = False

    monkeypatch.setattr(server.pymupdf, "open", lambda **kw: nullcontext(Document(pages)))
    files = {"file": ("test.pdf", b"mock")}
    source = client.post("/source", files=files).json()
    assert source["encoding_warning_pages"] == [2, 36, 104]
    assert len(source["pages"]) == 104
    assert source["pages"][35] == "1\ufffd20 participants"
    assert source["pages"][1] == "NCT1234\ufffd5678"
    for stream in (True, False):
        response = client.post("/extract", files=files, data={"field": "study_title"},
                               params={"stream": stream})
        assert response.status_code == 200
        if stream:
            events = [json.loads(line) for line in response.text.splitlines()]
            assert events[0]["encoding_warning_pages"] == [2, 36, 104]
            result = events[-1]
        else:
            result = response.json()
        assert result["pages"] == 104
        assert result["runs"]["v3"]["encoding_warning_pages"] == [2, 36, 104]
        assert result["runs"]["v3"]["extraction"]["nct_id"] == "unknown"
    pages[:] = [page("\x00 \n\x00")]
    assert client.post("/source", files=files).status_code == 422


def test_binary_txt_still_rejected(client):
    response = client.post("/source", files={"file": ("binary.txt", b"a\x00b")})
    assert response.status_code == 422
    assert "null characters" in response.json()["detail"]


def test_api_reference_routes(client):
    spec = client.get('/openapi.json').json()
    assert set(spec['paths']) == {'/health', '/source', '/extract', '/sample.pdf'}
    assert client.get('/swagger').status_code == 200
    reference = client.get('/docs', follow_redirects=False)
    if reference.status_code == 307:
        assert reference.headers['location'] == '/swagger'
    else:
        assert reference.status_code == 200
        assert 'API reference · Clinical ARM' in reference.text
        assert "connect-src 'self'" in reference.headers['content-security-policy']
        assert 'src="/favicon.svg"' in reference.text
