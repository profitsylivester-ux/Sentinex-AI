# Backup memory, reminders, settings, tasks, calendar, config into data\snapshots\ (a new zip each time; nothing is deleted).
& (Join-Path $PSScriptRoot '.venv\Scripts\python.exe') (Join-Path $PSScriptRoot 'tools\backup.py') create
