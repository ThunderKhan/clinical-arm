"""Minimal ClinicalTrials.gov API v2 client.

Everything here was verified against the live API (2026-12-23). The v2
search endpoint is GET /api/v2/studies (the older path
/api/v2/studies/search now collides with the by-id route and returns
HTTP 400 "Invalid prefix in parameter name" errors).
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import requests

from .config import (
    DOC_URL_TEMPLATE,
    MAX_DOWNLOAD_BYTES,
    MAX_RETRIES,
    REQUEST_PAUSE_S,
    REQUEST_TIMEOUT_S,
    SEARCH_ENDPOINT,
    STUDY_ENDPOINT_TEMPLATE,
    USER_AGENT,
)

_RETRYABLE_STATUS = (429, 500, 502, 503, 504)


def _get_json(url: str, params: dict[str, Any] | None = None) -> dict:
    """GET a JSON document with retries and polite pacing."""
    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            response = requests.get(
                url,
                params=params,
                timeout=REQUEST_TIMEOUT_S,
                headers={"User-Agent": USER_AGENT},
            )
            if response.status_code in _RETRYABLE_STATUS:
                raise requests.HTTPError(f"HTTP {response.status_code} from {url}")
            response.raise_for_status()
            time.sleep(REQUEST_PAUSE_S)
            return response.json()
        except Exception as exc:  # noqa: BLE001 - retry any transport error
            last_error = exc
            time.sleep(min(2**attempt, 30))
    raise RuntimeError(f"GET failed after {MAX_RETRIES} attempts: {url!r}: {last_error!r}")


def search_studies(params: dict[str, Any]) -> dict:
    """Search studies via GET /api/v2/studies."""
    return _get_json(SEARCH_ENDPOINT, params)


def get_study(nct_id: str) -> dict:
    """Fetch a full study record (includes documentSection and derivedSection)."""
    return _get_json(STUDY_ENDPOINT_TEMPLATE.format(nct_id=nct_id))


def protocol_document_url(nct_id: str, filename: str) -> str:
    """URL of a "ProvidedDocs" large document hosted by ClinicalTrials.gov."""
    return DOC_URL_TEMPLATE.format(folder=nct_id[-2:], nct_id=nct_id, filename=filename)


def protocol_documents(study: dict) -> list[dict]:
    """Return the Protocol-type large documents of a full study record.

    Each item: {label, filename, size_bytes, date, upload_date, url}.
    """
    docs = (
        study.get("documentSection", {}).get("largeDocumentModule", {}).get("largeDocs", [])
        or []
    )
    out: list[dict] = []
    for doc in docs:
        if doc.get("typeAbbrev") == "Prot":
            filename = doc.get("filename", "")
            out.append(
                {
                    "label": doc.get("label"),
                    "filename": filename,
                    "size_bytes": doc.get("size"),
                    "date": doc.get("date"),
                    "upload_date": doc.get("uploadDate"),
                    "url": protocol_document_url(study_id(study), filename),
                }
            )
    return out


def study_id(study: dict) -> str:
    return study.get("protocolSection", {}).get("identificationModule", {}).get("nctId", "")


def download_file(url: str, dest: Path) -> dict:
    """Stream-download a file to dest with retries; return a result dict."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    last_error: Exception | None = None
    for attempt in range(1, MAX_RETRIES + 1):
        tmp = dest.with_suffix(dest.suffix + ".part")
        try:
            with requests.get(
                url, stream=True, timeout=REQUEST_TIMEOUT_S,
                headers={"User-Agent": USER_AGENT},
            ) as response:
                if response.status_code in _RETRYABLE_STATUS:
                    raise requests.HTTPError(f"HTTP {response.status_code} from {url}")
                response.raise_for_status()
                declared = int(response.headers.get("Content-Length") or 0)
                if declared > MAX_DOWNLOAD_BYTES:
                    return {
                        "ok": False, "url": url, "path": str(dest),
                        "error": f"declared size {declared} exceeds cap {MAX_DOWNLOAD_BYTES}",
                    }
                size = 0
                with open(tmp, "wb") as handle:
                    for chunk in response.iter_content(chunk_size=256 * 1024):
                        if not chunk:
                            continue
                        size += len(chunk)
                        if size > MAX_DOWNLOAD_BYTES:
                            raise ValueError(f"download exceeded {MAX_DOWNLOAD_BYTES} bytes")
                        handle.write(chunk)
            tmp.replace(dest)
            time.sleep(REQUEST_PAUSE_S)
            return {
                "ok": True, "url": url, "path": str(dest),
                "status_code": response.status_code, "size_bytes": size,
                "content_type": response.headers.get("Content-Type"),
            }
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            tmp.unlink(missing_ok=True)
            time.sleep(min(2**attempt, 30))
    return {"ok": False, "url": url, "path": str(dest), "error": repr(last_error)}
