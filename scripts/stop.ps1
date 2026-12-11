param([switch]$AppOnly, [switch]$TunnelOnly)
$ErrorActionPreference = 'Stop'
$runtime = Join-Path $PSScriptRoot '..\.runtime'
if (!$AppOnly -and !$TunnelOnly) {
    $names = @('tunnel', 'app')
} elseif ($AppOnly) {
    $names = @('app')
} else {
    $names = @('tunnel')
}
foreach ($name in $names) {
    $path = Join-Path $runtime "$name.pid"
    if (!(Test-Path -LiteralPath $path)) { continue }
    $recorded = Get-Content -LiteralPath $path
    $process = Get-Process -Id ([int]$recorded[0]) -ErrorAction SilentlyContinue
    if ($process -and $process.StartTime.ToUniversalTime().Ticks -eq [long]$recorded[1]) {
        if ($name -eq 'app' -and $process.ProcessName -eq 'python') {
            & "$env:SystemRoot\System32\taskkill.exe" /PID $process.Id /T /F | Out-Null
            if ($LASTEXITCODE -ne 0) { throw 'Could not stop the verified Streamlit process tree.' }
        } elseif ($name -eq 'tunnel' -and $process.ProcessName -in @('cloudflared', 'ngrok')) {
            $process.Kill()
        }
        $null = $process.WaitForExit(5000)
    }
    Remove-Item -LiteralPath $path
}
