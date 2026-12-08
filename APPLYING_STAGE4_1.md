# Applying Stage 4.1: fixes from the live evaluation (Windows)

This ZIP holds only the changed files: no `backend/.env`, no PDF, no new packages and no frontend changes.

## 1. Stop the backend, then copy the files in (PowerShell)
Extract the ZIP to Downloads first, then:
```powershell
$src  = "$env:USERPROFILE\Downloads\BriefReady_Stage4_1\BriefReady"
$dest = Join-Path ([Environment]::GetFolderPath("Desktop")) "brief"
robocopy $src $dest /E /XF .env
Test-Path "$dest\backend\.env"                 # should print True
Test-Path "$dest\BriefReady_Round1.pdf"        # should print True
```

## 2. Run the tests and the evaluation
```powershell
cd "$dest\backend"
.venv\Scripts\Activate.ps1
python -m pytest                       # expect: 199 passed
python scripts\evaluate.py             # SIMULATED: expect 156/156
python scripts\evaluate.py --live      # LIVE: about 10 to 20 API calls
```
For the live run, expect "non-website-logo" to pass "confirmed: three options". "unsupported-restaurant" should show `SKIP  quotes_rejected_min (simulated only)`, so the live total is out of 155. Live outputs vary between runs, so a different check may occasionally fail. If one does, `eval_results.json` now contains each case's items, so please share it.
