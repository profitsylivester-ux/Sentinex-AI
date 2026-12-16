# Start Sentinex: checks everything, starts Ollama if needed, then opens the app.
#   .\start_sentinex.ps1          start
#   .\start_sentinex.ps1 -Check   run the checks only (starts nothing)
param([switch]$Check)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$py   = Join-Path $root '.venv\Scripts\python.exe'
$pyw  = Join-Path $root '.venv\Scripts\pythonw.exe'
$app  = Join-Path $root 'sentinex.py'
$modelsDir = [Environment]::GetEnvironmentVariable('OLLAMA_MODELS', 'User')
if (-not $modelsDir) { $modelsDir = Join-Path $root 'models\ollama' }

function Fail([string]$msg) {
    Write-Host "SENTINEX CANNOT START: $msg" -ForegroundColor Red
    if (-not $env:SENTINEX_NO_DIALOG) { try { Add-Type -AssemblyName PresentationFramework
          [void][System.Windows.MessageBox]::Show("$msg`n`nSee SETUP_NEW_PC.md in $root", 'Sentinex cannot start', 'OK', 'Error') } catch {} }
    exit 1
}

# 1. files
if (-not (Test-Path $py))  { Fail "The Python environment is missing ($py). Run clean_install_check.ps1 or see SETUP_NEW_PC.md." }
if (-not (Test-Path $app)) { Fail "sentinex.py is missing in $root." }
foreach ($m in 'models\stt\faster-whisper-small\model.bin', 'models\vad\silero_vad.onnx', 'models\tts\en_US-lessac-medium.onnx') {
    if (-not (Test-Path (Join-Path $root $m))) { Fail "Model file missing: $m. Run: .venv\Scripts\python.exe tools\verify_models.py" }
}
$ErrorActionPreference = 'Continue'
& $py -c "import importlib.util as u,sys;sys.exit(any(u.find_spec(m) is None for m in ('PySide6','faster_whisper','piper','sounddevice','yaml','pydantic')))"
$ErrorActionPreference = 'Stop'
if ($LASTEXITCODE -ne 0) { Fail "A Python package is missing in the environment. Run clean_install_check.ps1." }

# 2. already running?
$running = Get-CimInstance Win32_Process -Filter "Name like 'python%.exe'" | Where-Object { $_.CommandLine -match [regex]::Escape('sentinex.py') }
if ($running -and -not $Check) { Write-Host 'Sentinex is already running.'; exit 0 }

# 3. Ollama
$ollamaExe = (Get-Command ollama -ErrorAction SilentlyContinue).Source
if (-not $ollamaExe) { $c = Join-Path $env:LOCALAPPDATA 'Programs\Ollama\ollama.exe'; if (Test-Path $c) { $ollamaExe = $c } }
function Test-Ollama { try { Invoke-RestMethod 'http://127.0.0.1:11434/api/version' -TimeoutSec 2 | Out-Null; $true } catch { $false } }
if (-not (Test-Ollama)) {
    if (-not $ollamaExe) { Fail 'Ollama is not installed (https://ollama.com). It is needed for chat.' }
    if ($Check) { Write-Host 'Ollama: not running (would be started).' }
    else {
        Write-Host 'Starting Ollama...'
        $env:OLLAMA_MODELS = $modelsDir
        Start-Process $ollamaExe -ArgumentList 'serve' -WindowStyle Minimized
        $ok = $false
        for ($i = 0; $i -lt 30 -and -not $ok; $i++) { Start-Sleep -Seconds 1; $ok = Test-Ollama }
        if (-not $ok) { Fail 'Ollama did not start within 30 seconds.' }
    }
} else { Write-Host 'Ollama: running.' }

# 4. chat model present?
if (Test-Ollama) {
    $model = 'llama3.2:3b'
    try { $s = Get-Content (Join-Path $root 'data\settings.json') -Raw | ConvertFrom-Json; if ($s.chat_model) { $model = $s.chat_model } } catch {}
    $tags = (Invoke-RestMethod 'http://127.0.0.1:11434/api/tags').models.name
    if ($tags -notcontains $model) { Fail "Chat model '$model' is not installed in Ollama. Run: ollama pull $model" }
    Write-Host "Chat model: $model present."
    # warn if models live on C: although D: is intended (D-004)
    $cBlobs = Join-Path $env:USERPROFILE '.ollama\models\blobs'
    if ((Test-Path $cBlobs) -and -not (Get-ChildItem (Join-Path $modelsDir 'blobs') -ErrorAction SilentlyContinue)) {
        Write-Host "WARNING: Ollama is storing models on C: ($cBlobs), not $modelsDir. See SETUP_NEW_PC.md section 'Move Ollama models to D:'." -ForegroundColor Yellow
    }
}
if ($Check) { Write-Host 'All checks passed.'; exit 0 }

# 5. start the app (no console window). Microphone and speech stay off until you enable them in the app.
Start-Process $pyw -ArgumentList "`"$app`"" -WorkingDirectory $root
Write-Host 'Sentinex started.'
