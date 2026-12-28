# Clinical ARM training PDF audit

Use Python 3.12 with PyMuPDF 1.26.6 and Tesseract 5 with English data on PATH. Open PowerShell in experiments/ocr and run

    python -m pip install PyMuPDF==1.26.6
    tesseract --version
    python audit.py D:\Projects\clinical-arm\data\protocols 3
    python report.py
    python review.py D:\Projects\clinical-arm\data\protocols NCT03052725 16

Optional argument to report.py is the full path to the v4 pilot train.jsonl for exact criterion matching. The queue CSV is generated locally. The page viewer opens a local HTML file. Protect private-pages, which contains original text, unverified OCR and the last viewed page. Do not commit it. Remove that directory before changing scanner settings to invalidate cached results. The lock requires the same 54 PDFs. No model updates or automatic text replacements occur.

Sparse means fewer than 50 non-whitespace-trimmed characters. Fragmented means over 60 English letter runs with over 35% singletons. Encoding flags three or more replacement or unexpected control characters. Clear means these warnings disappeared. It does not imply fidelity. tokens_differ compares ordered numbers, comparison operators and selected negations. Differences include newly readable text. Verify against page images including adjacent pages and units before labeling. Unflagged pages may still contain mistakes.
