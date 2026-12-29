# Clinical ARM Studio
Studio runs the trained v3 adapter with v4 source checks. Read the [four-page technical report](docs/Clinical-ARM-Technical-Report.pdf), [LaTeX source](latex/main.tex) and [demonstration guide](docs/DEMO.md). See [evaluation results](docs/RESULTS.md) for the separate model, replay and retrieval measurements.


A local research prototype for checking proposed trial metadata against the protocol.
Qwen2.5-0.5B-Instruct with a trained LoRA adapter proposes values for 13 fields.
The app separately identifies trial IDs and shows page evidence. Review every field
before using a result. The model can omit criteria, copy unrelated text and confuse
planned and actual counts. Do not use this prototype for clinical decisions.

## Run locally

Use Docker Desktop with Linux containers on an x86-64 CPU and a current browser.
The separately supplied `Clinical-ARM-Evaluator.zip` contains the original Colab export in
`models/clinical-arm-v3.zip`. For a Git checkout, copy that ZIP from the evaluator
bundle into the checkout’s `models/` directory first. Create the directory if needed. Keep it zipped. Without the adapter you get preview
and manual review only. The app checks its SHA-256 against
`7c57de8b3e4b22036bf09264d0d5d78982cebb441b9983d4d12e8b29d2bb402b`.

```powershell
docker compose up --build
```

Open [Studio](http://localhost:3000). The first build downloads dependencies
and about 1 GB of model weights. Subsequent runs use the Docker cache.
Check [health](http://localhost:3000/health) for ready=true.
Inference runs locally, one request at a time. A full CPU run can take minutes.
For the native Python and Node alternative see [Studio](docs/STUDIO.md).

1. Choose a public, authorized PDF or UTF-8 TXT, or paste text. Scanned pages
   need OCR before upload. The bundled sample is fictional.
2. Choose Clinical ARM v3. Start with Study title under Extraction fields
   or run all fields. Compare both runs the same Studio pipeline with and
   without the adapter. The research benchmark separately isolates the adapter.
3. Inspect Result, including unknowns. Click citations to visit their pages.
   Use the braces for JSON and download the original machine output.
4. Open Review. Check the proposed value, find a passage or attach copied text
   from the normalized source page. Accept, correct, mark unknown or reopen.
   A quote match proves text presence only. Check inequalities, units, exclusions,
   amendment dates and list boundaries visually against the original.
5. Export review before leaving. The file holds the latest reviewed strings,
   outstanding fields, decisions, notes and a document fingerprint. Resume by
   reopening the same document and loading the review in a fresh Review tab.
   Model JSON and human decisions are separate. Changes to unsaved form inputs
   are lost when switching fields. Exported history is editable, not signed.

Use a trusted single-user machine. No authentication, persistent server database,
OCR or regulated audit controls are provided. Browser memory holds open files.
Protect exports like the source documents. Never upload identifiable patient data.
The preview colors in the sample document are printed in the PDF.

## Evidence and limitations

**Model selection.** The latest [paired comparison](docs/RESULTS.md#paired-adapter-comparison) on 10 protocols gave 21.00% exact F1 for v3 and 20.18% for the [weighted v4 candidate](docs/V4.md). Studio retains v3. Both adapters require human verification.


The frozen 10-protocol comparison scored 130 fields per variant. Exact F1 was
0.0% for base, 20.3% for v3 and 21.5% for Studio before the latest fallback.
The sample-size fallback replay reached 25.1% on that same set. A subsequent
v4 source-check replay reached 26.1% with unchanged v3 weights. These replays
reuse development feedback and are not fresh held-out evaluations.
These results are weak. The separate four-cover check covered only title and
phase. See [results](docs/RESULTS.md) before interpreting either evaluation.

## Reproduction

Python 3.12, Node 22.12+ and a CUDA runtime for training. In a fresh virtual
environment from the project root use the following CPU setup for local testing.

```powershell
python -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt -r requirements-server.txt pytest
npm ci --prefix web
npm run build --prefix web
python -m pytest -q
```

For a browser smoke test install playwright and its Chromium browser, stop
Studio and run `python tests/review_smoke.py`. CHROMIUM can point to an existing
compatible executable. This test uses a temporary text document and preview mode.

### Training data and adapter

ClinicalTrials.gov public protocols and registry records are selected by the
[cohort manifest](data/cohort-v1.json). See [source and access conditions](docs/DATASET_FEASIBILITY.md)
and [split plan](docs/VALIDATION.md). Do not redistribute protocol PDFs or
sensitive excerpts. Use a clean workspace for rebuilding training files.
Network access is needed for the source records. Stop on any checksum mismatch.

```powershell
python scripts/step7_expand.py
python scripts/step8_passages.py --fold 0
python scripts/step9_dataset.py --fold 0
python scripts/step15_colab_v2.py
python scripts/step18_sections.py
python scripts/step19_chunks.py
python scripts/step20_lists.py
python scripts/step21_colab_v3.py
```

Follow [Colab training](docs/V3.md). The original v3 training input SHA-256 was
`47887deb42d226f92de4d269cefec8c0329733fdd1428299d7ffd739dd9928b7`.
Step 21 accepts the original v2 export or one verified newer export, removing
one additional pilot title only for that exact export and rechecking the old hash.
The new trainer records time and CUDA memory for future runs. A newly trained
adapter can have a different checksum. Version and evaluate it separately.

For measurement see [benchmark](docs/BENCHMARK.md), [evaluation](docs/EVALUATION.md)
and [results](docs/RESULTS.md). Earlier pilot notes describe development stages.

## Research experiments

- [Reserved eligibility retrieval](docs/RESULTS.md#reserved-eligibility-retrieval) covered 974 of 1,235 unreviewed text matches across 189 studies. This experimental retriever is separate from Studio inference.

- [Evidence experiment](experiments/evidence/RESULTS.md) and [reproduction](experiments/evidence/METHODS.md) use scripts/step27_oracle.py on reviewed evidence for diagnosis only.
- [Eligibility classification](experiments/pilot/README.md) uses registry text. Its accuracy is separate from PDF extraction performance.
- [Selective OCR](experiments/ocr/README.md) audits the locked training PDFs and creates a local review queue. Of 290 flagged pages, 270 cleared text checks. No additional exact registry matches were found. OCR suggestions require visual review.
- Run python scripts/step28_replay.py PATH_TO_REFERENCES from the project root with the original local benchmark and adapter to replay Studio checks.

The Studio source-check version and the v3 model version are separate. No v4 language model is bundled.
