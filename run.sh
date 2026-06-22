#!/usr/bin/env bash
# Run Blacksmith using the PROJECT venv (not global Python).
cd "$(dirname "$0")"
exec .venv/Scripts/python.exe -m uvicorn blacksmith.asgi:application --reload --port 8001
