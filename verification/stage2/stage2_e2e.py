import re, sys, json
from playwright.sync_api import sync_playwright, expect

URL = "http://127.0.0.1:5173/"
OUT = sys.argv[1]
AXE = open("/tmp/e2e/node_modules/axe-core/axe.min.js").read()
results = []
def check(name, cond=True):
    results.append((name, bool(cond)))
    print(("PASS " if cond else "FAIL ") + name)

with sync_playwright() as p:
    browser = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    ctx = browser.new_context(viewport={"width": 1440, "height": 900}, permissions=["clipboard-read", "clipboard-write"])
    page = ctx.new_page()
    errors = []
    page.on("console", lambda m: m.type == "error" and errors.append(m.text))
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(URL)

    expect(page.get_by_text("No analysis yet")).to_be_visible(); check("Empty state shown on load")
    expect(page.get_by_text(re.compile("Backend connected"))).to_be_visible(); check("Footer shows backend connected (Stage 1 health check)")
    expect(page.get_by_text("Privacy", exact=True)).to_be_visible(); check("Privacy notice shown under input")
    page.screenshot(path=f"{OUT}/01-desktop-start.png", full_page=True)

    page.get_by_role("button", name="Analyse Request").click()
    expect(page.get_by_text("Paste a client request to analyse.")).to_be_visible(); check("Empty input shows validation error")

    ta = page.locator("#request-input")
    ta.fill("Build me a mobile app for my gym please.")
    page.get_by_role("button", name="Analyse Request").click()
    expect(page.get_by_text("Analysing request…")).to_be_visible(); check("Loading state shown")
    expect(page.get_by_text("The request could not be analysed")).to_be_visible(); check("Non-sample request shows honest 'engine not connected' error")
    page.screenshot(path=f"{OUT}/02-desktop-error.png", full_page=True)
    page.get_by_role("button", name="Load sample request").click()
    sample_len = len(ta.input_value())
    expect(page.get_by_text(f"{sample_len:,} / 5,000 characters")).to_be_visible(); check(f"Character count correct ({sample_len})")
    page.get_by_role("button", name="Clear").click()
    check("Clear empties input", ta.input_value() == "")
    expect(page.get_by_text("0 / 5,000 characters")).to_be_visible()
    ta.fill("x" * 5001)
    check("Over-limit disables Analyse", page.get_by_role("button", name="Analyse Request").is_disabled())
    page.get_by_role("button", name="Use sample request").click()
    original = ta.input_value()

    page.get_by_role("button", name="Analyse Request").click()
    page.screenshot(path=f"{OUT}/03-desktop-loading.png")
    expect(page.get_by_text("Analysis results")).to_be_visible(timeout=5000); check("Results shown after analysis")
    expect(page.get_by_text("Demonstration data, not AI output")).to_be_visible(); check("Mock-data notice shown")
    expect(page.get_by_text("Review before use")).to_be_visible(); check("Human-review notice shown")
    summary = page.locator("section[aria-labelledby=summary-heading]").inner_text()
    check("Summary counts 6 confirmed / 4 unclear / 5 missing / 2 conflicts / 30%",
          all(s in summary for s in ["6\nConfirmed", "4\nUnclear", "5\nMissing", "2\nConflicts", "30%"]))
    expect(page.get_by_text(re.compile(r"Evidence check: all \d+ quotes found"))).to_be_visible(); check("All evidence quotes validated against request")
    check("Original request panel shows exact submitted text",
          page.locator("#original-request .whitespace-pre-wrap").inner_text() == original)
    page.screenshot(path=f"{OUT}/04-desktop-results.png", full_page=True)
    page.screenshot(path=f"{OUT}/05-desktop-results-top.png")

    # Evidence highlighting: request -> card
    page.locator("mark", has_text="Complete it ASAP").click()
    card = page.locator("#item-u2")
    check("Clicking highlight activates matching requirement card", "ring-2" in card.get_attribute("class"))
    check("Card receives focus", page.evaluate("document.activeElement.id") == "item-u2")
    check("Clicked highlight marked aria-pressed", page.locator("mark", has_text="Complete it ASAP").get_attribute("aria-pressed") == "true")
    # card -> request
    page.locator("#item-c2").get_by_role("button", name=re.compile("with online ordering")).click()
    check("'Show in request' highlights the phrase", page.locator('mark[data-item~="c2"]').first.get_attribute("aria-pressed") == "true")
    # keyboard on mark
    page.locator("mark", has_text="cash on pickup only").focus()
    page.keyboard.press("Enter")
    check("Keyboard Enter on highlight activates conflict card", "ring-2" in page.locator("#item-x2").get_attribute("class"))
    # question related link
    page.locator("#questions").get_by_role("button", name="Budget").click()
    check("Question 'Related' link selects requirement", page.locator('mark[data-item~="u3"]').first.get_attribute("aria-pressed") == "true")
    page.locator("mark", has_text="Complete it ASAP").click()
    page.locator("#original-request").screenshot(path=f"{OUT}/06-evidence-highlight.png")

    # Brief editing
    budget = page.locator("#brief-budget")
    budget.fill("₹40,000 to ₹60,000")
    brief = page.locator("#brief")
    expect(brief.get_by_text("Edited by you")).to_have_count(1); check("Edited brief field labelled 'Edited by you'")
    page.get_by_role("button", name="Revert Budget to the generated text").click()
    check("Revert restores generated value", budget.input_value() == "To be confirmed")
    budget.fill("₹40,000 to ₹60,000")

    # Checklist
    cl = page.locator("#checklist")
    cl.get_by_role("checkbox", name="Build menu page showing items and prices").check()
    expect(cl.get_by_text("1 of 5 completed")).to_be_visible(); check("Checklist tick updates progress")
    cl.get_by_role("button", name="Edit task: Implement online ordering for in-store pickup").click()
    cl.locator("input[id^=edit-]").fill("Implement online ordering for pickup with order confirmation")
    cl.get_by_role("button", name="Save").click()
    expect(cl.get_by_text("Implement online ordering for pickup with order confirmation")).to_be_visible(); check("Checklist item edited")
    cl.locator("#new-task").fill("Set up order notification (method to be confirmed)")
    cl.get_by_role("button", name="Add task").click()
    expect(cl.get_by_text("Added by you")).to_be_visible(); check("New task added and labelled 'Added by you'")
    cl.get_by_role("button", name="Delete task: Test ordering flow end to end on mobile and desktop").click()
    expect(cl.get_by_text("1 of 5 completed")).to_be_visible(); check("Task deleted")
    page.locator("#brief").screenshot(path=f"{OUT}/07-brief-edited.png")
    cl.screenshot(path=f"{OUT}/08-checklist-edited.png")

    check("Original request unchanged after edits", page.locator("#original-request .whitespace-pre-wrap").inner_text() == original)

    # Copy
    page.get_by_role("button", name="Copy full result").click()
    expect(page.get_by_role("button", name="Copied")).to_be_visible()
    clip = page.evaluate("navigator.clipboard.readText()")
    check("Copy full result includes edits and mock disclaimer",
          "₹40,000 to ₹60,000" in clip and "[x] Build menu page" in clip and "Mock demonstration data" in clip and "Set up order notification" in clip)
    page.locator("#questions").get_by_role("button", name="Copy questions").click()
    check("Copy questions copies numbered questions", page.evaluate("navigator.clipboard.readText()").startswith("Client clarification questions"))
    page.get_by_role("button", name="Copy conflicts").click()
    check("Copy conflicts works", "Payment method" in page.evaluate("navigator.clipboard.readText()"))
    page.get_by_role("button", name="Copy original request").click()
    check("Copy original request is exact", page.evaluate("navigator.clipboard.readText()") == original)

    # Accessibility scan of the results page
    page.add_script_tag(content=AXE)
    axe = page.evaluate("axe.run(document, {runOnly: ['wcag2a','wcag2aa','wcag21aa']}).then(r => r.violations.map(v => ({id: v.id, impact: v.impact, n: v.nodes.length, t: v.nodes.slice(0,3).map(n=>n.target.join(' '))})))")
    print("AXE results page:", json.dumps(axe, indent=1))
    check("axe-core WCAG 2.1 AA: no violations on results page", len(axe) == 0)

    # Reset with confirmation
    page.get_by_role("button", name="New request").click()
    dialog = page.get_by_role("dialog", name="Discard your edits?")
    expect(dialog).to_be_visible(); check("New request with edits asks for confirmation")
    page.screenshot(path=f"{OUT}/09-discard-dialog.png")
    page.get_by_role("button", name="Keep editing").click()
    expect(dialog).to_be_hidden()
    check("'Keep editing' keeps edits", budget.input_value() == "₹40,000 to ₹60,000")
    page.get_by_role("button", name="New request").click()
    page.keyboard.press("Escape")
    expect(dialog).to_be_hidden(); check("Escape closes dialog without discarding")
    check("Edits still present after Escape", budget.input_value() == "₹40,000 to ₹60,000")
    page.get_by_role("button", name="New request").click()
    page.get_by_role("button", name="Discard and start new").click()
    expect(page.get_by_text("No analysis yet")).to_be_visible()
    check("Discard returns to empty input", ta.input_value() == "")
    check("Input focused after reset", page.evaluate("document.activeElement.id") == "request-input")

    # No-edit reset skips confirmation
    page.get_by_role("button", name="Use sample request").click()
    page.get_by_role("button", name="Analyse Request").click()
    expect(page.get_by_text("Analysis results")).to_be_visible(timeout=5000)
    check("Fresh analysis has no leftover edits", page.locator("#brief-budget").input_value() == "To be confirmed" and page.locator("#checklist").get_by_text("0 of 5 completed").is_visible())
    page.get_by_role("button", name="New request").click()
    expect(page.get_by_text("No analysis yet")).to_be_visible(); check("New request without edits resets without a dialog")

    page.add_script_tag(content=AXE)
    axe2 = page.evaluate("axe.run(document, {runOnly: ['wcag2a','wcag2aa','wcag21aa']}).then(r => r.violations.map(v => ({id: v.id, n: v.nodes.length})))")
    print("AXE start page:", axe2)
    check("axe-core WCAG 2.1 AA: no violations on start page", len(axe2) == 0)

    # Responsive layouts
    for name, w, h in [("tablet", 820, 1180), ("mobile", 390, 844)]:
        mp = ctx.new_page(); mp.set_viewport_size({"width": w, "height": h})
        mp.goto(URL)
        mp.screenshot(path=f"{OUT}/10-{name}-start.png", full_page=True)
        mp.get_by_role("button", name="Use sample request").click()
        mp.get_by_role("button", name="Analyse Request").click()
        expect(mp.get_by_text("Analysis results")).to_be_visible(timeout=5000)
        overflow = mp.evaluate("document.documentElement.scrollWidth - window.innerWidth")
        check(f"{name} ({w}px): no horizontal page overflow", overflow <= 0)
        mp.screenshot(path=f"{OUT}/11-{name}-results.png", full_page=True)
        mp.screenshot(path=f"{OUT}/12-{name}-results-top.png")
        mp.close()

    check("No console errors", not errors)
    if errors: print(errors)
    browser.close()

failed = [n for n, ok in results if not ok]
print(f"\n{len(results) - len(failed)}/{len(results)} checks passed")
sys.exit(1 if failed else 0)
