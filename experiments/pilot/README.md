# Eligibility classification pilot

From the clinical-arm checkout with Step 7 data, install scikit-learn and PyMuPDF and run python experiments/pilot/pilot.py data. This regenerates local train.jsonl and validation.jsonl and fits a CPU classifier. Keep generated excerpts private.

The pilot takes both sections only when all nonblank lines below the two registry headings use simple bullets or consecutive numbering. It skips complex layouts. It retains source order. Pages report exact, case-sensitive matches after whitespace normalization, without verifying section identity, context or completeness. No PDF text enters the classifier. Validation excludes verbatim training duplicates after case and whitespace normalization. The majority score is the largest validation class share.

This evaluates classification given a preselected criterion. It cannot measure PDF retrieval or list completeness. Keep trial IDs disjoint and have reviewers check full PDF sections including operators before training an extractor.

## Character feature comparison

After pilot.py, run python experiments/pilot/challenger.py experiments/pilot from the repository root with scikit-learn 1.8.0. Five-fold cross-validation groups by study and fits features within each fold. The validation split is reused from the earlier pilot. The feature union ties the original word model at 79 of 96 correct. Keep the simpler classifier. This measures preselected registry text classification only. It does not measure PDF extraction or change the deployed adapter.

## External registry comparison

Use the existing pilot split and scikit-learn 1.8.0. Extract both archives outside the checkout. Keep source data and local pilot JSONL private.

* Kury et al., [CHIA with scope, BigBio mirror](https://huggingface.co/datasets/bigbio/chia/blob/main/data/chia_with_scope.zip). The mirror specifies [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Archive SHA256 b51ec05ba42a3805daf9581dd22a305986f7c5ae3ca4dad36b70d37970fb69b2.
* UW Bio-NLP, [Leaf Clinical Trials](https://github.com/uw-bionlp/leaf-corpora/tree/461288aeba8b37fabd43bd7c55f0e1cb1bb10b9e/leaf_clinical_trials). UW Bio-NLP repository carries an MIT license. Preserve its notice. Confirm rights to underlying registry texts before redistribution.

From this directory with local pilot files already generated, run

    python -m unittest test_external
    python external.py PATH_TO_CHIA PATH_TO_LEAF_CLINICAL_TRIALS ../../data/protocols .

Each source text requires a nonempty annotation file. Labels come from CHIA filenames and Leaf section headings, not individual entity annotations. Leaf skips complex or wrapped lists. Exclude local and held-out IDs, repeated studies across corpora and case/whitespace-equivalent pilot text. Collapse duplicate external strings and drop conflicting labels. Near duplicates may remain. The external data are processed in memory.

The four arms use the same word classifier. See external-results.json. Neither corpus shares trial IDs with the 145 available PDFs. These are auxiliary registry examples only. No configuration improved the number correct on the reused 96-item validation split. A one-item difference is inconclusive. No independent test or adapter update was performed.
