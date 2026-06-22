# Run Blacksmith using the PROJECT venv (not global Python).
# Usage:  ./run.ps1
& "$PSScriptRoot\.venv\Scripts\python.exe" -m uvicorn blacksmith.asgi:application --reload --port 8001
