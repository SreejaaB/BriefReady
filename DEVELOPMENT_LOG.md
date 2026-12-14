# BriefReady development log

Records what was actually built in Round 2 and every change from the Round 1 proposal (`BriefReady_Round1.pdf`). Only verified facts go here.

## Changes from the Round 1 proposal

| # | Round 1 proposal | Round 2 decision | Reason | Date |
| --- | --- | --- | --- | --- |
| 1 | Ollama + local LLM for AI analysis (slides 11, 12, 15) | Google Gemini API via the `google-genai` Python SDK | Simplifies public deployment and lets judges use the working product without installing a local model | 2026-12-06 |
| 2 | One AI engine | Gemini primary, Groq (`openai/gpt-oss-120b`) as automatic fallback | Gemini often returned HTTP 503 in live testing, even after 3 retries | 2026-12-07 |
| 4 | Completeness scored over all 10 fixed categories | Categories that do not apply (pages, domain and hosting, payment) are shown as "Not relevant" and not scored | Avoids penalising, for example, a logo project for having no pages | 2026-12-07 |
| 3 | AI writes the completeness breakdown and the brief | Server builds both from the validated requirements | Live testing showed a mobile note under "Domain and hosting" and brief text that did not match the confirmed items | 2026-12-07 |

Consequences of change 1 that later stages must respect:
- Client text is now sent to an external API (Google), so the Round 1 privacy point "Local AI where possible" no longer applies. Keep: no permanent storage, no confidential text in logs, input size limits, treat pasted text as data not instructions.
- The API key must stay on the backend only (never in the frontend bundle or in Git).
- Gemini usage may have free-tier limits or costs; Round 1 said "Software cost ₹0 locally".
- Change 2 means a request may also go to Groq. The privacy notice names both services, and the Groq key has the same rules as the Gemini key.

Setup choices that are not changes to the proposal, recorded for clarity:
- Vite was added as the React build tool (Round 1 named React.js only).
- Flask runs on port 5001 instead of 5000 to avoid the macOS AirPlay conflict.

## Stage log

### Stage 1 – Project setup (2026-12-06)

Done and verified:
- Frontend scaffolded with `create-vite` 9.4.0 (React template): React 19.3, Vite 8.4, Tailwind CSS 4.3 through `@tailwindcss/vite`, oxlint.
- Backend Flask 3.1 app factory with `flask-cors`, `python-dotenv` and `google-genai` installed (Gemini not called yet).
- `GET /api/health` returns status and whether a Gemini key is set, never the key.
- Vite dev server proxies `/api` to Flask on 127.0.0.1:5001.
- Environment templates: `backend/.env.example`, `frontend/.env.example`.
- Root `.gitignore`, README, this log, local Git repository (not pushed).
- Verification: 3 backend tests pass; `npm run build` and `npm run lint` pass; both servers started; health endpoint answered directly and through the Vite proxy; headless Chrome rendered "Backend connected: ok".

Not done in Stage 1 (by design): request input, classification, evidence, validation, brief, checklist, questions, Gemini calls, deployment.

### Stage 2 – Frontend (2026-12-06)

Built the complete BriefReady interface in React and Tailwind, driven by hand-written mock data. No Gemini calls and no backend analysis were added.

Decisions:
- **Mock data is honest.** `src/data/mockAnalysis.js` is written by hand for the built-in sample request only and has `source: 'mock'`. Results show a "Mock data" badge and a "Demonstration data, not AI output" notice, and copied text starts with the same disclaimer. Any other request returns an "analysis engine is not connected yet" error rather than fake results.
- **Data contract.** The mock object's shape (requirements, conflicts, completeness, questions, brief, checklist) is the format the Flask API should return later. Only `services/analysisService.js` needs to change to connect it.
- **Evidence validation in the UI.** Quotes are matched word-for-word (case-sensitive) against the original request, mirroring the planned Python exact-quote rule. Each quote shows "Found in request" or "Not found in request", and the request panel reports how many quotes were verified.
- **Original request is immutable.** The submitted text is stored separately from the input box and from the editable results.
- **Provenance labels.** Brief fields and checklist items show "Mock data" (later "AI-extracted"), "Edited by you" or "Added by you". Edited brief fields can be reverted.
- **Completeness is transparent.** 10 categories; covered = 1, partly covered = 0.5, missing or conflicting = 0. Readiness: 85%+ with no conflicts = "Ready to plan", 60%+ = "Partly ready", otherwise "Needs clarification". The table and formula are shown in the UI.
- **Status never relies on colour alone.** Every status has a text label and icon. Highlights use different underline styles: solid (confirmed), dashed (unclear) and wavy (conflict).
- **Sample request changed from the Round 1 slide.** It is still the bakery example, but longer, with two deliberate contradictions (page count, payment method) so conflict detection can be demonstrated.
- **New dependencies:** `lucide-react` (icons) and `vitest` (dev, unit tests).
- **Privacy wording:** the privacy notice states that requests will be sent to Google's Gemini API once analysis goes live (see change 1).

Components: `layout/` (Header, Intro, Footer), `request/` (RequestInput, loading, empty and error states), `results/` (AnalysisSummary, OriginalRequestPanel, EvidenceQuote, RequirementSection, ConflictsPanel, CompletenessPanel, QuestionsPanel, ProjectBrief, DeliverablesChecklist, ResultsView), `common/` (Button, Badge, SourceBadge, CopyButton, ConfirmDialog, Notice, notices). The Stage 1 backend health check is kept as a small status line in the footer.

Verified results:
- `npm run lint` (oxlint): 0 warnings, 0 errors.
- `npm test` (Vitest): 14 of 14 tests pass. They cover quote matching, overlap handling, completeness scoring, that every mock quote appears in the sample request, input validation, that non-sample requests are refused and the copy text.
- `npm run build`: passes.
- Browser test with Playwright in headless Chrome against the running dev servers: 45 of 45 checks pass. They cover the empty, loading, validation and error states, character count, clear, sample, over-limit, summary counts, evidence highlighting in both directions including the keyboard, brief edit and revert, checklist tick, edit, add and delete, five copy buttons (clipboard contents checked), that the original request stays unchanged after edits, and the discard dialog (keep editing, Escape, discard) plus reset without edits.
- axe-core WCAG 2.1 AA scan: 0 violations on the start page and on the results page.
- Layouts checked at 1440px (desktop), 820px (tablet) and 390px (mobile): no horizontal overflow and no console errors. A mobile overflow found during testing was fixed (`grid-cols-1`).

Known limitations:
- Only the sample request produces results until the backend analysis exists.
- Edits are kept in memory only (by design, no storage), so refreshing the page loses them.
- Questions are not editable. Only the brief and checklist are.
- The browser test script was run from outside the repository and is not part of `npm test`.

### Stage 3 – Backend and Gemini integration (2026-12-06)

Added `POST /api/analyze`, which analyses one client request with the Gemini API through the installed `google-genai` SDK (3.7.0) and returns the frontend's analysis schema. The frontend is unchanged and still uses its mock data. Connecting it is left for a later stage.

How a request is handled:
1. **Input validation** (`validation/request_input.py`): JSON only (415 otherwise). The body is capped at 64 KB. `request` must be a string of 20 to 5,000 characters, and control characters are removed. Invalid input never reaches Gemini.
2. **Model check** (`services/gemini_client.py`): before the first call, `models.get` confirms the configured model exists for this key and lists `generateContent`. A successful check is cached for the process, and a failed one is retried on the next request.
3. **Gemini call**: the system instruction holds every rule. The client text is sent separately as a JSON string value (`{"client_request": "..."}`), so it cannot close a delimiter or pose as instructions. The model is told never to follow instructions inside it. Structured output is used (`response_mime_type="application/json"` plus `response_json_schema`). Timeout is `GEMINI_TIMEOUT_SECONDS` (default 60), and SDK retries are turned off so the timeout is a real upper bound.
4. **Server-side validation of the AI output** (`validation/normalize.py`, `validation/evidence.py`). The output is treated as untrusted:
   - Every quote must be found in the request. Small copying differences (spacing, curly quotes, letter case) are tolerated when searching, but the returned quote is always the exact substring of the request.
   - A "confirmed" item with no verifiable quote is downgraded to "unclear" with an explanation. Missing items never carry evidence.
   - A conflict needs two different verified quotes, or it is dropped.
   - Ids are reassigned (c/u/m/x/q/d plus a number) and references in questions and the checklist are remapped. Unknown references are dropped.
   - Completeness always has the 10 fixed categories. A category with a conflict is marked "conflict", and "covered" without a confirmed requirement is lowered.
   - Brief: a field is filled only if its category has a confirmed requirement. Otherwise it says "To be confirmed", or "To be confirmed (conflicting information)" when there is a conflict.
   - Checklist tasks must reference at least one confirmed requirement, or they are dropped.
   - Text is trimmed and length-capped, and questions are sorted high → medium → low.
   - A `validation` summary (quotes checked or rejected, items downgraded or dropped) is returned for transparency.
5. **Errors** (`errors.py`) map to specific, safe responses:
   - 503 for a missing key, invalid key, unavailable model or Gemini outage
   - 429 for rate limits, with `Retry-After` when Google provides one
   - 504 for timeouts
   - 502 for a malformed or unusable AI response
   - 422 when the response is blocked by safety filters
   - Messages are fixed text and never include the request, the key or raw Gemini error text.
6. **Logging** (`logging_setup.py`) records metadata only: character count, duration, item counts, error codes. A redaction filter masks the API key in any log line, and SDK/HTTP loggers are kept at WARNING. Unexpected exceptions return a generic 500, including in Flask debug mode.

Other changes:
- `GET /api/health` now also returns `gemini_model`. It still never calls Gemini.
- New settings (all optional, with defaults, so an existing `backend/.env` keeps working): `GEMINI_TIMEOUT_SECONDS`, `MIN_REQUEST_CHARS`, `LOG_LEVEL`.
- New `backend/scripts/check_gemini.py` for checking the live connection locally. It never prints the key.
- No new Python dependencies were added. `httpx2` (installed with google-genai) is used only to recognise timeout and network errors.

Verified results (cloud machine, no real API key):
- `python -m pytest`: 66 of 66 tests pass, all with a fake Gemini client. They cover:
  - schema shape, ids, exact quotes, and the prompt (request sent only as JSON data, never in the system instruction)
  - a prompt-injection request staying a plain string, and fabricated quotes being rejected or downgraded
  - near-miss quote correction, conflict dropping, the confirmed-only brief and checklist, completeness consistency, and question sorting and remapping
  - model check caching
  - every input validation case, including exactly 5,000 characters accepted and 5,001 rejected
  - 13 Gemini error cases (invalid key, 403, 429 and Retry-After, 404 on lookup and on generation, 500, 503, 504, bad request, timeout, connection error, unknown error), model without generateContent, retry after a failed model check
  - 7 malformed or blocked response cases, and fenced JSON
  - client created with the timeout and no retries
  - no key or request text in any response or log, including debug-mode crashes
- `pyflakes`: clean.
- Real network check with a fake key: `scripts/check_gemini.py` and `POST /api/analyze` on the running server both reached Google, were rejected, and returned `invalid_api_key` (503). Server logs contained neither the request text nor the key.
- Frontend files are byte-identical to Stage 2.

Not verified, and limitations:
- **No successful live Gemini call has been made**, because the real key exists only on the team laptop. Run `python scripts/check_gemini.py --analyze` there. It is the first test of real output quality and confirms Gemini accepts the response schema.
- The default model `gemini-3.8-flash` came from Google's model list (November 2026). The script confirms availability for your key.
- One analysis is one Gemini request. There is no caching or automatic retry, so free-tier rate limits apply directly.
- The prompt-injection defences reduce risk but cannot guarantee a model never misreads hostile text. The server-side quote checks limit the damage to what the request actually says.
- Quality of classification, questions and brief wording depends on the model and has not been evaluated on real requests yet.
- The Flask development server is for local use only. A production WSGI server is needed for deployment.

### Stage 3.1 – Gemini timeout fix (2026-12-06)

**Problem reported:** on the team laptop, `check_gemini.py --analyze` with `gemini-3.8-flash` timed out at both 60s and 120s. The model check passed, so the key and model were fine.

**Investigation** (this machine has no real key, so no successful live call could be made here):
- **Timeout units are correct.** `HttpOptions.timeout` is in milliseconds. The SDK (`google-genai` 3.7.0, `_api_client.get_timeout_in_seconds`) divides it by 1000 for the HTTP client and also sends it to Google as the `X-Server-Timeout` header in seconds. We passed `seconds * 1000`. A test now checks this conversion.
- **Thinking was at the model default.** Google's thinking documentation lists `gemini-3.8-flash` with thinking **on, default "medium"**, supporting low, medium and high. Stage 3 sent no thinking setting, so every analysis paid for medium reasoning over a long prompt and schema.
- **No output cap.** Stage 3 set no `max_output_tokens`. Developer forum reports describe Flash models with structured output sometimes looping until about 65,000 output tokens, and structured output plus thinking requests sometimes hanging. Either would exceed any reasonable timeout.
- **Large answer.** The schema allowed up to 30 requirements, 10 conflicts, 12 questions and 15 checklist tasks, with no length guidance per field. Output length is the main cost of generation time.
- Conclusion: the likely cause is the combination of default "medium" thinking, an unbounded and verbose structured answer, and no output cap. The new diagnostic script confirms which on the real key.

**Changes:**
- `GEMINI_THINKING_LEVEL` (default `low`) is sent as `thinking_config.thinking_level`. `default` sends nothing. Invalid values are rejected before any call, and a model that refuses the level returns `invalid_model_settings` (503) instead of a generic error.
- `GEMINI_MAX_OUTPUT_TOKENS` (default 8192, covering thinking and answer) caps runaway output. Hitting the cap returns a clear "hit the output limit" error instead of trying to parse cut-off JSON.
- Leaner schema: no descriptions and no item-count constraints (3,172 → 2,633 characters). Questions no longer carry model ids, which the server assigns anyway.
- Tighter prompt (2,850 → 2,214 characters) with explicit size limits: at most 8 confirmed, 6 unclear, 6 missing, 4 conflicts, 8 questions and 8 tasks, titles of 6 words or fewer, one-sentence explanations, quotes of 12 words or fewer. The server caps were lowered to match (24 requirements, 6 conflicts, 12 questions, 12 tasks).
- Token usage (thinking and answer tokens, finish reason, no content) is recorded per call, written to the `analysis ok` log line and shown by `check_gemini.py`.
- New `scripts/diagnose_gemini.py`. It runs a model check, a minimal text request, a small structured JSON request and the full analysis, each streamed so it can separate time to first token (queueing and thinking) from writing time. `--compare` times the full analysis across models (default: gemini-3.8-flash, gemini-3.6-flash, gemini-3.5-flash-lite) and thinking levels, then recommends the fastest working setting. It saves `gemini_diagnostics.json` with timings and counts only, and that file is git-ignored.
- Unchanged: the 60s default timeout, evidence validation, classification rules, privacy and logging rules, and error handling. Failures still return errors and never fall back to mock results. The frontend is unchanged.

**Verified results:** `python -m pytest` passes 79 of 79 tests (66 existing and 13 new). The new tests cover the thinking level being sent, model default, invalid level, model rejecting a level, the output-limit cut-off, lean schema, prompt limits, token usage logging without content, the millisecond conversion, and the diagnostic script (all steps, compare mode, wall limit, unsupported level, no key or text in the report). `pyflakes` is clean. A run against Google with a fake key returned `invalid_api_key` in 0.4s.

**Not yet verified:** real timings. Whether the full analysis now finishes in 15 to 30s on `gemini-3.8-flash` with `low` thinking must be measured on the laptop with `diagnose_gemini.py --compare`. If it is still slow, the script shows whether the delay is before the first token (thinking or queueing) or during writing (output length), and which model and level combination is fastest.

### Stage 3.2 – Live analysis connected to the frontend (2026-12-07)

**Live diagnostic results reported by the team** (laptop, real key, `diagnose_gemini.py --compare`):
- Every `gemini-3.8-flash` configuration failed.
- `gemini-3.6-flash` failed with upstream errors, timeouts or malformed JSON.
- `gemini-3.5-flash-lite` with `minimal` thinking completed the full analysis in **13.6s with 0 rejected quotes**. This is the only successful live analysis so far.
- The next normal analysis with the same setting failed with `upstream_unavailable` after 2.8s. The upstream HTTP status was not captured at the time (see below).

**Changes:**
1. **Default model** is now `gemini-3.5-flash-lite` with `minimal` thinking, set in `app/config.py` and `.env.example`. A local `backend/.env` that still says `gemini-3.8-flash` overrides this and must be edited.
2. **Bounded retries** (`services/analyzer.py`):
   - Up to `GEMINI_MAX_ATTEMPTS` (3) attempts, with exponential back-off (1s, 2s, ±20% jitter).
   - Only temporary failures are retried: Gemini 500/502/503, network errors, timeouts, malformed or empty AI output, and rate limits whose Retry-After is 10s or less (the wait is respected).
   - Permanent failures fail at once: invalid key, unknown model, invalid settings, blocked content, invalid input.
   - Each attempt gets `min(GEMINI_TIMEOUT_SECONDS, time left)` through a per-request SDK timeout. Retries stop when the overall `GEMINI_DEADLINE_SECONDS` (50s) would be passed, and no attempt starts with less than 5s left. SDK-level retries stay off.
3. **Upstream diagnostics without data exposure:**
   - Errors now carry Google's HTTP status, status word and ErrorInfo reason (for example `503 UNAVAILABLE` or `400 INVALID_ARGUMENT API_KEY_INVALID`), or the network exception type (for example `ConnectError`).
   - These appear in logs (`analysis attempt=N failed ... upstream_http=503 upstream_status=UNAVAILABLE`), in the error JSON (`upstream`, `attempts`, `retryable`, `retryAfterSeconds`), in `check_gemini.py`, in `diagnose_gemini.py` and under "Technical details" in the UI.
   - Google's free-text message is never logged or returned. `diagnose_gemini.py --repeat N` repeats the full analysis to measure reliability.
4. **Frontend connected** to `POST /api/analyze` (`services/api.js`, `services/analysisService.js`):
   - Loading state with an elapsed timer and a Cancel button.
   - Error state with a friendly message per error code, Try again (disabled with a countdown during long rate limits) and collapsible technical details.
   - Clear messages for a backend that is down and for a 70s client timeout.
   - The response shape is checked before rendering.
   - The results header shows the model, duration and number of attempts. The evidence panel reports quotes the server removed.
   - Privacy notice and header wording updated for live use.
   - **No mock fallback.** `data/mockAnalysis.js` is now only a unit-test fixture and is not imported by the app.
5. **Editable clarification questions:** edit text and priority, revert, delete, and add your own. Labels show "Edited by you" or "Added by you". Copy uses the edited questions, and edits count towards the discard confirmation.
6. **Tests no longer depend on the local `.env`.** Every setting is pinned in `TestConfig` and patched on `Config` by an autouse fixture, and retry sleeps are stubbed. The Stage 3.1 timeout test failed on the laptop because a local `GEMINI_TIMEOUT_SECONDS=120` leaked into it.
7. **Deployment prep:** `backend/wsgi.py`, `gunicorn` added to `requirements.txt` for Linux hosts only, and `DEPLOYMENT.md`. Nothing has been deployed.

**Verified (cloud machine, fake Gemini client unless stated):**
- Backend `python -m pytest`: **93 of 93 pass**. That includes 2 new diagnostic tests (repeat mode, upstream status recorded) and 11 new retry and deadline tests: recovery from a 503, back-off growth, giving up after 3 attempts with upstream status reported, malformed JSON retried, permanent errors not retried, short rate-limit wait honoured, long rate limit returned with Retry-After, network error type reported, per-attempt timeouts limited by the deadline, and no attempt started too late.
- The suite also passes **with a conflicting `backend/.env`** in place (`GEMINI_TIMEOUT_SECONDS=120`, `GEMINI_THINKING_LEVEL=high`, `GEMINI_MODEL=gemini-3.8-flash`).
- Frontend: `npm test` passes 20 of 20 (7 new live-service tests), `npm run lint` is clean and `npm run build` passes.
- Browser test (Playwright, headless Chrome) against the **real Flask backend with a fake Gemini**: 30 of 30 checks pass.
  - Covered: persistent 503 leading to an error with "tried 3 times" and "HTTP 503 UNAVAILABLE", no results or mock data on failure, the long rate-limit countdown, a transient 503 recovering on attempt 2, loading timer and cancel, live results labelled AI-extracted with the model name, evidence highlighting, question edit, revert, add, delete and copy, brief and checklist editing, the discard dialog, mobile layout at 390px, and the backend-down message.
  - axe-core WCAG 2.1 AA: 0 violations.
- Real network checks with a **fake** key, through gunicorn and `wsgi:app`: health OK, and `/api/analyze` returned `invalid_api_key` with `upstream {"http": 400, "status": "INVALID_ARGUMENT API_KEY_INVALID"}` after 1 attempt (not retried).

**Not verified:**
- **Live Gemini reliability.** One successful live run (13.6s) and one failure (`upstream_unavailable`, 2.8s) is all the evidence there is. Whether retries make `gemini-3.5-flash-lite` reliable enough has to be measured on the laptop (`diagnose_gemini.py --repeat 5`, and real use of the site).
- The upstream HTTP status of the 2.8s failure is unknown. If it repeats, the new technical details will show it. A fast 503 UNAVAILABLE would match Google's "model is experiencing high demand" response described in developer forum reports.
- Output quality on real (non-sample) requests has not been evaluated.

### Stage 3.3 – Groq failover and consistency fixes (2026-12-07)

**Why:** the team reported that Gemini often returned HTTP 503 even after three attempts, while successful live analyses confirmed that the frontend and backend integration works. Live testing also showed a mobile responsiveness note under "Domain and hosting".

**Groq model choice** (checked against Groq's own docs on 2026-12-07):
- `openai/gpt-oss-120b` is a **production** model, listed at about 500 tokens/s, and supports **strict** JSON Schema structured outputs (constrained decoding).
- `openai/gpt-oss-20b` (about 1,000 tokens/s) is the faster alternative with the same support, set through `GROQ_MODEL`.
- Llama 3.x models were retired on 2026-08-16 and Qwen 3.6 on 2026-09-14, so neither was considered. Streaming is not supported with structured outputs, so Groq is called without streaming.

**Changes:**
1. **New Groq provider** (`services/groq_client.py`, official `groq` SDK 1.7.0, pinned):
   - Sends the same system prompt and the same request-as-JSON-data message as Gemini, with `response_format` set to strict `json_schema`.
   - The schema is derived from the shared `ANALYSIS_SCHEMA` by `strict_schema()`, which adds required fields and `additionalProperties: false`. Gemini still receives the shared schema unchanged.
   - Request settings: `reasoning_effort=low`, `include_reasoning=false`, SDK retries off, and a per-attempt timeout.
   - Errors keep only the HTTP status and Groq's error-code token (for example `json_validate_failed` or `rate_limit_exceeded`). Groq's message text is never kept.
2. **Automatic failover** (`services/analyzer.py`, `analyse_with_failover`):
   - Gemini gets `GEMINI_BUDGET_SECONDS` (28s), retries included. If it still fails, the request switches to Groq for the rest of `ANALYSIS_DEADLINE_SECONDS` (50s), with up to 2 attempts and 20s per attempt. Groq therefore always gets at least about 20s.
   - The switch happens on temporary failures (503, timeouts, malformed output, rate limits) and on Gemini being unusable (no key, rejected key, unknown model, long rate limit). A long Gemini rate limit switches immediately, without waiting.
   - It does not happen for invalid input or safety-blocked content.
   - If both fail, the response is `503 all_providers_failed` with each provider's code, upstream status and attempts. No mock or cached result is ever returned.
   - Without `GROQ_API_KEY`, or with `AI_FAILOVER_ENABLED=false`, behaviour is exactly as in Stage 3.2.
3. **Response metadata:** `provider`, `providerLabel`, `model`, `fallbackUsed`, `fallbackReason`, `providerAttempts`, `attempts` and `durationMs`. `/api/health` adds `groq_configured`, `groq_model` and `failover_enabled`, never the keys.
4. **Consistency fixes** (`validation/normalize.py`, applied to both providers):
   - **Completeness** is built from the validated items instead of being taken from the AI. Notes list item titles, for example "Confirmed: Contact page. Unclear: Budget."
   - Mobile/responsive items filed under `technical` ("Domain and hosting") are moved to `design`. The prompt now defines every category, and says that `technical` means domain, hosting, email and servers only.
   - **Brief** lists every confirmed requirement with its verified quote, and nothing else. New fields "Domain and hosting" and "Other confirmed requirements" mean every category has a place.
   - **Questions** must point at an unclear, missing or conflicting item. Any open item without a question gets one (`questionsAdded`).
   - **Checklist** tasks must point at confirmed items. Any confirmed item without a task gets "Deliver: …" (`tasksAdded`).
   - The AI is no longer asked for completeness or brief text, which also shortens its answer.
5. **Frontend:**
   - Results say, for example, "Generated by Groq (openai/gpt-oss-120b) in 9.4s after 4 attempts · fallback used". An amber note explains why Gemini was skipped.
   - The copied full result includes the same line.
   - Errors name the provider that failed. "Both AI services failed" lists each provider under Technical details.
   - The footer shows whether the Groq fallback is on.
   - The privacy notice names Google Gemini and Groq.
6. **Diagnostics:** `scripts/diagnose_providers.py` tests each provider on its own (single attempt, `--repeat N`). It also runs a forced failover, where Gemini is made to fail without any request being sent and Groq must take over and pass validation. `--end-to-end` runs the website's real path. Output is timings, codes and counts only, saved to `provider_diagnostics.json` (git-ignored).
7. Docs: README, DEPLOYMENT, `.env.example` and `APPLYING_STAGE3_3.md` (Windows update steps).

**Verified on the cloud machine, with mocked AI providers (not live APIs):**
- Backend `python -m pytest`: **150 of 150 pass**, up from 93. New tests cover:
  - Gemini succeeding without fallback, Gemini failing and Groq succeeding, and both failing gracefully with no result fields.
  - The switch on 429, 504, a rejected key, an unknown model, malformed output and a missing key, and no switch for blocked content or invalid input.
  - Fabricated quotes from either provider being rejected.
  - The strict schema, and Groq error mapping without message text.
  - Deadline arithmetic: a Gemini timeout leaves 20s for Groq, and two slow providers still finish within 50s.
  - Consistency of the brief, completeness, questions and checklist, including the "Domain and hosting" mobile case.
  - The diagnostic script, and keys never appearing in logs or responses.
  - Two tests that run the **real `groq` SDK** against a local mock HTTP transport. They check the exact JSON body sent to `https://api.groq.com/openai/v1/chat/completions` and the parsing of success and 401 responses.
- Frontend: `npm test` passes **26 of 26**, `npm run lint` is clean and `npm run build` passes.
- Browser test (Playwright, headless Chrome) against the **real Flask backend with fake Gemini and fake Groq clients**: **39 of 39 checks pass**, with 0 axe-core WCAG 2.1 AA violations.
  - Covered: both providers failing with per-provider details, both rate-limited with a countdown, a Gemini outage answered by Groq with the provider line and fallback note, a transient Gemini 503 recovered without fallback, and the provider line on a normal result.
  - Also covered: the "Domain and hosting" row without a mobile note, the brief keeping the confirmed contact page and flagging the pages conflict, plus every Stage 3.2 check.

**Not verified:**
- **No live Groq call has been made.** This cloud machine's network proxy blocks `api.groq.com`. The diagnostic, run here with a fake key, correctly reported `APIConnectionError` as `upstream_unavailable`. Whether `openai/gpt-oss-120b` returns a valid analysis for this schema, and how fast, must be measured on the laptop with `python scripts/diagnose_providers.py`.
- Live Gemini reliability is unchanged from Stage 3.2: the team saw some successes and frequent 503s.
- The 50s overall deadline is a design value checked with a simulated clock. Real end-to-end timings have not been measured.

### Stage 4 – Accuracy, consistency and usability (2026-12-07)

**Starting point:** the team verified Stage 3.3 locally (Gemini, Groq and failover working). In live testing, "I need a website for my clothing business. Make it attractive and affordable. I need it as soon as possible." came back with *attractive* and *affordable* as confirmed requirements. The Gemini → Groq architecture is unchanged.

**Changes:**
1. **Classification** (`services/prompt.py`, applied to both providers):
   - "Confirmed" now requires something specific enough to build, price or schedule. Quality wishes, relative budgets and vague timing are always "unclear".
   - The model is told never to add functionality the client did not ask for, to list as "missing" only what this kind of project needs, and to record explicit exclusions as "Not required: …".
   - The prompt grew by about 600 characters, so the prompt-size guard test was raised from 3,000 to 4,000 characters. That is input only; output size is unchanged.
2. **Deterministic checks after the AI** (new `validation/quality.py`, wired into `validation/normalize.py`):
   - Vague confirmed items become unclear, with a reason that names the word ("affordable" with no amount; "as soon as possible" with no date). Hedged amounts and dates ("50k, maybe less", "next month or so") also count as vague.
   - A confirmed item needs a quote that supports it (shared wording or a related concept). Otherwise it becomes unclear and gets a **review** note.
   - Confirmed items whose quote is part of a contradiction leave the confirmed scope.
   - Duplicates are removed.
   - Items about payments, e-commerce, accounts or booking are removed when the request never mentions them.
   - Gaps the client explicitly excluded are removed, and the exclusion appears in a new brief field, **Out of scope**.
   - Missing items that the request seems to mention are flagged for review.
   - **Prompt-injection guard:** sentences that try to instruct the AI are detected. Items, conflicts and the project title built only on them are ignored, and a notice is shown.
   - Every correction is counted in `validation` and listed in the UI.
3. **Completeness:**
   - Still built by the server from the checked items, and now also skips categories that do not apply: pages only for websites, domain and hosting only for websites or apps, and payment only when paying, selling or ordering is mentioned. Skipped categories show as "Not relevant" with "–" points.
   - Readiness labels changed from "Ready to plan" and "Partly ready" to "Mostly complete" and "Partly complete".
   - The score explanation now states the formula and that the score is **not** a guarantee of development readiness.
4. **Questions:**
   - Priority is deterministic, from what the answer affects (scope, cost or timeline is high; implementation is medium; anything else is low), and questions are sorted by scope, then cost, then time.
   - Near-duplicate questions are merged.
   - Missing questions are generated from category templates that quote the client (You said “affordable”. What budget range…). The generic "Can you clarify: X?" wording is gone.
   - Editing, deleting, adding and reprioritising are unchanged.
5. **Brief and checklist:** built from confirmed, in-scope items only. Excluded items appear only under Out of scope and never in the checklist.
6. **Usability:**
   - A sticky **section navigation** bar (Request, Requirements, Conflicts, Completeness, Questions, Brief, Checklist, with counts) that scrolls sideways on phones.
   - **Print or save as PDF** on the brief prints only the brief, edits included, with a draft note. This uses a print-only copy outside the app and `@media print` styles.
   - "Why it is unclear:" labels, "Check this" review notes, a server-corrections list and a prompt-injection notice.
   - Navy and teal styling unchanged. No login and no database.
7. **Evaluation dataset:**
   - `backend/eval/cases.json` has 10 cases with their expected classifications: very vague ×2, detailed ×2, contradictory, non-website, explicit exclusions, ambiguous budget and deadline, prompt injection, and unsupported evidence.
   - `backend/eval/simulated_outputs.json` holds **hand-written** AI outputs containing typical mistakes.
   - `scripts/evaluate.py` checks outputs against the expectations, in simulated mode (default) or `--live` mode. The two are never mixed in one report.

**Verified on the cloud machine, simulated or mocked only:**
- Backend `python -m pytest`: **183 of 183 pass** (150 before). New tests: 29 Stage 4 regression tests, the clothing case included; 4 evaluation tests; and updated consistency tests for the deterministic question priority.
- `python scripts/evaluate.py` (SIMULATED): **156 of 156 checks pass across 10 cases**. This shows that the server corrects the hand-written mistakes. **It is not an accuracy figure for Gemini or Groq.** A test also confirms that the evaluator fails when the "attractive = confirmed" bug is put back.
- Frontend: `npm test` passes **30 of 30**, `npm run lint` is clean and `npm run build` passes.
- Browser test (Playwright, headless Chrome) against the real Flask backend with fake Gemini and Groq: **56 of 56 checks pass**, with 0 axe-core WCAG 2.1 AA violations.
  - Covered: every Stage 3.3 check; the section navigation and jumping; the score disclaimer; print mode showing only the edited brief (A4 PDF generated); the clothing request ending with 1 confirmed and 3 unclear items, no store, payment or login, and payment "Not relevant"; and the injection notice, with the title not taken from injected text.
  - Also covered: the mobile navigation at 390px with no sideways overflow.

**Not verified:**
- **No live evaluation has been run.** The cloud machine cannot reach the AI APIs (Groq is blocked by its proxy, and there is no real Gemini key here). How often the live models now classify correctly is unknown until `python scripts/evaluate.py --live` is run on the laptop.
- The rule-based checks can miss misreadings that share words with their quote, and can flag correct paraphrases. The dataset is small (10 cases).
- The printed PDF was checked in headless Chrome only, not in other browsers' print dialogs.

### Stage 4.1 – Fixes from the first live evaluation (2026-12-07)

**Live evaluation reported by the team** (laptop, real keys, `python scripts/evaluate.py --live`, Stage 4 code):
- **154 of 156 checks passed across 10 cases, with 0 failed analyses.** This is the first live accuracy measurement. The per-case provider split (Gemini or Groq) was not reported here, and the figure covers this 10-case dataset only.
- Failed: `non-website-logo` → `confirmed: three options`.
- Failed: `unsupported-restaurant` → `fabricated quotes rejected`.

**Investigation** (the Stage 4 report did not save item details, so the live output itself was not available; the causes below were reproduced on the cloud machine):
1. **`confirmed: three options` was a genuine analysis defect in BriefReady's server check, not in the evaluation.**
   - The evidence-support rule in `validation/quality.py` ignored single digits, so "**3** logo concepts" lost the word that matched "**three** options".
   - It also did not treat options, concepts and variations as the same idea.
   - A correctly quoted, correctly confirmed item with a paraphrased title ("3 logo concepts", "Multiple logo concepts", "3 logo variations") was therefore downgraded to Unclear as "unsupported". This reproduced in 2 of 5 title wordings tried, in every category.
   - In `eval_results.json` this shows as `"unsupportedDowngraded": 1` for that case.
2. **`fabricated quotes rejected` was an evaluation logic issue.**
   - The check required at least one quote to be rejected. That only makes sense for the hand-written simulated output, which contains invented quotes on purpose.
   - In live mode it fails whenever the real model quotes correctly, which is the desired behaviour. It was measuring the model's mistakes rather than BriefReady's handling of them.

**Changes:**
- `validation/quality.py`: digits count as words in the support check, and a concept group links options, concepts, variations, versions, alternatives, choices, drafts, samples and mock-ups. Unsupported claims are still rejected, for example "Mobile app", "Live chat support" or "Online store" quoted from "I need a website".
- `eval/cases.json`: the restaurant case's `quotes_rejected_min` moved to `simulated_only`. Simulated mode still enforces it. Live mode reports it as **SKIP (simulated only)** instead of dropping it silently.
  - Live outputs remain bound by the rules that matter there: every quote must be exact, and the restaurant case must not confirm a mobile app, delivery, reservations or payments.
  - No other expectation was changed or removed.
- `eval/simulated_outputs.json`: the logo case now uses a paraphrased title ("3 logo concepts"), like a live model would. The simulated evaluation fails with the Stage 4 rules (155 of 156) and passes with the fix (156 of 156).
- `scripts/evaluate.py`: the report now stores each case's classified items (status, category, title, evidence, reason, review note) and any skipped checks, so future failures can be diagnosed from `eval_results.json`.

**Verified (cloud machine, simulated or mocked):**
- Backend `python -m pytest`: **199 of 199 pass** (183 plus 16 new regression tests):
  - paraphrased titles supported, and unsupported titles still rejected;
  - the logo option item stays confirmed in 4 categories;
  - a correct live-like restaurant output passes in live mode, with the simulated-only check reported as skipped;
  - simulated mode still fails that output;
  - live mode still fails an unsupported "Mobile app";
  - the report includes item details.
- Simulated evaluation: 156 of 156. Frontend: unchanged, and was not re-run for this change.

**Not verified:** the fix has not been run live yet. Expected after `python scripts/evaluate.py --live`: 155 checks plus 1 skipped for the restaurant case, as long as the model behaves as it did in the first run (live outputs vary between runs). Known gap: the support check compares words, not numbers, so "10 product pages" quoted from "a 5-page website" would still count as supported.

### Stage 4.2 – Second live evaluation and pre-deployment fixes (2026-12-07)

**Live evaluation runs on the team laptop** (real keys, `python scripts/evaluate.py --live`). Live outputs vary between runs, and these figures cover this 10-case dataset only:

| Run | Code | Result | Analyses | Failed checks |
|---|---|---|---|---|
| 1 | Stage 4 | 154 of 156 | 10 of 10 succeeded | `non-website-logo` confirmed: three options; `unsupported-restaurant` fabricated quotes rejected |
| 2 | Stage 4.1 | 152 of 155 (98.1%), 1 skipped | 10 of 10 succeeded (all Gemini, gemini-3.5-flash-lite, no fallback) | `detailed-dental` completeness covered: pages; `contradictory-bakery` conflict found: pages; `contradictory-bakery` conflict count 2-2 |

Run 2 confirmed that both run 1 failures were resolved. The team also changed `tests/test_evaluation.py` to read the report with `encoding="utf-8"` (Windows' default code page could not read the ₹ sign). That fix is included in this stage, and the same change was made in `tests/test_stage4_1_live_fixes.py`.

**Investigation of run 2** (from the team's `eval_results.json`, which now includes each case's items):
1. **`detailed-dental` → completeness covered: pages. A genuine server defect.**
   - The model confirmed a pages item titled "Five specific pages" and quoted "Home, Services, About, Team and Contact.". The quote is exact and the item is correct.
   - The support check looks for a shared word or concept. The quote never says "page", so the item was downgraded to Unclear (`unsupportedDowngraded: 1`), and the pages category showed as Partly covered.
   - The same downgrade happened in `mostly-detailed-landscaping` ("Four site pages" quoting "Home, Services, Gallery and Contact"). No check failed there, but the user would have seen a wrong "Check this" note.
2. **`contradictory-bakery` → pages conflict and conflict count. A model miss, not a validation or evaluation defect.**
   - The request says "around 3 pages" and then asks for separate pages for cakes, breads, cookies, custom cake orders and a blog. The model kept the payment conflict but reported "around 3 pages" only as Unclear, and output no pages conflict. Nothing was dropped by the server (`conflictsDropped: 0`).
   - The expectation is correct and was left unchanged.
   - No deterministic rule was added. Reliably detecting this needs the server to count the pages a sentence asks for and compare that with a stated number. That means parsing free-text lists, which is fragile and would mainly be tuned to this one case. The model handled it correctly in run 1, so this is variation between runs.

**Change** (`validation/quality.py`, one narrow rule): a quote that names at least two common page names (home, about, services, contact, gallery, team, blog, FAQ, menu, pricing and similar) now supports a title about pages, sections or a sitemap. The rule is deliberately narrow:
- it does not apply when the title names its own pages ("Blog pages"), where the normal shared-word rule still decides;
- one page name is not enough;
- titles that are not about pages ("Online store", "Team photos") are not affected.

`eval/simulated_outputs.json`: the dental case now mirrors the live output (a page list as the only quote). With the Stage 4.1 rules the simulated evaluation fails exactly as live did (155 of 156, `completeness covered: pages`). With the fix it passes 156 of 156. No expectation was changed or removed; `eval/cases.json` only gained notes on the two cases.

**Verified (cloud machine, simulated or mocked):** backend `python -m pytest` **208 of 208 pass** (199 plus 9 new tests in `tests/test_stage4_2_page_lists.py`: the live dental and landscaping wordings are supported, the narrow cases above stay unsupported, and the dental item stays confirmed with pages Covered). Simulated evaluation: 156 of 156. Frontend: unchanged.

**Not verified:** the fix has not been run live yet. With the same model behaviour, run 3 would be expected to pass the dental check. The bakery pages conflict depends on the model and may pass or fail between runs.

**Remaining limitations (carried into Stage 5):**
- Conflicts are found by the AI only. The server verifies and keeps them, but does not detect a missed conflict itself, such as a stated page count contradicted by a longer list.
- The support check compares words and concepts, not numbers ("10 product pages" quoted from "a 5-page website" counts as supported).
- Correction rules are word lists and patterns; unusual wording can still be wrongly flagged or slip through, which is why the UI asks for human review.
- Accuracy figures come from 2 live runs over 10 hand-written cases, mostly answered by Gemini. Groq's accuracy on this dataset has not been measured separately.

### Stage 4.3 – UI/UX redesign (2026-12-08)

The person confirmed that Stage 4.2 works on the laptop: 208 backend tests pass, the live evaluation passed 152 of 155 applicable checks with 10 of 10 analyses, and the Gemini-to-Groq failover works. This stage changes the **frontend only**. Backend code, AI prompts, validation, API contracts, evaluation criteria and `.env` are unchanged, and no new dependencies were added.

**Information architecture:**
- The long single page is replaced by a workspace with four tabs: Overview, Requirements, Clarify and Brief.
  - The Requirements tab has its own Confirmed, Unclear, Missing and Conflicts tabs.
  - The Brief tab switches between the brief and the checklist.
- Every section stays mounted, so edits, checklist ticks and unsaved drafts survive switching tabs.
- The original request sits in a sticky side panel on desktop. On phones and tablets it collapses into a panel.
- Evidence navigation works across sections:
  - a highlighted phrase opens the right section and category, then focuses the card;
  - "Show in request" opens the panel (on mobile) and focuses the phrase;
  - related-requirement links on questions open the requirement.
- Home keeps an open analysis, with "Return to analysis". Replacing an analysis that has edits asks first, as New request already did.

**Design system:**
- Deep navy `#0B132B` with teal `#0D9488` and emerald accents, on a soft `#F5F7FA` background. Amber, rose and red mark unclear, missing and conflicting items, always together with an icon and a text label.
- Design tokens (colours, two shadows, fade-in and pop animations) live in `index.css`.
- The font stack is Inter, then the system font. No font download.
- New reusable components: Logo (a document resolving into a check mark), Tooltip, InfoTip, IconAction and InfoDialog.

**Landing:**
- Headline "From vague requests to clear project briefs." with a gradient accent and the suggested supporting text.
- An "Analyse a request" call to action that focuses the request box.
- Three numbered steps, and a static before/after visual labelled "Example".
- No testimonials, counts or accuracy claims.

**Request workspace:**
- Clear heading and helper text, a refined textarea with a character counter, and Use sample request, Clear and Analyse Request with tooltips.
- A visible Ctrl + Enter hint, and a compact preview of the four result sections.
- The privacy notice is one sentence naming Gemini and Groq, plus "Privacy details". It is still shown before submitting.

**Technical detail moved out of the main view:**
- "Generated by Google Gemini (model)…" and the fallback note are now under "Analysis details (for developers)"; the main view says "Analysis complete".
- The footer shows "Service available" or "Service unavailable". The key and fallback status is under "Developer details".
- The "AI-extracted" badge on every item is replaced by one AI-generated notice. Only "Edited" and "Added by you" badges remain.
- Server corrections are a collapsible line in the Overview.
- The evidence line reads "N supporting quotes verified against your request", with an info tip: the quote was found word for word, which does not prove the interpretation is right.
- Errors have plain headings by type (busy, usage limit, can't reach, took too long), a retry or countdown, and sanitised "Technical details". The network error no longer mentions the backend; that hint moved to the technical details.

**Loading:** honest messages that change only with elapsed time ("Analysing your client request…", "Looking for requirements and details that need clarification.", and after 20 s "This is taking a little longer than usual."), with a seconds counter and Cancel. No percentages or invented stages.

**Brief, checklist and questions:**
- The brief is a document: read-only headings, editable text with edit indicators, "Needs confirmation" badges, an Out of scope block, and a note that edits do not change the request, re-run the analysis or update other sections.
- The print view adds BriefReady branding.
- The checklist has round animated checkboxes, a progress bar and "x of y completed".
- Questions are grouped by priority with short hints and "Why ask", related-requirement chips, and Edit and Delete with tooltips (visible labels on phones).

**Accessibility:**
- Tabs use the ARIA tabs pattern with arrow-key support. Dialogs are native `<dialog>` and return focus.
- Tooltips appear on hover and on keyboard focus, and secondary icon actions show text labels on small screens.
- Contrast was checked with axe. Touch targets are at least 44 px for the workspace tabs, and `prefers-reduced-motion` is respected.
- Fixed in this stage: two confirm dialogs shared the same `id`, which gave the wrong dialog its accessible name.

**Removed files:** `results/SectionNav.jsx`, `AnalysisSummary.jsx`, `RequirementSection.jsx` and `ConflictsPanel.jsx` (replaced by the workspace components).

**Verified (cloud machine; the backend used fake Gemini and Groq clients, so no live AI calls):**
- Frontend unit tests (Vitest): **42 of 42 pass**. That is 30 existing plus 12 new in `workspace.test.js`, covering section and category lookup for evidence links, the default category, the attention list, loading messages without percentages, completeness and analysis summaries, and error headings.
- oxlint: clean. Production build (`npm run build`): succeeds. Backend: **208 of 208 pass**, with backend files byte-identical to Stage 4.2.
- Browser checks (Playwright with Chrome, real Flask backend with fake AI clients): **90 of 90 pass**, on two consecutive runs:
  - landing, navigation and dialogs, privacy disclosures, validation;
  - loading and cancel, the both-providers-down error with technical details, the rate-limit countdown, and the fallback result with provider details hidden by default;
  - all four sections, summary-card navigation, cross-section evidence navigation in both directions (desktop and 360 px);
  - question edit, add and delete, copy feedback and clipboard contents including edits, and edits kept across sections;
  - checklist progress, print showing only the edited brief, Home and replace confirmations;
  - no horizontal overflow in every section at 360, 768, 1024 and 1440 px, keyboard tab navigation, tooltips on focus, touch target size, reduced motion;
  - axe (WCAG 2.1 AA) with no serious or critical violations on 5 views, and no console errors.
- The Stage 4 browser script targeted the old single-page layout and was replaced by the Stage 4.3 script.

**Not verified:** the redesign has not been run against the live Gemini or Groq APIs, or in Firefox, Safari or a real phone. On the laptop, run one live analysis and check the print preview in your browser.

### Final pre-deployment quality fix (2026-12-08)

**Why:** the team ran six manual end-to-end tests on Stage 4.3. The UI worked, but the tests exposed functional defects: confirmed requirements wrongly downgraded, a website-shaped brief for a branding job, questions about information already given, and scores that were lowered as a result. The UI design, API shape, prompts, provider failover and evaluation criteria are unchanged.

**Root causes and fixes:**

1. **False "unclear" downgrades: a defect in the evidence-support check (`validation/quality.py`).**
   - *Cause:* the check compared only the AI's **title** with the quote.
     - Generic titles share no words with a concrete quote: "Specific visual styling" for "Use a white background, black text and Arial font.", or "Defined acceptance criteria" and "Project sign-off conditions" for a measurable completion sentence.
     - Colour names and fonts were also not part of the design concept.
     - Reproduced: 5 of 9 title wordings for the two reported quotes were downgraded with Stage 4.3 rules. The exact titles the live model used were not recorded, so this is reproduced with similar wordings, not the live output.
   - *Fix:* a title made only of generic category words is judged by the item's description and by whether the quote is concrete for the category:
     - design: a colour, font or similar;
     - completion criteria: complete, tested, sign-off and similar;
     - budget: an amount; timeline: a date; and so on.
   - Colour, typography and acceptance concept groups were added, and plain colour names count as concrete (no hex code needed). All 9 wordings are now confirmed.
   - *Tightened at the same time:* a number or colour in the title or description that contradicts the quote is now rejected. "10 product pages" from "a 5-page website" was previously accepted (a documented gap); "Blue colour theme" from "white background" is rejected.
   - Subjective wishes still become unclear. "luxurious", "luxury", "stunning", "sophisticated", "vibrant" and "fresh" were added to the vague list.
   - *Mixed statements:* a concrete design statement that also contains a subjective word ("modern with our blue and white brand colours") stays confirmed. A separate Unclear item is added for the subjective word only, unless the AI already listed it. This is counted as `mixedSplit`.
   - *Preferences:* confirmed items quoted with "ideally", "if possible", "preferably", "nice to have" and similar get `"preference": true`. They show a "Preference" label and "(preference)" in the brief and in copies.
   - *Conflicts:* a confirmed item now leaves the scope only when at least half of its quote lies inside a contradictory statement. Before, any overlapping character was enough, so "custom cake orders" next to "around 3 pages" was removed. Items that really are the contradiction ("cash on pickup only") are still taken out, and other confirmed items in the same category stay in the brief next to "To be confirmed (conflicting information)".

2. **Website-shaped brief for non-software projects (`normalize.py`, `quality.py`).**
   - *Cause:* the brief always used the website template, and "features" was always a relevant category. A branding job got "Pages: To be confirmed" and "Confirmed features: To be confirmed".
   - *Fix:* a project type (website, app, software or other) is detected from the request.
     - Features count for software only. Pages count for websites only. Hosting counts for websites, apps and systems.
     - A brief section is left out only when its topic is not relevant **and** nothing (confirmed, unclear, missing or conflicting) belongs to it, so no confirmed item can be dropped. The evaluation's "brief lists every confirmed requirement" check still applies.
     - Non-software projects label the features section "Confirmed deliverables".
     - Single-page requests ("one-page", "landing page") label it "Page sections (single-page website)" and ask which sections are needed.
   - The brief keeps the same `{id, label, value}` shape, so the frontend, copy and print needed no change.

3. **Questions about information already given.**
   - *Cause:* a "missing" item was only flagged when every word of it appeared in the request, so "Completion criteria", "Brand colours" or "Hex colour codes" were still asked after the client had answered them.
   - *Fix:* a missing item is dropped when a confirmed quote in the same category already shares its wording or a narrow concept (colours, fonts, completion criteria, budget amounts). The broad look-and-feel concept is never used for this, so "Logo" is still asked when only colours are known. This is counted as `answeredRemoved` and explained under "BriefReady corrected…".
   - A request with nothing open now gets **zero questions**. The Clarify tab says no questions are needed and still allows adding your own, and "Copy questions" copies "No clarification questions needed."

4. **Completeness.**
   - The formula is unchanged; the score now uses the corrected classifications. Categories that don't apply are not scored (features for non-software jobs, as well as pages, hosting and payment), and confirmed information no longer sits next to a spurious "missing" item.
   - "booking" no longer makes Payment relevant on its own: an appointment booking does not imply taking payments.
   - A fully specified request reaches 100%, and the "not a guarantee" warning stays.

5. **Evaluation results are no longer overwritten.** `scripts/evaluate.py` now writes simulated runs to `eval_results_simulated.json`. A live run writes `eval_results.json`, or a time-stamped file if that already exists. `.gitignore` covers `eval_results*.json`. Criteria and cases are unchanged.

**Verified (cloud machine; mocked or simulated only, no live provider calls):**
- Backend `python -m pytest`: **239 of 239 pass** (208 plus 31 new in `tests/test_final_quality_fix.py`). The new tests cover:
  - explicit styling under 5 headings, a colour contradiction, and a generic title with an unrelated quote;
  - 4 measurable acceptance wordings, and no question when criteria are given;
  - 5 subjective wishes, and a quantity contradiction;
  - a mixed statement and its de-duplication, and a preference;
  - a branding brief and its scoring, a single-page site, and systems and apps keeping features;
  - zero questions with 100%, already-answered colour questions with Logo still asked;
  - confirmed items inside a conflicting category, an edge-overlap item;
  - the no-overwrite rule.
- pyflakes: clean. Simulated evaluation: **156 of 156**, unchanged.
- Frontend: Vitest **44 of 44** (2 new), oxlint clean, production build OK.
- Browser checks (Playwright, real Flask backend with fake AI clients): the Stage 4.3 regression suite passes **90 of 90**. A new suite passes **18 of 18**: a fully specified request (100%, nothing urgent, zero questions handled and copyable, add question still works) and a branding request (no Pages, hosting or payment sections; "Confirmed deliverables"; every deliverable in the brief and the printout; 3 categories not scored).

**Not verified:** none of this has been run against live Gemini or Groq. Live outputs vary, so the six manual scenarios should be re-run on the laptop. The live evaluation should also be re-run (it now writes a new file instead of replacing the old one).

**Remaining limitations:** the rules are word lists and patterns.
- A generic title is trusted when the quote is concrete for its category, so a wrong but generic heading can pass. The exact quote stays visible for review.
- Conflicts are still found by the AI only.
- Project type and relevance come from keywords. A request that never names its medium (for example "design something for our launch") is treated as non-software.

### Final reliability fix (2026-12-08)

Fixes for the defects found in the last round of manual live testing. Validation only: no new AI calls, no prompt or API changes, no new dependencies, and the 50-second analysis deadline is unchanged.

1. **Semantic evidence validation.** "I will provide all photographs and text." was downgraded under "Client-supplied media" and "Client supplies content".
   - *Cause:* the concept groups had no "supplying" or "content and media" group, so paraphrases shared no word or concept with the quote.
   - *Fix:* two concept groups (provide/supply/send/share… and content/media/photographs/images/text/copy…).
   - *Still strict:* a title that names a material the quote lacks ("photos and logo", "videos") is rejected, and so is a title that gives the job to the provider ("Photography service", "Copywriting service included") when the client says they supply it.
2. **Missed requirements: coverage check** (`app/validation/coverage.py`).
   - After the AI's items are validated, the request is split into statements and scanned for budgets, dates and deadlines, exclusions, "I/we will provide…", completion criteria, quantities, colours, preferences and subjective style words.
   - Each statement that no item quotes becomes a candidate with the exact words of the request. It then goes through the normal checks (a hedged budget still becomes unclear) and carries the review note "Added by BriefReady: the AI did not list this statement".
   - Budgets and dates are cut to their own clause ("My budget is ₹15,000", not the whole sentence). Facts such as "we have no logo yet", colour words inside names and "natural" with no style cue are not taken as statements.
   - It never runs on an empty AI answer, which is still an error. It is counted as `coverageAdded`.
3. **Brief from the full item.** Each line now shows the validated description, when it shares wording with the quotes and contradicts none of their numbers, colours or materials, and **every** quote. Clauses stated as wishes ("…, and ideally be printed on recycled paper") become separate preference items. They are listed under a new **Preferences (optional)** brief field and left out of the mandatory line. If a topic's own section is empty, a confirmed statement filed elsewhere is referenced there ("From “Brand identity package”: “Use pastel green and cream colours.”").
4. **Exclusions.**
   - Excluded phrases no longer make a topic relevant. A topic with only excluded items is scored as not relevant ("Excluded by the client: …") and has no brief section, so there is no more "Payment: To be confirmed".
   - Several exclusions in one sentence are all found.
5. **Questions.**
   - A missing item is also removed when a confirmed statement filed under another category answers it. That needs both the category's concrete evidence (an amount, a date, a domain…) and shared wording.
   - A missing item that only names its category ("Budget", "Deadline") is removed when that category has a confirmed item.
   - Questions about excluded topics go with their items. Zero questions remain possible.
6. **Completeness consistency.**
   - A relevant category that nothing was said about used to score 0 with no item and no question. That is how the dental test showed 90% with nothing open.
   - It is now either "covered by" a confirmed statement filed elsewhere, or listed as a missing item with its question (`gapsAdded`).
   - Scores are not inflated. A genuine gap (for example hosting never mentioned) keeps the score below 100% and is visible.
7. **Final consistency validation** (`app/validation/consistency.py`).
   - It checks every confirmed in-scope item: it must be in the brief once, with its evidence, and preferences and exclusions must be in their own fields.
   - Open items must not be in the brief. Every open item has a question, and every question is tied to an open item.
   - The checklist covers in-scope items only. Completeness statuses must match the items.
   - Findings go to `validation.consistencyIssues`. The issues are not logged, because they quote the request; only their count is logged. The frontend shows a warning when there are any.

**Verified (cloud machine; mocked or simulated only, no live provider calls):**
- Backend `python -m pytest`: **301 of 301 pass**.
  - 239 existing tests. Assertions in 4 existing test files were updated for the intended changes: all quotes and descriptions in brief lines, gap items now listed, an excluded topic scored as not relevant with no Payment section, and a second exclusion now found. No check was removed.
  - 62 new tests in `tests/test_reliability_fix.py`:
    - 24 content paraphrase combinations and 5 negative cases;
    - photography and branding recovery;
    - 9 paraphrased coverage statements and 5 must-not-invent cases;
    - no duplicates, and an empty answer stays empty;
    - brief details from every quote, must and wish split, and descriptions that are not backed by the quote;
    - exclusions;
    - questions already answered, and zero questions with 100%;
    - the dental-style 90% case, photography scoring only its real gaps, and "covered by";
    - consistency on all 10 simulated eval outputs and both scenarios, and a test that seeded contradictions are reported.
- pyflakes: clean. Simulated evaluation: **156 of 156**, with criteria and cases unchanged.
- Frontend: Vitest **47 of 47** (3 new), oxlint clean, production build OK.
- Browser (Playwright, real Flask backend, fake AI): Stage 4.3 suite **90 of 90** and final-fix suite **18 of 18**. A new suite of **20 of 20** checks:
  - photography: budget recovered, content still confirmed, review note, no payment question or section, exclusion under Out of scope, payment "Excluded by the client";
  - branding: Preferences section, all details kept, recycled paper only under preferences, copy and print include preferences, subjective wish unclear, no overflow at 360px.

**Not verified:** nothing here has been run against live Gemini or Groq. The scenarios in the tests are written to resemble the reported cases, not copied from the live runs.

**Remaining limitations:**
- The coverage check knows a fixed set of statement types, and a pattern can misread a sentence. Added items are marked for review.
- Who-supplies-what is only checked in clear cases.
- Gap items make missing topics explicit, so requests that say little now show more missing items and questions. This is honest, but longer.

### Round 3 (2026-12-12 to 2026-12-14)

Round 3 added interactive clarification (`POST /api/clarify`), scope-aware questions and stricter consistency checks, then fixed the final bugs found in manual testing. The details and measured results are in:
- `backend/ROUND3_IMPROVEMENT1_REPORT.md` (consistency across repeated runs)
- `backend/ROUND3_IMPROVEMENT2_REPORT.md` (interactive clarification)
- `backend/ROUND3_IMPROVEMENT3_REPORT.md` (scope intelligence)
- `backend/ROUND3_STAGE5_FIXES_REPORT.md` (final bug fixes)
- `backend/ROUND3_FINAL_VERIFICATION.md` (final automated, live and manual verification)

All 13 final manual checks passed on 14 Dec 2026, including PDF export in Chrome and Edge and the mobile layout at 369 px. Groq, the fallback provider, still misses the duplicate-question (6.2%) and coverage (96.7%) targets; Gemini meets all of them. The API has no rate limiting.
