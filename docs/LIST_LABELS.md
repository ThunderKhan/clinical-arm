# T005-04 · First two list items

Run `python scripts/step20_lists.py` after step 19. The local output
`data/expanded/fold-0/v3/list-examples.jsonl` contains 22 AI-selected
partial examples across 16 Fold 0 training studies in the original replay.
The 44 excerpts cover five inclusion lists, seven exclusion lists, two
primary endpoint lists and eight secondary endpoint lists.

The manifest records a study, field, one-based page, SHA-256 of a complete
step 19 passage and two zero-based half-open character ranges within that
passage. The source is the normalized, contact-masked passage. No answers
or offsets are passed to the model. The prompt asks for the first two
listed items only. Outputs are checked by the existing excerpt validator.

These are weak labels. Matching a passage does not verify PDF fidelity,
semantic correctness or list completeness. Full-field labels take precedence.
Only missing or unreviewed slots qualify. Review the local evidence before
promotion. Keep these examples separate from full-list references and
never mark remaining items absent. For V3, split by study before adding
auxiliary examples and exclude all validation IDs from training. Check
token lengths with the actual tokenizer. Compare with and without this
auxiliary task on development studies before adopting it.
