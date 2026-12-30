# Clinical ARM Studio

## Docker Compose

Start Docker Desktop with Linux containers. From the repository root run
`docker compose up --build`. Open http://localhost:3000 after startup.
Press Ctrl+C to stop. Port 3000 is published only on the local loopback interface.
No local Python or Node installation is required.

For inference, place the original Colab ZIP at `models/clinical-arm-v3.zip`
before starting. Leave it out to preview documents without extraction.
An invalid adapter fails startup. The adapter directory is read-only and
excluded from the build. The first inference startup downloads the pinned
Qwen checkpoint (about 1 GB) into the Docker volume. Subsequent launches
reuse that cache. Removing the volume with `docker compose down -v` clears it.
If you add the adapter while preview is running, restart the service and refresh.
The health endpoint reports `ready: false` during preview.

## Native setup

Use Node 22.12+ and the Python environment from [the local API guide](SERVER.md).
From the repository root, build once and launch the local server.

```powershell
npm ci --prefix web
npm run build --prefix web
python scripts/step23_server.py --preview
```

Open http://localhost:3000 and click **Try a sample**. The two-page protocol is
fictional. Its colored sections are printed in the sample PDF. They do not
represent model detections. Preview mode disables Run and returns HTTP 503
for extraction. Stop with Ctrl+C and restart with the original Colab archive
to use local inference.

```powershell
python scripts/step23_server.py --adapter "$env:USERPROFILE\Downloads\clinical-arm-v3.zip"
```

Refresh after switching modes. For frontend development, keep FastAPI running
and use `npm run dev --prefix web` in another terminal. Vite proxies API
requests to the local server. Rebuild and restart to serve changes on port 3000.

## Review a protocol

1. On Home, drop text-based PDF or UTF-8 TXT files onto the file dropper itself,
   or browse for files. Review the local-ready/error rows, then choose **Open pipeline**
   to group the ready files. Staging does not upload files or run extraction.
   Press N to paste text, or use Add document for the open pipeline. Run processes
   the selected document. The sidebar starts contracted; hover over Meridian and
   click to expand it, then use the explicit collapse button on the right of the
   expanded header. Press Ctrl+Shift+S to toggle either state. Press Ctrl+K (or Cmd+K) to open and focus pipeline search.
2. Expand Extraction fields and select Study title for a quick CPU check. Select
   all fields for a complete pass. Compare models runs V3 and the base sequentially.
3. Watch Result for progress. Stop disconnects the stream. The server can stay
   busy until the current field finishes. Display toggles only affect the result view. Study summary shows the supported extracted values as labeled rows and lists with page links when enabled; the original summary and JSON export are unchanged.
4. Select a citation to jump to its page. Highlights cover matching PDF text
   runs when the viewer locates a unique quote on an unrotated page. Layout or
   text extraction differences can prevent highlighting. Verify wording, units
   and operators against the original. Scanned pages require separate OCR.
5. Export JSON before refreshing. The export includes full completed runs,
   even for fields hidden in the view. Usage lists completed runs in this tab.

The workspace is single-user. Uploaded documents and review decisions stay in memory; refreshing or closing clears them. Settings saves your first and last name, resized avatar and default display/model preferences in this browser only. **Save run history on this browser** is off by default. When enabled, completed runs (file name, selected model, time, extracted values and evidence excerpts) are stored locally in IndexedDB and restored in Usage after refresh or restart. No document bytes or review decisions are stored. Saved runs may contain sensitive text; enable this only on a trusted device and clear history before sharing it. Clear run history asks for confirmation; turning off saving removes stored copies but retains the current session list. Removing a pipeline leaves its completed runs in Usage. Export important runs before clearing browser storage. Use authorized, de-identified documents only. Keep the service on
localhost. Model outputs are research suggestions and require human review.

## Studio section checks

The current API labels each run with `pipeline: studio-sections-v7` (see [protocol sections](#protocol-sections)). The initial v3 section checks below are retained and extended by newer rules. Both model variants use the same application checks. Existing offline evaluation and training defaults stay fixed.
When comparing runs, record both the model revision and pipeline version.

Studio preserves PDF line breaks to find headings before normalizing whitespace
for citation offsets. It focuses on recognized design, duration, phase, eligibility
and endpoint sections when the selected text fits 6,000 characters. Otherwise it
uses the existing retrieval windows. For paired fields it rejects quotes traced
to the opposing section during fallback. The parser can miss unrecognized headings,
tables, continuations or long lists. Selection remains bounded to two sections
of up to five pages each.

After exact quote matching, conservative checks look for phase, design and
duration wording, an unambiguous area keyword in the cited text, and omitted
items in straightforward numbered lists. Rejected answers become `unknown` with
a reason in `details` and are omitted from the summary. Unless the source recovery rules below apply, an incomplete list is
withheld as a whole. This can reduce recall. A keyword match alone cannot prove
clinical correctness and a list can still be incomplete.

For a smoke test, rerun all fields on the same document and export JSON. Review
new answers and abstentions separately. Replaying old answers tests filtering,
not new generation or accuracy. Use separate annotated documents for evaluation.

### Source recovery in v2

These Studio-only rules run after model generation and validation, for both
variants. The results are hybrid outputs. Report them separately from model-only
metrics. No model weights or offline evaluation defaults change.

- `source_list` replaces a rejected incomplete eligibility list only for a
  single section with one item per line, consecutive numbering from 1, and
  a recognized next heading on the same page. Verify completeness manually.
- `participant_duration` preserves an explicit per-person qualifier in a
  duration section. It gives participation time. Overall trial length can
  remain unknown. `source_duration` recovers a bare duration under an explicit
  heading. Multiple duration candidates trigger review.
- `population_quote` extends an existing indication excerpt with an immediately
  adjacent qualifying adjective from a population section. This describes the
  participants, without establishing a clinical diagnosis.

Check `details[field].status` and the cited excerpts before using a value.
Rules are deliberately narrow and may miss wrapped text or unusual headings.

## Unreadable PDF characters

Studio replaces each null character in extracted PDF text with a visible replacement
character (�). This keeps page numbers intact and avoids silently joining digits.
Review and Result list affected pages, including pages that already contained �.
The source response and each completed run include optional one-based
`encoding_warning_pages` when needed. Compare uncertain values with the original PDF.
The marker cannot reconstruct missing text. Use external OCR for scans without a
text layer. TXT uploads must be UTF-8 without null characters.

## Protocol sections

Studio exports the pipeline identifier **studio-sections-v7**. It still runs the v3
adapter. The paired model scores in the report predate these application rules.

- The reader keeps page numbers while skipping identified history and contents
  pages for model retrieval. It recognizes a title from cover labels or a
  capitalized study heading and follows numbered objective and endpoint parents.
- Section items can span lines. New items can start on the next page. The
  parser requires a closing heading and declines uncertain lists such as
  numbering gaps, nested bullets or an item split across two pages. Check the
  original lead-in for group restrictions and whether all or any items apply.
- For PDF uploads Studio decodes ≥, ≤, ± and bullets from aligned Symbol or
  SymbolMT spans using the [Adobe encoding](https://www.unicode.org/Public/MAPPINGS/VENDORS/ADOBE/symbol.txt).
  Offsets refer to decoded text. Verify thresholds visually. Unresolved operators
  still block automatic acceptance of the list.
- Phase recovery accepts a label ending in a colon followed by a value on
  the next nonempty line of the same page. Conflicting labels block recovery.
- Therapeutic area and evidence can each be unwrapped from a single-element
  array. The category must still be supported by the quote and vocabulary.
  Pain alone does not determine a specialty.
- A duration taken from a design label describes that label only. The citation
  includes the design sentence. Verify the visit schedule separately.
- One fenced JSON object or one literal string in place of an excerpt array can
  be revalidated. Truncated, duplicate-key and unsupported answers cannot be
  repaired this way. A separate source rule can still supply an answer.

Use the field status and page evidence to distinguish rule-derived results
from direct model matches. The output is a set of suggestions for review.

### Two-protocol check

| v6 input | Pages | Populated | Time |
| --- | ---: | ---: | ---: |
| [NCT01994382](https://cdn.clinicaltrials.gov/large-docs/82/NCT01994382/Prot_000.pdf) | 145 | 11/14 | 547.6 s |
| [NCT03297944](https://cdn.clinicaltrials.gov/large-docs/44/NCT03297944/Prot_SAP_001.pdf) | 7 | 8/14 | 317.9 s |

Both titles ran into adjacent metadata. On the first PDF the exclusions quote on page 16 only introduces the list on page 17. On the second, a title was returned as a secondary endpoint. Screening and completion counts can differ, so neither alone establishes enrollment.

Studio v7 checks cover boundaries, rejects title labels in outcome answers and flags list introductions. Explicit total enrollment labels can supply a count when unambiguous. These rules were developed after inspecting both outputs. Use a fresh sample for independent scoring.

With the existing external audit and context pilot, run `python experiments/pilot/check_studio.py <external-root>` against a rebuilt, idle local Studio. The selection seed stays fixed. Outputs go in `studio-v7-check`. Keep the original v6 exports for comparison.

## API reference

Open `/docs` for the self-hosted [Scalar](https://github.com/scalar/scalar) API reference. It reads the live `/openapi.json` schema, includes local request testing and code samples, and loads its assets from the Studio build. The original Swagger UI remains at `/swagger` (its default upstream assets may require internet access). In preview mode, test `/health` and `/source` using fictional or authorized material; `/extract` returns 503 until a model is loaded. No remote proxy is configured for Scalar. If the frontend has not been built, `/docs` redirects to Swagger.
