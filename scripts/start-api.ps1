param([ValidateSet(8501,8502)][int]$Port = 8501, [switch]$Isolated)
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $projectRoot '.runtime'
$null = New-Item -Path $runtime -ItemType Directory -Force
if ($Isolated -and $Port -ne 8502) { throw 'The isolated browser preview uses port 8502.' }
$bundle = if ($Isolated) { 'frontend\dist-nova\index.html' } else { 'frontend\dist\index.html' }
if (!(Test-Path (Join-Path $projectRoot $bundle))) { throw 'Build React first.' }
$health = "http://127.0.0.1:$Port/api/health"
try { $existing = Invoke-RestMethod -Uri $health -TimeoutSec 2 } catch { $existing = $null }
if ($existing.status -eq 'ok') { $existing | ConvertTo-Json -Compress; return }
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$arguments = if ($Isolated) { '-m scripts.serve_nova_preview' } else {
    "-m uvicorn license_sahulat.api:app --host 127.0.0.1 --port $Port --no-access-log"
}
$app = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $projectRoot `
    -RedirectStandardOutput (Join-Path $runtime "api-$Port.out.log") `
    -RedirectStandardError (Join-Path $runtime "api-$Port.err.log") -WindowStyle Hidden -PassThru
$marker = if ($Port -eq 8501) { 'app.pid' } else { 'api-stage.pid' }
@($app.Id, $app.StartTime.ToUniversalTime().Ticks) | Set-Content (Join-Path $runtime $marker)
foreach ($attempt in 1..35) {
    if ($app.HasExited) { break }
    try { $ready = Invoke-RestMethod -Uri $health -TimeoutSec 2 } catch { $ready = $null }
    if ($ready.status -eq 'ok') {
        Write-Output "FastAPI on http://127.0.0.1:$Port"
        $ready | ConvertTo-Json -Compress
        return
    }
    Start-Sleep -Seconds 1
}
throw "FastAPI health verification failed. See .runtime/api-$Port.err.log."
