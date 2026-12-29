# T005-02 · Bounded protocol inputs

Run `python scripts/step19_chunks.py` after step 14. The script reads the pinned
Fold 0 training PDFs through the existing membership and fingerprint checks.
It recomputes step 18 spans from the same PDFs so line breaks and offsets agree.
Labels are used only to measure retrieval after packing.

Local outputs under `data/expanded/fold-0/v3/`:

- `chunks.jsonl` has one row per study and field. Each group in `chunks` is a
  separate input to `request(field, group, expanded=True)`. Each excerpt retains
  its one-based page. Keep this file local because it contains protocol text.
- `overflow` in each row retains oversized excerpts for review. Exclude them from
  inference until resolved. Never treat an overflow as a negative label.
- `chunk-report.json` counts input groups, overflow excerpts and labeled cases.
  **Before** counts cases with all quotes on the right pages before packing.
  **Retained** allows quotes in different groups. **Together** requires a
  single group containing every annotated quote on its corresponding page.

The 3,072-byte limit includes UTF-8 instructions, JSON escaping and page metadata.
It is a conservative staging budget. Check the actual tokenizer with the chat
template and answer before enforcing the 4,096-token training limit.

Original V2 windows stay intact. New section pages split only when oversized,
at line-initial numbered, lettered or bullet markers. Adjacent page excerpts
can move together into the next group. Page breaks, nested lists and PDF layout
can still separate a condition from its context. The splitter cannot repair
operators lost during PDF extraction. Review overflow and ambiguous cases.

This step creates inputs only. A retained quote can be a small part of a list.
The training audit cannot establish full-list recovery or held-out accuracy.
