# Applying the Stage 3.1 Gemini timeout fix

This ZIP holds **only the 18 changed or new files plus this guide**. It has no `backend/.env` and no PDF, so your key and the PDF cannot be overwritten. No files are deleted, and no new packages are needed.

## 1. Stop the backend
Press `Ctrl + C` in the backend terminal.

## 2. Copy the files into your project (PowerShell)
Change the first path if you extracted the ZIP somewhere else.

```powershell
$src  = "$env:USERPROFILE\Downloads\BriefReady_Stage3_1_fix\BriefReady"
$dest = Join-Path ([Environment]::GetFolderPath("Desktop")) "brief"
robocopy $src $dest /E /XF .env
Test-Path "$dest\backend\.env"      # should still print True
```

## 3. Check your backend\.env
- **Remove or raise nothing** about the timeout: keep `GEMINI_TIMEOUT_SECONDS=60` (or delete the line, 60 is the default).
- Optional new settings (defaults shown, you don't have to add them):
  ```
  GEMINI_THINKING_LEVEL=low
  GEMINI_MAX_OUTPUT_TOKENS=8192
  ```

## 4. Run the regression tests
```powershell
cd "$dest\backend"
.venv\Scripts\Activate.ps1
python -m pytest            # expect: 79 passed (Gemini is faked, no key used)
```

## 5. Run the diagnostics with your real key
```powershell
python scripts/diagnose_gemini.py              # 4 timed steps with your settings
python scripts/diagnose_gemini.py --compare    # also tries gemini-3.6-flash and gemini-3.5-flash-lite, and thinking levels
```
- Each step shows total time, **time to first token** (queueing + thinking) and thinking/answer token counts.
- `--compare` makes about 9 extra Gemini requests and ends with the fastest working setting and the `.env` lines to use it.
- Levels a model does not support show as `invalid_model_settings`. That is expected (for example `minimal` on gemini-3.8-flash).
- A report `gemini_diagnostics.json` is saved in `backend/` with timings and counts only (no key, no text). It is git-ignored. You can paste its contents to me if something is still slow.

## 6. Confirm the normal path
```powershell
python scripts/check_gemini.py --analyze
```
You should see `OK in <seconds>` with thinking and answer token counts.
