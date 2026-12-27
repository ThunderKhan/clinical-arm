"""Single-process local inference. No registry, network calls or saved uploads."""
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import re
from threading import Lock
from time import perf_counter
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from .adapter import attach
from .baseline import MODEL, REVISION, infer, load_model
from .pdf_extract import pymupdf
from .schema import ASSIGNMENT_FIELDS

V3 = "7c57de8b3e4b22036bf09264d0d5d78982cebb441b9983d4d12e8b29d2bb402b"
MAX_BYTES = 25 * 1024 * 1024
MAX_CHARS = 2_000_000
FIELDS = ASSIGNMENT_FIELDS[1:]


def pdf_pages(data):
    try:
        with pymupdf.open(stream=data, filetype="pdf") as doc:
            if not doc.is_pdf or doc.needs_pass:
                raise HTTPException(422, "Use an unlocked PDF.")
            if len(doc) > 500:
                raise HTTPException(413, "PDF exceeds 500 pages.")
            pages = []
            size = 0
            for page in doc:
                text = page.get_text("text")
                size += len(text)
                if size > MAX_CHARS:
                    raise HTTPException(413, "Too much extracted text.")
                pages.append(text)
            return pages
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "Cannot read this PDF.") from exc


def document(text, file):
    if bool(text.strip()) == (file is not None):
        raise HTTPException(422, "Provide either pasted text or one PDF/TXT file.")
    if file is not None:
        suffix = Path(file.filename or "").suffix.lower()
        if suffix not in (".pdf", ".txt"):
            raise HTTPException(415, "Choose a PDF or UTF-8 TXT file.")
        data = file.file.read(MAX_BYTES + 1)
        if len(data) > MAX_BYTES:
            raise HTTPException(413, "File exceeds 25 MiB.")
        if suffix == ".pdf":
            pages = pdf_pages(data)
        else:
            try:
                pages = [data.decode("utf-8-sig")]
            except UnicodeDecodeError as exc:
                raise HTTPException(422, "Save the TXT file as UTF-8.") from exc
    else:
        pages = [text]
    if sum(map(len, pages)) > MAX_CHARS:
        raise HTTPException(413, "Too much text.")
    if not any(p.strip() for p in pages) or any("\x00" in p for p in pages):
        raise HTTPException(422, "No usable text. Scanned documents need OCR first.")
    return pages


def identifier(pages):
    found = {}
    for page, text in enumerate(pages, 1):
        for match in re.finditer(r"\bNCT[0-9]{8}\b", text, re.I):
            found.setdefault(match[0].upper(), dict(page=page, snippet=match[0]))
    if len(found) == 1:
        key, quote = found.popitem()
        return dict(status="document_id", value=key, evidence=[quote])
    return dict(status="ambiguous" if found else "missing", value="unknown", evidence=[])


def extract(pages, fields, variant, tokenizer, model):
    adapted = variant == "v3"
    start = perf_counter()
    with nullcontext() if adapted else model.disable_adapter():
        predictions = infer(pages, fields, tokenizer, model, 256, expanded=True)
    elapsed = round(perf_counter() - start, 3)
    results = {"nct_id": identifier(pages)}
    for field in fields:
        item = predictions[field]
        results[field] = {key: item[key] for key in ("value", "status", "evidence")}
    values = {key: item["value"] for key, item in results.items()}
    missing = [key for key, value in values.items() if value == "unknown"]
    lines = []
    for key, value in values.items():
        if key in missing:
            continue
        display = " / ".join(value) if isinstance(value, list) else str(value)
        label = "NCT ID" if key == "nct_id" else key.replace("_", " ").capitalize()
        lines.append(f"{label} — {display}")
    return dict(model=MODEL, revision=REVISION, adapted=adapted, variant=variant,
                adapter_sha256=V3 if adapted else None, inference_seconds=elapsed,
                extraction=values, details=results, unknown_fields=missing,
                summary="\n".join(lines) or "No supported fields found.")


def create_app(tokenizer, model):
    app = FastAPI(title="Clinical ARM", version="0.1.0")
    busy = Lock()

    @app.get("/health")
    def health():
        return dict(model=MODEL, revision=REVISION, adapter="v3", busy=busy.locked())

    @app.post("/extract")
    def run(text: str = Form(""), file: UploadFile | None = File(None),
            variant: Literal["v3", "base", "both"] = Form("v3"),
            field: str | None = Form(None)):
        """Omit field for all fields. Use one field for a quick local check."""
        if field is not None and field not in FIELDS:
            raise HTTPException(422, "Unknown extraction field.")
        if not busy.acquire(blocking=False):
            raise HTTPException(409, "Model busy. Retry when the current request finishes.")
        try:
            pages = document(text, file)
            fields = [field] if field else FIELDS
            variants = ("v3", "base") if variant == "both" else (variant,)
            runs = {v: extract(pages, fields, v, tokenizer, model) for v in variants}
            return dict(pages=len(pages), runs=runs)
        finally:
            busy.release()

    return app


def local_app(path, threads):
    if sha256(path.read_bytes()).hexdigest() != V3:
        raise ValueError("Select the original clinical-arm-v3.zip from Colab.")
    tokenizer, base = load_model(offline=True, threads=threads, buffered=True)
    model, digest = attach(base, path)
    if digest != V3:
        raise ValueError("Adapter changed during loading.")
    return create_app(tokenizer, model)
