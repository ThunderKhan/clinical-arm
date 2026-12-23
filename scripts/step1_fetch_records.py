"""Step 1 - discover 10 diverse trials with usable public protocol PDFs and save registry records.

Selection criteria per diversity bucket (documented, deterministic: first
matching candidate in API relevance order):
  1. the study has a Protocol-type large document on ClinicalTrials.gov
     (documentSection.largeDocumentModule.largeDocs, typeAbbrev "Prot");
  2. the document downloads from clinicaltrials.gov/ProvidedDocs and is a PDF;
  3. it has a text layer (>= 100 chars/page and >= 5000 chars total) - scanned
     PDFs that would need OCR are rejected and reported;
  4. it is long enough to be a full protocol (>= 10 pages) - short protocol
     synopses/summaries are rejected and reported.

Modes:
  default        - read data/manifest.json if present, re-download any missing records
  --discover     - re-run discovery against the live API (writes a new manifest)
  --nct-ids A,B  - fetch records for an explicit NCT ID list (writes a manifest)

Internet access is required. All requests go to the ClinicalTrials.gov
API v2 (GET /api/v2/studies, GET /api/v2/studies/{nctId}).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clinical_arm import api, ensure_utf8_console, pdf_extract  # noqa: E402
from clinical_arm.config import (  # noqa: E402
    DISCOVERY_FIELDS,
    MANIFEST_PATH,
    PROTOCOLS_DIR,
    RECORDS_DIR,
    ensure_data_dirs,
)

# PDF usability thresholds (see module docstring).
MIN_PAGES = 10
MIN_CHARS_PER_PAGE = 100
MIN_TOTAL_CHARS = 5000

PDF_MAGIC = b"%PDF-"

# Ten diversity buckets: different indications, phases, study types.
DISCOVERY_BUCKETS = [
    {"bucket": "oncology-phase2", "params": {"query.cond": "breast cancer",
     "filter.advanced": "AREA[Phase]PHASE2 AND AREA[StudyType]INTERVENTIONAL"}},
    {"bucket": "vaccine-phase3", "params": {"query.cond": "vaccine",
     "filter.advanced": "AREA[Phase]PHASE3 AND AREA[StudyType]INTERVENTIONAL"}},
    {"bucket": "cardiology", "params": {"query.cond": "heart failure",
     "filter.advanced": "AREA[StudyType]INTERVENTIONAL"}},
    {"bucket": "diabetes-phase4", "params": {"query.cond": "type 2 diabetes",
     "filter.advanced": "AREA[Phase]PHASE4 AND AREA[StudyType]INTERVENTIONAL"}},
    {"bucket": "neurology-alzheimer", "params": {"query.cond": "Alzheimer",
     "filter.advanced": "AREA[StudyType]INTERVENTIONAL"}},
    {"bucket": "psychiatry-depression", "params": {"query.cond": "depression",
     "filter.advanced": "AREA[StudyType]INTERVENTIONAL"}},
    {"bucket": "respiratory-child-asthma", "params": {"query.cond": "asthma",
     "filter.advanced": "AREA[StdAge]CHILD AND AREA[StudyType]INTERVENTIONAL"}},
    {"bucket": "oncology-phase1", "params": {"query.cond": "cancer",
     "filter.advanced": "AREA[Phase]PHASE1 AND AREA[StudyType]INTERVENTIONAL"}},
    {"bucket": "observational-cohort", "params": {"query.cond": "cohort",
     "filter.advanced": "AREA[StudyType]OBSERVATIONAL"}},
    {"bucket": "nephrology-ckd", "params": {"query.cond": "chronic kidney disease",
     "filter.advanced": "AREA[StudyType]INTERVENTIONAL"}},
]


def _first_protocol_doc(study: dict) -> dict | None:
    docs = (
        study.get("documentSection", {}).get("largeDocumentModule", {}).get("largeDocs", [])
        or []
    )
    for doc in docs:
        filename = doc.get("filename", "")
        if doc.get("typeAbbrev") == "Prot" and filename.lower().endswith(".pdf"):
            return doc
    return None


def _brief(study: dict) -> dict:
    protocol = study.get("protocolSection", {})
    identification = protocol.get("identificationModule", {})
    return {
        "nct_id": identification.get("nctId"),
        "brief_title": identification.get("briefTitle"),
        "conditions": protocol.get("conditionsModule", {}).get("conditions", []),
        "study_type": protocol.get("designModule", {}).get("studyType"),
        "lead_sponsor": protocol.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {}).get("name"),
    }


def _evaluate_protocol_pdf(pdf_path: Path) -> tuple[bool, str, dict]:
    """Check a downloaded protocol PDF for usability; returns (ok, reason, stats)."""
    if not pdf_path.exists():
        return False, "download_failed", {}
    try:
        if pdf_path.stat().st_size < 1000:
            return False, "suspiciously_small_file", {}
        with open(pdf_path, "rb") as handle:
            if handle.read(len(PDF_MAGIC)) != PDF_MAGIC:
                return False, "not_a_pdf", {}
    except OSError:
        return False, "download_failed", {}
    extraction = pdf_extract.extract_pdf(pdf_path)
    stats = {
        "pages": extraction["pages"],
        "chars": extraction["chars"],
        "chars_per_page": extraction["chars_per_page"],
    }
    if extraction["error"]:
        return False, "extraction_error", stats
    if extraction["pages"] < MIN_PAGES:
        return False, "too_short_for_full_protocol", stats
    if extraction["chars"] < MIN_TOTAL_CHARS or extraction["chars_per_page"] < MIN_CHARS_PER_PAGE:
        return False, "no_text_layer_scanned", stats
    return True, "ok", stats


def _save_record(nct_id: str) -> Path:
    path = RECORDS_DIR / f"{nct_id}.json"
    record = api.get_study(nct_id)
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def discover() -> None:
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "discovery",
        "api_base": "https://clinicaltrials.gov/api/v2",
        "search_fields": DISCOVERY_FIELDS,
        "selection_criteria": {
            "protocol_document": "documentSection.largeDocumentModule.largeDocs with typeAbbrev=Prot",
            "host": "clinicaltrials.gov/ProvidedDocs (direct download, no auth)",
            "pdf_usability": {
                "min_pages": MIN_PAGES,
                "min_chars_per_page": MIN_CHARS_PER_PAGE,
                "min_total_chars": MIN_TOTAL_CHARS,
                "note": "scanned/no-text-layer PDFs and short protocol synopses are rejected and reported",
            },
        },
        "trials": [],
        "bucket_stats": [],
        "failed_buckets": [],
    }
    for bucket in DISCOVERY_BUCKETS:
        params = {
            **bucket["params"],
            "fields": DISCOVERY_FIELDS,
            "pageSize": 1000,
            "countTotal": "true",
        }
        print(f"[discover] bucket={bucket['bucket']} params={bucket['params']}")
        data = api.search_studies(params)
        studies = data.get("studies", [])
        protocol_candidates = 0
        evaluated = 0
        rejected: list[dict] = []
        chosen: tuple[dict, dict, dict, int] | None = None

        for rank, study in enumerate(studies):
            doc = _first_protocol_doc(study)
            if not doc:
                continue
            protocol_candidates += 1
            if chosen is not None:
                continue
            nct_id = study["protocolSection"]["identificationModule"]["nctId"]
            pdf_path = PROTOCOLS_DIR / f"{nct_id}.pdf"
            evaluated += 1
            if not (pdf_path.exists() and pdf_path.stat().st_size >= 1000):
                result = api.download_file(api.protocol_document_url(nct_id, doc.get("filename", "")), pdf_path)
                if not result.get("ok"):
                    pdf_path.unlink(missing_ok=True)
                    rejected.append({"nct_id": nct_id, "reason": "download_failed", "detail": result.get("error")})
                    continue
            ok, reason, stats = _evaluate_protocol_pdf(pdf_path)
            if ok:
                chosen = (study, doc, stats, rank)
            else:
                pdf_path.unlink(missing_ok=True)
                rejected.append({"nct_id": nct_id, "reason": reason, **stats})

        stats_out = {
            "bucket": bucket["bucket"],
            "fetched": len(studies),
            "total_matches": data.get("totalCount"),
            "with_protocol_doc": protocol_candidates,
            "evaluated": evaluated,
            "rejected": rejected,
        }
        if chosen is None:
            print(f"    no usable protocol PDF in this bucket - SKIPPED "
                  f"({protocol_candidates} candidates, {len(rejected)} rejected)")
            manifest["failed_buckets"].append(stats_out)
            continue
        study, doc, stats, rank = chosen
        brief = _brief(study)
        nct_id = brief["nct_id"]
        record_path = _save_record(nct_id)
        manifest["trials"].append({
            **brief,
            "bucket": bucket["bucket"],
            "rank_in_bucket": rank,
            "document": {
                "label": doc.get("label"),
                "filename": doc.get("filename"),
                "size_bytes": doc.get("size"),
                "date": doc.get("date"),
                "pages": stats.get("pages"),
                "chars": stats.get("chars"),
                "chars_per_page": stats.get("chars_per_page"),
            },
            "record_path": str(record_path.relative_to(record_path.parents[2])),
        })
        stats_out["selected_nct_id"] = nct_id
        stats_out["selected_rank"] = rank
        manifest["bucket_stats"].append(stats_out)
        if rejected:
            reasons = ", ".join(f"{r['nct_id']}:{r['reason']}" for r in rejected)
            print(f"    rejected before selection: {reasons}")
        print(f"    selected {nct_id} (rank {rank} of {len(studies)}; "
              f"{protocol_candidates} candidates have protocol PDFs; {evaluated} evaluated)")

    # Remove stale protocol PDFs of rejected trials from earlier runs.
    accepted = {t["nct_id"] for t in manifest["trials"]}
    for pdf_path in list(PROTOCOLS_DIR.glob("*.pdf")):
        if pdf_path.stem not in accepted:
            pdf_path.unlink()
            print(f"[discover] removed stale protocol PDF: {pdf_path.name}")

    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[discover] wrote manifest with {len(manifest['trials'])} trials -> {MANIFEST_PATH}")


def from_ids(nct_ids: list[str]) -> None:
    trials = []
    for nct_id in nct_ids:
        record = api.get_study(nct_id)
        path = RECORDS_DIR / f"{nct_id}.json"
        path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
        docs = api.protocol_documents(record)
        if not docs:
            print(f"[nct-ids] WARNING: {nct_id} has no Protocol document in its record")
        brief = _brief(record)
        trials.append({
            **brief,
            "bucket": "manual",
            "document": {
                "label": docs[0]["label"] if docs else None,
                "filename": docs[0]["filename"] if docs else None,
                "size_bytes": docs[0]["size_bytes"] if docs else None,
                "date": docs[0]["date"] if docs else None,
            },
            "record_path": f"data/records/{nct_id}.json",
        })
        print(f"[nct-ids] saved record {nct_id}")
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "manual",
        "trials": trials,
    }
    MANIFEST_PATH.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[nct-ids] wrote manifest -> {MANIFEST_PATH}")


def from_manifest() -> None:
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    for trial in manifest["trials"]:
        nct_id = trial["nct_id"]
        path = RECORDS_DIR / f"{nct_id}.json"
        if path.exists():
            print(f"[manifest] record exists: {nct_id}")
            continue
        _save_record(nct_id)
        print(f"[manifest] downloaded record: {nct_id}")


def main() -> None:
    ensure_utf8_console()
    ensure_data_dirs()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--discover", action="store_true", help="re-run live discovery")
    parser.add_argument("--nct-ids", type=str, default="", help="comma-separated NCT IDs")
    args = parser.parse_args()

    if args.nct_ids:
        from_ids([n.strip() for n in args.nct_ids.split(",") if n.strip()])
    elif args.discover or not MANIFEST_PATH.exists():
        discover()
    else:
        from_manifest()


if __name__ == "__main__":
    main()
