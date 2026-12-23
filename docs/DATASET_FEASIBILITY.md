> Historical Task 001 baseline. See README verification audit for updated results.

# Dataset feasibility - ClinicalTrials.gov protocol corpus (Task 001)

Generated: 2026-12-23 (UTC). All numbers below are measured outputs of this
repository's pipeline runs (see `data/`); nothing is estimated by hand.

## 1. Executive summary

Verdict: **feasible**. ClinicalTrials.gov (API v2) provides, for a subset of
trials, both (a) structured registry records that map cleanly onto 10 of the
14 assignment JSON fields and (b) the original sponsor protocol PDF, hosted
for direct public download. In a 10,000-record scan across 10 diversity
buckets, 5.7% of trials had a protocol document; after a PDF usability gate
(text layer + minimum length), 10/10 buckets yielded a full text-based
protocol. Collecting the assessment's 100-500 labelled examples is a matter
of scaling this exact pipeline (a few dozen API pages plus PDF downloads).

Main risks for later tasks (all manageable, none blocking): label noise
(registry metadata can diverge from the protocol text - measured below),
scanned PDFs that would need OCR (excluded by the gate), duplicate/related
study families (leakage - see section 8), and API drift (v2 endpoints changed
once already; behavior re-verified live here).

## 2. Source and access

- Registry records: `GET https://clinicaltrials.gov/api/v2/studies/{nctId}`
  (full JSON record: `protocolSection`, `derivedSection`, `documentSection`).
- Protocol PDFs: sponsor-uploaded "large documents" listed in
  `documentSection.largeDocumentModule.largeDocs` (`typeAbbrev = "Prot"`),
  hosted at
  `https://clinicaltrials.gov/ProvidedDocs/{NN}/{NCT ID}/{filename}`
  - direct download, no authentication. Research notes: `docs/API_RESEARCH.md`.
- Sample saved under `data/records/` (10 JSON) and `data/protocols/ (10 PDFs,
  0.7-12.4 MB each, 31.1 MB total).

## 3. The 10-trial sample (from `data/manifest.json`)

| NCT ID | bucket (query) | lead sponsor | indication(s) | registry phase | study type | PDF pages | extracted chars |
|---|---|---|---|---|---|---|---|
| NCT05070247 | oncology-phase2 | Takeda | pancreatic, HCC, mesothelioma, other solid tumors | Phase 1/2 | interventional | 245 | 571,355 |
| NCT02723773 | vaccine-phase3 | GlaxoSmithKline | herpes zoster | Phase 3 | interventional | 186 | 427,414 |
| NCT03808948 | cardiology | Charite University, Berlin | CHF | N/A | interventional | 70 | 181,260 |
| NCT05433584 | diabetes-phase4 | Eli Lilly | type 2 diabetes | Phase 4 | interventional | 134 | 292,574 |
| NCT03044249 | neurology-alzheimer | Mediti Pharma Inc. | psychosis/agitation in Alzheimer's dementia | Phase 2 | interventional | 69 | 147,844 |
| NCT02959307 | psychiatry-depression | Massachusetts General Hospital | major depressive disorder | N/A | interventional | 45 | 124,146 |
| NCT03560466 | respiratory-child-asthma | Sanofi | asthma (pediatric) | Phase 3 | interventional | 159 | 392,037 |
| NCT02112526 | oncology-phase1 | Acerta Pharma BV | ABC diffuse large B-cell lymphoma | Phase 1 | interventional | 80 | 184,519 |
| NCT03811470 | observational-cohort | Guang Ning | China diabetes registry (multiple diabetes forms) | N/A | observational | 35 | 51,083 |
| NCT05696444 | nephrology-ckd | Medtronic - MITG | bladder/prostate/kidney cancer, pelvic tumors | N/A | interventional | 112 | 192,297 |

Diversity achieved: 10 distinct sponsors, 9 interventional + 1
observational, phases covering 1, 1/2, 2, 3, 4 and N/A, and therapeutic areas
covering oncology (x3), infectious diseases, cardiology, endocrinology (x2),
neurology, psychiatry and respiratory medicine. Note: bucket names are the
*search queries*, not guaranteed properties of the selected trial - e.g. the
"chronic kidney disease" query surfaced a Medtronic robotic-surgery study in
urologic cancers (the query terms match its eligibility/protocol content).

## 4. Protocol availability and PDF quality (measured)

- 10,000 candidate records scanned (10 buckets x first 1000 search hits).
- 571/10,000 (5.7%) had a Protocol-type document. Per bucket: 39, 126, 57,
  49, 77, 38, 66, 44, 18, 57 per 1000 - observational protocols are the
  rarest (18/1000), interventional phase 2/3 in common conditions the
  richest.
- 14 documents evaluated for usability (first candidates per bucket); 4
  rejected with recorded reasons (`data/manifest.json` -> bucket_stats):
  - 1 scanned image PDF without a text layer (66 pages, 130 extractable
    characters) - would need OCR;
  - 3 "protocol synopses"/summaries, too short to be a full protocol
    (1, 4 and 5 pages).
- All 10 accepted protocols are text-based: 35-245 pages, 51,083-571,355
  extracted characters, ~1,450-2,770 chars/page - comfortably within PyMuPDF
  extraction quality needed for later fine-tuning inputs.

Scaling estimate for 100-500 examples: at ~4% usable-protocol yield
(5.7% having documents, ~70% of those passing the gate in this sample),
collecting 100-500 pairs requires scanning roughly 2,500-15,000 records
(3-15 paged search requests) plus 100-500 PDF downloads (~3 MB average ->
0.3-1.5 GB storage). Clearly feasible; downloads dominate wall-clock time.

## 5. Registry-label verification against protocol text (measured)

`data/reports/verification_summary.md` / `verification_report.json` hold the
full detail (per field: status, evidence snippet, page, notes). Aggregate
over 10 trials x 14 fields = 140 findings:

| status | count | meaning |
|---|---|---|
| supported | 94 | clear textual evidence in the protocol |
| partial | 18 | weaker/incomplete textual overlap |
| derived | 20 | label derived by construction (2 fields x 10 trials) |
| not_found | 5 | no evidence found |
| label_unknown | 3 | registry label itself is "not applicable" |

Per field:

| field | outcome across 10 trials |
|---|---|
| study_title | 10 supported (7 by exact full-title match) |
| objective | 10 supported (token coverage vs protocol text) |
| indication | 10 supported |
| inclusion_criteria | 10 supported (registry criteria text appears in protocol) |
| exclusion_criteria | 10 supported |
| primary_endpoints | 10 supported |
| secondary_endpoints | 10 supported |
| estimated_sample_size | 9 supported, 1 not_found |
| target_patient_population | 8 supported, 2 partial |
| nct_id | 7 supported, 3 not_found |
| phase | 7 partial, 3 label_unknown (N/A) |
| study_design | 9 partial, 1 not_found |
| therapeutic_area | 10 derived (MeSH-based mapping) |
| study_duration | 10 derived (registry dates) |

Notable failure cases (exactly the "errors and failure cases" the assessment
asks to document):

1. **nct_id absent from the protocol text (3/10).** The NCT number is
   assigned by the registry and is frequently not printed in the document.
   The model should predict "unknown" for nct_id unless it is printed.
2. **Phase is only partially verifiable (7/10 partial).** Registry phases are
   typically a subset of the phases *mentioned* in the protocol (e.g.
   registry "Phase 1/2" while the text also mentions phase 3 - often
   cross-references to related trials). Lexical checks cannot fully resolve
   the *actual* trial phase; expect label noise here.
3. **3 trials have registry phase N/A** (device/surgical and registry-type
   studies) while their protocol text mentions phases of other trials - the
   model must learn "not applicable" as a valid answer.
4. **estimated_sample_size 1 not_found:** NCT03811470 (diabetes registry,
   target 1,000,000) phrases its enrollment as "million around" (nonstandard
   word order), which the count-regex misses - a concrete verifier (and
   label) weakness.
5. **study_design partial in 9/10:** allocation/model/masking keywords are
   not always stated verbatim (e.g. "Non-Randomized" single-group studies
   rarely write "non-randomized"). Component-level notes are recorded per
   trial.
6. **Scanned-PDF and synopsis rejections** (see section 4) - these are the
   documents the later model will NOT see unless OCR/summary augmentation is
   added.

Verification is partly circular for criteria/endpoints (registry values were
submitted by the sponsor from the same protocol), which is why the high
support rates there are expected; the value of the check is catching drift,
as in items 2-4 above.

## 6. Licensing and access conditions

- **Registry records** (protocolSection, derivedSection, etc.):
  ClinicalTrials.gov is an official U.S. National Library of Medicine /
  NIH database. U.S. federal government works are in the public domain in
  the U.S.; NLM's web policies (`https://www.nlm.nih.gov/web_policies.html`)
  govern reuse. Registry data is factual study information, not personal
  data.
- **Protocol PDFs**: these are sponsor-uploaded documents
  (FDAAA/FDARA "large documents"). They are posted for public access, but
  copyright in the document itself typically remains with the sponsoring
  organization; some contain confidential treatment of sponsor IP.
  Recommended handling (followed here): use for research/evaluation; do not
  redistribute the raw PDF corpus in a public repository - ship the manifest
  + re-download pipeline instead (as this repo does). If the final
  deliverable ever republishes derived training pairs, re-check sponsor
  terms and the ClinicalTrials.gov terms pages first.
- **No patient-identifiable data**: registry records and protocol templates
  contain no real patient-level data, satisfying the assessment's
  confidentiality constraint.

## 7. Limitations

1. **Label noise**: registry fields are post-hoc curated summaries; measured
   divergences include phase subset/superset issues, N/A semantics, and
   enrollment basis differences (target vs actual). For Task 002 evaluation,
   spot-check a human-audited subset rather than trusting registry labels
   blindly.
2. **Two assignment fields are derived approximations** and inject label
   noise if used as-is at scale: `therapeutic_area` (MeSH-category mapping -
   reasonable but debatable at boundaries, e.g. Alzheimer's sits between
   Neurology and Psychiatry in MeSH) and `study_duration` (registry start/
   completion dates, not the protocol's stated treatment-duration).
   `objective` is the registry brief summary, a proxy for the protocol's
   objective section.
3. **Scanned protocols excluded** (OCR out of Task 001 scope) and **protocol
   synopses excluded** (short documents) - both reduce achievable corpus size
   and bias it toward recent, larger-sponsor, results-reporting trials.
4. **Observational studies are rare** in the protocol-document pool
   (18/1000 here) - the 100-500 example dataset will skew interventional.
5. **Lexical verification is heuristic** (token coverage + regexes over
   whitespace-flattened text); page attribution in evidence snippets is
   approximate.
6. **API drift**: the v2 search endpoint path already changed once
   (`/api/v2/studies/search` -> `/api/v2/studies`); the pipeline encodes the
   behavior verified on 2026-12-23 and should be re-verified if a run fails.
7. English-language, US-registry-centric corpus.

## 8. Potential data leakage and planned mitigations

Within this 10-trial sample: 10 distinct sponsors, no duplicates - no
leakage yet. At 100-500 examples the real risks are:

1. **Duplicate records of the same study** (e.g., a trial re-registered
   under a new NCT ID, or sub-studies/extensions of one protocol).
2. **Study families**: basket/platform/umbrella protocols with
   near-identical text across multiple NCT records; same compound +
   indication + sponsor across phase 1/2/3 protocols with heavy boilerplate
   overlap.
3. **Sponsor template boilerplate** (criteria, consent-language style)
   inflating similarity across unrelated trials - style overlap is
   acceptable, content duplication is not.

Planned mitigations for the Task 002 split (assessment: "avoid leakage
between duplicate, related or near-identical studies"):

- **Dedupe**: exact NCT-ID duplicates (none possible by construction), plus
  near-duplicate detection on normalized official titles and on secondary
  protocol IDs (`orgStudyIdInfo.id`, `secondaryIdInfos`) - records sharing a
  sponsor protocol number join the same group.
- **Group-aware split**: cluster by (lead sponsor, compound/intervention
  name, condition bucket); assign whole clusters to train / validation /
  test so no family straddles splits.
- **Family hold-out for the demo protocol**: the "unseen protocol" used for
  the final demo must come from a held-out family, not just a held-out NCT
  ID.
- **Stratification** by phase and study type so rare classes (N/A, phase 1,
  observational) appear in every split.
- **No registry text as model input**: model input is protocol PDF text
  only; registry JSON is used solely to build labels - this is by design and
  not leakage, but the same protocol must never appear with different NCT
  IDs on both sides of a split.

## 9. Blockers and next steps

Blockers: none. Follow-ups for Task 002: scale discovery to 100-500 pairs
with the same gate; implement the group-aware split; decide the
label-curation policy for the two derived fields (therapeutic_area,
study_duration) - either manual audit of a subset or reframing them as
"derived, accept noise"; optionally add OCR (ocrmypdf/tesseract) to recover
scanned protocols and treat synopses as an augmentation tier.

Artifacts backing every number above: `data/manifest.json` (discovery stats,
rejections), `data/reports/download_log.json`,
`data/reports/extraction_quality.json`, `data/reports/verification_report.json`,
`data/reports/verification_summary.md`, `data/pairs/` (10 input-output
pairs).
