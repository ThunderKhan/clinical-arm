# Eligibility classification pilot

From the clinical-arm checkout with Step 7 data, install scikit-learn and PyMuPDF and run python experiments/pilot/pilot.py data. This regenerates local train.jsonl and validation.jsonl and fits a CPU classifier. Keep generated excerpts private.

The pilot takes both sections only when all nonblank lines below the two registry headings use simple bullets or consecutive numbering. It skips complex layouts. It retains source order. Pages report exact, case-sensitive matches after whitespace normalization, without verifying section identity, context or completeness. No PDF text enters the classifier. Validation excludes verbatim training duplicates after case and whitespace normalization. The majority score is the largest validation class share.

This evaluates classification given a preselected criterion. It cannot measure PDF retrieval or list completeness. Keep trial IDs disjoint and have reviewers check full PDF sections including operators before training an extractor.
