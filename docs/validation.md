# Validation of the 67-study release

Run `npm run validate` to check the committed public data without any third-party Python dependencies. It checks record uniqueness; route and PRISMA arithmetic; eligibility before QA; criterion sums and pass gates; study/report reconciliation; category memberships and chart denominators; 66 paired coding records and 14 agreement measures; numeric figure-citation mappings; all 11 figure assets and download links.

During the rebuild, criterion-level scores were cross-checked between the final and standalone QA workbooks. All 14 κ values and observed agreement were independently recalculated from the recorded pairs; bootstrap bounds were retained from the supplied agreement workbook. The public first/second-coder matrices were checked against the aligned D1–D3 pairs. Original workbook files were read only.

`npm run build` performs TypeScript checking and creates the static GitHub Pages build. The Pages workflow validates public JSON then builds from the lockfile; it does not require the private source workbooks or regenerate figures in CI.

All 11 published vector PDFs were checked byte-for-byte against the corrected source package. Every built data file, figure and download was served successfully over local HTTP. A live browser interaction test could not be completed in this environment; post-deployment browser verification remains pending.
