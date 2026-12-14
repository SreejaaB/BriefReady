# BriefReady

**Understand First. Build Better.**

BriefReady turns an incomplete client project request into a structured, evidence-based project brief: confirmed, unclear and missing requirements with the original wording as evidence, an editable brief, a deliverables checklist and prioritised clarification questions.

Team Marvel (Sreeja B, Kaavya S) · CodeCrafters India 2026 · Round 3

> **Status: working product (Round 3 build).** Live at https://brief-ready-iota.vercel.app/ (API: https://briefready-1-vjmh.onrender.com/api/health). The frontend sends requests to `POST /api/analyze`, which calls Google Gemini (`gemini-3.5-flash-lite`, minimal thinking) and retries temporary failures. If Gemini still fails, the request switches automatically to Groq (`openai/gpt-oss-120b`) within the same 50-second deadline. Both providers use the same prompt and schema, and every quote is validated on the server. The results show which provider and model answered and whether the fallback was used. If both fail, the user sees an error: the app never falls back to sample data. See `DEPLOYMENT.md` for hosting requirements.
>
> Round 3 added interactive clarification (`POST /api/clarify`: answer the questions and the brief updates), scope-aware questions and consistency checks. Measured results are in `backend/ROUND3_IMPROVEMENT1_REPORT.md`, `ROUND3_IMPROVEMENT2_REPORT.md`, `ROUND3_IMPROVEMENT3_REPORT.md`, `ROUND3_STAGE5_FIXES_REPORT.md` and `ROUND3_FINAL_VERIFICATION.md`.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19 + Vite 8 |
| Styling | Tailwind CSS 4 (Vite plugin) |
| Backend | Python 3 + Flask 3 |
| AI | Google Gemini API (`google-genai` SDK), with Groq (`groq` SDK) as automatic fallback |
| Validation | Python (evidence and requirement rules) |
| Communication | REST API, JSON |
| Database | None |

## Folder structure

```
BriefReady/
├── BriefReady_Round1.pdf      Round 1 proposal (reference)
├── README.md
├── DEVELOPMENT_LOG.md         Changes from the Round 1 proposal
├── DEPLOYMENT.md              Hosting requirements
├── .gitignore
├── backend/
│   ├── run.py                   Starts the Flask dev server
│   ├── requirements.txt         Runtime dependencies
│   ├── requirements-dev.txt     + test tools
│   ├── pytest.ini
│   ├── .env.example             Template for backend/.env (Gemini and Groq keys etc.)
│   ├── scripts/                 check_gemini.py (live check), diagnose_gemini.py (timing diagnostics)
│   ├── app/
│   │   ├── __init__.py          create_app() factory, CORS, JSON error handlers
│   │   ├── config.py            Reads environment variables
│   │   ├── errors.py            Safe error types and messages
│   │   ├── logging_setup.py     Metadata-only logging, API key redaction
│   │   ├── routes/              health.py (GET /api/health), analyze.py (POST /api/analyze), clarify.py (POST /api/clarify)
│   │   ├── services/            gemini_client.py, prompt.py, response_schema.py, analyzer.py
│   │   └── validation/          request_input.py, evidence.py, normalize.py, quality.py, coverage.py, consistency.py, categories.py
│   └── tests/                   pytest suite with fake Gemini and Groq clients (no real API calls)
└── frontend/
    ├── package.json
    ├── vite.config.js           Tailwind plugin + /api proxy to Flask
    ├── .env.example             Template for frontend/.env.local
    ├── index.html
    └── src/
        ├── main.jsx
        ├── App.jsx              Views (home, workspace) and states: idle, loading, error, results
        ├── index.css            Tailwind entry + design tokens (navy, teal, shadows, motion)
        ├── data/                sampleRequest.js, mockAnalysis.js (MOCK, replaced when the backend analysis exists)
        ├── services/            api.js (backend calls), analysisService.js (mock analysis)
        ├── hooks/               useResultEditor.js (editable state), useMediaQuery.js
        ├── utils/               evidence matching, completeness score, copy formatting,
        │                        workspace.js (section navigation), messages.js (user-facing text)
        ├── components/
        │   ├── common/          Button, Logo, Tooltip, InfoTip, IconAction, dialogs, notices
        │   ├── layout/          Header (Home, How it works, About), Intro (landing), Footer, InfoDialogs
        │   ├── request/         RequestInput, loading/empty/error states
        │   └── results/         ResultsView (workspace), WorkspaceTabs, OverviewSection,
        │                        RequirementsSection, QuestionsPanel, ProjectBrief,
        │                        DeliverablesChecklist, OriginalRequestPanel, CompletenessPanel
        └── __tests__/           Vitest unit tests
```

## Prerequisites

- Node.js 20.19+ or 22.12+ (required by Vite 8) and npm
- Python 3.10+
- Git
- A Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey)
- Optional but recommended: a Groq API key from [GroqCloud](https://console.groq.com/keys) for the automatic fallback

## Setup (first time)

### 1. Backend

macOS / Linux:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env          # then put your Gemini key in backend/.env
```

Windows (PowerShell):

```powershell
cd backend
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env        # then put your Gemini key in backend\.env
```

### 2. Frontend

```bash
cd frontend
npm install
```

Optional: `cp .env.example .env.local` to override frontend settings. Never put secrets in frontend env files, because every `VITE_` value is visible in the browser.

## Running locally

Use two terminals.

**Terminal 1, backend** (from `backend/`, with the virtual environment active):

```bash
python run.py
```

The API runs at http://127.0.0.1:5001. Check it at http://127.0.0.1:5001/api/health.

**Terminal 2, frontend** (from `frontend/`):

```bash
npm run dev
```

Open http://localhost:5173. The footer should say **"Backend connected"**. Choose **Use sample request**, then **Analyse Request**. A live Gemini analysis usually takes 10 to 30 seconds.

The Vite dev server forwards every `/api/...` request to Flask, so the frontend code always calls relative `/api/...` paths. Port 5001 is used instead of Flask's usual 5000 because macOS AirPlay Receiver often occupies 5000.

## Useful commands

| Where | Command | What it does |
| --- | --- | --- |
| backend | `python -m pytest` | Run backend tests (Gemini and Groq are mocked, no keys needed) |
| backend | `python scripts/evaluate.py` | Run the evaluation dataset (simulated; add `--live` for real providers) |
| backend | `python scripts/diagnose_providers.py` | Test Gemini and Groq separately against the live APIs, plus a forced failover |
| backend | `python scripts/check_gemini.py` | Check your key and model against the live Gemini API |
| backend | `python scripts/check_gemini.py --analyze` | Also run one real analysis of a fictional sample |
| backend | `python scripts/diagnose_gemini.py --compare` | Time each Gemini step and compare models and thinking levels |
| frontend | `npm test` | Run frontend unit tests (Vitest) |
| frontend | `npm run build` | Production build into `frontend/dist` |
| frontend | `npm run lint` | Lint with oxlint |

## API

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Liveness. `{"status", "service", "gemini_configured", "gemini_model", "groq_configured", "groq_model", "failover_enabled"}`. Calls no AI provider. |
| POST | `/api/analyze` | Analyse one client request with Gemini, or Groq if Gemini fails. |
| POST | `/api/clarify` | Apply the client's answers to clarification questions and return the updated analysis. Body: `{"request", "analysis" (unchanged from /api/analyze), "applied": [...], "pending": [{"answerId", "questionId", "question", "relatedIds", "answer"}]}`, up to 256 KB. Same providers, failover and error format as `/api/analyze`. The original request is never changed. |

`gemini_configured` and `groq_configured` only say whether a key is set. Keys are never returned or logged.

### POST /api/analyze

Request: `Content-Type: application/json`, body `{"request": "<client request, 20 to 5,000 characters>"}`.

Success (200): the same shape as `frontend/src/data/mockAnalysis.js`, with `"source": "ai"`, plus the provider details, `attempts`, `durationMs` and a `validation` summary:

```json
{
  "source": "ai", "provider": "gemini|groq", "providerLabel": "Google Gemini|Groq", "model": "gemini-3.5-flash-lite",
  "fallbackUsed": false, "fallbackReason": null,
  "providerAttempts": [{"provider": "gemini", "model": "...", "outcome": "ok|failed", "attempts": 1, "durationMs": 13600}],
  "attempts": 1, "durationMs": 13600, "generatedAt": "2026-12-07T12:00:00+00:00",
  "projectTitle": "...",
  "requirements": [{"id": "c1", "status": "confirmed|unclear|missing", "category": "...", "title": "...", "detail": "...", "reason": "...", "evidence": ["exact quote"], "review": "optional note for the human"}],
  "conflicts": [{"id": "x1", "category": "...", "title": "...", "explanation": "...", "evidence": ["quote A", "quote B"], "question": "..."}],
  "completeness": [{"id": "goal", "label": "Project goal", "status": "covered|partial|missing|conflict|not_applicable", "note": "..."}],
  "questions": [{"id": "q1", "priority": "high|medium|low", "question": "...", "impact": "...", "relatedIds": ["u1"]}],
  "brief": [{"id": "overview", "label": "Project overview", "value": "... or To be confirmed"}],
  "checklist": [{"id": "d1", "text": "...", "requirementIds": ["c1"]}],
  "validation": {"quotesChecked": 0, "quotesRejected": 0, "downgradedToUnclear": 0, "conflictsDropped": 0, "itemsDropped": 0, "questionsAdded": 0, "tasksAdded": 0,
                 "vagueDowngraded": 0, "unsupportedDowngraded": 0, "conflictDowngraded": 0, "duplicatesRemoved": 0,
                 "assumptionsRemoved": 0, "excludedRemoved": 0, "questionsMerged": 0, "flaggedForReview": 0,
                 "injectionDetected": false, "injectionIgnored": 0}
}
```

How the server checks the AI's output (`app/validation/normalize.py` and `quality.py`; the same rules apply to Gemini and Groq, and they are plain word lists and patterns, so results are repeatable):

- **Evidence:** every quote must appear word for word in the request. A "confirmed" item also needs a quote that actually supports it (shared wording or a related concept such as "ASAP" for a deadline); otherwise it becomes "unclear" with a **"Check this"** review note.
- **Classification:**
  - Stated but vague wishes become "unclear", with the reason shown. Examples: "attractive" or "modern" without specifics, a budget with no amount ("affordable", "limited") or a hedged one ("50k, maybe less"), and timing with no date ("ASAP", "next month or so").
  - Items whose quote is part of a contradiction leave the confirmed scope.
  - Duplicates are removed.
  - Features the client never mentioned are removed: payments, e-commerce, accounts or booking.
  - Gaps the client explicitly excluded ("no online payments") are removed. The exclusion is recorded as **Out of scope** in the brief.
  - "Missing" items that the request seems to mention are flagged for review.
- **Prompt injection:** text that tries to instruct the AI ("ignore previous instructions…") is detected. Items and titles built only on it are ignored, and the user sees a notice.
- **Completeness** is deterministic and built from the checked items:
  - covered = confirmed only; partial = confirmed plus open points, or vague only; conflict = a verified contradiction; missing = nothing said.
  - Categories that do not apply are **not relevant** and are not scored: pages for non-websites, domain and hosting when no website or app is mentioned, and payment when nothing is sold, paid or ordered.
  - Score = points ÷ relevant categories (covered 1, partial 0.5, missing or conflicting 0). The UI explains this, and says the score is **not** a guarantee that a project is ready for development.
- **Brief** lists every confirmed, in-scope requirement with its quote, and nothing else. Everything else says "To be confirmed".
- **Questions:**
  - Every unclear, missing or conflicting item gets a question, and near-duplicates are merged.
  - Priority is set from what the answer affects: scope, cost and timeline are high (goal, features, pages, budget, timeline, payment, conflicts); implementation is medium (content, design, hosting, completion); anything else is low.
  - Generated questions quote the client, for example: You said “affordable”. What budget range do you have in mind?
- **Checklist** tasks must refer to confirmed, in-scope items, and every such item gets a task.
- The response's `validation` object counts every correction, and the request panel lists them under "Server checks corrected the AI output".

Errors always look like `{"error": "<safe message>", "code": "<code>", "retryable": true|false}`. Provider failures also include `provider`, `attempts` and `upstream` (`{"http": 503, "status": "UNAVAILABLE"}`: the provider's status code and status token only, never message text), and rate limits include `retryAfterSeconds`.

Retries and failover: temporary failures (HTTP 500/503, timeouts, malformed AI output, rate limits of 10s or less) are retried with 1s, 2s back-off. If Gemini still fails within `GEMINI_BUDGET_SECONDS` (28s), or cannot be used at all (missing or rejected key, unknown model, long rate limit), the request switches to Groq for the rest of `ANALYSIS_DEADLINE_SECONDS` (50s). Problems caused by the request itself (invalid input, safety block) do not switch. If Groq also fails the response is `503 all_providers_failed`, with one entry per provider under `providers`. Without `GROQ_API_KEY`, Gemini's own error is returned as before.

| Status | code | When |
| --- | --- | --- |
| 400 | `invalid_request` | Body not a JSON object, `request` missing, not a string, empty or under 20 characters |
| 413 | `request_too_long` | Over 5,000 characters, or body over 64 KB |
| 415 | `unsupported_media_type` | Not sent as JSON |
| 422 | `response_blocked` | Gemini declined the request (safety filters) |
| 429 | `rate_limited` | Gemini quota or rate limit hit (`Retry-After` header when Google provides one) |
| 502 | `malformed_response` / `upstream_error` | Unusable AI output, or another Gemini error |
| 503 | `gemini_not_configured` / `invalid_api_key` / `model_unavailable` / `upstream_unavailable` | Server configuration or provider availability (only when the Groq fallback is off or not configured) |
| 503 | `all_providers_failed` | Gemini failed and the Groq fallback failed too |
| 504 | `timeout` | The provider did not answer within its per-attempt timeout |

### Evaluation dataset

`backend/eval/cases.json` holds 10 requests with their expected classifications:
- very vague (2);
- detailed (2, one with a subjective wish);
- contradictory;
- non-website;
- explicitly excluded functionality;
- ambiguous budget and deadline;
- prompt injection;
- unsupported evidence or misleading interpretation.

`scripts/evaluate.py` compares an analysis against these expectations, plus rules that apply to every case (exact quotes, the brief made of confirmed items only, a question for every open item, the checklist from confirmed scope only).

```powershell
python scripts/evaluate.py          # SIMULATED: hand-written AI outputs with typical mistakes (eval/simulated_outputs.json)
python scripts/evaluate.py --live   # LIVE: sends the 10 requests to Gemini (Groq on failure); uses your quota
```

Simulated mode tests the server's correction rules only. It says nothing about how accurate the AI models are. Only `--live` results describe real model behaviour. Checks listed under a case's `simulated_only` (for example "fabricated quotes rejected", which needs a planted fabrication) run only in simulated mode. In live mode they are printed as `SKIP`, never silently dropped. Results, including each case's classified items, are saved to `eval_results_simulated.json` (simulated) or `eval_results.json` (live). If `eval_results.json` already exists, a live run writes a time-stamped file next to it instead, so earlier results are never overwritten.

Live runs on the team laptop (10 cases, 10 of 10 analyses succeeded each time):
- Run 1 (Stage 4): 154 of 156 checks passed.
- Run 2 (Stage 4.1): 152 of 155 passed, with 1 skipped. One failure was a server defect, fixed in Stage 4.2. Two were a model miss on the bakery pages conflict.

Details are in `DEVELOPMENT_LOG.md` (Stages 4.1 and 4.2). Live outputs vary between runs.

### Testing both providers and the failover (on your computer)

Keys stay in `backend/.env` and are never printed. From `backend/` with the virtual environment active:

```powershell
python scripts/diagnose_providers.py                  # Gemini once, Groq once, then a forced failover test
python scripts/diagnose_providers.py --repeat 3       # reliability: 3 runs per provider
python scripts/diagnose_providers.py --end-to-end     # also the website's exact Gemini-then-Groq path
python scripts/diagnose_providers.py --provider groq  # only Groq
```

The forced failover test makes Gemini fail on purpose (nothing is sent to Gemini) and checks that Groq takes over and its answer passes the evidence checks. It saves `provider_diagnostics.json` with timings, codes and counts only.

### Testing the live Gemini connection (on your computer)

Your key stays in `backend/.env` and is never printed. From `backend/` with the virtual environment active:

```powershell
python scripts/check_gemini.py            # checks the key and that GEMINI_MODEL is available
python scripts/check_gemini.py --analyze  # also runs one real analysis of a fictional request
```

If the model is not available, the script lists models your key can use. Put one in `GEMINI_MODEL` and run it again.

If the analysis is slow or times out, run the timing diagnostic. It times a minimal request, a small JSON request and the full analysis separately, and `--compare` tries other models and thinking levels and recommends the fastest working one:

```powershell
python scripts/diagnose_gemini.py
python scripts/diagnose_gemini.py --compare
```

It saves `gemini_diagnostics.json` with timings and token counts only (no key, no text).

To test the HTTP endpoint, start the backend (`python run.py`) and in a second PowerShell window run:

```powershell
$body = @{ request = "I need a modern website for my bakery with online ordering. Complete it ASAP." } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5001/api/analyze -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 10
```

Use made-up or anonymised requests: anything you send goes to Google's Gemini API, and to Groq's API when the fallback is used.

## Environment variables

Backend (`backend/.env`, copied from `backend/.env.example`):

| Variable | Purpose | Default |
| --- | --- | --- |
| `GEMINI_API_KEY` | Gemini API key | empty |
| `GEMINI_MODEL` | Gemini model name | `gemini-3.5-flash-lite` |
| `GEMINI_THINKING_LEVEL` | `minimal`, `low`, `medium`, `high` or `default`. Lower is faster | `minimal` |
| `GEMINI_TIMEOUT_SECONDS` | Max wait for one Gemini attempt | `30` |
| `GEMINI_MAX_ATTEMPTS` | Attempts for temporary Gemini failures | `3` |
| `GEMINI_MAX_OUTPUT_TOKENS` | Cap on generated tokens (thinking + answer) | `8192` |
| `GEMINI_BUDGET_SECONDS` | Time Gemini may use (retries included) before switching to Groq | `28` |
| `GROQ_API_KEY` | Groq API key. Empty turns the fallback off | empty |
| `GROQ_MODEL` | Groq model (must support strict structured outputs) | `openai/gpt-oss-120b` |
| `GROQ_REASONING_EFFORT` | `low`, `medium` or `high` (gpt-oss models) | `low` |
| `GROQ_TIMEOUT_SECONDS` | Max wait for one Groq attempt | `20` |
| `GROQ_MAX_ATTEMPTS` | Attempts for temporary Groq failures | `2` |
| `GROQ_MAX_OUTPUT_TOKENS` | Cap on generated tokens | `8192` |
| `AI_FAILOVER_ENABLED` | `false` stops the automatic switch to Groq | `true` |
| `ANALYSIS_DEADLINE_SECONDS` | Max total time for one analysis, both providers included (old name `GEMINI_DEADLINE_SECONDS` still works) | `50` |
| `CORS_ORIGINS` | Allowed frontend origins, comma-separated | `http://localhost:5173,http://127.0.0.1:5173` |
| `PORT` | Backend port | `5001` |
| `FLASK_DEBUG` | `1` enables auto-reload | `0` |
| `MAX_REQUEST_CHARS` | Max length of a pasted request | `5000` |
| `MIN_REQUEST_CHARS` | Min length of a pasted request | `20` |
| `LOG_LEVEL` | App log level | `INFO` |

Frontend (`frontend/.env.local`, optional):

| Variable | Purpose | Default |
| --- | --- | --- |
| `VITE_API_BASE_URL` | Deployed backend URL (production only) | empty, uses the dev proxy |
| `VITE_DEV_BACKEND_URL` | Where the dev proxy sends `/api` | `http://127.0.0.1:5001` |

## Security notes

- `.env` files are ignored by Git; only `.env.example` templates are committed.
- The Gemini and Groq keys live only on the backend and never reach the browser. Both are redacted from logs as a second safeguard.
- Client requests pasted into BriefReady are not stored and are never written to logs. Logs record only lengths, timings and error codes.
- Client text is sent to Gemini (or Groq) as a JSON string value, separate from the instructions, and the model is told to treat any instructions inside it as text. Every quote in the AI output is checked against the original request on the server.
- Error responses use fixed messages and never echo the request, a key or raw provider error text.

## Using the results

How the server treats a few common cases (validation is deterministic and the same for Gemini and Groq):
- Explicit details stay **confirmed**, even under a generic heading. That covers colours ("white background"; no hex code needed), fonts, quantities, deliverables and measurable completion criteria. Subjective wishes ("attractive", "luxurious", "modern", "affordable", "ASAP") are **unclear**.
- A mixed statement ("modern, with our blue and white colours") keeps the concrete part confirmed and adds only the subjective word as unclear.
- Wording such as "ideally" or "if possible" is kept as a **Preference**, not a must. When one statement mixes a must and a wish ("must list ingredients, and ideally be printed on recycled paper"), the wish becomes its own item and is listed under **Preferences (optional)** in the brief.
- Paraphrases of who supplies content are understood: "I will provide all photographs and text" supports "Client-supplied media" or "Client supplies content". A title that adds something the quote does not say (a logo, videos, or "Photography service" when the client supplies the photos) is still rejected.
- **Coverage check (no extra AI call).** After validation, the request is scanned for statements no item quotes: budget amounts, dates and deadlines, explicit exclusions, "I/we will provide…" responsibilities, completion criteria, quantities, colours, preferences and subjective style words. Each one found is added with the client's exact words and a note "Added by BriefReady: the AI did not list this statement", and goes through the same checks as the AI's items. It never runs on an empty AI answer, so a failed analysis is still reported as a failure.
- Exclusions ("We do not need login, online payments or booking") are listed under **Out of scope**. An excluded topic gets no brief section, no "To be confirmed", no missing item and no question, and is scored as not relevant.
- The brief uses each confirmed item's validated description (when it is backed by the quotes and contradicts none of their numbers, colours or materials) and **every** supporting quote, not only the first.
- Completeness always matches the lists. A relevant topic nothing was said about is either covered by a confirmed statement filed elsewhere ("Covered by: …") or listed as a missing item with a question. A score below 100% is therefore always explained by an open item.
- A final consistency check compares the sections (brief, questions, checklist, completeness, exclusions, evidence) and reports any contradiction as `validation.consistencyIssues`, shown as a warning under "BriefReady corrected…". The tests require it to be empty.
- No question is generated for information the client already gave, so a fully specified request can have zero questions and score 100%. The score still does not guarantee readiness.
- The brief follows the project type. A branding job lists "Confirmed deliverables" with no Pages or hosting sections, and a one-page site lists page sections.

Results open in a workspace with four sections. The tab bar stays at the top, and switching sections never re-runs the analysis or loses edits.

- **Overview:** the counts (each card opens that category), the completeness ring with an expandable "How is this calculated?", and a "Needs your attention" list that links to the right place.
- **Requirements:** Confirmed, Unclear, Missing and Conflicts tabs. Conflicting statements are shown side by side with the question to ask.
- **Clarify:** questions grouped by priority. You can edit, delete, change the priority of, add and copy them.
- **Brief:** the editable project brief (with "To be confirmed" and Out of scope) and the deliverables checklist.

The original request stays beside every section on desktop, and is a collapsible panel on phones. Selecting a highlighted phrase opens the matching card, even in another section. **Show in request** on a card highlights the phrase.

**Print or save as PDF** prints only the brief, including your edits, with BriefReady branding. Choose "Save as PDF" in the browser's print dialog.

Home returns to the start page and keeps an open analysis, with a "Return to analysis" button. Analysing a new request, or choosing New request, asks first if you have made edits. Provider and model details are under "Analysis details (for developers)". The backend configuration is under "Developer details" in the footer.

## Known limitations

- The correction rules are word lists and patterns. They catch common mistakes (vague wishes, assumed features, unsupported quotes) but not every misreading. A paraphrase with no shared words can be wrongly flagged, and a wrong item that happens to share words with its quote can slip through. That is why items carry "Check this" notes and the UI asks for human review.
- The support check compares words and related concepts. A number or colour in the title that contradicts the quote ("10 product pages" quoted from "a 5-page website", "Blue theme" from "white background") is rejected. Other paraphrases with no shared word or concept can still be wrongly flagged, and a wrong item that shares words with its quote can slip through.
- A generic title ("Specific visual styling", "Completion criteria") is judged by the item's description and by whether the quote is concrete for its category (a colour or font, a test or sign-off condition). This relies on the AI's description being honest; the exact-quote rule still applies.
- Conflicts are detected by the AI only. The server verifies quoted conflicts but does not find a missed one, for example "around 3 pages" followed by a longer list of pages.
- A quote that lists page names ("Home, About and Contact") supports a title about pages; other paraphrases still need a shared word or concept.
- The interface uses Inter only if it is installed on the device; otherwise it uses the system font (Segoe UI on Windows). No web font is downloaded.
- Edits to the brief, questions and checklist live only in the open browser tab. Closing or reloading the tab loses them (no database by design).
- Category relevance and the project type (website, app, other software, or a non-software job such as branding) are decided from keywords in the request. Brief sections that do not apply, and that nothing was said about, are left out.
- A "missing" item is dropped as already answered when a confirmed quote in the same category shares its wording or a narrow concept (colours, fonts, completion criteria, budget amounts). An unusual wording of the same question may still be asked.
- Exclusion detection looks for phrases such as "no …", "don't need …", "don't include …" and "… is not needed". Unusual wording may be missed. "We have no logo yet" is treated as a fact, not an exclusion.
- The coverage check recognises a fixed set of statement types (budgets, dates, exclusions, responsibilities, completion criteria, quantities, colours, preferences, subjective style words). Other kinds of statement the AI skips are not recovered. Added items are marked for review because a pattern can misread a sentence.
- Who-supplies-what is checked only for clear cases (the client says "I/we will provide…" and the title names a designer, agency or service).
- **Groq misses two Round 3 scope targets.** On the full 23-case scope evaluation (14 Dec 2026) Groq met question relevance (93.8%) but missed duplicate questions (6.2%, 8 of 130) and coverage (96.7%, 58 of 60). Gemini, the primary provider, met all three (95.3%, 2.3%, 100%). These are recorded as missed, not corrected.
- **No API rate limiting.** Anyone with the public URL can use up the Gemini and Groq free-tier quotas (see DEPLOYMENT.md, Known constraints).
- **Provider differences.** Groq (the fallback) judges some statements differently from Gemini. In live tests it more often accepts relative or approximate details as settled ("next month", "by month end", "around 30k"), so those are not asked about, and it more often adds a second question on the same topic (for example a success measure and completion criteria). BriefReady never upgrades an AI "unclear" to confirmed, so these differences are not corrected automatically. See backend/ROUND3_STAGE5_FIXES_REPORT.md for the measured figures.
- **A monthly budget is still confirmed with the client.** When the AI marks "Monthly budget is ₹20,000" as unclear (monthly or total?), BriefReady asks whether that is the full, fixed budget instead of asking for a budget again.
- The evaluation dataset has 10 hand-written cases. Simulated results test the server rules, not the AI models.
