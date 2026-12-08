# Updating your local BriefReady project to Stage 3

This ZIP has **no** `backend/.env` and **no** `BriefReady_Round1.pdf`, so copying it over your project cannot overwrite your key or delete the PDF. No files were removed between Stage 2 and Stage 3, so copying files over the old ones is enough.

## 1. Stop the running servers
Press `Ctrl + C` in the backend and frontend terminals.

## 2. Copy the new files into your project (PowerShell)
Change the first path if you extracted the ZIP somewhere other than Downloads.

```powershell
$src  = "$env:USERPROFILE\Downloads\BriefReady_Stage3\BriefReady"
$dest = Join-Path ([Environment]::GetFolderPath("Desktop")) "brief"
Test-Path "$dest\backend\.env"     # should print True (your key file)
robocopy $src $dest /E /XF .env
Test-Path "$dest\backend\.env"     # still True: robocopy /E only adds and replaces, it never deletes
```

Prefer File Explorer? Open the extracted `BriefReady` folder, select everything inside it, copy it into `Desktop\brief` and choose **Replace the files in the destination**.

## 3. Check the backend
```powershell
cd "$dest\backend"
.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt     # no new packages in Stage 3; this just confirms
python -m pytest                        # expect: 66 passed (uses a fake Gemini, no key needed)
python scripts/check_gemini.py          # checks your key and model, never prints the key
python scripts/check_gemini.py --analyze   # one real Gemini analysis of a fictional request
```

Optional new settings you may add to `backend\.env` (defaults shown, all optional):
```
GEMINI_TIMEOUT_SECONDS=60
MIN_REQUEST_CHARS=20
LOG_LEVEL=INFO
```

## 4. Try the endpoint
Start the backend with `python run.py`, then in a second PowerShell window:
```powershell
$body = @{ request = "I need a modern website for my bakery with online ordering. Complete it ASAP." } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5001/api/analyze -ContentType "application/json" -Body $body | ConvertTo-Json -Depth 10
```

The frontend is unchanged in this stage and still shows mock data.
