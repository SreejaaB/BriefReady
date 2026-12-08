# Applying Stage 4.3: UI/UX redesign (Windows)

This ZIP holds only the changed frontend files and the updated README and DEVELOPMENT_LOG. It contains no `backend/.env`, no PDF, no `eval_results.json` and no backend changes. No new packages are needed.

## 1. Stop both servers, then copy the files in (PowerShell)
Extract the ZIP to Downloads first, then:
```powershell
$src  = "$env:USERPROFILE\Downloads\BriefReady_Stage4_3\BriefReady"
$dest = Join-Path ([Environment]::GetFolderPath("Desktop")) "brief"
robocopy $src $dest /E /XF .env
Test-Path "$dest\backend\.env"                 # should print True
Test-Path "$dest\BriefReady_Round1.pdf"        # should print True
```

## 2. Remove the four replaced components
```powershell
$r = "$dest\frontend\src\components\results"
Remove-Item "$r\SectionNav.jsx", "$r\AnalysisSummary.jsx", "$r\RequirementSection.jsx", "$r\ConflictsPanel.jsx" -ErrorAction SilentlyContinue
```
Keep `RequirementsSection.jsx` (with an "s"): that is the new one.

## 3. Check
```powershell
cd "$dest\frontend"
npm test              # expect: 42 passed
npm run build         # expect: built without errors
cd "$dest\backend"
.venv\Scripts\Activate.ps1
python -m pytest      # expect: 208 passed (backend unchanged)
```

## 4. Run and try it
Terminal 1: `cd "$dest\backend"; .venv\Scripts\Activate.ps1; python run.py`
Terminal 2: `cd "$dest\frontend"; npm run dev`, then open http://localhost:5173

Please check with one live analysis:
- Overview, Requirements, Clarify and Brief all show your results.
- Clicking a highlighted phrase opens the matching card.
- Edits stay when you switch tabs.
- **Print or save as PDF** shows only the brief with your edits.

Nothing has been committed, pushed or deployed.
