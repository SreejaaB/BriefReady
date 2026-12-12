# Round 3, Improvement 1: Consistent and Reliable AI Analysis

Team Marvel, BriefReady. Branch `round-3`, starting commit `854816c`. Work done on 12 December 2026 on Kaavya's laptop.
Nothing has been committed, pushed, merged or deployed. Improvements 2 and 3 have not been started.

**Final correction round (12 December 2026, afternoon).** After Sreeja's review, eight corrections and checks were
made. They are described in the new section 0 below; sections 1 to 11 have been updated with the final numbers. All
earlier evaluation files are kept unchanged.

## 0. Final corrections after review

| # | Review point | What was found | What changed |
|---|---|---|---|
| 1 | Groq completeness inconsistency (landing page) | Groq once filed "Landing page for my yoga classes" as a confirmed **pages** item, which made pages "covered" (44%) while Gemini left pages missing (33%). A one-page or single-page goal also counted as answering pages through the "Covered by" rule. | A pages item whose quote only names the project type ("landing page", "one-page", "single page", "web page") is filed as **goal**. It stays pages when the quote gives structure: sections, two or more page names, a page count above one, a named page, or "one page for each service". "One-page" no longer answers the pages category; "5-page" still does. This is evidence-based and does not look at which provider answered. |
| 1 | Logo cross-provider score (Gemini 36, Groq 25) | The same statement, "I need three options to choose from", was filed under features by Gemini (which makes the "Confirmed deliverables" category count), and under other or design by Groq. | On non-software projects, an item titled by a count of design options ("Three logo options", "four concepts") whose quote states that count is filed under **design**, the same category the existing rule-based coverage check already uses for "three options". A wider package ("Brand identity package: logo concepts and labels") stays where it was, so the Round 2 branding tests are unchanged. Logo now scores 25 on both providers. |
| 2 | Missing-item matching in the metrics | Missing items were matched by category alone, so "Logo" and "Brand colours" (both design) could be merged into one concept and hide a disagreement. | Missing items now match only if they share the category **and** either share a title word or both only name the category ("Timeline" / "Deadline"). The rule is stricter, so it can only lower agreement. All saved reports were re-scored into new `_metrics_v3` files; originals untouched (section 6). |
| 3 | Money and recovery false positives | Probing 40 phrasings found: a past cost ("our old site cost ₹30,000"), a per-unit or monthly price ("₹500 per page", "₹50,000 per month") and alternatives ("₹50,000, or ₹70,000 if you include a shop", "$2,000 or ₹1,60,000", "if you add ordering, the budget is ₹80,000") could become a **confirmed** budget, through the AI or through the Round 2 coverage check. "Rs. 45,000" and "₹1.5 lakh" were cut in two by the sentence splitter. Deadline recovery accepted "30 January or 15 February" and "between 1 and 15 February". | New `recovery.amount_doubt()`: a budget with a condition, an amount that is not this project's budget, or alternative amounts or currencies is shown as **unclear** with a reason, whoever proposed it. Automatic recovery also skips amounts with "excluding/including/plus GST". The shared sentence splitter keeps decimals and abbreviations (Rs., Dr., approx.). Deadline recovery skips statements with two dates, "between", "either" or "or". Small explicit budgets with a currency ("$500", "₹800") stay confirmed; bare small numbers ("budget is 50") still do not count. |
| 4 | Conflict-side merging and workspace links | Checked all 195 saved live runs and new tests: every question link points to an existing item or conflict, every checklist task points only to confirmed in-scope items, every quote is exact text of the request (the frontend highlights by exact match), every open item and conflict has a question, and the brief shows "conflicting information" for the category. | No code change needed. Two regression tests now protect this, including AI questions and checklist tasks that point at a merged item. |
| 5 | Real failover, locally | See section 6, "Failover verified locally". Gemini invalid key, Gemini timeout, both keys invalid, and restored configuration were all run against the real backend and real APIs. During the live evaluation Gemini also returned real 503 and 429 errors, and Groq answered 7 of those 50 runs automatically. | No code change needed. Keys were overridden only for the test process; `.env` and production settings were not edited, and no key appeared in any response or log. |
| 6 | Regression tests | | 47 new tests (177 in the Round 3 file). No evaluation case is built into production code, no score is frozen, and no assertion was removed. |
| 7 | Rerun tests and evaluations | | Backend 478 passed, frontend 47 passed, simulated 156/156, website path 50/50, Groq only 49/50 (section 6). |
| 7b | Found in the Groq rerun | In 1 of 5 Groq runs the AI left out the goal of "I need a website for my clothing business" entirely, so BriefReady added a "Project goal" gap saying it was not mentioned (score 17 instead of 28). | New `recovery.explicit_goal()`: when no item uses it, one plain statement asking for a named deliverable ("I need a website for…") is confirmed as the goal with a "Check this" note. Hedged ("maybe"), competing ("…we also want an app") or already-used statements are left alone. One existing test was extended for this (section 5). |
| 8 | Report | | This document. |

## 1. Summary

- **Money is now read by meaning.** A new parser (`money.py`) understands ₹60,000, 60000 INR, ₹60k, 60 thousand rupees,
  Rs. 60,000, Indian grouping (1,50,000), lakh and crore, ranges, "up to", "at least" and "around", and eight currencies.
  Equivalent amounts match, different amounts or currencies never do, and dates, page counts, quantities, phone numbers
  and years are not read as money.
- **Explicit budgets and deadlines are recovered** from the client's own words when the AI leaves them unclear, with
  strict safeguards (no hedges, conditions, exclusions, conflicts, injected text or competing statements).
- **Contradictions are found by rules**, not only by the AI: page count against requested pages, mutually exclusive
  payment methods, and different deadlines. Uncertain cases are shown as unclear items to check, not as conclusions.
- **Completeness is more stable**: the same statement is filed in the same category on every run, exclusions no longer
  count as answering a category, generic duplicate "missing" items no longer downgrade an answered category, and
  items that only restate one side of a conflict are merged into the conflict.
- **Provider settings follow current guidance**: Gemini keeps its default temperature (Google's Gemini 3 guide), a
  best-effort seed is sent to both providers, and the shared prompt is tighter. Failover, retries and timeouts are unchanged.
- **Final review round**: landing-page and design-option categorisation made provider-independent, stricter metric
  matching, doubtful budgets (conditional, alternative, past or per-unit) never confirmed, a plainly stated goal
  recovered when the AI leaves it out, and failover verified against the real APIs (section 0).
- **Repeat-run evaluation**: `evaluate.py --repeat N` measures agreement, score spread, unsupported items,
  contradiction detection, providers, failures and timings, and keeps every run's raw output.

## 2. Files modified and why

New files

| File | Why |
|---|---|
| `backend/app/validation/money.py` | Parse and compare monetary amounts (currency, value, range or limit). |
| `backend/app/validation/contradictions.py` | Rule-based page, payment and deadline contradictions. |
| `backend/app/validation/recovery.py` | Find one explicit budget or deadline statement that can be safely confirmed; `amount_doubt()` keeps conditional, alternative and non-project amounts unclear; `explicit_goal()` for a goal the AI left out. |
| `backend/scripts/consistency_metrics.py` | Repeat-run metrics and the matching methodology. |
| `backend/tests/test_round3_reliability.py` | 177 new regression tests (130 first round, 47 final round). |
| `backend/ROUND3_IMPROVEMENT1_REPORT.md` | This report. |

Changed files

| File | Change |
|---|---|
| `app/validation/quality.py` | Shared sentence splitter that keeps decimals and abbreviations; `words()` keeps amounts whole; `contradicts_specifics()` compares money by meaning; budget items need a real amount; generic goal titles are judged by their quote. |
| `app/validation/coverage.py` | Budget statements found with `money.py`; titles keep "up to", "at least", ranges; doubtful amounts are added as unclear, not confirmed; uses the shared sentence splitter. |
| `app/validation/normalize.py` | Adds rule conflicts, stable categories (including landing pages and design option counts), doubtful-budget downgrade, recovery, merging of conflict-side items, exclusion handling and redundant generic gap removal. |
| `app/services/prompt.py` | Shorter, sharper rules on categories, amounts, one missing item per category, and what is or is not a conflict (still under 4,000 characters). |
| `app/services/gemini_client.py`, `groq_client.py`, `app/__init__.py`, `app/config.py`, `.env.example` | Optional `AI_SEED` (default 1214, `off` disables). Gemini temperature still not set. |
| `scripts/consistency_metrics.py` (new, above) | Final round: stricter matching of missing items. |
| `scripts/evaluate.py` | `--repeat`, `--label`, `--pause`, `--metrics-from`, `--provider groq`. Simulated and single-run modes unchanged. |
| `tests/helpers.py` | Pins `AI_SEED` so tests never depend on a local `.env`. |
| 5 existing test files | Updated for corrected behaviour (section 5). |

## 3. Root causes fixed

| Problem from the audit | Root cause | Fix |
|---|---|---|
| "Budget of 60000 INR" with quote "Our budget is ₹60,000" downgraded | `words()` split "₹60,000" into "₹60" and "000", so the numbers {60000} and {000} looked contradictory | Amounts compared as money by `money.py`; tokens keep the whole number |
| ₹50,000 vs ₹60,000 passed | Both produced the token "000", so they "matched" | Value, currency and limit must all match |
| Confirmed budget not recovered once an unclear budget existed | Coverage treats any budget item as "covered" and its quote as used | `recovery.py` upgrades the unclear item from the request's own words, or adds one, and removes duplicates |
| Budget wrongly partial | Same as the first row | Fixed with it |
| Identical requests gave different classifications and scores | The AI filed the same statement under pages in one run and features in another; exclusions made categories "covered"; extra unclear items for each side of a conflict appeared in some runs | `_stable_category()`, exclusions no longer answer a category, conflict-side items merged |
| Bakery page conflict missed (historically missed in 2 of 5 runs; missed in 4 of 5 in this baseline) | Only the AI looked for contradictions | Rule-based page, payment and deadline checks run every time |
| Stray "missing" items made covered categories partial | Generic gaps ("Content supply") kept after the category was answered | Removed when the title only names its category; specific gaps ("Logo") are kept |
| Gemini and Groq classified differently | Different wording, e.g. Groq's "Project goal" failed the evidence check | Same prompt and schema, deterministic validation for both, generic goal titles judged by the quote |

## 4. Technical implementation details

**Money (`money.py`).** One regular expression finds an optional currency, a number (digits with Indian or Western
grouping, decimals, or number words such as "sixty"), an optional multiplier (k, thousand, lakh, crore, million) and an
optional second number for ranges. Each amount becomes `(currency, low, high, kind)`. `same_amount()` needs equal
values, no currency clash (a missing currency is not a clash) and the same kind (exact and approx count as the same).
A number with no currency or multiplier is money only next to a budget word and only if it is 1,000 or more. Numbers
followed by pages, days, products, months and similar words, or preceded by a month, are never money.

**Recovery (`recovery.py`).** A budget is recovered only when exactly one statement in the request states a budget, it
has a single unambiguous amount (not "around"), and its sentence has no hedge or condition (maybe, or so, if, unless,
flexible, could, might, later, a question mark). A deadline needs one explicit date or duration ("by 12 February",
"within 6 weeks"); relative dates ("next month") are never recovered. Statements inside exclusions, conflicts or
injected instructions are skipped. The recovered item quotes the exact clause and carries a "Check this" note.
Final round: a past cost, a recurring or per-unit price, the price of what the client sells, a qualified amount
("excluding hosting", "plus GST") or a deadline window or alternative ("between 1 and 15 February", "30 January or
15 February") is never recovered. Separately, any **confirmed** budget, from the AI or from the coverage check, becomes
unclear with a reason when its amount has a condition ("if you add ordering, ₹80,000"), is not this project's budget
("our old site cost ₹30,000", "₹500 per page"), or is one of several alternatives or currencies.

**Contradictions (`contradictions.py`).** Each rule reads statements (sentences split at ";", "but", "while"...).
Pages: a stated count (exact, "around", "up to", "at least") against pages explicitly requested in another statement.
Exact or maximum counts conflict when more pages are requested; "around N" needs at least two more; one more, or a
preference such as "ideally", is a review item; minimums, unmentioned pages and alternatives never conflict.
Payments: "X only" or a refusal ("no online payments") against a required method that it rules out; "cash or card"
is an alternative; a hedged or later option is a review item. Dates: two whole-project deadlines with different
dates; milestones and other events (designs, photos, deposits) are ignored, and a date cannot be compared with a
duration. Every finding quotes both statements exactly, duplicates of AI conflicts are dropped, and confirmed items
inside a conflict leave the confirmed scope as before.

**Completeness consistency (`normalize.py`).** On websites, "pages" is kept for quotes about pages or sections, and
displayed information becomes a feature. A quote that only names the type of site ("landing page", "one-page") is
the goal, not the page structure; a page count of one does not answer the pages category. On non-software projects a
count of design options is a design item. Exclusions are filed by what is excluded. A category that only has
exclusions is not covered. Generic "missing" titles are dropped when the category already has a confirmed item.
Scores are still computed only from the validated items; nothing is capped, frozen or adjusted.

**Providers.** Google's Gemini 3 developer guide recommends keeping temperature at the default of 1.0, so it is not
set. Both providers accepted a `seed` in a live check; Google and Groq describe it as best effort, so it is treated as
a small help, not a guarantee. Retries, timeouts, failover and error handling are unchanged.
Sources: [Gemini 3 developer guide](https://ai.google.dev/gemini-api/docs/gemini-3) (temperature),
[Vertex AI content generation parameters](https://docs.cloud.google.com/vertex-ai/generative-ai/docs/multimodal/content-generation-parameters) (seed is best effort).

**Evaluation matching methodology.** See the docstring of `scripts/consistency_metrics.py`. Items with evidence are
matched across runs by the character spans of their quotes in the request (at least 50% overlap, plus the same
category or a shared title word). Missing items, which have no evidence, match only when they share the category
and either share a title word or both only name the category (final round; before, the category alone was enough). Each run contributes
at most one item per concept. A run without a matching item counts as status "absent", so omissions count as
disagreement. Concept agreement = runs with the most common status ÷ successful runs; case agreement is the mean over
concepts; overall agreement is the mean over all concepts (micro) and over cases (macro). Failed runs are listed and
counted, and agreement is computed over successful runs only. The completeness score uses the website's formula.

## 5. Tests

Actual results on 12 December 2026 (Kaavya's laptop, `D:\brief (2)\brief\.venv`):

| Suite | Before | After |
|---|---|---|
| Backend (pytest) | 301 passed | **478 passed** (301 existing + 177 new), 0 failed |
| Frontend (vitest) | 47 passed | **47 passed**, 0 failed (no frontend code changed) |
| Simulated evaluation | passing | 156/156 checks (`eval_results_simulated.json` is rewritten by every simulated run, as before) |

Final-round tests (47) cover: a goal left out by the AI recovered from a plain statement, and not from hedged, competing or already-used statements; landing-page and one-page quotes with and without structure, from either provider's
filing; "one-page" not answering pages while "5-page" does; design option counts filed the same whichever category
the AI chose, while a wider package stays put; the metrics keeping distinct missing items apart while still matching
reworded ones; budget recovery refusing past, per-unit, monthly, qualified, conditional, alternative and approximate
amounts; small and abbreviated explicit budgets still recovered; deadline alternatives and windows refused; the
sentence splitter; doubtful budgets never confirmed by the AI or by coverage; plain budgets still confirmed; and
question links, checklist links, exact-quote highlighting and the brief staying intact when conflict sides are merged.

New tests in `tests/test_round3_reliability.py` cover: equivalent currency formats (₹, Rs, INR, rupees, k,
thousand, number words, lakh, crore, Indian grouping, USD, EUR, GBP, AED, SGD); incorrect amounts; currency
mismatches; ranges, maximums, minimums and approximations; dates, page counts, quantities, phone numbers and years
that are not money; ambiguous and hedged budgets; explicit and ambiguous deadlines; evidence-based recovery
(budget, deadline, wrong-amount titles, adding a missing budget once, duplicates); irrelevant versus genuinely missing
items; stable categories and exclusions; not_applicable handling; completeness consistency across differently worded
AI outputs; no score inflation for vague requests; page, payment and date contradictions; false-positive prevention
for each rule; review items for uncertain cases; duplicate prevention against AI conflicts; existing evidence
verification; prompt injection; Gemini and Groq settings (default temperature, seed on and off); a malformed AI answer
still returning an error; the Groq fallback getting the same rules; repeat-run metrics and the evaluation script;
generic goal titles from either provider; speed on long repetitive input; and the two named cases (dental budget,
contradictory bakery).

Existing tests changed because the behaviour was corrected (each change is commented in the test):

1. `test_analyze.py::test_conflict_needs_two_verified_quotes` and `test_failover.py::test_fabricated_evidence_from_groq_is_rejected`:
   the fake AI payment conflict with a fabricated quote is still dropped, but the sample request really says "cash on
   pickup only" and "pay online by card", so the rule-based check now reports that conflict. The tests now expect it.
2. `test_final_quality_fix.py::test_confirmed_payment_item_survives_a_conflict_in_the_same_category` and
   `test_stage4_quality.py::test_confirmed_item_inside_a_conflict_leaves_confirmed_scope`: an item that only restates
   one side of a conflict is now merged into the conflict instead of also appearing as an unclear item. It still
   leaves the confirmed scope, which is what these tests protect; unrelated items in the same category stay confirmed.
3. `test_reliability_fix.py::test_coverage_recovers_paraphrased_statements` (one case): "I can spend up to $800" is
   now titled "Budget up to $800" instead of "Budget of $800", so the maximum is preserved.
4. `tests/helpers.py` pins `AI_SEED`, like every other setting.
5. Final round, `test_stage4_quality.py::test_missing_item_already_in_request_is_flagged_for_review`: its example was
   a missing goal for "I need a website for my clothing business". That goal is now confirmed from the request instead
   of being flagged, so the test now checks the review flag with a missing design item ("Attractive and affordable",
   whose words are in the request) and also checks the new goal behaviour. The review flag itself is unchanged.

## 6. Before and after repeated-run evaluation

### 6.1 Final round (code as delivered, 12 December 2026, afternoon)

Methodology: the stricter missing-item matching (section 4). Files, all in `backend/` (git-ignored, nothing deleted):

- Website path, 5 runs x 10 cases: `eval_results_repeat_final2_20261212-145113.json`
- Groq only, 5 runs x 10 cases, 25-second pause: `eval_results_repeat_final2-groq_20261212-145542.json`
- Groq only, clothing recheck after the goal fix: `eval_results_repeat_final2-groq-clothing-recheck_20261212-152836.json`
- Local failover check: `eval_results_failover_20261212.json`
- Earlier reports re-scored with the stricter matching: `*_metrics_v3.json` next to each original

| Measure | Website path (Gemini, Groq on failure) | Groq only |
|---|---|---|
| Successful analyses | **50/50** | **49/50** (1 Groq `upstream_unavailable`, restaurant run 5) |
| Providers used | Gemini 43, **Groq 7 by automatic failover** (Gemini returned real 503 and 429 errors) | Groq 49 |
| Status agreement (micro / macro) | **99.4% / 99.4%** | **93.7% / 94.2%** |
| Lowest case agreement | 96.0% (restaurant) | 87.3% (dental) |
| Max completeness spread | **0 pp** (all 10 cases) | **11 pp** (clothing: 28, 28, 28, 28, 17) |
| Unsupported confirmed requirements | **0** | **0** |
| Bakery page / payment conflict | 5/5 and 5/5 | 5/5 and 5/5 |
| False-positive conflicts (8 cases expecting none) | 0 runs | 0 runs |
| Expectation checks | 775/775 | 761/762 (clothing run 5: goal not confirmed) |
| Mean response time | 3.94 s (failover runs 6 to 10 s) | 4.18 s |

Scores per case, website path: clothing 28, app 22, **dental 89**, **bakery 10**, logo 25, furniture 44, yoga 33,
injection 11, restaurant 22, landscaping 61, identical in all 5 runs of each case. The two disagreements: the
restaurant's "View menu" item appeared in 3 of 5 runs, and one Groq-answered landscaping run added a "Post-launch
support" gap.

Groq only, per case: clothing 28, 28, 28, 28, **17**; app 22 x5; dental 83, 89, 89, 89, 89; bakery 10, 10, 10, 10, 15;
logo 25 x5; furniture 44, 44, 50, 44, 44; yoga 33 x5; injection 11 x5; restaurant 22 x4 (1 failed); landscaping 61 x5.
What varied, read from the saved outputs:
- **Clothing 17**: Groq left the goal out entirely and BriefReady added a "not mentioned" goal gap. This is the
  problem fixed afterwards (section 0, 7b). Re-validating the saved items of that run with the final code gives 28,
  like the other four. A live recheck (5 Groq runs of this case) was then cut short by Groq's rate limit: **3 of 5
  runs were rate-limited**; the 2 that ran confirmed the goal and scored 28 and 22. The 22 comes from a different
  variation: Groq listed the budget as missing instead of reading "affordable" as an unclear budget.
- **Dental 83**: Groq added an unclear "Appointment form fields" item next to the confirmed form, so features was
  partial. That is a legitimate open question, not an error, so it was not suppressed.
- **Furniture 50**: Groq read "simple catalogue website" as a subjective design wish in 1 run.
- **Bakery 15**: Groq added an unclear "Simple design" item in 1 run. Both conflicts were found in every run.
- Agreement is lower than on the website path mostly because Groq adds or drops optional gaps (maintenance,
  platform choice, technical setup) from run to run; these count as disagreement under the stricter matching.

**Effect of the stricter missing-item matching** (same saved runs, only the metric changed): baseline 96.6% to
95.9%; first-round Groq run 97.0% to 96.7%; first-round final website-path run unchanged at 99.8%. The baseline logo
case drops from 100% to 91.1% because two different design gaps are no longer merged. Scores and spreads do not depend
on matching and are unchanged.

**Failover verified locally** (`eval_results_failover_20261212.json`). The real backend (`run.py`) was started four
times with environment overrides for that process only; `.env` and production settings were not touched. Each time a
real request was sent to `/api/analyze` over HTTP:

| Scenario | HTTP | Answered by | Notes |
|---|---|---|---|
| Gemini key invalid, Groq normal | 200 | Groq, `fallbackUsed: true` | Gemini `invalid_api_key` (400), then failover; 9 requirements |
| Gemini timeout forced (1 s budget), Groq normal | 200 | Groq, `fallbackUsed: true` | Gemini `timeout`, then failover; 10 requirements |
| Both keys invalid | 503 | nobody | `all_providers_failed` with each provider's code; clear message; no mock result |
| Configuration restored | 200 | Gemini, `fallbackUsed: false` | normal operation |

The check compared every response, the health endpoint and every server log line against the real key values
without printing them: **no key appeared anywhere**, and the fake test key was not logged either. Logs show only
provider, error code, upstream status and timings. In addition, during the website-path evaluation Gemini really
was unavailable for 7 of 50 requests (503 UNAVAILABLE and 429 RESOURCE_EXHAUSTED after its retries), and Groq answered
all 7 automatically with all checks passing.

### 6.2 First round (morning)

All live runs used the real APIs through the same code path as the website (Gemini first, Groq on failure),
5 runs per case, 10 cases. Raw results for every run are kept in `backend/` (git-ignored, nothing deleted):

- Baseline (code at 854816c): `eval_results_repeat_baseline_20261212-105230.json`
- Baseline metrics recomputed with the final methodology: `eval_results_repeat_baseline_20261212-105230_metrics_v2.json`
- Final (final code): `eval_results_repeat_final_20261212-112000.json`
- Earlier final run before the last two small changes (speed fix, generic goal titles): `eval_results_repeat_final_20261212-111043.json`
- Groq only, final code, 3 runs per case: `eval_results_repeat_final-groq_20261212-112335.json`
- Groq only, first attempt (15 of 30 runs rate-limited): `eval_results_repeat_final-groq_20261212-111508.json`

**Methodology change, stated openly.** My first version matched missing items by title similarity, and flagged
"Five specific pages" quoting "Home, Services, About, Team and Contact" as unsupported because the quote has no
digit. Reading the baseline showed both were weaknesses of the measurement, not of the product: missing items have
no evidence and differently worded titles for the same gap ("Content supply", "Website content provision") were
counted as disagreement, and an enumeration of five pages does back "five pages". I changed the methodology before
measuring the final run and recomputed the baseline with the same final methodology, so the comparison below is
like for like. With the first methodology the baseline read 94.5% agreement and 6 unsupported items.

| Measure (Gemini path, 5 runs x 10 cases) | Baseline | Final |
|---|---|---|
| Successful analyses | 50/50 | 50/50 |
| Provider usage | Gemini 50, Groq 0 | Gemini 50, Groq 0 |
| Requirement status agreement (micro / macro) | 96.6% / 97.6% | **99.8% / 99.8%** |
| Lowest case agreement | 87.1% (bakery) | 98.0% (restaurant) |
| Max completeness score spread | 17 pp (furniture) | **0 pp** |
| Unsupported confirmed requirements | 0 | **0** |
| Bakery page conflict found | 1 of 5 runs | **5 of 5** |
| Bakery payment conflict found | 5 of 5 | 5 of 5 |
| False-positive conflicts (8 cases expecting none) | 0 runs | 0 runs |
| Existing expectation checks passed | 765/775 | **775/775** |
| Mean response time | 2.55 s | 2.18 s |

Per case (scores are the completeness % of each run):

| Case | Baseline agreement | Baseline scores | Final agreement | Final scores |
|---|---|---|---|---|
| vague-clothing | 100% | 28 x5 | 100% | 28 x5 |
| vague-app | 100% | 22 x5 | 100% | 22 x5 |
| **detailed-dental** | 100% | 89 x5 | 100% | 89 x5 |
| **contradictory-bakery** | 87.1% | 15, 10, 15, 15, 15 | 100% | 10 x5 |
| non-website-logo | 100% | 36 x5 | 100% | 36 x5 |
| excluded-furniture | 94.5% | 44, 44, 39, 56, 39 | 100% | 44 x5 |
| ambiguous-yoga | 98.0% | 44, 44, 44, 44, 39 | 100% | 33 x5 |
| prompt-injection | 100% | 11 x5 | 100% | 11 x5 |
| unsupported-restaurant | 96.4% | 22 x5 | 98.0% | 22 x5 |
| mostly-detailed-landscaping | 100% | 61 x5 | 100% | 61 x5 |

What changed in specific cases:
- **Dental (named regression check):** in this baseline the budget was confirmed in all 5 runs (89%), unlike the
  83-89 seen in older files, because Gemini happened to title it with "₹60,000". The bug was still live: the same
  analysis with the title "Budget of 60000 INR" was downgraded. The regression test now checks four title formats
  plus a wrong amount, and all keep the budget covered.
- **Furniture:** the budget was downgraded in 2 of 5 baseline runs ("Budget of 40000 rupees"), and an exclusion filed
  under pages made pages "covered" in 1 run. Both fixed; 44% in every run.
- **Bakery (named regression check):** the AI found the page conflict in 1 of 5 baseline runs; the rules added it in
  the other 4 final runs, so both conflicts appear every time.
- **Yoga:** the score moved from 44 to 33 in every run. "List class timings" is now a feature, so the pages category
  is honestly missing (the landing page's sections were never given). This lowers the score; it was not tuned.
- **Restaurant:** one remaining disagreement: "Display menu" was a separate item in 1 run and part of another item in 4.

Groq only (final code, 3 runs per case at a 20-second pause): 30/30 succeeded, agreement 97.0% (micro) and 97.3%
(macro), 0 unsupported confirmed items, both bakery conflicts in 3 of 3 runs, mean 3.48 s, and **max spread 11 pp
(yoga: 33, 33, 44)**. Gemini and Groq gave the same scores on 8 of 10 cases; the logo case differs (Gemini 36,
Groq 25) and yoga differs in one Groq run. No Groq baseline was measured, so no before-and-after claim is made for Groq.
A first Groq attempt at a 3-second pause lost 15 of 30 runs to Groq's rate limit; that file is kept.

## 7. Acceptance criteria

Final status, measured on the final-round runs (section 6.1). These are results on 10 cases on one day, not
guarantees for every request.

| Target | Result | Evidence |
|---|---|---|
| ≥ 90% requirement status agreement over 5 runs | **Met**: 99.4% on the website path; 93.7% with Groq alone | final2 files |
| Completeness spread ≤ 10 pp per case | **Met on the website path** (0 pp in all 10 cases, including 7 failover runs). **Not met in the measured Groq-only run**: clothing 11 pp. Its cause was fixed afterwards and the saved run re-validates at 0 pp, but a live Groq recheck could not be completed (3 of 5 runs rate-limited), so this is **not claimed as met for Groq alone** | final2-groq and recheck files |
| Zero unsupported confirmed requirements | **Met**: 0 in 50 website-path runs and 49 Groq runs (by this checker; see limits) | same |
| Rule-based detection for page counts, payments and dates | **Met**: bakery both conflicts 5/5 on both providers; no false-positive conflicts | `contradictions.py`, tests |
| Repeat-run evaluation support | **Met** | `evaluate.py --repeat`, `consistency_metrics.py` |
| Regression tests for every new rule | **Met**: 177 new tests | `test_round3_reliability.py` |
| Automatic failover | **Met locally**: invalid key, timeout, both failed, restored; plus 7 real failovers during evaluation | section 6.1 |
| No unresolved regressions | **Met as far as tested**: 478/478 backend, 47/47 frontend, 156/156 simulated, 775/775 live checks on the website path | sections 5, 6 |

## 8. Remaining limitations and risks

- **Live coverage is small.** 10 cases, 5 runs each, on one day. Agreement and spread are measurements on these
  cases, not a promise that every request will be analysed identically. AI output is not deterministic.
- **Groq alone varies more than the website path.** It adds or drops optional items (form fields, maintenance,
  platform choice, "simple" as a style wish) from run to run. These are legitimate readings and were not suppressed.
  The landing-page and logo differences were fixed by evidence-based rules; the clothing goal omission was fixed after
  the Groq run, but its live recheck was cut short by Groq's rate limit. A second Groq variation seen there ("affordable"
  as a missing budget instead of an unclear one) was not changed.
- **The final code was measured live before the goal-recovery fix.** That fix only applies when no item uses the goal
  statement and no confirmed goal exists; re-validating every saved run with the final code changes only the clothing
  outlier. It was confirmed live in 2 Groq runs only.
- **Recovered items carry a "Check this" note.** Budget, deadline and goal recovery confirm the client's own words
  only in plain, single statements; everything else stays as the AI read it.
- **Seeds are best effort.** Google and Groq do not guarantee identical output for a fixed seed; the improvement in
  consistency comes mostly from the deterministic validation.
- **The rules are English, pattern-based and conservative.** They read the common phrasings tested here; other wording
  ("we'd rather not take cards") may be missed and then relies on the AI. Dates are compared only when both are
  calendar dates or both are durations. Rules never invent a conflict from one statement; such cases become review items.
- **The unsupported-requirement checker is independent but simple** (evidence exists, quotes are exact, no expected
  vague phrase, numbers match). It does not judge meaning the way a person would.
- **Money rules are conservative.** An amount with a condition, an alternative, a per-unit or monthly price, or a past
  cost is shown as unclear even when a person might read it as the budget. Bare numbers below 1,000 next to "budget"
  are not read as money; small amounts with a currency ("$500") are.
- **Merging conflict-side items** means a statement in a conflict is shown only inside the conflict, not as its own
  unclear item. This is a visible change in the Requirements tab for contradictory requests.
- **Very long, unusual inputs** (5,000 characters of repeated digits) still take several seconds in the existing
  coverage code; this was already the case before Round 3. The new rules are bounded and tested to stay fast.
- **The live evaluation spends API quota**: about 50 calls per 5-run evaluation. Groq's free tier allowed one full
  5-run pass at a 25-second pause, then rate-limited the recheck.
- **Not deployed**: the Round 2 production deployment is unchanged.

## 9. PowerShell commands for local verification

Run from `D:\brief (2)\brief`.

```powershell
.\.venv\Scripts\Activate.ps1
```

```powershell
cd backend; python -m pytest -q; cd ..
```

```powershell
cd frontend; npx vitest run; cd ..
```

```powershell
cd backend; python scripts/evaluate.py; cd ..
```

```powershell
cd backend; $env:PYTHONIOENCODING="utf-8"; python scripts/evaluate.py --live --repeat 5 --label final --pause 2; cd ..
```

```powershell
cd backend; $env:PYTHONIOENCODING="utf-8"; python scripts/evaluate.py --live --provider groq --repeat 5 --label groq --pause 25; cd ..
```

```powershell
cd backend; $env:PYTHONIOENCODING="utf-8"; python scripts/evaluate.py --metrics-from eval_results_repeat_baseline_20261212-105230.json; cd ..
```

```powershell
git status --short
```

## 10. Manual website testing

Start the backend (`cd backend; python run.py`) and the frontend (`cd frontend; npm run dev`), then open
http://localhost:5173.

1. Paste: `We are Lotus Physio. We need a 3-page website. We also want separate pages for Home, Treatments, About, Team and Contact. Our budget is Rs. 75,000 and we want to launch by 12 February. We will provide all photos and text.`
   Expect a page-count conflict quoting both statements, the budget and deadline confirmed, and no crash.
   (Checked on 12 December: 4 confirmed, 4 missing, 1 conflict, 44%.)
2. Paste the dental request from `eval/cases.json` several times. Budget, timeline, pages, content and hosting
   should be covered every time; only completion criteria is missing (89%).
3. Paste the bakery request several times. Both the pages and payment conflicts should appear every time.
4. Try `Our budget is ₹60k` vs `Our budget is 60 thousand rupees`: both confirmed. Try `Budget around 50k, maybe less`:
   unclear, with a question.
5. Try `Cash on delivery only. We might add online payments later.`: an unclear "Possible payment method conflict"
   with a "Check this" note, not a conflict.
6. Reliability: submit an empty box and a 10-character request (blocked with a message); press Analyse twice quickly;
   press Cancel during analysis; click New request after a result. Nothing should hang or crash.
7. Provider failure without editing `.env`: stop the backend, run `$env:GEMINI_API_KEY="invalid"; python run.py`
   in a new PowerShell window and analyse a request: it should be answered by Groq ("fallback used"). Also set
   `$env:GROQ_API_KEY="invalid"` in that window and restart: a clear "both AI services failed" error, no mock result,
   and the form stays usable. Close that window (the overrides end with it) and start the backend normally: Gemini again.

## 11. Text for the product PDF and README

**Consistent and reliable AI analysis (Round 3).** BriefReady treats every AI answer as untrusted and checks it
with deterministic rules before showing it. Every quote must exist word for word in the client's request. Amounts of
money are compared by meaning, not by text: ₹60,000, 60000 INR, ₹60k and 60 thousand rupees are the same budget, while
₹50,000, $60,000 or "up to ₹60,000" are not. Dates, page counts and quantities are never read as money, and vague or
conditional budgets ("around 50k, maybe less") stay unclear.

When the AI leaves a plainly stated budget or deadline unclear, BriefReady confirms it from the client's own words,
but only when there is exactly one such statement and it has no hedge, condition, exclusion or contradiction.

Three kinds of contradiction are found by rules on every analysis, whichever AI answered: a page count against more
separately requested pages, mutually exclusive payment methods, and different deadlines for the project. Each conflict
quotes both statements and asks one question. Uncertain cases (an approximate count only one page over, an option
"for later") are flagged for the user to check instead of being presented as conclusions.

Completeness is built only from validated items, with stable rules for which category a statement belongs to, so the
same request gets the same score. Gemini 3 is used with Google's recommended default temperature and a best-effort
seed; Groq is the automatic fallback with the same prompt, schema and validation.

**Measured result** (10 evaluation cases x 5 live runs, 12 December 2026, stricter final methodology): on the
website's path requirement status agreement was 99.4% (baseline 95.9% with the same methodology), the largest
completeness score difference between identical requests fell from 17 to 0 percentage points, the bakery page conflict
was found in 5 of 5 runs instead of 1 of 5, all 775 expectation checks passed and no unsupported requirement was
confirmed. Gemini was unavailable for 7 of the 50 requests and Groq answered them automatically. With Groq alone,
agreement was 93.7% and one case varied by 11 points before a fix for that case. These results come from a limited
evaluation and do not guarantee identical results for every request. Backend tests: 478 passing; frontend tests: 47
passing.
