"""Download the external inventory. Resume at file boundaries."""
import hashlib
import json
import re
import sys
import time
from collections import Counter
from pathlib import Path
from urllib.request import urlopen

import pymupdf


def inspect_pdf(path, size):
    if size is not None and path.stat().st_size != size:
        raise ValueError("Size differs from inventory")
    with path.open("rb") as stream:
        if stream.read(5) != b"%PDF-":
            raise ValueError("Missing PDF header")
        stream.seek(0)
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    with pymupdf.open(path, filetype="pdf") as doc:
        if not len(doc) or doc.needs_pass:
            raise ValueError("Empty or locked PDF")
        sparse = sum(len(page.get_text().strip()) < 50 for page in doc)
        return dict(sha256=digest, pages=len(doc), sparse_pages=sparse)


def download(folder, row):
    study, name = row["study"], row["filename"]
    if not (re.fullmatch(r"NCT[0-9]{8}", study)
            and re.fullmatch(r"[A-Za-z0-9_-]+\.pdf", name, re.I)):
        raise ValueError("Invalid inventory path")
    path = folder / study / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        try:
            return dict(status="cached", **inspect_pdf(path, row["size"]))
        except (ValueError, RuntimeError, pymupdf.FileDataError):
            pass
    url = f"https://cdn.clinicaltrials.gov/large-docs/{study[-2:]}/{study}/{name}"
    tmp = path.with_suffix(".part.pdf")
    for attempt in range(3):
        try:
            with urlopen(url, timeout=90) as response, tmp.open("wb") as out:
                while chunk := response.read(262144):
                    out.write(chunk)
            info = inspect_pdf(tmp, row["size"])
            tmp.replace(path)
            return dict(status="downloaded", **info)
        except Exception:
            if attempt == 2:
                raise
            time.sleep(3 * 2**attempt)
        finally:
            tmp.unlink(missing_ok=True)


def main(root):
    rows = json.loads((root / "protocols.json").read_text(encoding="utf8"))
    if not rows:
        raise ValueError("No protocols in inventory")
    counts = Counter()
    report = []
    for i, row in enumerate(rows, 1):
        try:
            result = download(root / "protocols", row)
        except Exception as exc:
            result = dict(status="failed", error=str(exc))
        counts[result["status"]] += 1
        report.append({**row, **result})
        print(i, "/", len(rows), row["study"], result["status"], result.get("error",""), flush=True)
        if result["status"] != "cached":
            time.sleep(0.6)
    tmp = root / "download-report.tmp"
    tmp.write_text(json.dumps(report, indent=2), encoding="utf8")
    tmp.replace(root / "download-report.json")
    print(json.dumps(dict(total=len(rows), downloaded=counts["downloaded"],
                          cached=counts["cached"], failed=counts["failed"],
                          pages=sum(r.get("pages",0) for r in report),
                          sparse_pages=sum(r.get("sparse_pages",0) for r in report)), indent=2))
    return int(counts["failed"] > 0)


if __name__ == "__main__":
    sys.exit(main(Path(sys.argv[1])))
