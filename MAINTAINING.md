# Maintaining the hub

## Local build

Use Python 3.12 from the repository root.

```sh
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest discover -s tests -v
python scripts/build_site.py
python -m http.server 3000 --directory dist
```

Open http://localhost:3000/ and /sheet-check/. To refresh link results, run `python scripts/fetch_sheet.py`, then `python scripts/check_links.py`, then rebuild. Commit only the generated link status in data/. The build requires a fresh public sheet. Tests alone use tests/fixtures, the December 2026 CSV snapshots. Refresh those only when changing the tests.

## Data and rendering

- Keep all content edits in the sheet. Keep the hub public, free and read-only. Use static Pages and scheduled Actions. No runtime AI, paid APIs, scheduled AI reviews, email campaigns, newsletters or approval PRs.
- config.yaml holds the sheet ID, tab names, numeric gids, public copy, related links and optional caucus Google Form URL. Google’s gviz export merged some headings and dropped blank rows during testing. fetch_sheet.py uses the gid export to retain physical row numbers. Copy a gid from the tab URL if a tab is replaced. It downloads all seven exports before writing build/raw/.
- parse.py finds the best matching header, skips legends and unchecked placeholders, and keeps unknown dates and invalid addresses visible. It reports missing columns, duplicates, link failures and suggested fixes. SHEET_FIXES.md is an editorial review. The parser matches original fragments by tab so corrected items drop off the report after a rebuild. Use ↵ for a line break. Never invent values or publish a blank fallback.
- To add a field, add its key and exact heading under the tab’s columns in config.yaml. Add a filters entry for a comma-separated filter. To add a tab, create a new key in display order, include sheet, gid and columns with name and url, and add a fixture and tests. Update the editor guide, counts and optional icon in site/directory.js. Keep the internal conferences key for the calendar.
- scripts/build_site.py combines the templates, local font, CSS, escaped JSON and browser script into dist/. The browser compares local calendar days, treats deadlines as open through the listed day and recalculates every minute. Times are displayed as posted. A cell with multiple competing deadlines is flagged for review. The calendar exports each readable meeting and deadline independently as all-day events with an exclusive end date. To subscribe in Google Calendar, use Other calendars → From URL with https://apa-neuromodulation-caucus.github.io/neuromodulation-hub/calendar.ics after publication. Importing a downloaded file gives a snapshot.
- The layout, date handling and calendar follow [Psychiatry Opportunities](https://github.com/Psychiatry-Opportunities/psychiatry-opportunities). Albert Sans is distributed under the [SIL Open Font License](site/OFL.txt).

## Publication and alerts

1. In GitHub Settings → Pages choose **GitHub Actions**. Allow workflows to deploy Pages, manage issues and commit monthly link results to main. Enable Issues. The workflows use the built-in token.
2. Run **Monthly link check** from Actions and then **Publish resource hub**. Verify both runs, the six categories on the deployed URL, the row links and a calendar import. The daily job runs at 09:17 UTC and on pushes to main. The monthly job runs at 05:23 UTC on the first. A commit by the workflow token is picked up on the next build.
3. A failed download or unreadable tab stops publication. Check the shared alert, fix access or headings, then rerun. A successful read closes the alert. The link job tries HEAD then GET, including redirects, and records failures in data/link_status.json. Blocked and inconclusive requests are excluded from the broken count. Review them manually. A clean check closes the issue.

## Caucus handoff

After review, collect one round of changes. Confirm two caucus organization owners, sheet ownership and a caucus-owned suggestion form and response sheet. Set suggest_url once available. Record a 20–30 minute walkthrough of editing, Sheet check and alerts. Daniel can then remove his own access. A custom domain is optional.
