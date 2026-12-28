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

## Side-by-side PDF review

After generating queue.jsonl in this directory, run in PowerShell

    python viewer.py queue.jsonl ..\..\data\protocols
    Start-Process .\private-review\index.html

The first 128 entries on the original run are flagged top choices. Later entries include alternative passages. The final number in the heading is candidate rank. Review the PDF, checking whether a negative condition appears under inclusion or exclusion. A registry exclusion can be phrased as an inclusion requirement in a protocol. Never infer equivalence from shared words alone.

Browser storage remembers decisions for this queue on the same device and path. Export before closing. Each export replaces the previous snapshot conceptually. Use the newest file alone with label.py. Keep the generated directory, browser profile and decisions private. Clear site data and delete private-review after exporting on shared machines. The viewer checks PDF hashes against the training lock. Use only a locally generated queue. It does not certify the source text or list completeness.

Run python audit_hits.py queue.jsonl ../../data/protocols after viewer generation. In the initial run, 120 of 128 flagged first passages were located verbatim after whitespace normalization on their native PDF pages. Eight came from OCR and could not be reproduced in the native text. For 42 of the 128 there was also an unflagged alternative. Neither presence nor an alternative establishes correctness.

## Pair approval

Use two independent reviewers in separate browser profiles with the identical queue file. Each should export a separate snapshot. Do not copy one review to supply both inputs. The script checks file identity but cannot authenticate reviewers. Keep all files local.

    python -m unittest test_approved
    python approved.py queue.jsonl first.jsonl second.jsonl ../../data/protocols pairs.jsonl

Use a fresh output path. Only matching labels for native text on the original hashed PDF page become retrieval pairs. No file is created if nothing qualifies. Disagreements require adjudication. Never treat a pair as a complete criterion list or an extraction target. Source presence alone cannot establish meaning.

### Visual check of eight flagged first OCR candidates

| Study | PDF page | Registry inclusion ordinal | Reason to withhold |
|---|---|---|---|
| NCT02782104 | 36 | 1 | Schedule footnote for a different prior-study pathway |
| NCT03808948 | 38 | 4 | Age operator ≥ misread as a digit |
| NCT06232408 | 7 | 1 | Consent criterion continues on page 8 |
| NCT06232408 | 8 | 2 | Age thresholds lost equality and the younger group has geographic restrictions |
| NCT06232408 | 8 | 3 | ≥ became > and the passage ends mid-sentence |
| NCT06232408 | 8 | 4 | Performance scale threshold lost equality and age-specific context is incomplete |
| NCT06232408 | 8 | 5 | Additional alternatives and conditions require context |
| NCT06232408 | 8 | 6 | Exceptions follow the retrieved passage |

These are assistant observations, not human approvals. Across all ranks 39 OCR candidates are excluded and 807 native candidates await review. No training or evaluation was performed.

## Screening all ranks

    python triage.py queue.jsonl ../../data/protocols screening.jsonl
    python -m unittest test_triage test_approved

Use a new output filename each time. The 846 passages include multiple alternatives per criterion. The 602 warnings can include harmless extra words or additional thresholds. The remaining 205 native passages still need semantic checks. All 39 OCR passages remain blocked. Four of those have proposed operator edits at five positions from visual inspection. Rebuild the viewer to compare them with the raw text. Edits require the locked PDF, matching study, inclusion ordinal, rank, page, source and original snippet digest. They never modify labels or the raw OCR. The review queue covers unmatched criteria only.
