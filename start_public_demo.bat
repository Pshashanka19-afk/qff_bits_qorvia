@echo off
echo ========================================================
echo Starting Quantum Whisper with Instant Public Cloudflare Link
echo ========================================================
echo.

if not exist ".venv\Scripts\python.exe" (
    echo Python venv not found at .venv. Using system python...
    start "Quantum Whisper Server" cmd /k "python run.py"
) else (
    start "Quantum Whisper Server" cmd /k ".venv\Scripts\python run.py"
)

echo Waiting 3 seconds for server to start...
timeout /t 3 /nobreak >nul

echo Starting public tunnel...
echo Look for the link ending in .trycloudflare.com below!
echo.
.\cloudflared.exe tunnel --url http://127.0.0.1:5000

