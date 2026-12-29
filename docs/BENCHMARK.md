# Studio regression benchmark

Use the reviewed Step 17 cohort with the original v3 ZIP in models/ and the
pinned Qwen checkpoint already cached by Studio. Run from the repository root
in Windows PowerShell. No running server or new Docker build is needed if the
Studio image and model cache already exist.

```powershell
docker compose run --rm -v "${PWD}:/bench" -w /bench studio python scripts/step24_benchmark.py
```

Add `--check` to verify the adapter, PDFs and reviewed key without inference.
For a separate reviewed file inside the project use `--references /bench/path/to/file.json`.
The script never overwrites the key. It reads only original PDF text during
inference. Manually corrected transcriptions apply only to key validation.

Each of ten studies has 13 scored fields. The registry ID is excluded.
Base disables LoRA. V3 enables it on identical expanded prompts. Studio uses
v3 with section selection, adjusted prompts, guards and source recovery via
the server extraction function. All three use greedy generation and 256 new
tokens per field. No training occurs. This previously inspected cohort measures
regressions. Use unseen protocols for an independent estimate.

Find report.json and 30 study/arm checkpoints under
`data/expanded/evaluation/benchmark/`. Rerun the same command after interruption.
Run one writer at a time. Use a fresh --output directory for changed settings
or dependencies. Checkpoints contain protocol excerpts and stay local.

- Overall and per-field scores use Step 17 exact values, ignoring list order,
  case and whitespace. Wrong answers on known fields count as both FP and FN.
  All returned values count, including rule-based recoveries. Unknown outputs
  on known fields count as misses. Only explicit abstentions on unknown keys
  earn correct_abstentions. List items also have a separate micro score.
- Source rate checks normalized page text and offsets where unambiguous.
  Reference rate additionally requires exact reviewer quotes on the same page
  and field, counting duplicates once per reference occurrence. Other valid
  wording can score zero. Neither rate establishes semantic correctness.
- Unsupported counts the literal unsupported status. Inspect statuses for other
  rejections and answers_without_full_evidence for missing or invalid citations.
- Seconds measure extraction after PDF parsing and model loading. Arms run in
  fixed order. Timings are descriptive and include possible warm-up effects.
