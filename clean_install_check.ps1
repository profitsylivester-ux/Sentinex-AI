# Rebuild a throw-away venv from requirements.txt (pinned) and run the full test suite in it.
# Your real .venv is NOT touched. Needs internet (or data\pip-cache for packages already downloaded).
param([string]$Python = '')
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
if (-not $Python) { $Python = (& py -3.11 -c "import sys;print(sys.executable)") }
if (-not $Python -or -not (Test-Path $Python)) { Write-Host 'Python 3.11 not found. Install 3.11.x or pass -Python <path>.' -ForegroundColor Red; exit 1 }
$ver = & $Python -c "import sys;print('%d.%d'%sys.version_info[:2])"
if ($ver -ne '3.11') { Write-Host "Need Python 3.11, found $ver." -ForegroundColor Red; exit 1 }
$venv = Join-Path $root 'data\tmp\clean-venv'
if (Test-Path $venv) { Write-Host "Folder exists: $venv. Delete it yourself first (nothing is deleted automatically)." -ForegroundColor Red; exit 1 }
& $Python -m venv $venv
$vpy = Join-Path $venv 'Scripts\python.exe'
$wheels = Join-Path $root 'data\wheels'
$req = Join-Path $root 'requirements.txt'
$cache = Join-Path $root 'data\pip-cache'
# step 1: use wheels already downloaded and hash-checked in data\wheels (no network); step 2: pip fetches only what is missing
$ErrorActionPreference = 'Continue'
$whl = @(Get-ChildItem $wheels -Filter *.whl -ErrorAction SilentlyContinue | % FullName)
if ($whl.Count) { & $vpy -m pip install --disable-pip-version-check --no-index --no-deps $whl }
& $vpy -m pip install --disable-pip-version-check --cache-dir $cache -r $req
$ErrorActionPreference = 'Stop'
if ($LASTEXITCODE -ne 0) { Write-Host 'INSTALL FAILED' -ForegroundColor Red; exit 1 }
# every top-level pin must be what got installed
$bad = 0
foreach ($line in Get-Content (Join-Path $root 'requirements.txt')) {
    if ($line -match '^([A-Za-z0-9_.-]+)==(\S+)') {
        $v = & $vpy -c "import importlib.metadata as m;print(m.version('$($Matches[1])'))"
        if ($v -ne $Matches[2]) { Write-Host "VERSION MISMATCH $($Matches[1]): wanted $($Matches[2]) got $v" -ForegroundColor Red; $bad++ }
    }
}
Push-Location $root
& $vpy -m pytest -q -p no:cacheprovider
$rc = $LASTEXITCODE
Pop-Location
if ($rc -eq 0 -and $bad -eq 0) { Write-Host 'CLEAN INSTALL CHECK: PASS' -ForegroundColor Green } else { Write-Host 'CLEAN INSTALL CHECK: FAIL' -ForegroundColor Red; exit 1 }
Write-Host "The test venv is at $venv - delete it yourself when you no longer need it."


