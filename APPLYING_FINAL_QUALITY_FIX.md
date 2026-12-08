# Applying the final quality fix (Windows)

`BriefReady_Final_Quality_Fix.zip` contains the **whole project source** at this version. It does not contain `backend/.env`, the Round 1 PDF, `eval_results*.json`, `node_modules`, `.venv` or build output. Copying it over your folder updates every file and leaves those untouched.

## 1. Stop both servers, then copy (PowerShell)
Extract the ZIP to Downloads first, then:
```powershell
$src  = "$env:USERPROFILE\Downloads\BriefReady_Final_Quality_Fix\BriefReady"
$dest = Join-Path ([Environment]::GetFolderPath("Desktop")) "brief"
robocopy $src $dest /E /XF .env eval_results*.json
Test-Path "$dest\backend\.env"                 # should print True
Test-Path "$dest\BriefReady_Round1.pdf"        # should print True
Test-Path "$dest\backend\eval_results.json"    # True if you had it: it is not replaced
```
If you haven't applied Stage 4.3's cleanup yet, also run:
```powershell
$r = "$dest\frontend\src\components\results"
Remove-Item "$r\SectionNav.jsx", "$r\AnalysisSummary.jsx", "$r\RequirementSection.jsx", "$r\ConflictsPanel.jsx" -ErrorAction SilentlyContinue
```

## 2. Check
```powershell
cd "$dest\backend"; .venv\Scripts\Activate.ps1
python -m pytest                    # expect: 239 passed
python scripts\evaluate.py          # SIMULATED: expect 156/156, saved to eval_results_simulated.json
cd "$dest\frontend"
npm test                            # expect: 44 passed
npm run build                       # expect: built without errors
```
No new packages are needed. Your existing `.env` settings and API configuration are unchanged.

## 3. Re-run your manual scenarios (live)
Start the backend (`python run.py`) and the frontend (`npm run dev`), then repeat the six manual tests. In particular check:
- "Use a white background, black text and Arial font." and the measurable completion sentence stay **Confirmed**.
- The PureGlow request gives a brief with "Confirmed deliverables" and no Pages section.
- No question asks for completion criteria or brand colours you already gave.

Optional: `python scripts\evaluate.py --live`. If `eval_results.json` already exists, it writes `eval_results_<date-time>.json` instead of replacing it.

Nothing has been committed, pushed or deployed.
