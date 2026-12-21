@echo off
title Jarvis
cd /d "%~dp0"
".venv\Scripts\python.exe" jarvis.py
rem Pause only when something went wrong, so you can read the error. After "goodbye" the window closes.
if errorlevel 1 pause
