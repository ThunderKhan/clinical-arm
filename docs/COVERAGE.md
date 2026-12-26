# Fold 0 coverage audit

After step 9 run `python scripts/step14_coverage.py`. The audit uses the pinned Fold 0 training IDs and PDF hashes. It does not modify the pilot index, review forms, Colab dataset or model. New output lives under data/expanded/fold-0/v2. Use it only after report.json is written successfully.

- audit.jsonl has one decision per study and field. Unresolved records may include up to two review windows with page references and a following page when an excerpt reaches a page break. These are raw local excerpts. They can include personal details. Keep them private.
- silver.jsonl contains only weak answers grounded in the model input. Approved human fields remain in the original review workflow and are excluded here. Step 13 still builds the original pilot.
- report.json separates missing passages, unreviewed items, retrieval misses and conflicting counts. None implies an unknown training target. A table or scan may require visual review.

The supplemental index records selected normalized PDF spans. Design phrases can describe only part of a design. Quoted durations must distinguish study length from treatment and follow-up. Counts target planned study-wide enrollment. Actual registry enrollment is not an equivalent target. A different estimated registry count is routed to review. Explicit conflict rationales accompany selected totals.

Therapeutic area is a derived classification based on the protocol title. Registry categories are weak corroboration and may disagree in overlapping specialties. Even agreement does not create a verbatim answer. The separate derived.jsonl file contains derived_silver examples only when a category agrees with the registry and the full indexed title is visible in model context. The category choices cover this pilot taxonomy only. A disagreement stays in derived_review. The silver_by_field report counts direct extraction only, so therapeutic_area remains zero there. Use derived_examples for the separate classification count.

The expanded therapeutic-area prompt asks for a category and title quote. The inference status derived checks vocabulary and literal quote presence only. It cannot prove the quote is a complete title or that the classification is correct. Default inference and step 13 still use the pilot contract. Do not count them as gold or use the training audit for evaluation.

This is a partial annotation pass. Completeness of long lists and all protocol amendments has not been verified. Neither the validation nor test documents are part of this audit.

## Longer evidence

Step 14 uses expanded retrieval for both pilot and supplemental rows. To reproduce the same inputs at inference, add --expanded to step12_baseline.py for both models. Its reports go into an expanded subdirectory. Default step 11 and step 12 behavior is unchanged. Keep v1 and v2 prompt settings explicit when comparing models.

Additional passages cover purpose and endpoint statements and duration language. Duration excerpts retain qualifiers distinguishing per-participant follow-up from whole-study timelines. For eligibility lists split across adjacent pages, both exact quotations must be visible to export a two-element answer. The second excerpt has its own page and digest. The audit is still partial and section matching does not guarantee list completeness.
