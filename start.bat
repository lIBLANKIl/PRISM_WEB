@echo off
rem PRISM: start web + API server on this PC, then open the browser.
rem Ollama must already be running with the PRISM model registered.
cd /d "%~dp0server"
if not exist .venv (
  python -m venv .venv
  .venv\Scripts\python -m pip install -r requirements.txt
)
start "" cmd /c "timeout /t 3 >nul & start http://localhost:8000"
.venv\Scripts\python -m uvicorn app:app --host 127.0.0.1 --port 8000
