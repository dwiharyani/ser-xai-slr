# Publishing the existing GitHub Pages site

This update targets https://github.com/dwiharyani/ser-xai-slr and its existing GitHub Pages site. Commit the changed source, public data and figure assets to main; the existing “Validate and deploy GitHub Pages” workflow validates, builds and deploys them. The workflow has not been replaced and the hosting platform is unchanged.

The workflow runs standard-library Python validation, npm ci, then the Vite/TypeScript build. It deploys dist using the existing github-pages environment. It does not regenerate figures or access the original spreadsheets. Node 22.12+ and Python 3.12 are used in CI.

Vite uses a relative base, so the existing /ser-xai-slr/ path and hash routes continue to work. The accidental #homedengan anchor redirects to the overview. VITE_REPOSITORY_URL sets the GitHub header link. The existing Pages permissions and publishing source remain applicable.

Run npm run validate and npm run build before pushing. If GitHub write credentials are unavailable, the prepared commit or update patch can be applied in an authenticated checkout; preparing local changes alone does not update the public site.
