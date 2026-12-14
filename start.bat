@echo off
cd /d %~dp0
if not exist .venv (
  echo Creation de l'environnement Python...
  python -m venv .venv
)
call .venv\Scripts\activate.bat
pip install -q -r requirements.txt
if not exist .env copy .env.example .env >nul
python scripts\seed_demo.py --recall
start "" http://localhost:8000
python -m uvicorn server:app --host 0.0.0.0 --port 8000
