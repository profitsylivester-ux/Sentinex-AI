# Turn ON start-at-login for YOUR user only: puts one visible shortcut in your Startup folder.
# No administrator rights, no registry, no scheduled task. Microphone and speech still start OFF.
$root = $PSScriptRoot
$lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'Sentinex.lnk'
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($lnk)
$s.TargetPath = (Get-Command powershell.exe).Source
$s.Arguments = "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$root\start_sentinex.ps1`""
$s.WorkingDirectory = $root
$s.Description = 'Start Sentinex at login (remove with disable_autostart.ps1)'
$s.Save()
Write-Host "Autostart ON. Shortcut: $lnk"
Write-Host 'Disable any time: .\disable_autostart.ps1 (or delete that shortcut).'
