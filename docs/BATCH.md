# Fold 0 silver evidence

Run step 9 first to validate human decisions. Use only the training partition.

```powershell
python scripts/step9_dataset.py --fold 0
python scripts/step11_batch.py --limit 5
python scripts/step11_batch.py
```

The committed fold0-spans index contains page numbers, zero-based half-open character offsets in whitespace-normalized pages and truncated SHA-256 checksums. It contains no protocol text. It records a partial annotation pass with AI-selected excerpts and programmatic title matching against registry metadata. Phase and population spans were also taken from titles. It is specific to the pinned PDFs. The command replays the decisions locally without API calls. It cannot generate new semantic judgments for another cohort.

The script reads training PDFs via the shared membership and fingerprint guard. It checks every selected quote and excludes approved fields. Per-study checkpoints depend on code, normalized text, annotations and approval state. Run again to resume. Only consume aggregate files after a successful run with report.json.

In data/expanded/fold-0/batch-66, silver.jsonl contains weak field examples. Each prompt uses the first two page prefixes plus up to three field candidates. Objectives, criteria and endpoints also use up to three 1,600-character windows beginning at matching headings. These remain weak labels. A bounded section can omit amendments or other eligibility groups. The same input builder should be used for inference. Contact trimming is heuristic. Review before sharing. No automatic changes to human decisions.

review.jsonl contains unresolved fields. Use step 10 for review. A retrieval miss means a selected quote was absent from inference context. Missing passages and unreviewed fields cannot be used as negative labels. Counts with competing values require review.

This is an intermediate field extraction dataset. It cannot establish full list completeness, clinical correctness, final schema compliance or independent model performance. Keep silver examples out of gold evaluation. No training or test scoring occurs.
