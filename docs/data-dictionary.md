# Public data dictionary — 30 November 2026

| File | Unit and coverage |
|---|---|
| screening.json / screening.csv | 1,233 unique screened records, with title if recorded, DOI, route and separate screening/full-text dispositions. |
| screening_source.json | 597 database/archive records. |
| openalex_source.json / openalex_records.csv | 636 citation-screened records across both rounds; 453 lack archived titles. |
| qa.json / qa.csv | 89 assessed reports; 71 have Q1–Q7 scores after eligibility. Six unavailable reports are represented in PRISMA, outside the assessed QA register. |
| eligibility_source.json / eligibility.csv | 89 final eligibility decisions, primary reason codes and evidence locators. |
| studies.json / taxonomy.csv | 67 distinct included studies. D1–D3 are single-label; D4 and named methods are multilabel. |
| synthesis_memberships.json / .csv | Each reported category count and its contributing study IDs. |
| agreement.json / coding_agreement.csv | 14 measures based on 66 paired studies, not the 67-study synthesis. |
| agreement_pairs.json / coding_pairs.csv | Initial D1–D3 codes and match flags for the 66 paired studies. |
| agreement_disagreements.json / coding_disagreements.csv | 56 category-level disagreements; private free-text reviewer comments omitted. |
| prisma_source.json / .csv | Reported selection counts, derivations and source stage labels. The source label “Included reports” at N=67 means distinct studies and is labelled accordingly on the web. |
| search_log.json / .csv | Database queries plus combined citation rounds. Source row 11 retains first-round values; the public citation entry uses current PRISMA and citation records. |
| figures.json | All 11 source vector PDFs and PNG renderings, with source hashes. |
| figure_references.csv | Supplied manuscript reference numbers, titles, DOIs and citation keys for the included and companion reports. |
| provenance.json | Source file hashes, scope and reconciliation notes. |

`speechInformation` distinguishes Acoustic (55), Acoustic and lexical (10), and Lexical (2). These classify the explanation, not the system input: both lexical-only explanations still occur in eligible systems that use audio. `lexical` in summary counts is the union of both lexical-bearing groups (12).

Null means unknown, absent or not applicable, never an inferred negative result. QA values are null for eligibility exclusions. D4, method, corpus and evaluation totals can exceed 67 because they are multilabel. Evaluation categories overlap; the union for “any explanation test” is 10 studies.

Study IDs are stable audit keys, not manuscript citations. Figure 11 uses bracketed reference numbers resolved by figure_references.csv. OpenAlex records without a report-level ID use OA-W… IDs. No full abstracts or third-party full-text papers are redistributed.
