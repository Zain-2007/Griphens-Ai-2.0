param([switch]$Public, [ValidateSet('Ngrok')][string]$Provider = 'Ngrok')
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $projectRoot '.runtime'
$null = New-Item -Path $runtime -ItemType Directory -Force
$local = 'http://127.0.0.1:8501'
& (Join-Path $PSScriptRoot 'start-api.ps1')
if (!$Public) { return }

$tunnelLog = Join-Path $runtime 'tunnel.err.log'
$tunnelPID = Join-Path $runtime 'tunnel.pid'
$tunnelHeaders = @{'ngrok-skip-browser-warning'='1'}
$tunnelPattern = 'https://[a-z0-9-]+\.ngrok(?:-free\.(?:app|dev)|\.app)'
if (Test-Path -LiteralPath $tunnelPID) {
    $recorded = Get-Content -LiteralPath $tunnelPID
    $existing = Get-Process -Id ([int]$recorded[0]) -ErrorAction SilentlyContinue
    if ($existing -and $existing.StartTime.ToUniversalTime().Ticks -eq [long]$recorded[1] -and (Test-Path $tunnelLog)) {
        $known = [regex]::Match((Get-Content $tunnelLog -Raw | Out-String), $tunnelPattern).Value
        if ($known -and (Invoke-WebRequest "$known/api/health" -UseBasicParsing -TimeoutSec 5 -Headers $tunnelHeaders).StatusCode -eq 200) {
            Write-Output "Public URL $known"
            return
        }
        throw 'The existing tunnel did not pass the health check. Inspect .runtime/tunnel.err.log before restarting it.'
    }
}
$tunnel = Get-Command ngrok.exe -ErrorAction Stop
$tunnelArgs = "http $local --inspect=false --log=stderr --log-format=json"
$connection = Start-Process -FilePath $tunnel.Source `
    -ArgumentList $tunnelArgs -WorkingDirectory $projectRoot `
    -RedirectStandardOutput (Join-Path $runtime 'tunnel.out.log') -RedirectStandardError $tunnelLog `
    -WindowStyle Hidden -PassThru
@($connection.Id, $connection.StartTime.ToUniversalTime().Ticks) | Set-Content $tunnelPID
foreach ($attempt in 1..30) {
    if ($connection.HasExited) { break }
    $log = if (Test-Path $tunnelLog) { Get-Content $tunnelLog -Raw } else { '' }
    $url = [regex]::Match(($log | Out-String), $tunnelPattern).Value
    if ($url) {
        try {
            if ((Invoke-WebRequest "$url/api/health" -UseBasicParsing -TimeoutSec 4 -Headers $tunnelHeaders).StatusCode -eq 200) {
                Write-Output "Public URL $url"
                return
            }
        } catch {
            Start-Sleep -Seconds 1
        }
    } else {
        Start-Sleep -Seconds 1
    }
}
throw "$Provider public health check did not pass. Local FastAPI is available."
