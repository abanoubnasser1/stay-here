@echo off
cd /d "%~dp0"
if exist ".venv\ready" goto run
echo First run: installing, this needs internet...
py -3.12 -m venv .venv || python -m venv .venv || goto fail
".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt || goto fail
echo ok> ".venv\ready"
:run
start "" ".venv\Scripts\pythonw.exe" -m stay_here %*
exit /b 0
:fail
echo Setup failed. Python 3.10 or newer is required: https://www.python.org
pause
exit /b 1
