<p align="center">
  <img src="web/public/clinical-arm-mark.svg" alt="Clinical ARM Meridian mark" width="64" height="64">
</p>
<h1 align="center">Clinical ARM</h1>
<p align="center">Clinical Automated Research Mining</p>
<p align="center"><strong>Extract trial metadata from protocol PDFs and review the evidence on the original page.</strong></p>

<p align="center">
  <a href="pyproject.toml"><img alt="Python 3.12" src="docs/assets/badge-python.svg"></a>
  <a href="requirements-server.txt"><img alt="FastAPI" src="docs/assets/badge-api.svg"></a>
  <a href="web/package.json"><img alt="React 19" src="docs/assets/badge-ui.svg"></a>
  <a href="docs/V3.md"><img alt="Qwen2.5 0.5B with LoRA" src="docs/assets/badge-model.svg"></a>
  <a href="compose.yaml"><img alt="Docker" src="docs/assets/badge-run.svg"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> · <a href="#how-verification-works">Architecture</a> · <a href="#measured-evidence">Evaluation</a> · <a href="docs/Clinical-ARM-Technical-Report.pdf">Technical report</a> · <a href="docs/README.md">Documentation</a>
</p>

<p align="center">
  <img src="latex/studio.png" width="100%" alt="Clinical ARM Studio showing a synthetic protocol beside model selection and extraction settings">
</p>
<p align="center"><em>Studio in preview mode, using the fictional walking study. The colored sections are part of the sample PDF; they are not model-generated detections.</em></p>

## What is Clinical ARM?

Reading a clinical trial protocol often means tracing the study design, enrollment, endpoints and eligibility criteria across dozens of pages. Clinical ARM runs a fine-tuned Qwen2.5-0.5B-Instruct model locally and returns proposed field values with excerpts from the document. A researcher can inspect the source, correct the proposal or mark it unknown.

In the sample protocol, the same sentence gives 120 participants in total and 60 per group. A quotation that contains 60 is real, but 60 would be the wrong answer to the enrollment question. Keeping the value and its evidence together makes that distinction reviewable.

The workbench supports:

- Text-based PDF, UTF-8 TXT and pasted text. Stage several documents in one pipeline and run extraction on the selected document.
- A choice of the original Qwen2.5 model, the Clinical ARM v3 LoRA adapter, or a sequential comparison of both.
- A searchable PDF viewer, page-level evidence, field statuses, a structured study summary and the original result JSON.
- Manual review with page quotes, corrections and an export separate from the machine result.
- Local API access through FastAPI and a self-hosted Scalar reference.

Clinical ARM proposes 13 learned fields. The NCT registration ID is identified separately when the document contains a single distinct ID.

| Group | Fields |
| --- | --- |
| Study | Title, objective, therapeutic area, indication, phase, design |
| Population | Target patient population, inclusion criteria, exclusion criteria |
| Outcomes | Primary endpoints, secondary endpoints |
| Planning | Estimated sample size, study duration |

## Quick start

Install Git and Docker Desktop with Linux containers on an x86-64 machine. Docker bundles the Python and Node environments, so no separate installation is needed.

```bash
git clone https://github.com/ThunderKhan/clinical-arm.git
cd clinical-arm
```

Choose a mode before starting:

| Mode | What you need | What you can do |
| --- | --- | --- |
| Preview | Repository only | Open the sample or an authorized document; inspect pages and try manual review. Extraction is disabled. |
| Inference | Original v3 adapter ZIP | Run the fine-tuned model or compare it with the base model. |

For inference, extract the outer evaluator bundle and copy its original inner archive into `models/clinical-arm-v3.zip`. Leave the inner ZIP intact. Check its SHA-256 against the supplied [adapter manifest](models/README.md). The weights are not distributed in this Git repository; see [reproduction](docs/REPRODUCTION.md) to train a separate adapter.

Start Studio from the repository root:

```bash
docker compose up --build
```

Open [Studio at localhost:3000](http://localhost:3000) and check [health](http://localhost:3000/health). The first inference startup downloads about 1 GB of pinned base-model weights. Later starts reuse the Docker model cache.

- `ready: false` indicates preview mode or an unavailable model. Inspect health and startup logs before attempting extraction.
- `ready: true` means the model is loaded and can accept an extraction request when idle. If you added the adapter while preview was running, restart Studio and refresh the browser.
- Stop with `Ctrl+C`. Keep the cache volume unless you intend to download the base weights again.

For development without Docker, see the [native setup](docs/STUDIO.md#native-setup).

## From document to reviewed result

1. Choose **Try a sample**, or drop authorized files onto the Home file dropper. Select **Open pipeline** to open the staged documents. Staging does not send a file for inference.
2. In **Configure**, choose the model and fields. For a quick CPU check, select **Study title** and press **Run**. A full 13-field pass took 636 seconds (about 10.6 minutes at the median) for v3 in the paired CPU benchmark; actual runtime varies by document and machine.
3. In **Result**, select a citation to inspect its source page. Read the field status and check the context, including units and qualifiers. Use **Export JSON** to save the original result.
4. In **Review**, accept a supported suggestion, attach a source quote to a correction, or mark the field unknown. Use **Export review** before refreshing or closing. To resume review, reopen the same source document and import its saved review JSON.

<p align="center">
  <img src="latex/review.png" width="100%" alt="Clinical ARM manual review showing the sample protocol with 120 participants in total, 60 per group, and an attached page 2 quotation">
</p>
<p align="center"><em>Manual review of the fictional protocol's enrollment sentence. The attached page quote supplies context for the reviewed value; it is not an inference benchmark.</em></p>

Use the original JSON for model comparisons and the review export for human-corrected values. Review decisions never overwrite the original model output.

## How verification works

```mermaid
flowchart TD
    A["PDF / text"] --> B["Page text and document fingerprint"]
    B --> C["Field-specific retrieval"]
    C --> D["Qwen2.5 + v3 LoRA"]
    D --> E["JSON and source checks"]
    E --> F["Result with citations or unknowns"]
    F --> G["Human review"]
    B --> G
    G --> H["Separate review export"]
```

Studio runs the current `studio-sections-v7` retrieval and validation pipeline. This is an application revision, not a new model: Clinical ARM still uses the v3 adapter, and the base and fine-tuned variants receive the same source checks. The checks can reject unsupported answers or recover values from unambiguous source text. They cannot establish clinical correctness or guarantee complete lists.

- [Retrieval and source checks](src/clinical_arm/source_checks.py): field-level source validation and conservative recovery.
- [Inference service](src/clinical_arm/server.py): one extraction at a time, streamed per-field results and one-based page citations.
- [Document viewer](web/src/Viewer.jsx) and [review editor](web/src/Review.jsx): source navigation and independently stored review decisions.

Read the [protocol section rules](docs/STUDIO.md#protocol-sections) before comparing results across pipeline versions.

### Local API

Open [the Scalar API reference](http://localhost:3000/docs) in a running Studio instance. It uses the same local OpenAPI schema and lets you test requests without a remote proxy. Swagger remains at [localhost:3000/swagger](http://localhost:3000/swagger).

| Endpoint | Purpose |
| --- | --- |
| `GET /health` | Check model readiness and whether inference is busy |
| `POST /source` | Read source text from one PDF or TXT file without inference |
| `POST /extract` | Extract one or all learned fields; accepts text or a PDF/TXT file |
| `GET /sample.pdf` | Download the fictional two-page protocol |
| `GET /openapi.json` | Inspect the API schema |

Example with inference enabled (PowerShell):

```powershell
$body = @{text="Study title: Example protocol for a walking study"; field="study_title"; variant="v3"}
Invoke-RestMethod -Method Post -Uri http://localhost:3000/extract -Body $body | ConvertTo-Json -Depth 12
```

Preview mode supports source inspection but returns HTTP 503 for extraction. Concurrent extraction requests return 409. See [the API guide](docs/SERVER.md) for form parameters, streaming, citation offsets and error responses.

## Measured evidence

The paired CPU comparison used the same ten previously inspected protocol PDFs. There were 130 reference fields, of which 123 had known values. This measures regression on that set, not generalization to unseen protocols or the current hybrid Studio pipeline.

| Model | Valid JSON | Filled | Exact answers | Precision | Recall | Exact F1 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Qwen2.5 base | 6 | 0 | 0 | Undefined | 0% | 0% |
| **v3 LoRA** | **127** | **96** | **23** | **23.96%** | **18.70%** | **21.00%** |
| v4 weighted LoRA | 126 | 95 | 22 | 23.16% | 17.89% | 20.18% |

The weighted v4 candidate returned one fewer exact answer and the same 73 false positives, so Studio retains v3. The fine-tune improved JSON compliance more than field accuracy. Both adapters had zero exact full-field matches for the eligibility and endpoint lists. All 100 v3 quotations occurred on their cited pages, but only 21 exactly matched the reference quotations. A verified text occurrence is not proof that the answer is correct.

**Application checks:** v6 populated 19 of 28 fields (67.9%) across two reserved protocols. Review exposed an exclusions-list introduction returned as the list itself, and a study title returned as an endpoint. Those errors informed the v7 section checks; the two inspected documents cannot establish v7 accuracy.

The [evaluation record](docs/RESULTS.md) separates the adapter comparison, source-rule replays and the reserved passage-retrieval experiment. A complete independent field-level evaluation of the updated Studio pipeline is still outstanding.

## Privacy and limits

Use authorized, de-identified research documents on a trusted single-user machine. Studio binds to localhost and has no authentication or persistent review database.

Uploaded documents and human review decisions remain in the current browser session. Keep the original document and export result and review JSON before closing or refreshing. Profile preferences, including a resized avatar, persist in the same browser. If you enable **Save run history on this browser** in Settings, completed runs are restored in Usage from local IndexedDB. The saved records include file names, model metadata, extracted values and evidence excerpts, but not document bytes or human review decisions. This option is off by default. Turning it off and saving settings removes saved copies but retains the current session list. **Clear run history** in Usage removes both the session list and saved records after confirmation.

Protect exports and saved runs like their source documents. Keep clinical PDFs, private evaluation keys and adapter archives outside Git.

- Input limits: 25 MiB per file, 500 PDF pages and two million extracted characters. Scans need OCR first; encrypted PDFs are not supported. The [offline OCR experiment](experiments/ocr/README.md) is separate from live inference.
- Citation matching can fail if a PDF's text layer or page orientation differs. Read the original page before accepting a value.
- The system is a research prototype, not a clinical decision tool or a production multiuser service.

## Reproduce and test

Use the [reproduction guide](docs/REPRODUCTION.md) for training data, adapter fingerprints, CPU test commands and browser regression checks. Training requires a CUDA runtime; the Studio inference path runs on CPU. Follow the [data access conditions](docs/DATASET_FEASIBILITY.md) and [study split plan](docs/VALIDATION.md) before rebuilding any dataset.

## Documentation

| Task | Reference |
| --- | --- |
| Evaluate the project | [Technical report](docs/Clinical-ARM-Technical-Report.pdf) · [Demo guide](docs/DEMO.md) |
| Run or integrate Studio | [Studio guide](docs/STUDIO.md) · [API guide](docs/SERVER.md) · [Adapter setup](models/README.md) |
| Inspect model development | [v3 training](docs/V3.md) · [v4 comparison](docs/V4.md) · [Evaluation record](docs/RESULTS.md) |
| Explore the research | [Documentation index](docs/README.md) · [Reproduction](docs/REPRODUCTION.md) |

Clinical ARM's code is [MIT licensed](LICENSE). The project uses public [ClinicalTrials.gov](https://clinicaltrials.gov/) records and protocols, [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct), and LoRA. Their own access and license conditions apply.
