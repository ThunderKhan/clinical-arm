"""Step 4 - verify that registry labels are supported by the protocol text.

For every assignment field of every pair, classify the evidence in the
protocol text as supported / partial / not_found / discrepancy / derived /
label_unknown / unsupported / not_applicable. Outputs:

  data/reports/verification_report.json   - full machine-readable findings
  data/reports/verification_summary.md   - human-readable tables

Runs offline once pairs and PDFs exist.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clinical_arm import ensure_utf8_console, pdf_extract, verify  # noqa: E402
from clinical_arm.config import MANIFEST_PATH, PAIRS_DIR, PROTOCOLS_DIR, REPORTS_DIR, ensure_data_dirs  # noqa: E402

_STATUS_ORDER = ["supported", "partial", "not_found", "discrepancy", "derived", "label_unknown", "unsupported", "not_applicable"]


def _md_escape(value: str, limit: int = 90) -> str:
    text = " ".join(str(value).split())
    if len(text) > limit:
        text = text[:limit] + "..."
    return text.replace("|", "/").replace("\n", " ")


def main() -> None:
    ensure_utf8_console()
    ensure_data_dirs()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    reports: list[dict] = []
    rows_md: list[str] = [
        "# Registry label verification against protocol text",
        "",
        f"Generated: {datetime.now(timezone.utc).isoformat(timespec='seconds')} (UTC)",
        "",
        "Unsupported means insufficient evidence. Not applicable is distinct from missing. ",
        "Statuses: **supported** (local textual match only) / **partial** (weaker overlap) / "
        "**not_found** (no matching section or candidate) / **discrepancy** (conflicting values) / "
        "**derived** (label derived from registry metadata, only indirectly checkable) / "
        "**label_unknown** (missing registry label).",
        "",
    ]

    for trial in manifest["trials"]:
        nct_id = trial["nct_id"]
        pair_path = PAIRS_DIR / f"{nct_id}_output.json"
        pdf_path = PROTOCOLS_DIR / f"{nct_id}.pdf"

        if not pair_path.exists() or not pdf_path.exists():
            print(f"[verify] {nct_id}: SKIPPED (missing pair or PDF - run steps 2 and 3)")
            continue

        pair = json.loads(pair_path.read_text(encoding="utf-8"))
        extraction = pdf_extract.extract_pdf(pdf_path)
        if extraction["error"]:
            print(f"[verify] {nct_id}: SKIPPED (PDF extraction error: {extraction['error']})")
            continue
        text = extraction["text"]
        page_texts = extraction["page_texts"]

        report = verify.verify_pair(pair, page_texts, text)
        report["bucket"] = trial.get("bucket")
        report["brief_title"] = trial.get("brief_title")
        reports.append(report)
        print(f"[verify] {nct_id}: {dict(sorted(report['status_counts'].items()))}")

        rows_md.append(f"## {nct_id} - {_md_escape(trial.get('brief_title', ''), 70)}")
        rows_md.append(f"Bucket: {trial.get('bucket')}; pages: {extraction['pages']}; "
                       f"chars: {extraction['chars']}")
        rows_md.append("")
        rows_md.append("| field | status | registry value | evidence / notes |")
        rows_md.append("|---|---|---|---|")
        for finding in report["fields"]:
            evidence = finding.get("evidence") or []
            snippet = evidence[0]["snippet"] if evidence else ""
            page = f" (p.{evidence[0]['page']})" if evidence and evidence[0].get("page") else ""
            notes = finding.get("notes") or ""
            cell = (_md_escape(snippet, 80) + page + ((" — " + _md_escape(notes, 80)) if notes else ""))
            if not snippet and notes:
                cell = _md_escape(notes, 90)
            rows_md.append(
                f"| {finding['field']} | {finding['status']} | "
                f"{_md_escape(pair.get(finding['field']))} | {cell} |"
            )
        rows_md.append("")

    # Aggregate table
    aggregate: Counter = Counter()
    for report in reports:
        for finding in report["fields"]:
            aggregate[(finding["field"], finding["status"])] += 1

    rows_md.append("## Aggregate across all verified trials")
    rows_md.append("")
    fields = [f for f, _ in aggregate] or []
    ordered_fields = []
    for f in ["nct_id", "study_title", "objective", "therapeutic_area", "indication",
              "phase", "study_design", "target_patient_population", "inclusion_criteria",
              "exclusion_criteria", "primary_endpoints", "secondary_endpoints",
              "estimated_sample_size", "study_duration"]:
        if any(f == field for field in fields):
            ordered_fields.append(f)
    rows_md.append("| field | " + " | ".join(_STATUS_ORDER) + " | total |")
    rows_md.append("|---|" + "---|" * (len(_STATUS_ORDER) + 1))
    for field in ordered_fields:
        counts = [aggregate[(field, status)] for status in _STATUS_ORDER]
        total = sum(counts)
        rows_md.append(f"| {field} | " + " | ".join(str(c) for c in counts) + f" | {total} |")
    rows_md.append("")

    report_path = REPORTS_DIR / "verification_report.json"
    report_path.write_text(json.dumps(reports, indent=2, ensure_ascii=False), encoding="utf-8")
    summary_path = REPORTS_DIR / "verification_summary.md"
    summary_path.write_text("\n".join(rows_md), encoding="utf-8")
    print(f"[verify] {len(reports)} trials verified -> {report_path}")
    print(f"[verify] summary -> {summary_path}")


if __name__ == "__main__":
    main()
