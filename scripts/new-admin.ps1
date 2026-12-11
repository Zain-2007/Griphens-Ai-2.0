$ErrorActionPreference = 'Stop'
$project = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
$runtime = Join-Path $project '.runtime'
$null = New-Item -ItemType Directory -Path $runtime -Force
$credential = Join-Path $runtime 'operator-admin.dpapi'
if ((Test-Path -LiteralPath $credential) -or (Test-Path -LiteralPath (Join-Path $project '.env'))) {
    throw 'Admin setup already exists. Use the interactive password command to change it.'
}
$random = [System.Security.Cryptography.RandomNumberGenerator]::Create()
$bytes = New-Object byte[] 32
try {
    $random.GetBytes($bytes)
    $password = [Convert]::ToBase64String($bytes)
    $protected = ConvertTo-SecureString -String $password -AsPlainText -Force
    $encrypted = ConvertFrom-SecureString -SecureString $protected
    Push-Location $project
    try {
        $password | & (Join-Path $project '.venv\Scripts\python.exe') -m scripts.new_admin --from-stdin
        if ($LASTEXITCODE -ne 0) { throw 'Could not create the admin password hash.' }
        $encrypted | Set-Content -LiteralPath $credential -Encoding ASCII
        Write-Output 'Encrypted operator password saved under .runtime\operator-admin.dpapi.'
    } finally {
        Pop-Location
        $protected.Dispose()
    }
} finally {
    [Array]::Clear($bytes, 0, $bytes.Length)
    $random.Dispose()
    Remove-Variable -Name password -ErrorAction SilentlyContinue
}
