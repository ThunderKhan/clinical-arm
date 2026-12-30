# Local inference API

Use Python 3.12, the existing virtual environment and the original V3 adapter ZIP.
For a clean CPU setup install the project with python -m pip install -e ".[test]"
then install torch==2.7.1 from the PyTorch CPU index followed by
python -m pip install -r requirements-server.txt. The application uses the
pinned Hugging Face cache offline. On a new machine populate it once while online.

```powershell
python -c "from huggingface_hub import snapshot_download; from clinical_arm.baseline import MODEL, REVISION; snapshot_download(MODEL, revision=REVISION, allow_patterns=['*.json','*.txt','model.safetensors'])"
```

Start in the repository with the correct path to the original V3 download.

```powershell
python scripts/step23_server.py --adapter "$env:USERPROFILE\Downloads\clinical-arm-v3.zip"
```

Open http://localhost:3000/docs for the local Scalar API reference (or /swagger for the original Swagger UI), or use a second PowerShell terminal.

```powershell
Invoke-RestMethod http://localhost:3000/health
$body = @{text="Study title: Example protocol for a walking study"; field="study_title"; variant="v3"}
Invoke-RestMethod -Method Post -Uri http://localhost:3000/extract -Body $body | ConvertTo-Json -Depth 12
```

POST /extract accepts form data. Supply text or a file (PDF or UTF-8 TXT).
Omit field for all 13 learned fields. Optional variant is v3, base or both.
Comparison temporarily disables LoRA for the base call. Models run sequentially
on CPU with the same retrieval and 256-token generation limit per field.
Full requests can take many minutes. Readiness and busy status are available
via GET /health. Concurrent extraction returns 409. Stop with Ctrl+C.

Each run includes extraction, evidence and statuses in details, a formatted
summary, unknown fields, model revision, adapter fingerprint and inference
seconds including retrieval and validation, excluding upload, PDF parsing
and model loading. NCT ID is a document heuristic using a single distinct
identifier. References can mislead it. Evidence page numbers start at one.
Pasted text and TXT use page one. A text match does not establish clinical
correctness. No chunk merging is enabled.

Use authorized public protocols only. No clinical decisions. Local prototype,
no authentication. Keep on loopback. Uploads may be spooled temporarily by
the framework. Application limits after form parsing are 25 MiB, 500 PDF
pages and two million characters. No OCR or encrypted PDF support.

## Review workspace integration

Use a same-origin frontend proxy forwarding /api/extract to /extract and
/api/health to /health on the local host. Preserve the query string. Disable
proxy buffering and allow long requests. Keep the model on the host while
developing. A container has its own loopback, so a containerized proxy cannot
assume 127.0.0.1 points to Windows. Do not expose the inference port publicly.

GET /health returns model, revision, adapter, adapter_sha256, fields and busy.
For progressive rendering use POST /extract?stream=true with the same form as
/extract. Read the response with fetch and TextDecoderStream. Split on newlines,
retaining any incomplete line for the next read. A network read may include
multiple records. Do not use EventSource for this POST.

| Event | Client action |
| --- | --- |
| start | Allocate progress for total generated fields across selected variants. |
| field | Render result under variant and field. Increment completed count once. |
| heartbeat | Keep waiting. No new result yet. |
| complete | Use runs and pages as the final result, including metadata and summary. |
| error | Mark the run incomplete. Never export partial results as final. |

An early EOF without complete is also a failure. Validation and busy errors
return HTTP errors before streaming. On disconnect, stopping is best effort at
a field boundary. The model stays locked through the active generation.
The stream does not store request history. Use the original browser File or
pasted text for the source pane. Render extracted values as text, never HTML.

Evidence start and end are half-open Unicode code point indices on one page
after whitespace normalization (collapse whitespace to a space and trim).
Repeated text yields null offsets. A missing quote yields unknown. These are
not PDF coordinates. PDF viewers should navigate to the one-based page and
search for the snippet. Show page and quote without a precise highlight when
the viewer's text layer differs. Document ID is metadata, outside progress.
