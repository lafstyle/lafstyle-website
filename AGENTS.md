# LaFS development instructions

- Production: https://lafstyle.jp/ ; source of truth: main. Never reconstruct missing files from chat.
- Start with git status, latest main, open PRs, changed paths and CI summaries. Read only relevant files.
- Preserve approved copy, fonts, layout, mobile behavior and existing functionality unless explicitly tasked.
- Develop on a branch; no production merge, article publication or LINE delivery without explicit owner approval.
- Keep credentials and personal data outside Git; never log tokens, diagnostic IDs or form submissions.
- Tests must never create real bookings, send emails or messages, or mutate customer data. Use mocks for integrations.
- Use targeted checks during editing and full existing regression before release; never equate mocked tests with live integration success.
- Inspect changed UI at desktop/mobile; human review remains required for copy, design and usability. Do not claim unseen screenshots were reviewed.
- Report exact commit, CI run, pass/fail/skipped counts, live verification and outstanding blockers. Do not repeatedly retrieve unchanged successful logs.
- On failure, inspect failing job/step only, fix on branch, rerun. Do not weaken assertions to force a pass.
- No paid services or expanded notification scope without approval.
- Read docs/operations.md for operational entry points and release gates.
