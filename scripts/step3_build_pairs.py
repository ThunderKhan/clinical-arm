"""Step 3 - extract protocol text with PyMuPDF and build input-output pairs.

For each trial:
  data/pairs/{nct}_input.txt   - full extracted protocol text (model input)
  data/pairs/{nct}_output.json - registry fields mapped to the assignment
                                  JSON schema (training label)

Extraction quality is logged to data/reports/extraction_quality.json.
Runs offline once the PDFs are downloaded.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clinical_arm import ensure_utf8_console  # noqa: E402
from clinical_arm.config import MANIFEST_PATH, PAIRS_DIR, PROTOCOLS_DIR, RECORDS_DIR, REPORTS_DIR, ensure_data_dirs  # noqa: E402
from clinical_arm import mapping, pdf_extract, schema  # noqa: E402


def main() -> None:
    ensure_utf8_console()
    ensure_data_dirs()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    rows: list[dict] = []

    # Remove artifacts of trials that are no longer in the manifest.
    valid_ids = {trial["nct_id"] for trial in manifest["trials"]}
    for path in list(PAIRS_DIR.glob("*")):
        if path.name.split("_")[0] not in valid_ids:
            path.unlink()
            print(f"[pairs] removed stale artifact: {path.name}")

    for trial in manifest["trials"]:
        nct_id = trial["nct_id"]
        record_path = RECORDS_DIR / f"{nct_id}.json"
        pdf_path = PROTOCOLS_DIR / f"{nct_id}.pdf"
        row: dict = {"nct_id": nct_id, "bucket": trial.get("bucket")}

        if not record_path.exists():
            row.update({"error": "registry record missing - run step 1"})
            rows.append(row)
            print(f"[pairs] {nct_id}: FAILED (missing registry record)")
            continue

        study = json.loads(record_path.read_text(encoding="utf-8"))
        pair = mapping.registry_to_pair(study)
        issues = schema.validate_pair(pair)

        if pdf_path.exists():
            extraction = pdf_extract.extract_pdf(pdf_path)
            row.update({
                "pages": extraction["pages"],
                "chars": extraction["chars"],
                "chars_per_page": extraction["chars_per_page"],
                "text_based": extraction["text_based"],
                "extraction_error": extraction["error"],
            })
            if extraction["error"]:
                print(f"[pairs] {nct_id}: FAILED (PDF extraction error: {extraction['error']})")
            else:
                input_path = PAIRS_DIR / f"{nct_id}_input.txt"
                input_path.write_text(extraction["text"], encoding="utf-8")
                print(f"[pairs] {nct_id}: {extraction['pages']} pages, "
                      f"{extraction['chars']} chars ({extraction['chars_per_page']}/page), "
                      f"text_based={extraction['text_based']}")
        else:
            row.update({"error": "protocol PDF missing - run step 2"})
            print(f"[pairs] {nct_id}: FAILED (missing protocol PDF)")

        output_path = PAIRS_DIR / f"{nct_id}_output.json"
        output_path.write_text(json.dumps(pair, indent=2, ensure_ascii=False), encoding="utf-8")
        row["schema_issues"] = issues
        row["input_path"] = str((PAIRS_DIR / f"{nct_id}_input.txt")) if pdf_path.exists() else None
        row["output_path"] = str(output_path)
        rows.append(row)

    report_path = REPORTS_DIR / "extraction_quality.json"
    report_path.write_text(json.dumps(rows, indent=2, ensure_ascii=False), encoding="utf-8")
    complete = sum(1 for r in rows if not r.get("error"))
    print(f"[pairs] {complete}/{len(rows)} pairs complete -> {PAIRS_DIR}")
    print(f"[pairs] extraction quality report -> {report_path}")


if __name__ == "__main__":
    main()
