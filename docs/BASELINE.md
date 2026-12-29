# Original model smoke test

Use Python 3.12 in the project virtual environment.

```powershell
python -m pip install torch==2.7.1 --index-url https://download.pytorch.org/whl/cpu
python -m pip install -r requirements-baseline.txt
python scripts/step12_baseline.py --fields study_title objective --max-new-tokens 192
python scripts/step12_baseline.py --offline --all-fields
```

The first invocation fetches pinned Qwen2.5-0.5B-Instruct weights from Hugging Face. Inference uses local CPU float32 and greedy decoding. A small decoder-only instruction model keeps weight memory close to 2 GB and allows later LoRA experiments. Long evidence lists remain challenging. Increase --max-new-tokens for longer answers. --threads defaults to 4.

The default study NCT01736124 is a training study. The CLI rejects other partitions before loading weights. This is a development check only. It reads the PDF directly and uses the same field prompts and retrieval as the batch silver export. It never reads answers. A full run makes 13 separate calls.

Each run replaces the local data/expanded/fold-0/baseline/STUDY.json for that study. Keep raw predictions local. Generation seconds exclude model loading, retrieval and tokenization. A matched response has literal support, but may quote irrelevant or incomplete text. Enrollment must additionally agree with a single candidate count. Inspect the raw text and failure status before interpreting unknowns. Independent baseline and adapter evaluation still require clean unseen studies.

## Windows checkpoint access violation

If Windows exits with 0xC0000005 during the checkpoint slice read, try the optional buffered loader with the previously downloaded checkpoint.

```powershell
python -X faulthandler -u scripts/step12_baseline.py --offline --buffered --fields study_title --threads 2 --max-new-tokens 64
```

This verifies the pinned checkpoint digest, reads safetensors from bytes and passes the state dictionary directly to Transformers. Allow several GB of free RAM for temporary copies and inference. BF16 reduces resident parameter storage but can be slower on some CPUs and can change predictions. Use the same precision in both comparison arms. This is a workaround for a native crash, not a diagnosis of its root cause.
