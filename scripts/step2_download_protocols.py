"""Step 2 - download the protocol PDF for each trial in the manifest.

PDFs come from ClinicalTrials.gov "ProvidedDocs":
    https://clinicaltrials.gov/ProvidedDocs/{last two digits}/{NCT}/{filename}

Every file is checked for the %PDF- magic bytes. Results are logged to
data/reports/download_log.json. Idempotent: existing PDFs are skipped.
Internet access is required.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from clinical_arm import api, ensure_utf8_console  # noqa: E402
from clinical_arm.config import MANIFEST_PATH, PROTOCOLS_DIR, REPORTS_DIR, ensure_data_dirs  # noqa: E402

PDF_MAGIC = b"%PDF-"
MIN_VALID_PDF_BYTES = 1000


def _is_pdf(path: Path) -> bool:
    try:
        with open(path, "rb") as handle:
            return handle.read(len(PDF_MAGIC)) == PDF_MAGIC
    except OSError:
        return False


def main() -> None:
    ensure_utf8_console()
    ensure_data_dirs()
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    log: list[dict] = []

    for trial in manifest["trials"]:
        nct_id = trial["nct_id"]
        filename = (trial.get("document") or {}).get("filename")
        dest = PROTOCOLS_DIR / f"{nct_id}.pdf"
        entry = {"nct_id": nct_id, "filename": filename, "path": str(dest)}

        if not filename:
            entry.update({"ok": False, "error": "no protocol document in manifest"})
            log.append(entry)
            print(f"[download] {nct_id}: FAILED (no protocol document in manifest)")
            continue

        if dest.exists() and dest.stat().st_size >= MIN_VALID_PDF_BYTES and _is_pdf(dest):
            entry.update({"ok": True, "skipped": True,
                          "size_bytes": dest.stat().st_size})
            log.append(entry)
            print(f"[download] {nct_id}: already downloaded ({dest.stat().st_size} bytes)")
            continue

        url = api.protocol_document_url(nct_id, filename)
        entry["url"] = url
        result = api.download_file(url, dest)
        entry.update({k: v for k, v in result.items() if k != "path"})
        if result.get("ok") and _is_pdf(dest):
            print(f"[download] {nct_id}: OK ({result.get('size_bytes')} bytes)")
        else:
            entry["ok"] = False
            entry["error"] = entry.get("error") or "downloaded file is not a valid PDF"
            dest.unlink(missing_ok=True)
            print(f"[download] {nct_id}: FAILED ({entry.get('error')})")
        log.append(entry)

    out_path = REPORTS_DIR / "download_log.json"
    out_path.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")
    ok = sum(1 for e in log if e.get("ok"))
    print(f"[download] {ok}/{len(log)} protocol PDFs available -> {out_path}")


if __name__ == "__main__":
    main()
