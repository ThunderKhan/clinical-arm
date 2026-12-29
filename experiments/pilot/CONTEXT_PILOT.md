# Criterion review pilot

With the original matches inventory and protocol directory in place, run from the repository root in PowerShell. The second directory contains the original review-1, review-screened-1, review-screened-2 and review-fresh-1 JSON exports.

```powershell
python experiments/pilot/context_review.py "D:\Projects\clinical-arm-external" "$HOME\Downloads"
```

Keep evidence-review/context-pilot.json outside Git. It contains decisions, registry text, exact page offsets, up to 600 surrounding characters per side on the same page, and a list of remaining native studies reserved for later evaluation. Preserve the original exports. The reservation applies to this pilot only. Check aliases, document overlap and previous training runs before any downstream split.

The outcome is a reviewer's rejection of an individual match. Accepted snippets cannot stand in for complete eligibility lists. Unsure decisions remain in the file but are excluded from scoring. Both logistic regressions use the same five study-grouped folds and a 0.5 threshold. AP means average precision for the rejection class. Feature design used reviewed errors, so these are exploratory results even with grouped folds. No predictions are written into training labels. This experiment cannot measure Clinical ARM extraction accuracy.
