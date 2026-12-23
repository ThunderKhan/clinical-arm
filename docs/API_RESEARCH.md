# ClinicalTrials.gov API v2 - research notes

Research date: **2026-12-23 (UTC)**. All endpoint behavior below was verified
directly against the live API (`https://clinicaltrials.gov/api/v2`) from this
project's scripts; nothing below is copied from unverified blog posts. Where
official documentation pages are cited, the URL is given.

## Base URL and endpoints (verified live)

| Purpose | Endpoint | Status |
|---|---|---|
| Search studies | `GET https://clinicaltrials.gov/api/v2/studies` | verified (HTTP 200) |
| Single study (full record) | `GET https://clinicaltrials.gov/api/v2/studies/{nctId}` | verified (HTTP 200) |
| Search-area definitions | `GET https://clinicaltrials.gov/api/v2/studies/search-areas` | verified (HTTP 200) |
| Bulk download | `GET https://clinicaltrials.gov/api/v2/studies/download` | documented, not used in Task 001 |

**Important pitfall (verified):** the older search path
`/api/v2/studies/search` no longer works - it now collides with the by-id
route and returns HTTP 400 with messages such as
`Invalid prefix in parameter name: query.term` or
`` `pageSize` is unknown parameter ``. Use `GET /api/v2/studies` for search.
`POST /api/v2/studies/search` returns 404; there is no v3.

## Search parameters (verified live)

- `query.term`, `query.cond`, `query.intr`, `query.titles`, `query.spons`,
  `query.locn`, `query.id`, `query.outc`, `query.patient` - Essie free-text
  searches per search area.
- `filter.advanced` - Essie expression with `AREA[<Name>]` syntax, e.g.
  `AREA[Phase]PHASE2 AND AREA[StudyType]INTERVENTIONAL`. Verified valid area
  names in expressions: `Phase`, `StudyType`, `StdAge`, `OverallStatus`,
  `NCTId`. `AREA[DocumentType]...` is **not** a valid area (HTTP 400), and
  `filter.phase` is not a valid parameter (HTTP 400).
- `fields` - **pipe-separated classic-style field names** limiting the
  response, e.g. `fields=NCTId|BriefTitle|Condition|Phase|StudyType|LeadSponsor|OverallStatus|EnrollmentCount|LargeDoc`.
  Verified: `LargeDoc` returns `documentSection.largeDocumentModule` (this is
  how protocol documents can be scanned at scale), `HasResults` returns
  `hasResults`. Invalid names return HTTP 400.
- `pageSize` - verified up to 1000 (documented maximum 1000).
- `pageToken` - pagination token from the previous response
  (`nextPageToken`).
- `countTotal=true` - adds `totalCount` to the response.
- `sort` - e.g. `LastUpdatePostDate:desc` (not needed for Task 001).
- `format` - `json` (default) or `csv`.

The full list of search areas is machine-readable at
`GET /api/v2/studies/search-areas` (bundles -> areas -> `param` names);
the Study bundle exposes params `term, cond, intr, locn, outc, titles, id,
spons, patient`.

## Record structure relevant to the assignment (verified live)

Top level: `protocolSection`, `derivedSection`, `documentSection`,
`resultsSection`, `hasResults`. Key modules used by the mapping:

| Assignment field | Registry source (v2 path) |
|---|---|
| nct_id | `protocolSection.identificationModule.nctId` |
| study_title | `protocolSection.identificationModule.officialTitle` (fallback `briefTitle`) |
| objective | `protocolSection.descriptionModule.briefSummary` (best effort; see docs) |
| indication | `protocolSection.conditionsModule.conditions` |
| phase | `protocolSection.designModule.phases` (e.g. `["PHASE2","PHASE3"]`, `["NA"]`) |
| study_design | `protocolSection.designModule.{studyType, designInfo{allocation, interventionModel, primaryPurpose, maskingInfo{masking, whoMasked}}}` |
| target_patient_population | composed from `protocolSection.eligibilityModule.{sex, minimumAge, maximumAge, healthyVolunteers}` + conditions |
| inclusion/exclusion criteria | `protocolSection.eligibilityModule.eligibilityCriteria` (single text blob; split on "Exclusion Criteria") |
| primary/secondary endpoints | `protocolSection.outcomesModule.{primaryOutcomes, secondaryOutcomes}` (`measure`, `timeFrame`, `description`) |
| estimated_sample_size | `protocolSection.designModule.enrollmentInfo.{count, type}` |
| study_duration | derived from `protocolSection.statusModule.{startDateStruct, primaryCompletionDateStruct, completionDateStruct}` |
| therapeutic_area | derived from `derivedSection.conditionBrowseModule.{meshes, ancestors}` (NLM MeSH browsing) + keyword fallback |

## Protocol documents ("large documents") - verified live

Documents live in `documentSection.largeDocumentModule.largeDocs` of the
full record (returned by the single-study endpoint and by search when the
`LargeDoc` field is requested). Each entry has `typeAbbrev`
(`"Prot"` = study protocol; others include `"SAP"`, `"ICF"`), `label`,
`date`, `uploadDate`, `filename` (e.g. `Prot_000.pdf`) and `size`.

The PDF itself is hosted by ClinicalTrials.gov at:

```
https://clinicaltrials.gov/ProvidedDocs/{last two digits of NCT ID}/{NCT ID}/{filename}
```

Example (verified, HTTP 200, `%PDF-1.7` magic bytes):

```
https://clinicaltrials.gov/ProvidedDocs/28/NCT04368728/Prot_000.pdf
```

No authentication is required. The default search response does **not**
include `documentSection`; request `fields=...|LargeDoc` to scan for it
(this project scans 1000 candidates per diversity bucket that way).

## Politeness / limits

No published rate limits; the API pages ask users to pace requests. This
project pauses 0.5 s between calls and retries with backoff on 429/5xx.
Data is refreshed daily (weekdays).

## Sources consulted

Official (primary):

- ClinicalTrials.gov data and API documentation portal:
  `https://clinicaltrials.gov/data-api/api` (and the pages under
  `https://clinicaltrials.gov/data-guide/` / `https://clinicaltrials.gov/data-api/`).
  These pages are JavaScript-rendered; where the rendered text was not
  retrievable, the behavior was instead verified directly against the live
  API endpoints (stronger evidence anyway - see the "verified live" marks).
- NLM Technical Bulletin, May 2024, "ClinicalTrials.gov API Version 2.0 Now
  Available" - `https://www.nlm.nih.gov/pubs/techbull/ma24/ma24_clinicaltrials_api.html`
  (v2 announcement; classic API retired June 2024; v2 uses OpenAPI 3.0,
  ISO 8601 dates, JSON as primary format).

Third-party corroboration (secondary, read but not blindly trusted):

- `https://heurekaskills.com/clinicaltrials-gov` - independently measured
  notes on the v2 API (2026-10-21), including the search-areas endpoint and
  the retirement of `/api/query/` legacy paths.

## Discovery queries used by this project (exact, reproducible)

Ten diversity buckets, each queried as
`GET /api/v2/studies?query.cond=...&filter.advanced=...&fields=NCTId|BriefTitle|Condition|Phase|StudyType|LeadSponsor|OverallStatus|EnrollmentCount|LargeDoc&pageSize=1000&countTotal=true`:

| bucket | query.cond | filter.advanced |
|---|---|---|
| oncology-phase2 | breast cancer | `AREA[Phase]PHASE2 AND AREA[StudyType]INTERVENTIONAL` |
| vaccine-phase3 | vaccine | `AREA[Phase]PHASE3 AND AREA[StudyType]INTERVENTIONAL` |
| cardiology | heart failure | `AREA[StudyType]INTERVENTIONAL` |
| diabetes-phase4 | type 2 diabetes | `AREA[Phase]PHASE4 AND AREA[StudyType]INTERVENTIONAL` |
| neurology-alzheimer | Alzheimer | `AREA[StudyType]INTERVENTIONAL` |
| psychiatry-depression | depression | `AREA[StudyType]INTERVENTIONAL` |
| respiratory-child-asthma | asthma | `AREA[StdAge]CHILD AND AREA[StudyType]INTERVENTIONAL` |
| oncology-phase1 | cancer | `AREA[Phase]PHASE1 AND AREA[StudyType]INTERVENTIONAL` |
| observational-cohort | cohort | `AREA[StudyType]OBSERVATIONAL` |
| nephrology-ckd | chronic kidney disease | `AREA[StudyType]INTERVENTIONAL` |

The same list is in `scripts/step1_fetch_records.py` (`DISCOVERY_BUCKETS`).
