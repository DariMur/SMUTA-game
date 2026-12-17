param(
    [string]$Distribution = 'Ubuntu',
    [string]$LinuxProject = '/home/dasha/smuta-game'
)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$stateFile = Join-Path $projectRoot 'outputs/wsl-keepalive.json'
$keeperAlive = $false
if (Test-Path -LiteralPath $stateFile) {
    $previous = Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json
    $process = Get-Process -Id $previous.processId -ErrorAction SilentlyContinue
    $keeperAlive = $process -and $process.ProcessName -eq 'wsl' -and $process.StartTime.ToUniversalTime().ToString('o') -eq $previous.startedAt
}
if (-not $keeperAlive) {
    $keeper = Start-Process -FilePath 'wsl.exe' -ArgumentList @('-d', $Distribution, '--exec', 'sleep', 'infinity') -WindowStyle Hidden -PassThru
    New-Item -ItemType Directory -Path (Split-Path -Parent $stateFile) -Force | Out-Null
    @{processId=$keeper.Id; startedAt=$keeper.StartTime.ToUniversalTime().ToString('o'); distribution=$Distribution} | ConvertTo-Json | Set-Content -LiteralPath $stateFile -Encoding utf8
}
$ErrorActionPreference = 'Continue'
& wsl.exe -d $Distribution --cd $LinuxProject --exec docker compose up -d
if ($LASTEXITCODE -ne 0) { throw 'Cannot start the game. Check Docker in WSL.' }
Write-Output 'Game started: http://localhost:3000'
