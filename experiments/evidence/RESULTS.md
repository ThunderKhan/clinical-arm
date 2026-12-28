# Clinical ARM v3 | Evidence experiment

The model weights stayed frozen. Reviewed passages are an artificial advantage. These scores describe known answers on a development set and cannot be used as deployment estimates.

| Input | Exact | Wrong | Missed | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- | --- |
| Normal retrieval | 23 | 68 | 100 | 25.3% | 18.7% | 21.5% |
| Reviewed windows | 22 | 56 | 101 | 28.2% | 17.9% | 21.9% |
| Reviewed quotes alone | 29 | 50 | 94 | 36.7% | 23.6% | 28.7% |

Normal retrieval gained 1 and lost 0 exact answers against archived v3. 3 generations reached the limit. The generated count was correct for 2/8 before validation and 1/8 after validation. Exact list excerpts matched 1/109.

Reviewed windows gained 7 and lost 8 exact answers against batched v3. 3 generations reached the limit. The generated count was correct for 6/8 before validation and 0/8 after validation. Exact list excerpts matched 1/109.

Reviewed quotes alone gained 15 and lost 9 exact answers against batched v3. 0 generations reached the limit. The generated count was correct for 8/8 before validation and 0/8 after validation. Exact list excerpts matched 9/109.

## Exact answers by group

Groups overlap. Complete evidence means every reviewed quote occurs on the right page in the original input. It does not assess alternate valid passages.

| Group | Known | Normal | Windows | Quotes |
| --- | --- | --- | --- | --- |
| Fits 256 tokens | 97 | 23 | 22 | 29 |
| Over 256 tokens | 26 | 0 | 0 | 0 |
| Fits, all evidence in normal input | 63 | 22 | 20 | 24 |
| Fits, some evidence missing | 34 | 1 | 2 | 5 |
| No transcription correction needed | 119 | 23 | 22 | 29 |
| List fields | 39 | 0 | 0 | 6 |
| Other fields | 84 | 23 | 22 | 23 |
| List fields that fit | 16 | 0 | 0 | 6 |

## Exact answers by field

| Field | Known | Normal | Windows | Quotes |
| --- | --- | --- | --- | --- |
| study_title | 10 | 5 | 7 | 6 |
| objective | 10 | 1 | 2 | 1 |
| therapeutic_area | 9 | 5 | 1 | 2 |
| indication | 10 | 4 | 4 | 3 |
| phase | 8 | 4 | 4 | 4 |
| study_design | 10 | 0 | 1 | 4 |
| target_patient_population | 10 | 3 | 3 | 2 |
| inclusion_criteria | 10 | 0 | 0 | 0 |
| exclusion_criteria | 10 | 0 | 0 | 0 |
| primary_endpoints | 10 | 0 | 0 | 6 |
| secondary_endpoints | 9 | 0 | 0 | 0 |
| estimated_sample_size | 8 | 1 | 0 | 0 |
| study_duration | 9 | 0 | 0 | 1 |

## Exact answers by protocol

| Study | Known | Normal | Windows | Quotes |
| --- | --- | --- | --- | --- |
| NCT02165761 | 11 | 1 | 4 | 4 |
| NCT02315066 | 13 | 3 | 4 | 2 |
| NCT02605642 | 11 | 0 | 1 | 2 |
| NCT02787044 | 13 | 0 | 0 | 1 |
| NCT02788513 | 13 | 2 | 2 | 2 |
| NCT03482882 | 13 | 5 | 2 | 4 |
| NCT04539938 | 11 | 3 | 3 | 4 |
| NCT04762680 | 12 | 4 | 3 | 3 |
| NCT05755906 | 13 | 0 | 0 | 0 |
| NCT06370715 | 13 | 5 | 3 | 7 |

## Interpretation

Compare windows with normal retrieval to see whether local context around reviewed passages helps. Compare quotes alone with windows to test sensitivity to extra context and known boundaries. Neither comparison proves how much an automatic retriever can recover. For the next experiment, select evidence by item ID and copy from the document, preserving list boundaries, numbers and operators. Audit the count verifier separately before changing it. Keep the seven unknowns for future abstention tests.
