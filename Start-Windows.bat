@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe py -3.11 -m venv .venv
if not exist .venv\Scripts\python.exe goto failed
if not exist .venv\release-ready (
 .venv\Scripts\python.exe -m pip install -r requirements.txt
 if errorlevel 1 goto failed
 echo installed>.venv\release-ready
)
.venv\Scripts\python.exe start.py
if errorlevel 1 goto failed
exit /b 0
:failed
echo Check Python 3.11, your internet connection and the message above.
pause
exit /b 1
