"""Project-wide configuration: paths, API settings and constants.

All paths are pathlib-based so the project runs unchanged on Windows,
Linux and macOS.
"""

from pathlib import Path

# Repository root: src/clinical_arm/config.py -> parents[2] == repo root.
BASE_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = BASE_DIR / "data"
RECORDS_DIR = DATA_DIR / "records"
PROTOCOLS_DIR = DATA_DIR / "protocols"
PAIRS_DIR = DATA_DIR / "pairs"
REPORTS_DIR = DATA_DIR / "reports"
MANIFEST_PATH = DATA_DIR / "manifest.json"


def ensure_data_dirs() -> None:
    """Create the data output directories if they do not exist."""
    for directory in (RECORDS_DIR, PROTOCOLS_DIR, PAIRS_DIR, REPORTS_DIR):
        directory.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# ClinicalTrials.gov API v2 (verified against the live API; see
# docs/API_RESEARCH.md for the full research notes).
#
#   Search:        GET /api/v2/studies          (NOT /api/v2/studies/search)
#   Single study:  GET /api/v2/studies/{nctId}
#   Search areas:  GET /api/v2/studies/search-areas
#
# Large protocol PDFs ("ProvidedDocs") are hosted at:
#   https://clinicaltrials.gov/ProvidedDocs/{last two digits of NCT}/{NCT}/{filename}
# ---------------------------------------------------------------------------

API_BASE = "https://clinicaltrials.gov/api/v2"
SEARCH_ENDPOINT = f"{API_BASE}/studies"
STUDY_ENDPOINT_TEMPLATE = f"{API_BASE}/studies/{{nct_id}}"
DOC_URL_TEMPLATE = "https://clinicaltrials.gov/ProvidedDocs/{folder}/{nct_id}/{filename}"

USER_AGENT = "clinical-arm/0.1 (ClinicalTrials.gov API v2 research probe; local research use)"
REQUEST_TIMEOUT_S = 60
REQUEST_PAUSE_S = 0.5  # be polite between API calls
MAX_RETRIES = 4

MAX_DOWNLOAD_BYTES = 200 * 1024 * 1024

# Classic-style field names accepted by the v2 `fields` parameter
# (pipe separated). Validated live on 2026-12-23.
DISCOVERY_FIELDS = (
    "NCTId|BriefTitle|Condition|Phase|StudyType|LeadSponsor|"
    "OverallStatus|EnrollmentCount|LargeDoc"
)
