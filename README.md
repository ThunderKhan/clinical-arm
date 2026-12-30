<p align="center">
  <img src="docs/assets/clinical-arm.svg" alt="Clinical ARM" width="320">
</p>

<p align="center"><strong>Extract study details from a clinical protocol and check each answer against the source page.</strong></p>
<p align="center">Clinical Automated Research Mining</p>

<p align="center">
  <a href="pyproject.toml"><img alt="Python 3.12" src="docs/assets/badge-python.svg"></a>
  <a href="requirements-server.txt"><img alt="FastAPI" src="docs/assets/badge-api.svg"></a>
  <a href="web/package.json"><img alt="React 19" src="docs/assets/badge-ui.svg"></a>
  <a href="docs/V3.md"><img alt="Qwen2.5 0.5B with LoRA" src="docs/assets/badge-model.svg"></a>
  <a href="compose.yaml"><img alt="Docker" src="docs/assets/badge-run.svg"></a>
</p>

<p align="center">
  <a href="#quick-start">Quick start</a> · <a href="#how-verification-works">Architecture</a> · <a href="#measured-evidence">Results</a> · <a href="docs/Clinical-ARM-Technical-Report.pdf">Technical report</a> · <a href="docs/README.md">Documentation</a>
</p>

<p align="center"><img src="docs/assets/studio.png" width="100%" alt="Clinical ARM Studio with a fictional walking study beside the review editor and its attached title quotation"></p>
<p align="center"><em>Manual review in preview mode. The reviewer entered the title and attached its source. The colored sections are printed in the fictional PDF.</em></p>

## What is Clinical ARM?

Clinical ARM Studio is a local workbench for reviewing trial protocols. It proposes 13 fields, including study design, eligibility criteria, endpoints and enrollment. It also identifies the trial registration ID separately. A reviewer can check a quote, correct the value or mark the field unknown.

**A real quote can answer the wrong question.** In the sample study, 60 participants per group and 120 participants in total are both on the same page. Only 120 answers the enrollment question. Studio keeps the PDF, the proposed answer and the review decision together so a researcher can check that distinction.

## Quick start

### 1. Choose a mode

Use Docker Desktop with Linux containers on an x86-64 machine. From a terminal with Git installed, run

```powershell
git clone https://github.com/ThunderKhan/clinical-arm.git
Set-Location clinical-arm
```

- **Preview** works without model weights. Open the sample, inspect pages and try manual review. Run is disabled.
- **Inference** requires the original `models/clinical-arm-v3.zip` from the separately supplied evaluator bundle. Extract the outer bundle and copy the inner ZIP into this checkout's `models` directory. Keep the inner ZIP intact. To train your own adapter, see [reproduction](docs/REPRODUCTION.md).

### 2. Start Studio

```powershell
docker compose up --build
```

Open [Studio](http://localhost:3000) and check [health](http://localhost:3000/health). Expect `ready: true` for inference and `false` for preview. The first inference startup downloads about 1 GB of base weights. Docker caches them for later runs. Restart the service after adding the adapter.

### 3. Review and export

1. Choose **Try a sample**, upload an authorized text-based PDF or UTF-8 file, or paste text.
2. With v3 loaded, select **Study title** and **Run** for a quick check. A full document took about 10.6 minutes at the median in the CPU comparison.
3. Open **Result** and select a citation to inspect its page. Use the braces to inspect JSON. Download the original model output separately.
4. In **Review**, accept a supported value, attach a quote to a correction or mark it unknown. **Export review before leaving.** To resume, reopen the same document and import the review in a fresh Review tab.

## How verification works

```mermaid
flowchart TD
  A["PDF or text"] --> B["Page text and document fingerprint"]
  B --> C["Retrieve passages for one field"]
  C --> D["Qwen2.5 with v3 adapter"]
  D --> E["Check JSON, values and page quotes"]
  E --> F["Machine JSON with citations or unknowns"]
  F --> G["Human review"]
  B --> G
  G --> H["Separate review export"]
```

The [React viewer](web/src/Viewer.jsx) displays the original page. The [FastAPI service](src/clinical_arm/server.py) processes one request at a time. [Source checks](src/clinical_arm/source_checks.py) can reject a proposal or recover a value from explicit text. The [review editor](web/src/Review.jsx) records decisions independently of model output.

## Measured evidence

The paired CPU run compared three model variants on the same ten previously inspected protocols. Of 130 reference fields, 123 had known answers. These results measure regression on that set. Generalization to new protocols remains unmeasured.

| Model | Valid JSON | Filled | Exact answers | Precision | Recall | Exact F1 |
|---|---:|---:|---:|---:|---:|---:|
| Qwen2.5 base | 6 | 0 | 0 | Undefined | 0% | 0% |
| **v3 LoRA** | **127** | **96** | **23** | **23.96%** | **18.70%** | **21.00%** |
| v4 weighted LoRA | 126 | 95 | 22 | 23.16% | 17.89% | 20.18% |

**Studio field review.** On two reserved protocols, v6 populated 19 of 28 fields (67.9%). Review found a list introduction presented as exclusions and a title presented as an endpoint. These examples guided [v7 source checks](docs/STUDIO.md#protocol-sections). They cannot establish v7 accuracy.

**Studio retains v3.** Weighting yielded one fewer exact answer with the same 73 false positives. Both adapters scored zero exact full-field matches for eligibility and endpoint lists. Check those sections in full.

All 100 v3 quotations occurred on the cited pages. Only 21 exactly matched the reference quotations. [Field-level results](docs/RESULTS.md) separate these measurements from earlier Studio rule replays and retrieval experiments.

## Privacy and limits

Use public or authorized research documents on a trusted single-user machine. Never upload identifiable patient information. The application has no authentication or persistent review database. Exported history is editable. Protect exports like their source documents. This research prototype is unsuitable for clinical decisions.

## FAQ

**Does Studio read scanned PDFs?** Run OCR before uploading scans. The [offline OCR experiment](experiments/ocr/README.md) is separate from live inference.

**What does studio-sections-v7 mean?** It identifies the [source checks and section retrieval](docs/STUDIO.md#protocol-sections). Studio still uses v3 weights. The weighted v4 model was evaluated separately.

**Can I run without Docker?** Yes. Follow the [native setup](docs/STUDIO.md#native-setup). For tests, training and benchmarking, see [reproduction](docs/REPRODUCTION.md).

## Documentation and attribution

Start with the [technical report](docs/Clinical-ARM-Technical-Report.pdf), [demo guide](docs/DEMO.md) or [documentation index](docs/README.md). The project uses [ClinicalTrials.gov](https://clinicaltrials.gov/) records and public protocols, [Qwen2.5-0.5B-Instruct](https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct) and LoRA. See [data access conditions](docs/DATASET_FEASIBILITY.md) before rebuilding the dataset.
