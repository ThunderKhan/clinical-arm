# Eligibility classification pilot

From the clinical-arm checkout with Step 7 data, install scikit-learn and PyMuPDF and run python experiments/pilot/pilot.py data. This regenerates local train.jsonl and validation.jsonl and fits a CPU classifier. Keep generated excerpts private.

The pilot takes both sections only when all nonblank lines below the two registry headings use simple bullets or consecutive numbering. It skips complex layouts. It retains source order. Pages report exact, case-sensitive matches after whitespace normalization, without verifying section identity, context or completeness. No PDF text enters the classifier. Validation excludes verbatim training duplicates after case and whitespace normalization. The majority score is the largest validation class share.

This evaluates classification given a preselected criterion. It cannot measure PDF retrieval or list completeness. Keep trial IDs disjoint and have reviewers check full PDF sections including operators before training an extractor.

## Character feature comparison

After pilot.py, run python experiments/pilot/challenger.py experiments/pilot from the repository root with scikit-learn 1.8.0. Five-fold cross-validation groups by study and fits features within each fold. The validation split is reused from the earlier pilot. The feature union ties the original word model at 79 of 96 correct. Keep the simpler classifier. This measures preselected registry text classification only. It does not measure PDF extraction or change the deployed adapter.
