"""Audit external PDFs locally. OCR is optional and never overwrites native text."""
import argparse
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

import pymupdf as pdf


def flags(text):
    words = re.findall("[a-zA-Z]+", text)
    issues = []
    if len(text.strip()) < 50:
        issues.append("sparse")
    if len(words) > 60 and sum(len(w) == 1 for w in words) > .35 * len(words):
        issues.append("fragmented")
    if text.count("\ufffd") >= 3 or sum(ord(c) < 32 and c not in "\r\n\t" for c in text) >= 3:
        issues.append("encoding")
    return issues


def render(page, dpi):
    scale = min(dpi / 72, 2600 / max(page.rect.width, page.rect.height))
    return page.get_pixmap(matrix=pdf.Matrix(scale, scale), colorspace=pdf.csGRAY, alpha=False)


def save(path, data):
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
    tmp.replace(path)


def audit(root, ocr=False):
    report = json.loads((root / "download-report.json").read_text(encoding="utf8"))
    inventory = json.loads((root / "protocols.json").read_text(encoding="utf8"))
    def identity(row):
        return row["study"], row["filename"], row["requested"]
    if not report or Counter(map(identity, report)) != Counter(map(identity, inventory)):
        raise ValueError("Download report does not match inventory")
    out = root / "page-audit"
    out.mkdir(exist_ok=True)
    counts = Counter()
    hashes = set()
    queue = []
    for index, row in enumerate(report, 1):
        study, name, requested = identity(row)
        if (row["status"] not in ("cached","downloaded") or not re.fullmatch(r"NCT[0-9]{8}", study)
                or not re.fullmatch(r"[A-Za-z0-9_-]+\.pdf", name, re.I)):
            raise ValueError("Check download report for " + study)
        path = root / "protocols" / study / name
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest != row["sha256"]:
            raise ValueError("Changed PDF " + str(path))
        hashes.add(digest)
        dest = out / (digest + ".json")
        cache = json.loads(dest.read_text(encoding="utf8")) if dest.exists() else {}
        pages = []
        with pdf.open(path) as doc:
            if len(doc) != row["pages"]:
                raise ValueError("Page count changed")
            for page in doc:
                n = page.number + 1
                text = page.get_text()
                issues = flags(text)
                counts["pages"] += 1
                counts.update(issues)
                entry = dict(page=n, native=text, issues=issues)
                if issues:
                    blank = not text.strip() and min(render(page, 72).samples) >= 250
                    entry["likely_blank"] = blank
                    if blank:
                        counts["likely_blank"] += 1
                    else:
                        counts["ocr_candidates"] += 1
                        queue.append(dict(study=study, requested=requested, filename=name,
                                          sha256=digest, page=n, issues=issues))
                        if cache.get("sha256") == digest and len(cache["pages"]) == len(doc):
                            entry["ocr"] = cache["pages"][n-1].get("ocr")
                        if ocr and entry.get("ocr") is None:
                            try:
                                result = subprocess.run(
                                    ["tesseract","stdin","stdout","-l","eng"],
                                    input=render(page, 180).tobytes("png"), capture_output=True,
                                    check=True, timeout=90, env=dict(os.environ, OMP_THREAD_LIMIT="1"))
                                entry["ocr"] = result.stdout.decode("utf8")
                            except (subprocess.SubprocessError, OSError, UnicodeError) as exc:
                                entry["error"] = str(exc)
                                counts["ocr_errors"] += 1
                        if entry.get("ocr") is not None:
                            counts["ocr_processed"] += 1
                            if flags(entry["ocr"]):
                                counts["ocr_still_flagged"] += 1
                pages.append(entry)
        save(dest, dict(sha256=digest, pages=pages))
        if index % 10 == 0:
            print(index, "/", len(report), flush=True)
    counts["files"] = len(report)
    counts["unique_pdf_hashes"] = len(hashes)
    counts["ocr_pending"] = counts["ocr_candidates"] - counts["ocr_processed"]
    save(out / "queue.json", queue)
    save(out / "summary.json", counts)
    return counts


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--ocr", action="store_true")
    args = parser.parse_args()
    if args.ocr and not shutil.which("tesseract"):
        parser.error("Install Tesseract with English data and add it to PATH")
    summary = audit(args.root, args.ocr)
    print(json.dumps(summary, indent=2))
    raise SystemExit(int(summary["ocr_errors"] > 0))
