# Round 3 final verification and deployment (Stages 6 and 7)

Code verified: commit `9d2b19e` on `round-3`. No code changed after it.

## Manual testing (Sreeja B, 14 Dec 2026)

All 13 final manual checks passed, including:
- PDF export in Chrome and in Edge;
- mobile layout at 369 px wide;
- the five Stage 5 fixes, as listed in the Stage 6 manual checklist.

The 14 earlier manual tests from Stages 4 and 5 were not repeated.

## Automated checks (14 Dec 2026, on 9d2b19e)

| Check | Result |
| --- | --- |
| Backend pytest | 566 passed |
| Frontend Vitest | 73 passed (9 files) |
| oxlint | clean |
| Production build (vite) | OK |
| Fresh clone of `round-3` following README steps only (Windows) | 566 backend and 73 frontend tests pass, build OK, `/api/health` 200 |
| `pip check` / `npm audit` | no broken requirements / 0 vulnerabilities |
| Secrets in Git | none (only the fake test key in `tests/helpers.py`) |

## Live evaluations

| Target | Gemini (primary) | Groq (fallback) |
| --- | --- | --- |
| Improvement 1: consistency, `evaluate.py --live --repeat 5` | 50/50 runs, 775/775 checks, 100% status agreement, 0 unsupported confirmed (2 runs answered by Groq after Gemini 503s) | covered only through those fallback runs |
| Improvement 2: clarification scenarios | 7/7 | 7/7 (13 Dec) |
| Improvement 3: question relevance (target at least 90%) | 95.3% | 93.8% |
| Improvement 3: duplicate questions (target at most 5%) | 2.3% | **6.2% (8/130), missed** |
| Improvement 3: scope coverage (target 100%) | 100% | **96.7% (58/60), missed** |

The Groq figures come from the full 23-case run on 14 Dec 2026. The two coverage misses were the software-hr features and the "by month end" date in mixed-logo-cards. The evaluation criteria and ground truth were not changed.

## Error handling

- Invalid inputs return 400, 404, 405, 413 and 415 as documented.
- With a rejected Gemini key, Groq answers (200).
- With both keys rejected, the API returns 503 `all_providers_failed` and shows no sample data.
- The app recovers on the next request.
- Known wording issue: that 503 message says "try again in a minute" although `retryable` is false.

## Production deployment (14 Dec 2026)

| Step | Result |
| --- | --- |
| `main` fast-forwarded to `round-3` | `854816c` to `89da383` (docs-only commit on top of `9d2b19e`), normal push, no force |
| Backend (Render, auto-deploy from `main`) | Live about two minutes after the push. `/api/health` 200 with both providers configured and failover on. `POST /api/clarify` with `{}` returns 400 (404 before the deploy). A live analysis showed Round 3 behaviour. The exact deployed commit still needs confirming on Render's Events page. |
| Frontend (Vercel, deployed by Sreeja B from `main` `89da383`) | Ready, Latest and Current Production, on the original domain https://brief-ready-iota.vercel.app/ |
| Production smoke checks (Sreeja B, incognito) | **9/9 passed**: analysis, scope intelligence, interactive clarification, completeness updates, brief and checklist updates, PDF export and empty-input handling |
| Independent user testing | Pending |

## Known limitations (unchanged)

- No API rate limiting: anyone with the URL can use up the free-tier provider quotas.
- Groq misses the duplicate and coverage targets above, and it judges some relative or approximate details differently from Gemini.
- Gemini returns occasional 503 errors at busy times. These are handled by retry and Groq failover, and are not bugs.
- The Render free tier sleeps when idle, so the first request after a pause is slow.
- Edits live only in the open browser tab.
