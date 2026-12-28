# Training eligibility review

Run from experiments/alignment after generating the pilot training file and OCR cache. Use a fresh virtual environment. Only models.py needs internet. Keep JSONL files local.

    python -m pip install -r requirements.txt
    python models.py
    python check.py
    python align.py ../pilot/train.jsonl ../ocr/private-pages Xenova hits.jsonl
    python review_queue.py ../pilot/train.jsonl hits.jsonl queue.jsonl
    python label.py queue.jsonl decisions.jsonl

Use fresh output names for reruns. A partial hits file will fail queue construction. The queue requires the original pilot snapshot. Each line groups one registry list in order. Literal rows retain page pointers. For unmatched rows the union of top three BM25 and three RapidFuzz spans from the same study is ranked by normalized containment, MiniLM cross-encoder score and BGE cosine as tie-break. Neural inputs truncate at 256 tokens. Windows cover 1, 3 or 6 lines on one page. Duplicate normalized spans retain only the first location.

Counts describe first candidates only. Quarantine flags different ordered numbers, symbols, common units or selected words, including extra context. The checks are incomplete and can flag benign differences. Near text requires ratio >=80 and semantic candidate requires cosine >=0.75 after earlier checks. These are uncalibrated sorting rules.

Check original PDF images, section, neighboring pages, numbering and operators. Label equivalent evidence positive, unrelated text negative and plausible but incorrect matches hard negative. Skip uncertainty. Restart label.py to revisit skipped pairs. All decisions remain review only. Independently check literal rows and missing PDF-only items before claiming complete lists. No training export or changes to Studio.
