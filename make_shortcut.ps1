# Creates a Desktop shortcut "Sentinex" that runs start_sentinex.ps1. Only writes that one .lnk on your own Desktop.
$root = $PSScriptRoot
$lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Sentinex.lnk'
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$s.TargetPath = (Get-Command powershell.exe).Source
$s.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$root\start_sentinex.ps1`""
$s.WorkingDirectory = $root
$s.Description = 'Start Sentinex'
$s.Save()
Write-Host "Shortcut created: $lnk"
