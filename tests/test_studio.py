from pathlib import Path

import pytest

pytest.importorskip("fastapi")
pytest.importorskip("python_multipart")
pytest.importorskip("httpx")
from fastapi.testclient import TestClient
from clinical_arm.server import create_app, pdf_pages


def test_preview_sample_and_disabled_inference():
    with TestClient(create_app(None, None)) as client:
        assert client.get("/health").json()["ready"] is False
        assert client.post("/extract", data={"text": "test"}).status_code == 503
        response = client.get("/sample.pdf")
        assert response.headers["content-type"] == "application/pdf"
        first, second = pdf_pages(response.content)
        assert "Walking and Sleep Quality in Adults" in first
        assert "120 participants" in second


def test_built_studio_does_not_shadow_api():
    index = Path(__file__).resolve().parents[1] / "web/dist/index.html"
    if not index.exists():
        pytest.skip("Build web first")
    with TestClient(create_app(None, None)) as client:
        assert client.get("/").content == index.read_bytes()
        assert client.get("/openapi.json").json()["info"]["title"] == "Clinical ARM"
        assert client.get("/src/main.jsx").status_code == 404


def test_docker_preview_without_adapter(tmp_path):
    from clinical_arm.server import docker_app
    with TestClient(docker_app(tmp_path / "missing.zip", 2)) as client:
        assert client.get("/health").json()["ready"] is False


def test_docker_rejects_wrong_adapter_before_download(tmp_path):
    from clinical_arm.server import docker_app
    adapter = tmp_path / "clinical-arm-v3.zip"
    adapter.write_bytes(b"wrong")
    with pytest.raises(ValueError, match="original"):
        docker_app(adapter, 2)


def test_docker_warm_cache_stays_offline(tmp_path, monkeypatch):
    import sys
    from types import SimpleNamespace
    from hashlib import sha256
    from clinical_arm import server
    adapter = tmp_path / "clinical-arm-v3.zip"
    adapter.write_bytes(b"test")
    monkeypatch.setattr(server, "V3", sha256(b"test").hexdigest())
    cache = {}
    def download(model, filename, revision):
        assert (model, revision) == (server.MODEL, server.REVISION)
        assert filename not in cache
        cache[filename] = "cached"
    hub = SimpleNamespace(hf_hub_download=download,
                          try_to_load_from_cache=lambda model, filename, revision: cache.get(filename))
    monkeypatch.setitem(sys.modules, "huggingface_hub", hub)
    monkeypatch.setattr(server, "load_model", lambda **kwargs: (None, object()))
    monkeypatch.setattr(server, "attach", lambda model, path: (model, server.V3))
    for _ in range(2):
        with TestClient(server.docker_app(adapter, 2)) as client:
            assert client.get("/health").json()["ready"] is True
    assert {"generation_config.json", "tokenizer.json", "model.safetensors"} <= cache.keys()
