@echo off
title Jarvis setup
cd /d "%~dp0"
echo.
echo  ===================  Jarvis setup  ===================
echo  This installs everything Jarvis needs into this folder.
echo  It downloads about 1.5 GB, plus 4.6 GB for the AI brain.
echo  You only do this once.
echo.

rem ---- 1. Python: 3.13 if it is there (Jarvis was made with it), else 3.11 or newer
set "PY="
py -3.13 -c "import sys" >nul 2>nul
if not errorlevel 1 set "PY=py -3.13"
if not defined PY (
    py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY=py -3"
)
if not defined PY (
    python -c "import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)" >nul 2>nul
    if not errorlevel 1 set "PY=python"
)
if not defined PY goto :no_python

rem ---- 2. Jarvis's own Python box (.venv) and his packages
if not exist ".venv\Scripts\python.exe" (
    echo  [1/4] Making Jarvis's own Python folder: .venv
    %PY% -m venv .venv
    if errorlevel 1 goto :failed
)
echo  [2/4] Installing the packages. This can take a few minutes.
".venv\Scripts\python.exe" -m pip install --upgrade pip --quiet
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :failed

rem ---- 3. The AI models (voice, ears, wake word)
echo.
echo  [3/4] Downloading the AI models.
".venv\Scripts\python.exe" get_models.py
if errorlevel 1 goto :failed

rem ---- 4. The AI brain, through the free program Ollama
echo.
echo  [4/4] The AI brain.
where ollama >nul 2>nul
if errorlevel 1 goto :no_ollama
ollama pull gemma4:e2b
if errorlevel 1 echo  The AI brain did not download. Run this file again later. Jarvis's commands work without it.
goto :shortcut

:no_ollama
echo  Ollama is not installed. Jarvis's commands work without it, but he cannot chat or answer questions.
echo  To add the AI brain: install Ollama from https://ollama.com/download , then run this file again.

:shortcut
rem ---- A "Jarvis" shortcut on the desktop, with his icon
powershell -NoProfile -Command "$s = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Desktop') + '\Jarvis.lnk'); $s.TargetPath = '%~dp0Jarvis.bat'; $s.WorkingDirectory = '%~dp0'; $s.IconLocation = '%~dp0jarvis.ico'; $s.Save()" >nul 2>nul
echo.
echo  ===================  All done!  ===================
echo  Start Jarvis with the "Jarvis" shortcut on your desktop, or with Jarvis.bat in this folder.
echo  Then say "Hey Jarvis, what can you do?"
echo.
pause
exit /b 0

:no_python
echo  Python 3.13 is needed, and it was not found.
echo  Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
echo  Then run this file again.
echo.
pause
exit /b 1

:failed
echo.
echo  Something went wrong (see the lines above). Check the internet, then run this file again.
echo  Finished steps are not done twice.
echo.
pause
exit /b 1
