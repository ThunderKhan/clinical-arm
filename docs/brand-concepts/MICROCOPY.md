# Clinical ARM microcopy review

Reference: [Better Microcopy, pinned skill](https://github.com/rileycx/better-microcopy/blob/f9b2acd00367720aee73ebc77cc2619f1fd75f0e/skills/better-microcopy/SKILL.md). Reviewed the actual handlers, state and existing strings; no external skill scripts run.

| Surface | Decision |
| --- | --- |
| Home and sidebar | Keep the established Research overview and navigation labels. Search specifies pipeline names; removal names the pipeline and session. Run and Stop retain their concise labels, with precise action tooltips. |
| File intake and document viewer | Keep real file limits, scoped drop, byte progress, invalid-file reasons, page count, find counts and no-OCR caveats. Distinguish local staging from extraction. |
| Add document and rename | Name the accepted inputs; Rename performs a rename, not a vague save. |
| Models and profile | Preserve exact model names, distinguish original from fine-tuned adapter, and explain local avatar/settings persistence. Save settings names the action. |
| Usage and privacy | Distinguish session-only history, saving, confirmed local save and error. Opt-in mentions file names, extracted values and source excerpts; clearing and disabling specify exactly what is removed and what remains. |
| Configure | Result display names the switches accurately; they do not change inference. Keep single-field CPU guidance and validation limits. |
| Result and code | Keep unreviewed-output caveat, label export as JSON, preserve raw results, and give a concrete next step when unknown fields are hidden. Code tab points to the actual local endpoint and input path. |
| Human review | Keep evidence validation and page warnings; distinguish review JSON from original model output; resume errors name the required same-document export. |
| API reference | Docs describe current real endpoints, local model readiness, field selection, preview limitations, request formats and response/error schemas. No unsupported promises, fabricated example runs or changed API behavior. |

The existing no-auth/local-only boundary, model labels, input limits, API contracts, evidence validation, and clinical cautions are deliberately retained. Full source documents and manual reviews remain session-only.
