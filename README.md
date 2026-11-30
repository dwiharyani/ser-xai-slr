# Explainable AI for Speech Emotion Recognition

**A Systematic Review and Multidimensional Taxonomy**
Dwi Haryani · Hamdi A. Al-Jamimi · Björn W. Schuller

Research companion for the corrected 67-study manuscript and supplementary data, updated 30 November 2026. React, TypeScript and Vite retain the existing forest green, sage, brown and cream design. The six navigation pages, searchable records, filters and downloads remain available. Hosting stays at https://dwiharyani.github.io/ser-xai-slr/.

## Study flow

| Unit | Count |
|---|---:|
| Database/archive screened | 597 |
| Citation-screened, two rounds | 636 |
| Total screened | 1,233 |
| Reports sought | 95 |
| Not retrieved | 6 |
| Full texts assessed | 89 |
| Eligibility exclusions | 18 |
| QA-appraised | 71 |
| QA failures | 3 |
| Passing reports | 68 |
| Distinct included studies | 67 |
| Paired independent coding | 66 |

Companion M-0038 is merged with M-0444 in study-level synthesis. M-0814 is absent from paired independent coding, so agreement uses 66 studies. All 11 figures are preserved as source vector PDFs and PNG renderings. The full manuscript PDF is not published.

## Run and validate

```bash
npm ci
npm run validate
npm run build
npm run dev
```

Node 22.12+ is required. The site builds from committed public JSON with no spreadsheet runtime needed. The existing GitHub Actions workflow validates and deploys on main. See docs/publishing.md.

## Rebuild from the corrected source packages

Extract both corrected ZIPs outside this repository. Workbook reads require openpyxl. Plots require numpy, pandas, matplotlib and seaborn. PDF rasterization requires PyMuPDF. The optional public XLSX exporter requires Node and @oai/artifact-tool.

```bash
python scripts/rebuild_latest.py /path/Final_Included_Excluded_Studies_XAI_SER_Final.xlsx /path/XAI_SER_QA_Fix_Final.xlsx /path/XAI_SER_Screening_597_Full.xlsx
python scripts/build_agreement.py /path/XAI_SER_Inter_Rater_Reliability_66_Studies.xlsx
python scripts/export_public_coder_tables.py /path/XAI_SER_First_Coder_Coding.xlsx /path/XAI_SER_Second_Coder_Fix-HAJ.xlsx
python scripts/publish_figures.py /path/XAI_SER_Manuscript_Source_67_Studies/figures
npm run validate
```

The supplied plotting source is retained in scripts/make_figures_xai_ser.py with config/refnum.json. It can regenerate figures from the final workbook; published vector assets are the exact author-supplied PDFs. Corpus and method-family mappings are taken from that same script.

Historical files already in data/inputs are retained but are not inputs to the current rebuild. The new original workbooks and manuscript are not copied into the public website. Public data omit full abstracts and independent-reviewer free-text notes. The OpenAlex download archives recorded workbook rows for both rounds; no missing titles or abstracts are inferred.

See docs/protocol.md, docs/data-dictionary.md, docs/limitations.md, docs/figure-provenance.md and docs/update-notes.md for definitions, provenance and the two stale first-round source summary rows reconciled in this release.
