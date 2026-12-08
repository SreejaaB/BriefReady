# Applying Stage 4.2: fixes from the second live evaluation (Windows)

This ZIP holds only the changed files: no `backend/.env`, no PDF, no new packages and no frontend changes.

## 1. Stop the backend, then copy the files in (PowerShell)
Extract the ZIP to Downloads first, then:
```powershell
$src  = "$env:USERPROFILE\Downloads\BriefReady_Stage4_2\BriefReady"
$dest = Join-Path ([Environment]::GetFolderPath("Desktop")) "brief"
robocopy $src $dest /E /XF .env
Test-Path "$dest\backend\.env"                 # should print True
Test-Path "$dest\BriefReady_Round1.pdf"        # should print True
```

## 2. Run the tests and the evaluation
```powershell
cd "$dest\backend"
.venv\Scripts\Activate.ps1
python -m pytest                       # expect: 208 passed
python scripts\evaluate.py             # SIMULATED: expect 156/156
python scripts\evaluate.py --live      # LIVE: about 10 to 20 API calls
```
For the live run, "detailed-dental" should now pass "completeness covered: pages". The live total is still out of 155, with 1 SKIP for "unsupported-restaurant". The bakery pages conflict depends on the model, so it may pass or fail from run to run; this is recorded as a known limitation. Your `utf-8` fix in `tests/test_evaluation.py` is included, so copying these files keeps it.

## 3. Restart the backend
```powershell
python run.py
```
Nothing has been committed, pushed or deployed.
