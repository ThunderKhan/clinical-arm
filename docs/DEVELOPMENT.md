# Paired V2 and V3 development comparison

After step 21 run python scripts/step22_compare.py. Open Compare_V2_V3.ipynb
from data/expanded/fold-0/v3/compare in a fresh GPU runtime. Upload dev-prompts.json,
clinical-arm-v2.zip and clinical-arm-v3.zip together or in successive upload
dialogs. Inputs are checked by digest. Only prompts and model adapters are needed.
Run python scripts/step22_compare.py --score PATH_TO_DEV_PREDICTIONS_JSON locally.
The separate dev-metrics.json leaves the original benchmark untouched.

The 67 known weak labels across ten internal validation studies were already
used for checkpoint selection. Each original user message must match its
training export exactly. Replaying the original target through the validator
matches 57 excerpts or counts and 9 derived categories. One planned count
cannot be confirmed and remains in the denominator for both models.

Compare overall scores across models. Within each model compare lists with
chunked_lists on the same eight cases (six primary endpoints, one inclusion,
one exclusion, zero secondary). The 37 additional calls use section retrieval
and packing together. Their combined effect includes changes in context and
the number of generation calls. No isolated causal claim about splitting alone.

Only quotes validated against their own chunk are merged. Deduplicate by case
and whitespace within a field. Generation statuses and JSON validity are per
call, including failures. Latency is the median of summed generation seconds
per case, excluding loading, retrieval and tokenization. Exact accuracy counts
correct fields over all known cases. A failed answer misses the reference.
Additional true excerpts absent from weak labels may be counted as errors.
This diagnostic cannot assess abstention or replace fresh independent evaluation.
