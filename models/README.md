# Studio adapter

Copy the original Colab export here as `clinical-arm-v3.zip` without extracting it. The outer evaluator bundle contains this archive under `models/`. Docker mounts this directory read-only. Without the archive, Studio launches in preview mode.

Expected SHA-256 for the submitted adapter

```text
7c57de8b3e4b22036bf09264d0d5d78982cebb441b9983d4d12e8b29d2bb402b
```

From the repository root, check the file in PowerShell with `Get-FileHash .\models\clinical-arm-v3.zip -Algorithm SHA256`. If the checksum differs, verify the source of the archive. See [reproduction](../docs/REPRODUCTION.md) for separately trained adapters.
