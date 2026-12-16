# Restore a backup. Without -Apply it only shows what would change.  Close Sentinex first.
#   .\restore_data.ps1 -File sentinex-backup-20261217-101500.zip          (dry run)
#   .\restore_data.ps1 -File sentinex-backup-20261217-101500.zip -Apply   (restores; old files are kept as *.before-restore-*)
param([Parameter(Mandatory)][string]$File, [switch]$Apply)
$py = Join-Path $PSScriptRoot '.venv\Scripts\python.exe'
$tool = Join-Path $PSScriptRoot 'tools\backup.py'
if ($Apply) {
    $run = Get-CimInstance Win32_Process -Filter "Name like 'python%.exe'" | Where-Object { $_.CommandLine -match 'sentinex\.py' }
    if ($run) { Write-Host 'Close Sentinex before restoring.' -ForegroundColor Red; exit 1 }
    & $py $tool restore $File --apply
} else { & $py $tool restore $File }
