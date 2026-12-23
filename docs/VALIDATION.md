# Clinical ARM evaluation plan

## Reproduce the cohort

From the project root with dependencies installed, run:

    python scripts/step7_expand.py
    python scripts/step8_passages.py --fold 0

Step 7 reuses local records and PDFs. Rerun after an interruption. It reads the
pinned study IDs and PDF hashes in data/cohort-v1.json and writes a local lock
under data/expanded. Keep data/manifest.json unchanged. The earlier scripts
still operate on the pilot only. Do not commit downloaded documents or passages.

The initial discovery used the first 1,000 results per step 1 query, interleaved
by bucket after the pilots. It selected public Prot documents, requiring at
least 10 pages, 5,000 characters and 100 characters per page on average.
This favors text-based, publicly posted studies. Query buckets overlap and
do not represent population prevalence. Buckets describe discovery queries,
not reference labels. See DATASET_FEASIBILITY.md for access limitations.

Screening retains one representative when PDF hashes, NCT IDs, sponsor protocol
numbers or direct NCT references match. It also screens title token Jaccard
similarity at 0.80 and estimated five-word shingle Jaccard at 0.75 using
bottom-512 sketches. This can miss related studies and reject unrelated ones.
Before fitting, review family relationships and amendments. If leakage is found,
remove the family or keep it together and version the plan before scoring.

## What the split means

- The 10 pilot studies already influenced rules. They are training-only.
- Lock 20 fresh studies for a single final paired comparison. Pick across
  buckets using a stable hash order. Never select settings on this set.
- Assign the other 70 across five folds, balancing discovery buckets.
  Each fold has 66 training and 14 validation IDs. Every page, chunk and
  augmentation inherits its parent study's assignment.
- Step 8 only suggests PDF passages from the requested fold's training IDs.
  Results are neither approved answers nor complete protocol annotations.
  Never concatenate different training fold files. Keep scripts 3–6, registry
  hints and model predictions away from independent reference annotation.

## Before training

Freeze field definitions, normalization, unknown vs not applicable, and
matching rules for lists and spans. Obtain independently checked references
from full PDFs for evaluation, including page evidence and missing fields.
Review a sample twice and reconcile disagreements. Do not mark a retrieval
miss as a missing answer. Document silver-label precision on a reviewed
training subset and distinguish unreviewed from unknown. Count labelled
studies separately from passages. Freeze study IDs before augmentation.

## Experiment (planned)

1. Start with a tiny overfit smoke test on training data. Measure GPU memory
   and seconds per step before committing to the five-fold budget.
2. Score the unchanged pretrained model. For each candidate configuration
   initialize new LoRA weights on the same frozen base in each fold.
   Fit only training examples, masking prompt tokens from the loss.
   Keep retrieval, token budget, decoding and JSON schema identical at evaluation.
   Rebuild any learned retriever or few-shot bank from training data only.
3. Compare pooled out-of-fold field macro F1 with per-field precision, recall,
   F1 and support. Also report fold spread, JSON validity, completeness,
   unsupported claims, missing-value errors and local latency. Track retrieval
   misses separately. Invalid JSON counts as failed extraction. Never drop it.
4. Select configuration on development only. Fix the epoch budget from the
   validation runs, then restart from the base and refit on up to 80 development
   studies. If compute is tight, predeclare one fixed fold instead and disclose it.
5. Compare the frozen baseline and final adapter on identical unseen full PDFs.
   Report paired differences with uncertainty by resampling whole studies,
   not chunks. Twenty test studies imply wide uncertainty. Report failures and
   retain the baseline if adaptation degrades the intended outcome.

## Initial run on 23 December 2026

Of 115 candidates screened in sequence, 15 failed length or density rules.
The 100 selected PDFs contain 9,357 pages (287,817,835 bytes).
No family screen triggered among the 100. This does not establish independence.
No model was trained or scored.

Fold 0 candidate coverage out of 66 training protocols:

| Field | With a possible passage |
|---|---:|
| Objective | 63 |
| Inclusion | 57 |
| Exclusion | 61 |
| Primary endpoints | 52 |
| Secondary endpoints | 46 |
| Planned sample size | 38 |
| Target population | 51 |
| Title | 38 |
| Phase | 47 |
| Design | 59 |
| Indication | 58 |
| Therapeutic area | 5 |
| Duration | 49 |

These values depend on text extraction and can include false positives.
Resolve whether therapeutic area should be explicit or mapped via a documented
taxonomy before annotation. Count this separately from explicit extraction.
