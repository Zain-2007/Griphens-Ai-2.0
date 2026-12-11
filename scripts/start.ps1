param([switch]$Public, [ValidateSet('Cloudflare','Ngrok')][string]$Provider = 'Cloudflare')
$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $projectRoot '.runtime'
$null = New-Item -Path $runtime -ItemType Directory -Force
$python = Join-Path $projectRoot '.venv\Scripts\python.exe'
$local = 'http://127.0.0.1:8501'
$health = "$local/_stcore/health"

try {
    $response = Invoke-WebRequest -Uri $health -UseBasicParsing -TimeoutSec 2
} catch {
    $response = $null
}
if (!$response -or $response.StatusCode -ne 200) {
    $arguments = '-m streamlit run app.py'
    $app = Start-Process -FilePath $python -ArgumentList $arguments -WorkingDirectory $projectRoot `
        -RedirectStandardOutput (Join-Path $runtime 'streamlit.out.log') `
        -RedirectStandardError (Join-Path $runtime 'streamlit.err.log') -WindowStyle Hidden -PassThru
    @($app.Id, $app.StartTime.ToUniversalTime().Ticks) | Set-Content (Join-Path $runtime 'app.pid')
    $ready = $false
    foreach ($attempt in 1..25) {
        try {
            $ready = (Invoke-WebRequest -Uri $health -UseBasicParsing -TimeoutSec 2).StatusCode -eq 200
        } catch {
            Start-Sleep -Seconds 1
        }
        if ($ready) { break }
    }
    if (!$ready) { throw 'Streamlit health check did not become ready. See .runtime/streamlit.err.log.' }
}
Write-Output "Local URL $local"
if (!$Public) { return }

$tunnelLog = Join-Path $runtime 'tunnel.err.log'
$tunnelPID = Join-Path $runtime 'tunnel.pid'
$tunnelHeaders = @{}
$tunnelPattern = 'https://[a-z0-9-]+\.trycloudflare\.com'
if ($Provider -eq 'Ngrok') {
    $tunnelHeaders['ngrok-skip-browser-warning'] = '1'
    $tunnelPattern = 'https://[a-z0-9-]+\.ngrok(?:-free\.(?:app|dev)|\.app)'
}
if (Test-Path -LiteralPath $tunnelPID) {
    $recorded = Get-Content -LiteralPath $tunnelPID
    $existing = Get-Process -Id ([int]$recorded[0]) -ErrorAction SilentlyContinue
    if ($existing -and $existing.StartTime.ToUniversalTime().Ticks -eq [long]$recorded[1] -and (Test-Path $tunnelLog)) {
        $known = [regex]::Match((Get-Content $tunnelLog -Raw | Out-String), $tunnelPattern).Value
        if ($known -and (Invoke-WebRequest "$known/_stcore/health" -UseBasicParsing -TimeoutSec 5 -Headers $tunnelHeaders).StatusCode -eq 200) {
            Write-Output "Public URL $known"
            return
        }
        throw 'The existing tunnel did not pass the health check. Inspect .runtime/tunnel.err.log before restarting it.'
    }
}
$tunnel = if ($Provider -eq 'Ngrok') { Get-Command ngrok.exe -ErrorAction Stop } else { Get-Command cloudflared.exe -ErrorAction Stop }
$tunnelArgs = if ($Provider -eq 'Ngrok') {
    "http $local --inspect=false --log=stderr --log-format=json"
} else {
    "tunnel --protocol http2 --url $local"
}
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
            if ((Invoke-WebRequest "$url/_stcore/health" -UseBasicParsing -TimeoutSec 4 -Headers $tunnelHeaders).StatusCode -eq 200) {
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
throw "$Provider public health check did not pass. Local Streamlit is available."
