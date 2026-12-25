# Reviewing the Synaptix sample edition

Use the sample when reviewing the interface without PostgreSQL, RSS collection or AI credentials. It contains 18 illustrative stories. Answers come from local word matching, so this mode cannot establish whether the live research engine is accurate or fast.

## Start a design review

Use Node.js 24 and run `npm ci` once from the repository root. Start the interface on macOS or Linux with `npm run dev:sample`. Open the loopback address printed by Next.js. Confirm that the masthead says **Sample edition** before testing chat.

| Action | Expected result |
| --- | --- |
| Search for `passkeys` | One cybersecurity story appears. Its preview shows why it matters. |
| Select the article and ask how passkeys work | The answer identifies the sample edition and cites the matching story. |
| Start a fresh chat without a selected story and ask about `quasizygotic` | The assistant explains the limits of the sample and supplies no citation. |
| Save the passkeys story and reload | The story remains under Saved when browser storage is available. |
| Hover over the news wire, then move away | With motion enabled, headlines slow down and return to normal speed. |
| Turn off **Animate headlines** in Appearance | The news wire stays still after a reload. |

## Switch back to the real feed

Stop the sample server with Control+C. Run `bash scripts/run_local.sh` from the configured project directory. Verify that the sample label disappears. Live chat can incur charges. The launcher leaves scheduled RSS collection disabled unless explicitly enabled.

If the sample label persists, check for a manually set `NEXT_PUBLIC_SYNAPTIX_SAMPLE=1` in your shell or local environment files. Remove that override and restart the development server. Production builds always use the live client. A backend outage should show an error.

Sample and live bookmarks have separate storage keys. Appearance preferences are shared when both use the same browser origin. No database changes are needed to switch editions.

## Repeat the automated checks

Run `npm test` from the repository root. The following checks are suitable for development without an API account.

- `node scripts/test_sample.mjs` checks the sample data, combined filters, pagination, citations, missing stories and request cancellation.
- `node scripts/test_edition.mjs` checks five combinations of environment and sample flag. It rejects network activity in sample mode and simulates HTTP 503 errors in live mode.
- The other two suites check chat transport, search privacy and appearance preferences.

Tests use mocked requests. Repeat the visual review on a phone and desktop after layout changes.
