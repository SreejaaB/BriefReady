# Applying Stage 4: accuracy, consistency and usability (Windows)

This ZIP holds only the changed and new files. It has **no `backend/.env` and no PDF**, so your keys and the PDF cannot be overwritten, and no files are deleted. **No new packages** are needed, and no `.env` changes are needed.

## 1. Stop both servers
Press `Ctrl + C` in the backend and frontend terminals.

## 2. Copy the files in (PowerShell)
Extract the ZIP to your Downloads folder first, then:
```powershell
$src  = "$env:USERPROFILE\Downloads\BriefReady_Stage4\BriefReady"
$dest = Join-Path ([Environment]::GetFolderPath("Desktop")) "brief"
robocopy $src $dest /E /XF .env
Test-Path "$dest\backend\.env"                 # should print True
Test-Path "$dest\BriefReady_Round1.pdf"        # should print True
```
(robocopy exit codes 1 to 3 mean "files copied". They are not errors.)

## 3. Run the regression tests (no API calls)
```powershell
cd "$dest\backend"
.venv\Scripts\Activate.ps1
python -m pytest                         # expect: 183 passed
python scripts\evaluate.py               # SIMULATED: expect 156/156 checks passed (tests the server rules only)
cd "$dest\frontend"
npm test                                 # expect: 30 passed
npm run build
```

## 4. Run the evaluation against the real AI (first live accuracy check)
```powershell
cd "$dest\backend"
python scripts\evaluate.py --live
```
This sends the 10 evaluation requests to Gemini, or to Groq when Gemini fails, which is about 10 to 20 API calls. It prints passed and failed checks per case and which provider answered, and saves `eval_results.json`. These are the only numbers that describe real model accuracy. Please share the printed summary.

## 5. Test the website
Terminal 1: `cd "$dest\backend"; python run.py`
Terminal 2: `cd "$dest\frontend"; npm run dev`
Open http://localhost:5173, then:
1. Paste `I need a website for my clothing business. Make it attractive and affordable. I need it as soon as possible.` and analyse. You should get 1 confirmed item (the website), with attractive, affordable and as soon as possible under **Unclear**, each with a "Why it is unclear" line. No store, payment or login should appear. Payment shows **Not relevant** in Completeness.
2. Use the section bar under the summary tiles to jump between sections, and try it on your phone or in a narrow window.
3. Open **How the score is calculated** under Completeness.
4. In the Project brief, edit a field, then choose **Print or save as PDF**. Only the brief prints. Pick "Save as PDF" as the printer.
5. Analyse the sample request and check that question editing, adding, deleting and the checklist still work.

Nothing has been deployed, committed or pushed.
