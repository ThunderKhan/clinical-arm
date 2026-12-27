# Clinical ARM

## Run Studio

Run `docker compose up --build` in the repository, then open http://localhost:3000.
For inference, put the original Colab adapter in `models/clinical-arm-v3.zip` before startup.
Without it, the app starts in preview mode. See [Studio setup](docs/STUDIO.md).

**Task 002** — [100-study cohort and five-fold validation plan](docs/VALIDATION.md).
The commands below describe the original ten-study pilot.


**Clinical ARM (Clinical Automated Research Mining)** - Task 001: project
initialization and dataset feasibility for the Grae Z "Data-Efficient Clinical
Research Intelligence Model" assessment.

Task 001 scope (per instructions): initialize the project, research the
ClinicalTrials.gov API v2, download 10 diverse trial records with publicly
available full protocol PDFs, extract protocol text with PyMuPDF, map registry
fields to the assignment JSON schema, verify that registry labels are actually
supported by the protocol text, and document dataset feasibility, licensing,
limitations and potential data leakage. **No model training, no UI, no bulk
dataset download** (that is later tasks).


## Verification audit (Task 001.1)

Treat step 3 JSON as registry candidates only. Step 4 screens page-local text
and keeps registry values separate from evidence. Neither file is a training set.
Install tests with `python -m pip install -e ".[test]"` and run `python -m pytest -q`.
Run `python scripts/step4_verify_labels.py` after downloading the sample.

| Screening status | d7b1d9d | Revised |
|---|---:|---:|
| supported | 94 | 16 |
| partial | 18 | 63 |
| unsupported | 0 | 29 |
| not_found | 5 | 8 |
| derived | 20 | 20 |
| label_unknown | 3 | 0 |
| not_applicable | 0 | 4 |
| discrepancy | 0 | 0 |

Same ten PDFs and 140 checks. Definitions changed. These counts measure
screening behavior, not accuracy. Nine actual enrollment counts were excluded
from planned enrollment. The tenth had no recognized planned count.
The 16 matches cover IDs (7), titles (5), indications (2) and phases (2).
Review all fields against the PDF before creating gold labels. Partial
passages are review aids. Missing matches do not establish absence.
Page boundaries, short heading windows and literal matching can miss valid
paraphrases and multi-page lists. Design terms alone cannot validate a full
design. Phase mentions can still describe other studies.

## Repository layout

```
clinical-arm/
├── README.md                        this file
├── pyproject.toml                   package metadata (Python >= 3.12)
├── requirements.txt                 requests, PyMuPDF
├── data/
│   ├── manifest.json                the 10 selected trials + discovery statistics
│   ├── records/                      10 full API v2 study records (JSON)
│   ├── protocols/                    10 protocol PDFs from ClinicalTrials.gov
│   ├── pairs/                        10 x {NCT}_input.txt + {NCT}_output.json
│   └── reports/                     download log, extraction quality, verification
├── docs/
│   ├── API_RESEARCH.md              ClinicalTrials.gov API v2 research notes
│   └── DATASET_FEASIBILITY.md        feasibility, licensing, limitations, leakage
├── scripts/
│   ├── step1_fetch_records.py       discovery + registry record download
│   ├── step2_download_protocols.py  protocol PDF download
│   ├── step3_build_pairs.py         PyMuPDF extraction + field mapping
│   ├── step4_verify_labels.py       label verification vs protocol text
│   └── run_all.py                   run steps 1-4 in order
└── src/clinical_arm/
    ├── __init__.py
    ├── config.py                    paths, API settings, constants
    ├── schema.py                    assignment JSON schema + validation
    ├── api.py                        minimal API v2 client (requests)
    ├── pdf_extract.py                PyMuPDF wrapper
    ├── mapping.py                    registry record -> assignment JSON
    └── verify.py                    lexical label verification
```

`scripts/` bootstrap `src/` onto `sys.path` themselves, so **no package
installation is required**; `pip install -e .` also works if you prefer.

## Windows setup (PowerShell)

Requirements: Python 3.12 installed from python.org (the `py` launcher ships
with it) and internet access for steps 1-2.

```powershell
# 0. Open PowerShell in the extracted repository folder
cd C:\path\to\clinical-arm

# 1. Create and activate a virtual environment
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
# If activation is blocked by execution policy, allow it for this window only:
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass

# 2. Install dependencies
python -m pip install --upgrade pip
pip install -r requirements.txt

# 3. Run the whole Task 001 pipeline (steps 1-4)
python .\scripts\run_all.py
```

Individual steps:

```powershell
python .\scripts\step1_fetch_records.py        # registry records from manifest (internet)
python .\scripts\step2_download_protocols.py   # protocol PDFs, skips existing (internet)
python .\scripts\step3_build_pairs.py          # PyMuPDF extraction + mapping (offline)
python .\scripts\step4_verify_labels.py        # label verification (offline)
```

Re-discovering a fresh sample (queries the live API; results drift over time):

```powershell
python .\scripts\step1_fetch_records.py --discover
# or use an explicit trial list:
python .\scripts\step1_fetch_records.py --nct-ids NCT04368728,NCT05070247
```

All steps are idempotent: existing records/PDFs are skipped, so re-running is
safe and re-verification (steps 3-4) works fully offline once data is present.

## What was actually run and verified

Environment used for execution: Linux sandbox, **Python 3.12.16**,
requests 2.32.5, PyMuPDF 1.26.7, internet access available, run on
**2026-12-23 (UTC)**. Executed and verified end-to-end:

- API v2 research probes (endpoint paths, parameter names, field lists,
  document URL pattern) - all verified against the live API.
- `step1 --discover`: 10 diversity buckets, 10,000 study candidates scanned,
  571 had protocol documents, 14 evaluated for usability, 4 rejected
  (1 scanned/no-text-layer PDF, 3 protocol synopses too short).
- `step2`: 10/10 protocol PDFs downloaded (0.7-12.4 MB, 31.1 MB total).
- `step3`: 10/10 pairs built; all PDFs text-based (35-245 pages,
  51,083-571,355 extracted characters).
- `step4`: 10 trials verified; 140 field findings: 94 supported (historical verifier), 18 partial,
  20 derived (by construction), 5 not_found, 3 label_unknown. Full detail in
  `data/reports/verification_summary.md`.

NOT executed here (no Windows machine in this environment): the PowerShell
commands above. The code is Windows-compatible by construction (pure Python,
`pathlib` paths, UTF-8 file/console handling, no shell-outs, no OS-specific
calls), but treat Windows execution as untested until you run it locally.

Generated artifacts (records, PDFs, pairs, reports) are included in this
repository/ZIP as evidence, so everything above can be inspected offline.

## Notes

- Data source: ClinicalTrials.gov (registry records + sponsor-provided
  protocol documents). See `docs/DATASET_FEASIBILITY.md` for licensing,
  limitations and leakage analysis.
- This is a research prototype, not a clinically validated system; no
  clinical-care recommendations are made or implied.

## Protocol review

Run `python scripts/step5_review.py` after step 2. This offline pilot reads
PDFs directly. In the initial ten PDFs, it proposed passages for 10/10
objectives, 10/10 inclusion and 10/10 exclusion lists, 8/10 primary and
8/10 secondary endpoints, and 7/10 enrollment counts. These include false
positives. All 60 decisions start pending.

1. Open the study's files in `data/review/`. Candidates regenerate every run.
   Edit only the corresponding `.review.json`.
2. Check the PDF using one-based page numbers. Copy relevant snippets into
   evidence. Trim to the answer and add multiple quotes for lists or page
   breaks. Supply your own quotes if candidates are missing.
3. Approve only after checking completeness. For enrollment, supply an
   integer and a single quote showing the planned total. Exclude subgroup,
   arm, phase-specific, evaluable and actual counts. Fictional example below.

```json
"estimated_sample_size": {
  "status": "approved",
  "value": 120,
  "evidence": [{"page": 3, "snippet": "Planned enrollment: 120 participants"}]
}
```

4. Use `pending` for uncertainty, `rejected` for invalid suggestions and
   `absent` only after checking the full protocol. None are exported.
5. Rerun the command. It preserves decisions, checks PDF fingerprints,
   page quotes and count presence, and rebuilds `approved.jsonl`.
   Archive stale reviews before reviewing a changed PDF again.
   Automated checks cannot establish meaning or completeness.

Each line pairs selected full pages with one field (list of quotes or integer).
Use the field as the extraction instruction. Group rows by study and related
studies before splitting. These positive examples use reviewer-selected pages.
Evaluate retrieval separately on unseen full PDFs. Unknown examples and
the remaining fields still need separate work.

## Prioritize pending reviews

After step 3, run `python scripts/step6_rank.py`. This reruns step 5 and writes
two ignored files in data/review. Start with queue.jsonl, sorted high priority
first. Inspect the PDF before editing the corresponding review file.
Coverage ranks passages by the fraction of distinct registry terms found.
Below 20% or missing passages trigger priority review. Enrollment comparisons
require planned estimates. Priority is heuristic and has no measured accuracy.

silver.jsonl contains at most one matching phrase per pending field.
It can omit qualifications, timing and other list items. Keep it separate
from approved.jsonl. Do not score models against these suggestions.
Reserve independent study groups before scaling. Review held-out PDFs
without seeing ranked suggestions or registry labels. The original ten
studies informed these rules and belong in development only.
