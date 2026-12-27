# T005-03 · Supplementary exact excerpt F1

Step 17 with --score also writes excerpt-metrics.json beside metrics.json.
Use the same frozen key and predictions. No new generation is needed.

For inclusion criteria, exclusion criteria and primary and secondary endpoints,
compare validated excerpts within each study and field. Ignore case, whitespace
differences and list order. Match each occurrence once. Extra excerpts count as
false positives and missing ones as false negatives. Failed outputs miss every
known excerpt. Correct abstentions add no matches. Undefined ratios are null.
Pool counts before computing micro F1. The original strict score stays primary.

An excerpt can contain multiple criteria or part of one criterion. Changed
operators and different excerpt boundaries fail exact matching. This measures
text recovery and cannot establish clinical equivalence.

## Retrospective diagnostic on the frozen ten-study benchmark

| Model | Matched | Extra | Missed | Micro F1 |
|---|---:|---:|---:|---:|
| Base | 0 | 0 | 109 | 0% |
| V1 | 2 | 32 | 107 | 2.80% |
| V2 | 1 | 21 | 108 | 1.53% |

These are the original predictions, before multi-page retrieval and chunking.
The metric was added after seeing the original results. Use a fresh independent
evaluation for claims about changes informed by this benchmark.
