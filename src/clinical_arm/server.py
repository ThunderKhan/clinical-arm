"""Single-process local inference. No registry, network calls or saved uploads."""
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
import re
import json
from queue import Empty, Queue
from threading import Event, Lock, Thread
from time import perf_counter
from typing import Literal

from fastapi.responses import FileResponse, RedirectResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from fastapi import FastAPI, File, Form, HTTPException, UploadFile

from .adapter import attach
from .baseline import MODEL, REVISION, infer, load_model
from .pdf_extract import pymupdf
from .schema import ASSIGNMENT_FIELDS

V3 = "7c57de8b3e4b22036bf09264d0d5d78982cebb441b9983d4d12e8b29d2bb402b"
MAX_BYTES = 25 * 1024 * 1024
MAX_CHARS = 2_000_000
FIELDS = ASSIGNMENT_FIELDS[1:]


_pdf_lock = Lock()


# Adobe Symbol encoding, restricted to the Windows private-use mirror.
# https://www.unicode.org/Public/MAPPINGS/VENDORS/ADOBE/symbol.txt
_SYMBOL = str.maketrans({0xF0B3: "≥", 0xF0A3: "≤", 0xF0B1: "±", 0xF0B7: "•"})


def decode_symbols(page, text):
    """Change only aligned Symbol spans. Never guess from nearby digits."""
    if not any(chr(code) in text for code in _SYMBOL):
        return text
    try:
        layout = page.get_text("dict", flags=pymupdf.TEXTFLAGS_TEXT)
    except (RuntimeError, ValueError):
        return text
    spans = [span for block in layout["blocks"] for line in block.get("lines", [])
             for span in line["spans"]]
    if "".join(s["text"] for s in spans) != text.replace("\n", ""):
        return text
    result = list(text)
    pos = 0
    for span in spans:
        value = span["text"]
        while pos < len(text) and text[pos] == "\n":
            pos += 1
        if not text.startswith(value, pos):
            return text
        if re.fullmatch(r"(?:[A-Z]{6}\+)?Symbol(?:MT)?", span["font"]):
            result[pos:pos + len(value)] = value.translate(_SYMBOL)
        pos += len(value)
    return "".join(result)


def pdf_pages(data, *, studio=False):
    # PyMuPDF document reads must not overlap across concurrent review requests.
    with _pdf_lock:
        return _read_pages(data, studio=studio)


def _read_pages(data, *, studio=False):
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
                if studio:
                    text = decode_symbols(page, text)
                # Mark missing glyphs in place. Deleting them can join numbers or IDs.
                pages.append(text.replace("\x00", "\ufffd"))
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
            pages = pdf_pages(data, studio=True)
        else:
            try:
                pages = [data.decode("utf-8-sig")]
            except UnicodeDecodeError as exc:
                raise HTTPException(422, "Save the TXT file as UTF-8.") from exc
    else:
        pages = [text]
    if sum(map(len, pages)) > MAX_CHARS:
        raise HTTPException(413, "Too much text.")
    if any("\x00" in p for p in pages):
        raise HTTPException(422, "Text contains null characters. Save as UTF-8 without nulls.")
    if not any(p.replace("\ufffd", "").strip() for p in pages):
        raise HTTPException(422, "No usable text. Scanned documents need OCR first.")
    return pages


def text_quality(pages):
    from .protocol import unreadable
    affected = [i for i, page in enumerate(pages, 1) if unreadable(page)]
    return {"encoding_warning_pages": affected} if affected else {}


def identifier(pages):
    found = {}
    for page, text in enumerate(pages, 1):
        for match in re.finditer(r"\bNCT[0-9]{8}\b", text, re.I):
            found.setdefault(match[0].upper(), dict(page=page, snippet=match[0]))
    if len(found) == 1:
        key, quote = found.popitem()
        return dict(status="document_id", value=key, evidence=[quote])
    return dict(status="ambiguous" if found else "missing", value="unknown", evidence=[])


def detail(item, pages):
    """Return only validated output. Offsets refer to normalized page text."""
    quotes = []
    for ev in item["evidence"]:
        text = pages[ev["page"] - 1]
        snippet = ev["snippet"]
        start = text.find(snippet)
        if start < 0:
            return dict(status="unsupported", value="unknown", evidence=[])
        if text.find(snippet, start + 1) != -1:
            quotes.append(dict(ev, start=None, end=None))
        else:
            quotes.append(dict(ev, start=start, end=start + len(snippet)))
    return dict(status=item["status"], value=item["value"], evidence=quotes)


def extract(raw_pages, fields, variant, tokenizer, model, emit=None):
    pages = [" ".join(page.split()) for page in raw_pages]

    def progress(field, item):
        emit(dict(event="field", variant=variant, field=field, result=detail(item, pages)))

    options = {"on_field": progress} if emit else {}
    adapted = variant == "v3"
    start = perf_counter()
    with nullcontext() if adapted else model.disable_adapter():
        predictions = infer(raw_pages, fields, tokenizer, model, 256, expanded=True, studio=True, **options)
    elapsed = round(perf_counter() - start, 3)
    results = {"nct_id": detail(identifier(pages), pages)}
    for field in fields:
        item = predictions[field]
        results[field] = detail(item, pages)
    values = {key: item["value"] for key, item in results.items()}
    missing = [key for key, value in values.items() if value == "unknown"]
    lines = []
    for key, value in values.items():
        if key in missing:
            continue
        display = " / ".join(value) if isinstance(value, list) else str(value)
        label = "NCT ID" if key == "nct_id" else key.replace("_", " ").capitalize()
        lines.append(f"{label} — {display}")
    return dict(pipeline="studio-sections-v6", model=MODEL, revision=REVISION, adapted=adapted, variant=variant,
                adapter_sha256=V3 if adapted else None, inference_seconds=elapsed,
                extraction=values, details=results, unknown_fields=missing,
                summary="\n".join(lines) or "No supported fields found.", **text_quality(pages))


class Disconnected(Exception):
    pass


def stream_runs(pages, fields, variants, tokenizer, model, busy):
    """One worker owns the model lock through adapter restoration."""
    events = Queue()
    stopped = Event()

    def emit(event):
        if stopped.is_set():
            raise Disconnected
        events.put(event)

    def worker():
        try:
            emit(dict(event="start", pages=len(pages), **text_quality(pages), total=len(fields) * len(variants)))
            runs = {v: extract(pages, fields, v, tokenizer, model, emit) for v in variants}
            emit(dict(event="complete", pages=len(pages), runs=runs))
        except Disconnected:
            pass
        except Exception:
            events.put(dict(event="error", message="Local extraction failed."))
        finally:
            busy.release()
            events.put(None)

    async def body():
        try:
            while True:
                try:
                    event = await run_in_threadpool(events.get, timeout=10)
                except Empty:
                    event = dict(event="heartbeat")
                if event is None:
                    break
                yield json.dumps(event) + "\n"
        finally:
            stopped.set()

    response = StreamingResponse(body(), media_type="application/x-ndjson",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
    Thread(target=worker, daemon=True).start()
    return response


def create_app(tokenizer, model):
    app = FastAPI(title="Clinical ARM", version="0.1.0", docs_url="/swagger",
                  description="Extract clinical trial fields and source evidence on this machine. "
                              "Use authorized, de-identified documents. Outputs require human review.")
    busy = Lock()

    @app.get("/health", summary="Check local model readiness",
             description="Returns the model, adapter, supported fields and readiness. "
                         "A preview server reports ready=false and cannot run extraction.",
             responses={200: {"content": {"application/json": {"schema": {
                 "type": "object", "properties": {
                     "model": {"type": "string"}, "revision": {"type": "string"},
                     "adapter": {"type": "string"}, "adapter_sha256": {"type": "string"},
                     "fields": {"type": "array", "items": {"type": "string"}},
                     "busy": {"type": "boolean"}, "ready": {"type": "boolean"},
                 }}}}}})
    def health():
        return dict(model=MODEL, revision=REVISION, adapter="v3", adapter_sha256=V3,
                    fields=FIELDS, busy=busy.locked(), ready=model is not None)

    @app.post("/source", summary="Read protocol evidence",
              description="Accepts one PDF or UTF-8 TXT file (up to 25 MiB). Returns normalized pages "
                          "and optional source suggestions or one-based encoding warning pages. "
                          "This is document parsing, not model inference.",
              responses={200: {"content": {"application/json": {"schema": {
                  "type": "object", "required": ["pages"], "properties": {
                      "pages": {"type": "array", "items": {"type": "string"}},
                      "encoding_warning_pages": {"type": "array", "items": {"type": "integer", "minimum": 1}},
                      "suggestions": {"type": "object", "additionalProperties": True},
                  }}}}}, 413: {"description": "Document exceeds a size limit"},
                  415: {"description": "Unsupported document format"}})
    def source(file: UploadFile = File(...)):
        """Review against the same page normalization used for model citations."""
        pages = document("", file)
        from .source_checks import suggestions
        from .protocol import blocks, complete_items, retrieval_pages
        body = retrieval_pages(pages)
        hints = suggestions(body)
        for name, block in blocks(body).items():
            items = complete_items(block, review=True)
            if items:
                hints[name] = items
        return {"pages": [" ".join(page.split()) for page in pages], **text_quality(pages), **({"suggestions": hints} if hints else {})}

    @app.post("/extract", summary="Extract clinical trial fields",
              description="Provide text or one PDF/TXT file and choose a model variant. Omit field to extract all fields. "
                          "Set stream=true for newline-delimited JSON progress. Model output is unreviewed.",
              responses={200: {"description": "Completed extraction or streamed progress",
                  "content": {"application/json": {"schema": {"type": "object", "properties": {
                      "pages": {"type": "integer"}, "runs": {"type": "object", "additionalProperties": True}}}},
                      "application/x-ndjson": {"schema": {"type": "string"}}}},
                  409: {"description": "Model busy"}, 413: {"description": "Document exceeds a size limit"},
                  415: {"description": "Unsupported document format"}, 503: {"description": "Preview mode; model not loaded"}})
    def run(stream: bool = False, text: str = Form(""), file: UploadFile | None = File(None),
            variant: Literal["v3", "base", "both"] = Form("v3"),
            field: str | None = Form(None)):
        """Omit field for all fields. Use one field for a quick local check."""
        if model is None:
            raise HTTPException(503, "Preview only. Restart with --adapter to extract.")
        if field is not None and field not in FIELDS:
            raise HTTPException(422, "Unknown extraction field.")
        if not busy.acquire(blocking=False):
            raise HTTPException(409, "Model busy. Retry when the current request finishes.")
        transferred = False
        try:
            pages = document(text, file)
            fields = [field] if field else FIELDS
            variants = ("v3", "base") if variant == "both" else (variant,)
            if stream:
                response = stream_runs(pages, fields, variants, tokenizer, model, busy)
                transferred = True
                return response
            runs = {v: extract(pages, fields, v, tokenizer, model) for v in variants}
            return dict(pages=len(pages), runs=runs)
        finally:
            if not transferred:
                busy.release()

    @app.get("/sample.pdf", summary="Download fictional sample protocol",
             response_class=Response, responses={200: {"content": {"application/pdf": {
                 "schema": {"type": "string", "format": "binary"}}}}})
    def sample():
        from .sample import protocol
        with _pdf_lock:
            return Response(protocol(), media_type="application/pdf")

    frontend = Path(__file__).resolve().parents[2] / "web" / "dist"
    @app.get("/docs", include_in_schema=False)
    def api_reference():
        reference = frontend / "api-reference.html"
        if not reference.is_file():
            return RedirectResponse("/swagger")
        return FileResponse(reference, headers={
            "Content-Security-Policy": "default-src 'self'; script-src 'self'; "
            "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; "
            "font-src 'self' data:; connect-src 'self'; worker-src 'self' blob:; "
            "object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'",
            "Referrer-Policy": "no-referrer",
        })

    if (frontend / "index.html").is_file():
        app.mount("/", StaticFiles(directory=frontend, html=True), name="studio")
    return app


def docker_app(path, threads):
    if not path.exists():
        print("Preview only. Place clinical-arm-v3.zip in models/ and restart for inference.")
        return create_app(None, None)
    return local_app(path, threads, populate_cache=True)


def local_app(path, threads, *, populate_cache=False):
    if sha256(path.read_bytes()).hexdigest() != V3:
        raise ValueError("Select the original clinical-arm-v3.zip from Colab.")
    if populate_cache:
        from huggingface_hub import hf_hub_download, try_to_load_from_cache
        for filename in ("config.json", "generation_config.json", "tokenizer_config.json",
                         "tokenizer.json", "vocab.json", "merges.txt", "model.safetensors"):
            if not isinstance(try_to_load_from_cache(MODEL, filename, revision=REVISION), str):
                print(f"Downloading pinned model file {filename}")
                hf_hub_download(MODEL, filename, revision=REVISION)
    tokenizer, base = load_model(offline=True, threads=threads, buffered=True)
    model, digest = attach(base, path)
    if digest != V3:
        raise ValueError("Adapter changed during loading.")
    return create_app(tokenizer, model)
