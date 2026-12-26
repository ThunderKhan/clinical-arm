# Field review

Run from the repository root after step 7. Rebuild once when switching from the older queue format.

```powershell
python scripts/step9_dataset.py --fold 0
python scripts/step10_review.py --fold 0 --field study_title
python scripts/step9_dataset.py --fold 0
```

Use --help for all 13 field names. The review command shows literal matches or a single proposed count first, followed by passages and then missing evidence. These are hints only. Check the original PDF before approving. For a complete matching title type y, then y again to save. A literal item in a list may be only part of the answer.

For any field, enter the PDF page number, a space and the exact supporting text, for example `5 Phase II`. The number in brackets is the candidate index, not the page. Add separate lines for additional excerpts, then Enter to finish. For enrollment, enter a single supporting quote and the planned whole-study number. Explain conflicting counts. Confirm with y to save. Enter on an empty submission skips. Type q at the quote prompt to quit. Saved decisions persist. Run step 9 again to update exports.

Review forms, queue and raw sources stay local. Model inputs contain bounded context around reviewer-selected quotes. Common contact patterns are masked and nearby staff sections trimmed. This is a heuristic, not anonymization. Inspect exports before sharing or training. No automatic approvals. Missing evidence stays pending and does not mean the answer is unknown. Reviewer-selected context cannot measure retrieval quality.
