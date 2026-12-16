# Turn OFF start-at-login: removes only the Sentinex shortcut this project created in your Startup folder.
$lnk = Join-Path ([Environment]::GetFolderPath('Startup')) 'Sentinex.lnk'
if (Test-Path $lnk) { Remove-Item $lnk; Write-Host 'Autostart OFF (shortcut removed).' } else { Write-Host 'Autostart was already OFF.' }
