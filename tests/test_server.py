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
    def predict(pages, fields, tokenizer, model, budget, *, expanded):
        assert expanded and budget == 256
        pages = [" ".join(p.split()) for p in pages]
        choices = passages(pages)
        rows = {}
        for field in fields:
            raw = '{"study_title":["Example protocol"]}' if model.adapted else 'bad'
            inputs = model_input(pages, choices, field, expanded=True)
            status, value, evidence = validate(raw, field, inputs, choices[field], expanded=True)
            rows[field] = dict(status=status, value=value, evidence=evidence, raw=raw)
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
    assert result["details"]["study_title"]["evidence"] == [dict(page=2, snippet="Example protocol")]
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
