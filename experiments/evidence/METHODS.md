# Clinical ARM | Reviewed evidence experiment

## Scope

Development diagnostic on ten previously reviewed protocols. The model, LoRA adapter, prompts, validation and decoding limit remain fixed. The experiment asks whether changing only the supplied passages can recover exact answers. It is unsuitable for estimating performance on new studies. No fine-tuning was performed.

## Reproduce

Use the [archived benchmark source](https://github.com/ThunderKhan/clinical-arm/tree/f7e5f5b4f0b5dfd7a99ee7f8bdb53e69c5cb1638) with Python 3.12 and the CPU dependencies described in docs/BENCHMARK.md. Copy scripts/step27_oracle.py and tests/test_oracle.py into the same project folders. The private evaluation key, PDFs, checkpoints and model weights are excluded. Prepare the locked PDFs and produce or reuse the original step24 benchmark directory. Use the original v3 adapter and cached model. Run this command from the project root after adjusting the paths.

```powershell
python scripts/step27_oracle.py --references ".\references-130.json" --adapter ".\models\clinical-arm-v3.zip" --archive ".\data\expanded\evaluation\benchmark" --output ".\data\expanded\evaluation\oracle" --threads 6 --batch 12
```

Use an empty output directory for a new run. Resume only with unchanged software and settings. Local checkpoints contain excerpts. Keep them private. The summary files contain counts and metrics only.

## Design

* Exclude all seven reference unknowns before every comparison. These cases have no reviewed evidence. The test cannot measure abstention. Compare only with the plain v3 arm. Studio adds separate prompts and recovery rules.
* Normal uses the original expanded v3 input. Quotes uses only reviewed evidence strings with page numbers. Context takes those passages plus up to 180 characters on either side, merging overlapping ranges within a page. It uses the first occurrence if the quote repeats. Four fields require previously reviewed transcription corrections.
* Exact quotes reveal boundaries and often the full target. For 106 of 123 known fields the list of quoted strings equals the expected value. Even the context condition uses privileged locations. Changes in length, distractors, ordering, and transcription mean the differences cannot be attributed to retrieval alone.
* Decode on CPU in BF16 with greedy generation, left padding, a 256-token cap, and length-sorted batches of up to 12. Group sizes shrink for long inputs. The runtime gave the same sliding-window attention warning as before. Batched numerical differences can change the outputs. The normal summary checks against the earlier single-example run.
* Match after case and whitespace normalization and sorting list elements. A partially correct list fails the field-level test. Compute excerpt matches separately within each field. The reviewed excerpt can itself contain several criteria. A wrong answer counts as a false positive and a missed reference. A rejected answer counts as a miss.
* Budget categories use the token count of compact reference JSON. They describe the expected format, not an impossibility proof for all equivalent representations. The capped count measures generations reaching the limit without EOS.
* The count validator requires a unique candidate value from the original document and a full candidate snippet inside the supplied passages. Short reviewed quotes can fail that check. The raw count metric tests the integer before validation and does not establish source support.

## Control check

The archived single-example v3 run on the same 123 known fields had 22 correct answers, 67 wrong answers and 20.8% F1. The batched rerun had 23 correct and 68 wrong. The results table uses the latter run for both comparisons. These figures are distinct from the 130-field Studio comparison. All three input types used the same decoding settings, with batch sizes adjusted for input length. No model parameters or production rules changed.
