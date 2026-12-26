# Fold-specific training review

After step 7, run from the repository root in the Python environment.

```powershell
python scripts/step9_dataset.py --fold 0
python scripts/step9_dataset.py --fold 0 --review-titles
python scripts/step9_dataset.py --fold 0
```

Use one process at a time. The first command rebuilds passages directly from training PDFs. It requires the pinned cohort, local step 7 records, statistics and PDFs. It compares training fingerprints pairwise using the existing family heuristics. This cannot establish independence across splits. See VALIDATION.md for prior exposure. Reserve a fresh independent test set before final evaluation.

All files below live under ignored data/expanded/fold-0/. Keep them local. The title command shows the source page and a proposed title. Confirm only a complete title for this protocol, never a citation. Enter skips, q exits and y saves one decision immediately. The final command validates all decisions and refreshes exports. Rerun it after every review session.

- queue.jsonl contains pending fields and up to three candidates each. A missing candidate means retrieval failed or the field may be absent.
- silver.jsonl contains unverified, literal item matches. A single criterion or endpoint may be incomplete.
- Each STUDY.review.json persists across builds. To review other fields, inspect the protocol, set status to approved and supply evidence as a list of objects like `{"page": 2, "snippet": "Exact text from this page"}`. Pages count from one, including the cover. Whitespace is normalized. Include all relevant items for list fields. Leave uncertain or absent fields pending. To undo, reset status to pending and clear evidence.
- For estimated_sample_size use one quote, a positive integer value and a reason for conflicting counts. Check the planned whole-study total against the original PDF, including amendments. Reject actual, subgroup and per-arm counts. Quote validation cannot catch every extraction error.
- train.jsonl starts empty. Each approved field yields one chat example using the supporting page(s) and an extractive list or integer target. Feed only messages to a trainer. These are evidence extraction examples with reviewer-selected context. They do not measure end-to-end performance or teach missing-field behavior.
- quality.json is written last. Count unique studies separately from examples. Never treat machine matches as human labels or concatenate folds for evaluation.
