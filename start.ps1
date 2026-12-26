$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
$env:PARCEL_OLLAMA_URL = "http://127.0.0.1:11435"
$env:OLLAMA_HOST = "127.0.0.1:11435"
$env:OLLAMA_NO_CLOUD = "1"
$env:LANGSMITH_TRACING = "false"
$ready = $false
try { $null = Invoke-RestMethod "$env:PARCEL_OLLAMA_URL/api/tags" -TimeoutSec 2; $ready = $true } catch {}
if (!$ready) {
    $localOllama = "D:\RuleCheckLocal\ollama\ollama.exe"
    $command = Get-Command ollama -ErrorAction SilentlyContinue
    if (Test-Path $localOllama) {
        $exe = $localOllama
        if (Test-Path "D:\RuleCheckLocal\models") { $env:OLLAMA_MODELS = "D:\RuleCheckLocal\models" }
    } elseif ($command) { $exe = $command.Source }
    else { throw "Install Ollama from https://ollama.com/download/windows, then run this script again." }
    New-Item -ItemType Directory -Force data | Out-Null
    Start-Process -FilePath $exe -ArgumentList "serve" -WindowStyle Hidden -RedirectStandardOutput "data/ollama-out.log" -RedirectStandardError "data/ollama-error.log"
    for ($i = 0; $i -lt 30; $i++) {
        Start-Sleep -Seconds 1
        try { $null = Invoke-RestMethod "$env:PARCEL_OLLAMA_URL/api/tags" -TimeoutSec 2; $ready = $true; break } catch {}
    }
    if (!$ready) { throw "Ollama did not start. Check data/ollama-error.log." }
}
Write-Host "Dashboard: http://127.0.0.1:8010/"
& .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8010
exit $LASTEXITCODE
