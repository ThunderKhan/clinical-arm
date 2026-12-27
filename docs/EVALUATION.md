# Independent pilot

Run step 7 first for the 100 original fingerprints. Step 16 replays a separate
10-study lock, one per discovery bucket, selected in cached step 7 round-robin
order after excluding prior local records and PDFs. It checks the PDF hashes
and screens all 100 prior and earlier selected studies using cohort.related.
This is heuristic screening. Prior external exposure cannot be ruled out.
Do not tune on these studies or use them to select a checkpoint.

Run from the project root in the activated environment.

    python scripts/step16_holdout.py
    python scripts/step17_evaluate.py

Open data/expanded/evaluation/review.html locally. Review the full document
without model predictions. Select exact excerpts, one per item. Capture all
criteria and endpoints in their respective lists, including time points.
Use the full official title, stated phase, design, indication, intended
population, primary objective and overall study duration. For enrollment use
the planned study total with supporting context. For therapeutic area choose
the closest supported category and highlight the full title. Use unknown
only after checking the PDF for absent or ambiguous information. Resolve
uncertainty with a second reader. A blank slot blocks export.

Download regularly and reload the latest saved file to resume. Replace
data/expanded/evaluation/references.json with the completed download.
Keep this folder private. Check prompt excerpts for personal information
and permitted use before sending them to Colab.

    python scripts/step17_evaluate.py --freeze

Open Compare.ipynb in a GPU runtime. Upload prompts.json and the original
clinical-arm-adapter.zip and clinical-arm-v2.zip together. The notebook
checks exact file hashes. Keep the reference key local. Save predictions.json.

    python scripts/step17_evaluate.py --score "$env:USERPROFILE\Downloads\predictions.json"

Read metrics.json and audit.json in the evaluation directory. Each model
receives identical expanded prompts and greedy decoding with a 256-token cap.
Report cap hits, hardware and median generation seconds per field, excluding
tokenization, retrieval and model loading. Each field is one exact-set decision
(case and whitespace normalized, order ignored, multiplicity retained).
A wrong accepted value counts as FP and, if an answer exists, FN.
Rejected output cannot earn a correct abstention. Undefined ratios are null.
Overall scores pool decisions. Filled fraction measures accepted output
coverage. JSON validity uses the project parser including duplicate-key rejection.
Manually inspect raw answers and page citations for partial credit, semantic
errors and unsupported claims. Exact quotes alone cannot establish correctness.
Ten studies give exploratory results only. No model scores are supplied yet.

Eight title suggestions were located by an AI assistant reading protocol
pages before inference. These offsets are evaluation annotations only.
Never import them into training, retrieval or prompt generation. A hash
mismatch suppresses a suggestion. Verify the complete title against the
original page before confirming. Report this as AI-assisted review.
Two titles with fragmented text remain pending. Consult the PDFs rather
than treating extraction failures as missing study information.

The second review batch adds 29 proposed excerpts for titles, phase, design,
indication and population. Load your saved JSON before starting. Import fills
only blank slots. Verify scope and completeness before confirming, especially
for fields that may need multiple quotes. Skip questionable suggestions.
Two title excerpts preserve fragmented PDF spacing. Check visually against
page 1. These reference offsets never enter the inference prompts.

The third batch adds 20 suggestions. Numeric totals and therapeutic areas
show the proposed value alongside the source excerpt. Categories are
interpretations of titles. Verify them against the protocol and skip
ambiguous classifications. Confirm enrollment against the whole study.

Batch four adds 19 suggestions. Review each page in the scrollable
proposal before accepting the entire field. Skip incomplete proposals.
For lists crossing pages the reference uses consecutive verbatim blocks
with separate PDF page numbers. Any span mismatch suppresses the whole
proposal. Report truncation separately. Exact list scores are sensitive
to segmentation and the 256-token output limit, so audit partial answers
against the underlying items before interpreting the comparison.

Batch five adds 24 proposed answers. Fragmented PDF text is kept verbatim.
Check against the visual page, especially numbers and phase. INVESTED has
conflicting phase descriptions and no phase suggestion.

    python scripts/step17_evaluate.py --resume path/to/downloaded.json

This rebuilds review.html from the selected partial file, leaving both JSON
files untouched. Download your work again before closing. For final freeze,
place the completed review at references.json as above. Resume needs the
cached baseline tokenizer. reference-limits.json records compact reference
JSON token lengths (without EOS) and the result of replaying each answer
through the existing validator. These are diagnostics, not model metrics.
Alternative wording, segmentation and whitespace can affect length. Some
answers also fail because the prompt lacks text or the count guard rejects
them. Keep all examples in the benchmark. Never use these held-out results
to tune retrieval, generation or scoring.

The final batch proposes 21 fields and gives page-specific guidance for
nine further decisions. Click Next suggestion for proposals and Next pending
for manual decisions. PDF links require the local review.html to stay beside
its pdf directory. Confirm only complete answers. Check fragmented text and
numeric thresholds visually. A failed extraction does not establish that a
field was missing in the protocol. Leave unresolved cases pending.
Use Missing or ambiguous only after confirming the protocol cannot support
one answer under the field definition. Examples include multiple incompatible
enrollment targets and no applicable phase. Report limitations of the
single-integer enrollment and fixed therapeutic area schema separately.
Review notes and span metadata are never used to build prompts.

## PDF transcription and review provenance

The reviewer completed 126 fields before AI-assisted transcription of four
inclusion and exclusion lists on NCT06370715 PDF pages 23–27 and NCT02315066
pages 127–135. The reviewer visually compared those four lists to the PDFs
criterion by criterion and reported no discrepancies. The review did not
include a character-by-character audit. The second protocol includes
separate eligibility lists for parts A and B.

The page hashes and ordered character edits in evaluation-transcriptions.json
apply only to whitespace-normalized reference pages. Processing stops on
changed source text. The model, passage selector and prediction validator
continue to see the original extraction. This is an end-to-end benchmark.
Corrupt text, incomplete retrieval, incompatible count checks and generation
limits can prevent exact matches even for a capable model. Report diagnostics
and model metrics separately. Do not omit affected fields.

The frozen 130-field reference replay flagged 58 fields that failed input
or validation checks. Of 26 compact answers exceeding 256 tokens, 25 were
also among those 58. These counts describe reference replay only. No model
predictions were involved in this check.
