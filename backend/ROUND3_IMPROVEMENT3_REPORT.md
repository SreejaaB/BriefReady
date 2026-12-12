# Round 3, Improvement 3: Scope Intelligence and Context-Aware Clarification

Team Marvel, BriefReady. Branch `round-3`, on top of `c36b0a4` (Improvement 2).
Status: implemented and tested on 12 Dec 2026; open-details rule added the same day after the first live run. **All 14 manual browser tests passed** (Sreeja, 12 Dec 2026, section 10). Committed on the `round-3` branch; not merged into main and not deployed. The Groq live evaluation is still pending (quota).

---

## 1. What was wrong before

- **Website-shaped thinking.** The project type was one keyword check (website, app, software or "other"). The word "online", "shop" or "site" anywhere made a request a website, so a logo for a tea *shop* was asked how customers should pay, and flyers that "use the colours from our website" were asked about pages, domain and hosting. Question wording was the same for every project ("What is your target launch date?" for a logo).
- **Questions.** An AI question was kept as long as it was linked to an open item, even "Do you have any other requirements?" or one with invented prices ("Most shop apps cost ₹1,50,000"). Two questions were merged only when their wording was similar or they had exactly the same links, so "What is your budget?" and "How much are you planning to spend?" both stayed, while an uncovered open item got its own template question even when another question already asked the same decision.
- **Priority.** Fixed by category only. Nothing said which decisions hold up which.
- **Scope.** There was no single place that separated confirmed scope from the decisions still open, or said what each open decision affects.

## 2. What Improvement 3 adds

1. **Project profile** (`app/validation/scope.py`). Eight project types are read from the client's own words: website, mobile app, software system, logo and branding, print design, video and animation, marketing and social media, writing and content. Several types make a **mixed** project; none makes it **"Not stated"**. Patterns ask for the deliverable, not a mention: "use our existing logo", "link to our Instagram", "I will write the text", "an application form", a booking system on a website, a website named only as a reference ("colours from our website", "blog posts for our website"), excluded things ("No website needed, just flyers") and injected instructions do not change the type. The exact phrase that shows each type is kept as evidence.
2. **Topics by project type.** A topic is never dropped if the client said anything about it. Otherwise:
   - not a website, app or system (logo, print, video, marketing, writing): no features, pages, domain and hosting, or customer payments;
   - an app or system that is not a website: no pages;
   - a software system or a writing job: no visual design assumed; a software system: no "text and photos" content assumed;
   - "Not stated": nothing project-specific is assumed, and **"What should be delivered"** becomes the first open decision;
   - "We can pay ₹1,50,000" is the client's budget, not customers paying, so it no longer makes Payment relevant;
   - for a logo job the word "logo" names the deliverable, so it no longer counts as answering the design topic.
   Labels and wording follow the type: "Hosting and app store setup" for an app, "When do you need the printed items in hand?" for print, "Who will provide the footage, script, voice-over and music?" for video, and so on.
3. **Context-aware questions.** Every question is checked against the items it is linked to. It is rewritten from the item (quoting the client's words when an item is unclear) when it is generic, shares no wording or concept with its items, contains figures that are not in the request, contains injected instructions, or asks a non-website job about pages or a domain (unless the client's own words mention them). A rewritten question asks for one decision and is linked only to that decision's items. When part of a topic is already confirmed, a named open detail is asked by name ("Could you confirm the ad spend split?") instead of asking for the budget again. An AI impact sentence with invented figures, or with almost no content, is replaced by a fixed sentence for the topic.
4. **Semantic duplicate detection.** Each open item gets a **decision key**. Budget, timeline, goal, pages, content and completion criteria are one decision each; design is split into logo, colours, fonts, mobile and style; hosting into domain, hosting and email; features and other topics into one decision per named topic (so "loyalty points" and "table booking" stay separate even though both are features). Questions that ask for the same decisions are merged and keep every requirement link; a question that asks for more takes the place of a narrower one. An uncovered open item is linked to the question that already asks its decision instead of getting a second question. Each open item ends up in exactly one question.
5. **Dependency-aware priority.** A question is high when it is about a conflict, a scope-critical decision (what is made, features, pages, budget, deadline, payment; for logo, print and video jobs also the design direction; for video the footage) or blocks two or more other open decisions. Design and other preferences are medium, remaining details low. Within a priority: conflicts first, then the questions that block the most open decisions. Each question now carries `blocks` (open decisions that depend on it, for example "page structure and design"), `affects` (scope, effort, budget, timeline) and `priorityReason`, shown in the Clarify tab as "Why this priority".
6. **Scope summary** (`analysis.scope`). Project type with evidence; confirmed scope (only confirmed items, each marked as from the request or from a client answer; preferences marked; exclusions apart); unresolved decisions grouped by decision key, each with its status (conflicting, unclear, not stated), what it affects, whether it is scope-critical, a plain impact sentence with **no estimates**, and the question that asks it. Shown in a new **Project scope** card on the Overview tab and included in "Copy full result".
7. **Open details of confirmed features** (added after the first live run, with the team's approval). A feature the client names stays **confirmed**. When it is only named ("Also loyalty points", "Customers should book appointments") and it is a kind of feature whose rules change the work, the missing rules become a separate **open decision** linked to the feature (`detailOf`), with its own question:
   - booking ("How should table booking work: what can be booked and when, are there any limits, and how are bookings confirmed or cancelled?"), ordering, loyalty and rewards, accounts and sign-in, connections to other systems, and payments with no method named ("Which payment methods should members be able to use, and do you already have a payment provider?");
   - a deadline given only as a duration ("for 3 months") with no start or deadline anywhere: "When should the campaign start?".
   Nothing is added when the client already gave such a detail (in the feature's sentence, the sentence right after it, or any sentence about the same kind of feature: "through a form that emails our reception", "a free time slot", "1 point per ₹100", "UPI or card", "OTP"), when an open item or conflict already covers it, for preferences, exclusions, the client paying for the work, or simple features without business rules (a timetable, reminders). At most 4 are added per analysis. These decisions are scope-critical (features, payment, timeline), appear in the scope card with their own impact, make the Features score partial, are named in the brief ("Still to be agreed: Table booking rules"), and the Requirements tab shows which confirmed requirement each belongs to. In the clarification workflow a resolved answer confirms the detail (the feature was never downgraded), and a vague answer gets a follow-up asking for the same rules.
8. **Prompt.** The system prompt now asks for one decision per question, no already-answered or repeated decisions, and no invented figures in impacts (it stays under the 4,000-character limit checked by the speed tests). Each request carries a fixed project-type hint from the keyword check with the topics that kind of project usually needs. The hint is built only from BriefReady's own labels, never from client text, and says it is a hint only.

## 3. Architecture and data flow

```
request ──▶ AI (Gemini, Groq failover, unchanged) ──▶ normalise_analysis
                                                      ├─ existing Improvement 1 checks (unchanged)
                                                      ├─ project_profile(request)  ──▶ adjust_relevant, gap wording
                                                      └─ build_sections (shared with /api/clarify)
                                                           ├─ completeness (type-aware labels and notes)
                                                           ├─ questions: relevance check → rewrite → decision keys
                                                           │   → merge duplicates → one question per item
                                                           │   → plan_questions (priority, blocks, affects, reason)
                                                           ├─ brief, checklist (unchanged rules)
                                                           └─ build_scope (confirmed vs unresolved)
                                                      └─ consistency_issues (+ scope_issues)
```

Everything new is deterministic and runs without an AI call. `/api/clarify` (Improvement 2) calls the same `build_sections`, so after every applied, revised or removed answer the profile, questions, priorities and scope summary are rebuilt from the same rules. The browser does not send the scope back; the server always recomputes it from the request and the checked items.

## 4. Validation mechanisms

- **Nothing becomes confirmed here.** The scope summary only reads statuses decided by the existing checks (Improvement 1) and the answer checks (Improvement 2). An AI suggestion, a rewritten question or a type hint never confirms anything.
- **Consistency check extended** (`scope_issues`, run on every analysis and every clarification rebuild): every confirmed-scope entry must be a confirmed item; every open item and conflict must appear in the unresolved scope and nothing else may; every scope-critical decision must have a question (while under the 12-question cap); every linked question must exist. The tests require zero issues.
- **Open details** never change a confirmed item, carry no evidence (they are missing information), and must link to an existing requirement (checked in `scope_issues`).
- **No invented figures**: digits in a question or impact that are not in the request or its quotes cause a rewrite or a replaced impact.
- **Idempotence with clarification**: rebuilding with no answers reproduces the questions and the scope summary exactly for all 23 new cases and all 10 earlier cases.
- **Not weakened**: evidence checks, vague and hedge rules, money and date rules, contradiction detection, recovery, injection handling, answer checks and the Gemini to Groq failover are unchanged. All 515 earlier backend tests pass; three assertions were updated for the intended changes (section 6).

## 5. Files

**Backend, new**
- `app/validation/scope.py`: project profile, type-aware topics and wording, decision keys, question relevance, dependency priority, scope summary, scope consistency.
- `tests/test_round3_scope.py`: 33 tests (7 of them for open feature details, including fully specified features that must get no question).
- `eval/scope_cases.json`: the 23-scenario dataset; `eval/build_scope_cases.py`: the script that wrote it and checks that every quote is in its request.
- `scripts/evaluate_scope.py`: simulated and live scope evaluation.

**Backend, modified**
- `app/validation/normalize.py`: question building in `build_sections` (relevance, rewrite, decision-based merging, one question per item, planning, scope), profile-based relevance and gap wording, the deliverable decision for unknown projects, the start-date rule (a duration such as "for 3 months" does not answer "when does it start"), type-aware completeness and brief labels.
- `app/validation/consistency.py`: adds `scope_issues`.
- `app/validation/clarification.py`: follow-up wording uses the type-aware templates, and the detail question for open feature rules.
- `app/services/prompt.py`: question rules and the project-type hint.
- `tests/test_analyze.py`, `tests/test_consistency.py`: updated assertions (section 6).

**Frontend, new**: `src/components/results/ScopePanel.jsx`, `src/utils/scope.js`, `src/__tests__/scope.test.js` (6 tests).
**Frontend, modified**: `RequirementsSection.jsx` ("Open detail of a confirmed requirement: …" on detail cards), `OverviewSection.jsx` (scope card), `ResultsView.jsx` (scope data, "See question" navigation), `QuestionsPanel.jsx` ("Why this priority" line), `utils/formatResult.js` (scope in the full copy).

Four tabs, colours, cards and layout are unchanged. No new dependencies, no database, no authentication, no storage.

## 6. Automated test results (measured 12 Dec 2026)

| Suite | Result |
|---|---|
| Backend `pytest` | **548 passed** (515 existing + 33 new), 0 failed |
| Frontend `vitest` | **73 passed** (67 existing + 6 new) |
| Frontend `oxlint` | clean |
| Frontend `vite build` | succeeds |
| Improvement 1 simulated evaluation `scripts/evaluate.py` | **156/156** (unchanged) |

Existing assertions changed on purpose (no check removed):
1. `test_analyze.py`: the question schema now includes `blocks`, `affects`, `priorityReason`.
2. `test_consistency.py`: the acceptance template now names the project ("…that the website is complete…" instead of "…the work…").
3. `test_consistency.py`: a second timeline statement is linked to the existing deadline question instead of getting a second timeline question, so `questionsAdded` is 4, not 5. This was a duplicate question before.

## 7. Evaluation

### Scenarios (23)
Websites (vague, detailed, already answered, injection, duplicate-heavy, contradictory pages and payment, contradictory deadline), mobile apps (vague, detailed with payment, contradictory budget, several distinct features), software (inventory, vague HR tool), logo, print (with a website reference), video, marketing, writing (with a website reference), mixed logo + website, mixed website + app, mixed logo + business cards, and two requests that never say what should be made.

### Scoring criteria
Ground truth was written from each request alone before the first run: the project types, the **critical** unresolved decisions (change scope, budget or deadline), **other** legitimate open decisions, and **forbidden** topics (already answered, or irrelevant for the type). Matching is by keyword lists in `scripts/evaluate_scope.py` (client quotes removed from the question first):
- **Relevant**: linked to an item, has an impact sentence, matches a listed decision, matches no forbidden topic, not generic.
- **Duplicate**: everything it asks was already asked by one earlier question.
- **Coverage**: a critical decision is covered only if a question asks it **and** it is listed in the scope summary's unresolved decisions.

Transparency notes: the per-case decisions were never changed after the first run. The keyword lists were refined twice during development to remove words that caused false matches regardless of the case ("launch", "example", "logo"; duplicates were first counted against all earlier questions combined, then against one earlier question). Code changes made after looking at results are general rules (section 2), not case-specific. Nothing in the code reads the dataset.

### Results

Two live Gemini runs over the same 23 cases. Run 1 was before the open-details rule (section 2, item 7), run 2 after it. Nothing in the dataset, the ground truth or the scorer was changed between them.

| Metric | Target | Simulated (hand-written AI output, final code) | Live Gemini, run 1 | **Live Gemini, run 2 (final)** |
|---|---|---|---|---|
| Question relevance | ≥ 90% | **96.2%** (127/132) | 96.7% (116/120) | **96.1%** (122/127) |
| Semantic duplicate questions | ≤ 5% | **3.0%** (4/132) | 2.5% (3/120) | **2.4%** (3/127) |
| Coverage of critical decisions | 100% | **100%** (60/60) | 88.3% (53/60) | **100%** (60/60) |
| Project type correct | | 23/23 | 23/23 | 23/23 |
| Invented figures / unbacked confirmed scope / consistency issues | 0 | 0 / 0 / 0 | 0 / 0 / 0 | 0 / 0 / 0 |
| Raw AI questions before BriefReady's checks | | relevance 78.0%, duplicates 11.0% | relevance 96.2%, duplicates 1.9% | relevance 96.5%, duplicates 1.8% |

Files (git-ignored, in `backend/`): `eval_results_scope_simulated_20261212-223835.json`, `eval_results_scope_live_gemini_20261212-221329.json` (run 1), `eval_results_scope_live_gemini_20261212-224425.json` (run 2). Both live runs used Gemini for every case. **Groq was not run** for this improvement; it is pending together with the Improvement 2 Groq re-run when the quota resets: `python -X utf8 scripts/evaluate_scope.py --live --provider groq --label groq`.

What the simulated run means: it measures BriefReady's checks on fixed, deliberately imperfect AI outputs (generic questions, paraphrased duplicates, website questions for a logo or app, invented prices, questions about answered facts). It says nothing about model accuracy. The live runs are the real figures. A live run is one sample: Gemini's output varies between runs, so the figures can move by a few questions.

### What changed between the live runs
Run 1 missed 7 critical decisions, all features or details Gemini marked as settled although the client only named them: the in-app membership payment with no method (gym app); table booking, ordering ahead and loyalty points (restaurant app); booking on a "booking website" (dental deadline case); appointment booking (salon app); the campaign start date when only "for 3 months" is given (marketing). The general open-details rule covers all 7 in run 2; the features stay confirmed.

### Remaining misses (run 2), honestly
- **Relevance (5 of 127):**
  - "How should class booking work…" for the gym app. My ground truth (written before any run) did not list booking rules for that case, so it scores as not relevant. I think the question is legitimate ("book classes" says nothing about limits or cancellations), but I did not change the ground truth to count it.
  - The marketing budget question: the existing budget rule treats "Monthly budget is ₹20,000" as unclear (monthly vs total).
  - Questions on topics my ground truth did not list: marketing design, restaurant-app content, and a print-quantities question ("Can you tell us more about: Print quantities?"), which uses the generic fallback wording.
- **Duplicates (3 of 127):** "How should customers pay?" for "an app for my shop" (existing rule that "shop" implies selling, scored against an earlier features question), and two scorer keyword overlaps (premium design vs style, content in the photography case).
- In the simulated run, the salon app's "appointment booking" question is scored as a duplicate of "Besides booking, which features…", because the scorer sees "features" in both. These are two different decisions (which other features, and how booking works).

## 8. Known limitations

1. Project type and topics come from keyword patterns. Unusual wording can be missed (it then falls back to "Not stated" or to the closest type); every detection shows its evidence phrase.
2. Decision keys are word-based. Two different wordings of one feature ("online booking" vs "appointment scheduling") can stay as two questions.
3. The open-details rule knows six kinds of feature (booking, ordering, loyalty, accounts, connections, payments) and a duration without a start. A named feature of another kind (for example "a chat" or "reports") is not questioned further, and whether a detail was given is a keyword check, so an unusual wording of a detail can still produce the question.
4. The existing exclusion helper used by the older relevance check can blank words across a sentence end; the new profile uses its own clause-bounded version, the old helper was left unchanged.
5. The scope summary gives no numbers by design; it explains what a decision affects, not by how much.
6. Groq has not been evaluated on Improvement 3 yet (quota).
7. Rewritten questions use fixed templates, so they read more generic than a good AI question, but they are always about the linked item.
8. Open details add questions: a request that names many features gets up to 4 extra scope-critical questions.

## 9. Manual website testing

Start the backend (`cd backend`, `..\.venv\Scripts\python run.py`) and the frontend (`cd frontend`, `npx vite`), open http://localhost:5173.

1. **Logo job.** Analyse `We are opening a tea shop called Leaf & Ladle and need a new logo. We like earthy colours. Budget ₹15,000.` Expect in Overview: a **Project scope** card with "Project type: Logo and branding", confirmed items counted, and "Settle these first" listing the timeline and the earthy style. In Clarify: no questions about pages, domain, hosting or how customers pay; the deadline question mentions the final logo files; every question shows "Why ask" and "Why this priority". In "How is this calculated?": Pages, Domain and hosting and Payment are "Not relevant".
2. **See question.** In the scope card, select "See question" on a decision. Expect: the Clarify tab opens at that question.
3. **Unknown project.** Analyse `Design something for our launch next month. It should look premium.` Expect: project type "Not stated" with a note; the first high-priority question asks what should be delivered; no page, domain or hosting questions.
4. **Mixed project.** Analyse `We are a new interior design studio. We need a logo and a 5-page website: Home, Projects, Services, About, Contact. Budget ₹80,000 for both.` Expect: "Website + Logo and branding"; no budget question; a logo style question; website questions such as hosting.
5. **Print with a website reference.** Analyse `Need 500 flyers and 200 posters for our yoga studio's summer offer. Use our existing logo and the colours from our website.` Expect: "Print design"; no pages or hosting questions; the deadline question asks when the printed items are needed.
6. **Duplicates.** Use "Try the sample request" and analyse. Expect: one question per topic (one budget, one deadline); the two conflicts first under High priority, each showing what depends on it.
7. **Clarification still works.** Answer the budget question with `Our total budget is ₹60,000.` and apply. Expect: in Overview the scope card has one more confirmed item and the budget decision is gone from "Settle these first"; no new budget question appears in Clarify.
8. **Vague answer.** Answer the deadline with `Maybe next month, we'll see.` Expect: a follow-up question; the deadline stays under "Settle these first" and "See question" opens the follow-up.
9. **Remove answer.** Remove the budget answer. Expect: the budget decision is back in the scope card and its question is back.
10. **Copy full result.** Expect a "Project scope" section with confirmed scope, unresolved scope-critical decisions and "No cost or time estimates are given…".
11. **Features named without detail.** Analyse `We need an app where customers can book tables and order food ahead. Also loyalty points.` Expect: in Requirements, Table booking, ordering food ahead and Loyalty points are **Confirmed**; under Missing, "Table booking rules", "Ordering ahead details" and "Loyalty points rules", each saying "Open detail of a confirmed requirement: …". In Clarify: one high-priority question for each (for example "How should customers earn and use loyalty points?"). In the scope card they are listed under "Settle these first". In Brief, Confirmed features ends with "Still to be agreed: …".
12. **Fully specified feature.** Analyse `We are Bright Smile Dental. We need a 5-page website: Home, Services, About, Team and Contact. Patients should be able to request an appointment through a form that emails our reception.` Expect: no question about booking rules.
13. **Answering a detail.** In step 11, answer the loyalty question with `One point for every ₹100 spent; 100 points give a free dessert.` and apply. Expect: "Loyalty points rules" becomes Confirmed from the client's answer, Loyalty points stays Confirmed, and no loyalty question is left. Answer the table booking question with `Normal booking, nothing special.` Expect: a follow-up asking again what can be booked and when.
14. **Duration only.** Analyse `Run Instagram posts and Google ads for our gym for 3 months to get more sign-ups.` Expect: the question "When should the campaign start?". Add ` We want to start on 1 March.` to the request and analyse again. Expect: no start-date question.
15. **Mobile width.** Narrow to about 375 px. Expect the scope card stacks without horizontal scrolling.

### What I checked in the browser
Step 1 and step 2 with real Gemini on 12 Dec 2026, before the open-details rule: the scope card showed "Logo and branding", 3 confirmed, 2 critical decisions (timeline, earthy style); Clarify had no page, hosting or payment questions; "See question" opened the timeline question; no console errors. Steps 11 to 14 match automated tests in `tests/test_round3_scope.py` but were not clicked through in the browser. The other steps are covered by automated tests and are left for your manual check.

## 10. Manual verification results

Run by Sreeja in the browser on 12 Dec 2026, with real Gemini, following the steps in section 9. The tests were given one at a time (1 to 4), then as one set (5 to 14). Screenshots were kept by the team for the final submission.

| Test | What it checked | Result |
|---|---|---|
| 1 | Logo job: project type, Not relevant website topics, logo-worded questions, priority explanations | Passed, with 3 minor observations (below) |
| 2 | Scope card "See question" links and confirmed-count navigation | Passed |
| 3 | Unknown project type: "Not stated", "What should be delivered" first, no website or app assumed (score 20%) | Passed |
| 4 | Mixed logo + website project | Passed |
| 5 | Print job with a website reference | Passed |
| 6 | Sample request: one question per decision, conflicts first | Passed |
| 7 | A client answer updates requirements, completeness, scope card, brief and checklist; original request unchanged | Passed |
| 8 | A vague answer gets a follow-up | Passed |
| 9 | Removing an answer restores the open decision | Passed |
| 10 | Copy full result includes the project scope | Passed |
| 11 | Features named without detail stay confirmed; their rules become open decisions | Passed |
| 12 | A fully specified feature gets no extra question | Passed |
| 13 | Answering an open feature detail | Passed |
| 14 | Duration only gets a start-date question; mobile width | Passed |

**Total: 14 passed, 0 failed.** Improvements 1 and 2 kept working throughout (evidence quotes, statuses, the clarification workflow).

Observations recorded for final polishing (not fixed; no code was changed after testing):
1. Test 1: the checklist task "Deliver: Budget limit" is not an actionable task.
2. Test 1: a question asked who will provide the business name, although "Leaf & Ladle" is in the request.
3. Test 1: the earthy-colours question did not begin with the client's quote. This is expected behaviour, and the expected result I wrote for the test was wrong: BriefReady keeps a specific, relevant question in the AI's own words and adds the client's quote only to questions it writes or rewrites itself.

