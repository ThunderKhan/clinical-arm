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
