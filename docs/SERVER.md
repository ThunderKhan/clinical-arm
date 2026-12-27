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

Open http://127.0.0.1:8000/docs or use a second PowerShell terminal.

```powershell
Invoke-RestMethod http://127.0.0.1:8000/health
$body = @{text="Study title: Example protocol for a walking study"; field="study_title"; variant="v3"}
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:8000/extract -Body $body | ConvertTo-Json -Depth 12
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
