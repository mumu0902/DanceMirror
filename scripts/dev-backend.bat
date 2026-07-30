@echo off
cd /d %~dp0backend
if not exist .venv (
  echo [!] 请先创建虚拟环境: python -m venv .venv
  exit /b 1
)
call .venv\Scripts\activate.bat
if not exist .env copy .env.example .env
python run.py
