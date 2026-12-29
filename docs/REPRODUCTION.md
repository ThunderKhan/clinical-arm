# Reproduction

Python 3.12, Node 22.12+ and a CUDA runtime for training. In a fresh virtual
environment from the project root use the following CPU setup for local testing.

```powershell
python -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements.txt -r requirements-test.txt
npm ci --prefix web
npm run build --prefix web
python -m pytest -q
```

For the browser smoke test run `python -m playwright install chromium`, stop
Studio and run `python tests/review_smoke.py`. CHROMIUM can point to an existing
compatible executable. This test uses a temporary text document and preview mode.

### Training data and adapter

ClinicalTrials.gov public protocols and registry records are selected by the
[cohort manifest](../data/cohort-v1.json). See [source and access conditions](../docs/DATASET_FEASIBILITY.md)
and [split plan](../docs/VALIDATION.md). Do not redistribute protocol PDFs or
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

Follow [Colab training](../docs/V3.md). The original v3 training input SHA-256 was
`47887deb42d226f92de4d269cefec8c0329733fdd1428299d7ffd739dd9928b7`.
Step 21 accepts the original v2 export or one verified newer export, removing
one additional pilot title only for that exact export and rechecking the old hash.
The new trainer records time and CUDA memory for future runs. A newly trained
adapter can have a different checksum. Version and evaluate it separately.

For measurement see [benchmark](../docs/BENCHMARK.md), [evaluation](../docs/EVALUATION.md)
and [results](../docs/RESULTS.md). Earlier pilot notes describe development stages.

## Research experiments

- [Reserved eligibility retrieval](../docs/RESULTS.md#reserved-eligibility-retrieval) covered 974 of 1,235 unreviewed text matches across 189 studies. This experimental retriever is separate from Studio inference.

- [Evidence experiment](../experiments/evidence/RESULTS.md) and [reproduction](../experiments/evidence/METHODS.md) use scripts/step27_oracle.py on reviewed evidence for diagnosis only.
- [Eligibility classification](../experiments/pilot/README.md) uses registry text. Its accuracy is separate from PDF extraction performance.
- [Selective OCR](../experiments/ocr/README.md) audits the locked training PDFs and creates a local review queue. Of 290 flagged pages, 270 cleared text checks. No additional exact registry matches were found. OCR suggestions require visual review.
- Run python scripts/step28_replay.py PATH_TO_REFERENCES from the project root with the original local benchmark and adapter to replay Studio checks.

The Studio source-check version and the v3 model version are separate. No v4 language model is bundled.
