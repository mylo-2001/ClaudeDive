@echo off
chcp 65001 >nul
title ClaudeDive doctor
"%USERPROFILE%\.claude\skills-data\claudedive-python\Scripts\python.exe" -X utf8 "%USERPROFILE%\.claude\skills\screen-copilot\scripts\doctor.py" repair
pause
