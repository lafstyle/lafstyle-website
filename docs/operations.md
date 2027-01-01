# LaFS operations

## Source of truth
- Website: https://lafstyle.jp/ ; GitHub repository: lafstyle/lafstyle-website; production source: main.
- Read AGENTS.md first. Check current main SHA, open PRs, changed paths, CI conclusions; do not assume this document is a live status snapshot.
- GitHub Actions: https://github.com/lafstyle/lafstyle-website/actions
- Cloudflare: https://dash.cloudflare.com/ ; GA4 property 570906319: https://analytics.google.com/ ; Search Console domain lafstyle.jp: https://search.google.com/search-console ; Clarity: https://clarity.microsoft.com/
- External configuration, GAS deployments, Drive files and credentials are not backed up merely by backing up this repository. Inventory and recovery procedures for those systems remain to be verified. Never commit secrets.

## Routine
- Daily: uptime workflow (HTTP GET, expected public URLs, sitemap XML); investigate failed path and timestamp. Not an availability SLA or a check of every integration.
- Weekly: production SEO browser smoke (Tuesday morning JST, scheduler timing not guaranteed); existing site regression remains the release gate. Read run summary first; open failure logs only when needed. Existing GitHub notification preferences apply; confirm delivery separately.
- After merge: verify actual deployed version, run production checks; deployment can lag main. Do not treat a main SHA or a pre-deployment check as proof of live deployment.
- On UI/copy changes: inspect affected screenshots at desktop/mobile in full; automated geometry does not replace visual or editorial review.
- On form, booking, LINE or restricted-content changes: run dedicated mocked tests and authorized isolated integration tests. No real customer actions in automated tests.
- On failure: preserve evidence, identify failing URL/step/commit, reproduce safely, patch on branch and rerun. Revert by reviewed PR if necessary; external state requires separate recovery.
- Publish/merge only with owner approval. LINE publication and delivery have separate explicit approvals.

## SEO measurement
- GA4 custom event parameter service_slug; six slugs strategy, sns, advertising, recruitment, web-line, training. Existing consultation_click, diagnosis_click, booking_click are intent events, not completed conversions.
- Search Console: page, clicks, impressions, CTR, average position. GA4: organic landing sessions, events by service, verified completions separately. Compare complete 28-day windows, do not average CTR or positions across rows unweighted; missing data is not a proven zero. Exclude incomplete dates and avoid duplicate attribution.
- Baseline 2026-12-17 to 2026-12-30: service page impressions 1, clicks 0; SNS only; GA4 organic service landing query returned no rows. Recheck via connected sources rather than treating baseline as current.
- GA4 registration reported by owner; verify the custom dimension and actual received event after deployment. Automated local event capture is not GA4 receipt.
- Automated extraction, scheduled aggregation, conversion reconciliation and Clarity integration require separate implementation and permission verification.

## Minimal task brief
Task / approved scope / target files / current SHA / expected behavior / tests / release approval status.
Use a lightweight model for summaries and routine edits, stronger reasoning for architectural changes, security, complex debugging and substantive editorial review. No dependency on any particular subscription or model.
