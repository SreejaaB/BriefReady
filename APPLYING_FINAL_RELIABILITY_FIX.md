# Applying the final reliability fix (Windows)

`BriefReady_Final_Reliability_Fix.zip` contains the **whole project source** at this version. It does not contain `backend/.env`, the Round 1 PDF, `eval_results*.json`, `node_modules`, `.venv` or build output. Copying it over your folder updates every file and leaves those untouched.

## 1. Stop both servers, then copy (PowerShell)
Extract the ZIP to Downloads first, then:
```powershell
$src  = "$env:USERPROFILE\Downloads\BriefReady_Final_Reliability_Fix\BriefReady"
$dest = Join-Path ([Environment]::GetFolderPath("Desktop")) "brief"
robocopy $src $dest /E /XF .env eval_results*.json
Test-Path "$dest\backend\.env"                 # should print True
Test-Path "$dest\BriefReady_Round1.pdf"        # should print True
Test-Path "$dest\backend\eval_results.json"    # True if you had it: it is not replaced
```

## 2. Check
```powershell
cd "$dest\backend"; .venv\Scripts\Activate.ps1
python -m pytest                    # expect: 301 passed
python scripts\evaluate.py          # SIMULATED: expect 156/156, saved to eval_results_simulated.json
cd "$dest\frontend"
npm test                            # expect: 47 passed
npm run build                       # expect: built without errors
```
No new packages are needed. Your `.env`, API keys, models and failover settings are unchanged.

## 3. Re-run your manual scenarios (live)
Start the backend (`python run.py`) and the frontend (`npm run dev`), then repeat your tests. In particular check:
- "I will provide all photographs and text." stays **Confirmed** under any content-responsibility title.
- The photography request lists the budget and the login/payments/booking exclusion, shows no Payment section or payment question, and scores only its real gaps (each one listed as Missing with a question).
- The branding request lists "luxurious and natural" as Unclear. The brief keeps the three logo concepts, the colours and the mandatory ingredient information, and puts optional wishes under **Preferences (optional)**.
- Items marked "Added by BriefReady" quote your client's exact words. Check them like any other item.
- Under "BriefReady corrected…", no inconsistency warning should appear.

Optional: `python scripts\evaluate.py --live`. If `eval_results.json` already exists, it writes `eval_results_<date-time>.json` instead of replacing it.

Nothing has been committed, pushed or deployed.
