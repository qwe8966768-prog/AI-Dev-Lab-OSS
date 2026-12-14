@echo off
python "%~dp0handoff.py" %*
exit /b %errorlevel%
