# T005-01 · Long sections

Run `python scripts/step18_sections.py` after `python scripts/step14_coverage.py`.
Only Fold 0 training PDFs from the pinned cohort are opened, with fingerprint checks.
The V2 audit supplies comparison labels only. Existing model prompts, evaluation
files and datasets remain unchanged.

The script writes two local files under `data/expanded/fold-0/v3/`.

- `sections.jsonl` stores PDF fingerprints and spans per study and field. Page numbers start at 1. Slice whitespace-normalized page text with zero-based [start, end) offsets before contact masking.
- `report.json` compares expanded V2 inputs with those inputs plus section text. A hit requires every annotated snippet on its specified page, including any continuation. Multi-page means additions on multiple pages for that study and field, possibly from separate sections.

Heading detection uses line breaks, recognizes split section numbers and stops at known boundaries, blank pages or detected contents. Keep at most two sections per field, preferring numbered ones, with at least 50 characters per section and up to five pages each. These heuristic limits can miss short answers or longer lists. Unrecognized headings can include unrelated paragraphs. Added text can partially overlap V2 windows. Do not send the entire result as one prompt.

## Development replay on 66 training studies

| Field | Studies with additions | Multiple pages added | V2 hits | Extended hits |
|---|---:|---:|---:|---:|
| Inclusion | 40 | 31 | 12/13 | 13/13 |
| Exclusion | 47 | 39 | 9/9 | 9/9 |
| Primary endpoints | 29 | 15 | 32/33 | 32/33 |
| Secondary endpoints | 33 | 24 | 3/3 | 3/3 |

Added 674,986 characters across 264 study-field inputs over 1,580,897 V2 characters.
The 58 labeled cases are biased toward evidence already found by V2.
Unreviewed cases are excluded. This measures availability of annotated text only.
It cannot establish complete list recovery, precision or model accuracy.
