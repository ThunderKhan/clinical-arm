# Evaluation record

## Paired adapter comparison

**Decision: retain v3.** In the same CPU run, inverse square-root field weighting gave one fewer exact match and no reduction in false positives. The difference is too small to establish superiority across unseen protocols. The candidate did not demonstrate a reason to replace the working adapter.

| Variant | Exact | FP | FN | Precision | Recall | Exact F1 | Median seconds per PDF |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qwen base | 0 | 0 | 123 | undefined | 0% | 0% | 676.4 |
| v3 | 23 | 73 | 100 | 23.96% | 18.70% | 21.00% | 636.0 |
| v4 weighted | 22 | 73 | 101 | 23.16% | 17.89% | 20.18% | 667.0 |

The benchmark scored 13 fields on each of 10 previously inspected PDFs. Of 130 references, 123 had known values. No variant received credit for explicit correct abstention on any of the seven missing references. The base produced no accepted values. V3 populated 96 fields and v4 populated 95. All returned quotes occurred on the cited pages (100/100 and 99/99), but only 21 per adapter exactly matched reference quotes. Text presence cannot establish the correctness of a field.

The aggregate figures come from the completed Step 30 terminal output. The run used CPU BF16 and emitted a sliding-window SDPA compatibility warning. The original frozen v3 run below had 22 exact matches. The cause of the one-match variation is unresolved. Use the paired run for adapter selection. Studio rule replays are separate experiments.

[Training and comparison commands](V4.md) · Candidate ZIP SHA-256
`0c50fb881df0ce988ee2843e10671bdcc68a5701ac7ae785329fae2c1d3c72c5`

### Field-level error analysis

Each field was scored on ten protocols. Known counts exclude missing references. The base returned no accepted answers for any field.

| Field | Known | v3 exact | v4 exact | v3 F1 | v4 F1 |
|---|---:|---:|---:|---:|---:|
| Study title | 10 | 5 | 5 | 55.6% | 52.6% |
| Objective | 10 | 1 | 1 | 10.5% | 11.1% |
| Therapeutic area | 9 | 5 | 4 | 58.8% | 53.3% |
| Indication | 10 | 4 | 4 | 40.0% | 40.0% |
| Phase | 8 | 4 | 4 | 50.0% | 50.0% |
| Study design | 10 | 0 | 0 | 0.0% | 0.0% |
| Target patient population | 10 | 3 | 3 | 31.6% | 31.6% |
| Inclusion criteria | 10 | 0 | 0 | 0.0% | 0.0% |
| Exclusion criteria | 10 | 0 | 0 | 0.0% | 0.0% |
| Primary endpoints | 10 | 0 | 0 | 0.0% | 0.0% |
| Secondary endpoints | 9 | 0 | 0 | 0.0% | 0.0% |
| Estimated sample size | 8 | 1 | 1 | 20.0% | 20.0% |
| Study duration | 9 | 0 | 0 | 0.0% | 0.0% |

Therapeutic area accounts for the net loss of one exact answer. Equal counts elsewhere do not establish identical predictions. Title F1 fell because false positives rose from three to four. Objective F1 rose because false positives fell from eight to seven, with only one correct objective in either run.

Both adapters scored zero exact full-field matches for study design, duration and all four list fields. At the individual excerpt level, v3 matched 0 of 109 reviewed excerpts and v4 matched 1 of 109. Excerpt boundaries may differ, and the aggregate report does not measure semantic equivalence.

Invalid JSON fell from 124 of 130 base responses to 3 for v3 and 4 for v4. A further 2, 1 and 2 respectively failed shape validation. Format compliance improved much more than extraction quality. Reviewers should verify the entire eligibility and endpoint sections even when a citation resolves.

## Earlier frozen benchmark

The benchmark commit is f7e5f5b4f0b5dfd7a99ee7f8bdb53e69c5cb1638.
The first two variants use identical expanded prompts. Studio adds targeted
retrieval, prompts and source checks. All use greedy inference and a 256-token
generation cap. CPU times exclude model loading and PDF parsing. SDPA emitted
a sliding-window warning, so hardware and software changes require retesting.

| Frozen run | Exact | FP | FN | Precision | Recall | F1 | Populated | Median seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Qwen base | 0 | 0 | 123 | undefined | 0% | 0% | 0/130 | 220.3 |
| v3 | 22 | 72 | 101 | 23.4% | 17.9% | 20.3% | 94/130 | 137.1 |
| Studio sections v2 | 21 | 51 | 102 | 29.2% | 17.1% | 21.5% | 72/130 | 132.3 |

Base produced 123 invalid JSON responses and v3 produced four. Studio had
three final invalid JSON statuses. Rule recovery can mask earlier failures.
Six of seven unknown reference values were withheld by Studio, versus two by
v3. None was an explicit model abstention. All 90 Studio excerpts were found
on their source pages. Only 18 exactly matched the reviewed evidence.

The four list fields returned zero exact item matches against 109 reviewed
excerpts. A reviewed excerpt can span multiple criteria. Two Studio lists
match after restoring numbering and joining items. Keep the strict score.
Separately review individual items, preserving negation, units and operators.

## Audit and new source checks

Run step25_audit.py with --folder pointing at the original 30 checkpoints
and the existing Step 17 frozen references and PDFs. Use --references PATH
when the reviewed key lives elsewhere. The evaluation key stays private.
Audit output includes 390 row outcomes, per-row evidence availability and
a replay of new source rules on the prior Studio outputs. It never trains.
Of 123 known fields, 61 lacked at least one complete reference snippet at
the specified page in Studio inputs. Alternate valid passages and handwritten
transcription corrections limit this diagnostic. It is not a causal error count.

Studio sections v3 recovers only unknown fields using unique explicit enrollment
patterns or standalone early-page phase labels. These are review suggestions.
Four additional sample sizes matched in replay, with 25 exact answers, 51 FP,
98 FN and F1 25.1%. No further training or new latency measurement was involved.
These checks were developed on the benchmark. Do not present them as unseen performance.

## Restricted cover check

Run python scripts/step26_cover.py with Step 7 data, the pinned adapter and
a populated native Hugging Face cache. Four reserved studies with legible cover
metadata were selected before inference. The script extracts keys from fixed
cover boundaries and compares eight values with the same normalization. The
model never receives the keys. NCT02259114, NCT02545517 and NCT02588092
matched both fields with v3 and Studio. Both missed the title on NCT02615002.
Only Studio recovered its phase from a document label. Base matched 0/8, v3
6/8 and Studio 7/8. These four studies are now used. No full independent
13-field evaluation of this updated pipeline has been completed.

## Deployment decision

Use human review only. With 50 examples, prioritize representative trials,
negative examples and adjudicated long lists. Reserve untouched study families.
Compare retrieval alone, base and LoRA on identical inputs. Inspect disagreement
and expert correction time alongside precision, recall and exact citations.
Adopt the simplest option that meets agreed quality and latency targets. Reject
a weaker adapter if a simpler approach wins. Keep original predictions, document
fingerprints and reviewer corrections separate. Track failure rates by field
and PDF quality on each change. Do not train automatically on reviewer edits.

## Studio v4 source-check replay

The recorded Step 28 replay on the same 130 fields produced 26 exact matches,
50 false positives and 97 false negatives (26.1% exact F1). This follows the
25.1% sample-size replay. Both reused prior outputs. Neither trained a new
adapter. See the README for the private input requirements.

## Reserved eligibility retrieval

The local run at commit 81f73ee9deec50591ed02b96d6cabcbd497186cd used 189 reserved
studies with native text matches. It checked whether a retrieved passage of
the right field contained the first clean literal PDF occurrence of each
registry criterion at its exact offset. No reviewer judged these matches.
The denominator excludes criteria without a clean native match.

| Field | Same page as heading | With continuation pages | Total |
|---|---:|---:|---:|
| Inclusion | 251 | 313 | 426 |
| Exclusion | 531 | 661 | 809 |
| Combined | 782 | 974 | 1,235 |

Continuation pages added 192 matches (63.3% to 78.9%). Giving each study equal
weight yielded 69.35% coverage. Fifty studies had no covered matches. Of 400
passages, 122 hit a length or page cap. The counts do not establish why a
match was missed. The development result of 62/64 used manually accepted
examples and informed rule design, so the two percentages are not comparable.

Reproduce with the original local matches inventory, protocol PDFs and
context-pilot.json under the external corpus root.

```powershell
python experiments/pilot/reserved_sections.py "D:\Projects\clinical-arm-external"
```

Keep this set out of training. The output measures passage coverage only.
A matching substring can omit a qualifier or belong to a different cohort.
Do not treat these matches as verified labels or report them as model F1.
