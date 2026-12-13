# Round 3, Stage 5: final bug fixes

Status: implemented and tested on 13–14 Dec 2026 on the `round-3` branch (base commit 4164eb1). **Not committed, pushed, merged or deployed**: waiting for Sreeja's approval.

Scope: the five bugs approved after the Stage 5 audit, plus three general fixes found while investigating Groq's critical-decision coverage. There are no UI changes, no new features and no changes to PDF export. The evaluation criteria and ground truth are unchanged.

## 1. Changed files

| File | Change |
|---|---|
| `backend/app/validation/normalize.py` | B1 task wording, B3/B4 question wording, B5 brief pattern, B2 "Business name" items, coverage fixes 2 and 3 |
| `backend/app/validation/scope.py` | B2 name detection and wording, B3 wording per project type and plural grammar, coverage fixes 1 and 4 |
| `backend/tests/test_stage5_fixes.py` | New: 18 regression tests |
| `backend/tests/test_consistency.py` | One assertion updated for the intended B1 wording ("Build the agreed pages: Contact page" instead of "Deliver: Contact page") |
| `README.md`, `DEPLOYMENT.md` | Rate-limiting and provider limitations documented |

## 2. Fixes, with before and after

| # | Bug | Fix (general rule) | Before | After (live or test) |
|---|---|---|---|---|
| B1 | Checklist tasks that only repeat a label | Fallback tasks use the category wording in the first analysis too (it was only used after a clarification answer). A budget title without the amount gets the amount from the client's verified words. Design and maintenance got wordings as well. | "Deliver: Budget limit" | "Plan and price the work within the agreed budget: Budget ₹15,000" (live Gemini) |
| B2 | Asking for a business name that was given | The project profile records whether the request names the business ("called X", "named X", "We are X", where the name starts with a capital letter or digit). Then the logo content question leaves the name out, an AI question asking for the name is rewritten, and a missing "Business name" item is dropped. | "Who will provide the business name, tagline and any existing brand material?" | "Who will provide the tagline and any existing brand material (old logo, colours, fonts)?" (live Gemini) |
| B3 | Client quotes joined to unrelated questions | A quote is shown only when it supports the item (the existing support check, or the same figure). A stated figure is asked to be confirmed, not asked for again. An unclear feature with no usable quote is asked about by name. Features wording was added for logo, print, video, marketing and writing jobs. The plural grammar of "Who is the printed items for…" was fixed. | "You said 'Members should pay for memberships in the app.' Which features must the app have at launch?"; "You said '60 second'. Which features must be included at launch?" | "What should class booking include, and how should it work?"; "You said '60 second'. Is that final for video length, or could it still change?" |
| B4 | A stated budget asked for again | When the unclear budget item has an amount, the generated question asks whether that is the full, fixed budget. An AI question asking for a budget amount already given (with no new amount) is rewritten the same way. | "You said 'Monthly budget is ₹20,000.' What budget range do you have in mind for this campaign?" | "You said 'Monthly budget is ₹20,000.' Is that the full budget for all the work, and is it fixed?" |
| B5 | "Need a new logo" shown as style in the brief | The brief uses the same type-aware design pattern as the completeness score: for logo jobs the word "logo" names the deliverable, not a style. | Design: "From 'New logo for tea shop': 'We are opening a tea shop called Leaf & Ladle and need a new logo.'" | The Design section only points to colours, fonts or other style words (tested; colours stated in a logo request are still shown) |

## 3. Groq critical-coverage investigation

The first Groq run reached 91.7% (55/60). Each miss was traced to a cause, and four general fixes were added:

| Missed decision | Cause | Fix |
|---|---|---|
| Gym app: payment methods | Groq attached the payment quote to "Class booking". The open-details rule then took the payment as already being asked. | An open item's quote counts as "already asked" only if it supports that item (`scope.detail_decisions`) |
| Launch request: what to deliver | Groq's own wording ("What specific item or asset…") was kept, so the first decision had different wording per provider | For an unknown project, the goal question always uses BriefReady's wording: "What exactly do you need us to deliver, and where will it be used?" |
| Logo + website: logo style | Groq filed "We need a logo" under Design as confirmed, so the style looked settled | In logo jobs, a confirmed design item that only names the logo is re-filed as the goal, so the style stays an open decision |
| Restaurant app: loyalty and ordering ahead | Groq listed three features as one item ("Booking, ordering and loyalty"), and only the first got its open rules | Every feature named in a combined item gets its own open rules |
| HR tool: which functions | Groq confirmed "manage leave requests" as a feature. The open-details rule does not cover HR workflows. | Not fixed: it would need a new feature kind (a scope expansion) |
| Logo + business cards: timeline | Groq accepted "by month end" as a date. Gemini marks it unclear. | Not fixed: BriefReady never upgrades or downgrades an AI judgement on relative dates; treating "next month" or "month end" as vague would also reject reasonable client answers in Clarify |
| Grow-online request: budget (one run) | Groq accepted "around 30k" as a budget | Not fixed, for the same reason (approximate amounts are accepted on purpose) |

## 4. Test and evaluation results

| Check | Result |
|---|---|
| Backend tests | **566 passed** (548 before + 18 new) |
| Frontend tests | **73 passed** (no frontend code changed) |
| Frontend lint (oxlint) | clean |
| Frontend production build | succeeded |
| Simulated evaluation (`evaluate.py`) | 156/156 checks |
| Simulated scope evaluation | relevance 96.2%, duplicates 3.0%, coverage 100% (unchanged) |
| Live evaluation, Gemini (`evaluate.py --live`) | **155/155** checks, 10/10 cases |
| Live clarification, Gemini | **7/7** |
| Live clarification, Groq | **7/7** |
| Live scope, Gemini, final code | relevance **95.3%**, duplicates **2.3%**, coverage **100%** (60/60), 23/23 types, 0 invented figures |
| Live scope, Groq, last complete run (before the combined-feature fix) | relevance 93.8%, duplicates 3.1%, coverage **93.3%** (56/60), 23/23 types |
| Live scope, Groq, final code | 16 of 23 cases ran: coverage **100%** (40/40), relevance 92.0%, duplicates 4.6%. The other 7 hit Groq's free-tier daily limit (HTTP 429). That error was handled correctly (`rate_limited`), but those cases could not be measured. |

Result files (git-ignored, in `backend/`) all start with `eval_results_scope_live_stage5-`, `eval_results_clarification_stage5-` or `eval_results.json`.

## 5. Remaining issues and limitations

1. **Groq coverage is not proven at 100%.** In the last complete Groq run the misses were the HR features, "by month end" and the combined restaurant features (now fixed but not yet measured live). Run `python -X utf8 scripts/evaluate_scope.py --live --provider groq --label groq` once the Groq quota resets to confirm.
2. **A monthly budget still gets one confirmation question.** Both providers mark "Monthly budget is ₹20,000" as unclear (monthly or total?), and BriefReady never upgrades an AI "unclear". The question no longer asks for the budget again. It asks whether the amount is the full, fixed budget. The scope evaluation still counts it, because its ground truth forbids any budget question for that case.
3. **Provider differences.** Groq more often accepts relative or approximate details ("next month", "by month end", "around 30k") and sometimes asks two questions on one topic (success measure and completion criteria). These differences are documented in the README.
4. **No API rate limiting.** Anyone with the public URL can use up the free Gemini and Groq quotas (Groq's daily limit was reached during this stage's testing). This is documented in DEPLOYMENT.md. Share the URL only with the judges.
5. Wording only: when an AI marks a stated figure as unclear (for example print quantities), BriefReady asks the client to confirm it instead of skipping it.
