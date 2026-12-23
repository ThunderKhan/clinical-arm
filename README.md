# Clinical ARM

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
- `step4`: 10 trials verified; 140 field findings: 94 supported, 18 partial,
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
