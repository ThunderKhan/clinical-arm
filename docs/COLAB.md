# Fold 0 LoRA pilot

Run python scripts/step13_colab.py after step 9 from the repository root. It reruns the training-only step 11 and creates Clinical_ARM.ipynb and fold0.jsonl under data/expanded/fold-0/colab. Both files stay local until you upload them. Inspect the JSONL before uploading. It contains selected public protocol excerpts and can include residual personal information. Only use Colab if permitted to transfer these inputs. Do not publish the notebook outputs or input file.

Open the notebook in a fresh Colab runtime, select a GPU and run all cells. Select the matching JSONL at the upload prompt. Its digest is embedded in the notebook. Save the downloaded clinical-arm-adapter.zip before disconnecting. If the browser blocks the download, download the ZIP from the runtime file panel. The ZIP contains adapter weights and logs, not the base model.

One epoch uses rank 8 LoRA on attention query and value projections. Only assistant tokens contribute to loss. The input consists of silver field examples, excluding human-approved fields, and is uneven across fields. No validation or test documents participate. Loss is a training diagnostic. This pilot does not test generalization, complete the sample efficiency experiment or implement final deployment. Preserve the original baseline and evaluate separately on fresh independent data.
