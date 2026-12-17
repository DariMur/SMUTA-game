param(
    [Parameter(Mandatory = $true)][string]$ListenAddress,
    [ValidateRange(1, 65535)][int]$Port = 3000,
    [string]$Distribution = 'Ubuntu'
)

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
$resultPath = Join-Path $projectRoot 'outputs/wsl-lan-status.json'
$result = @{ ok = $false; port = $Port; listenAddress = $ListenAddress }
try {
    $principal = [Security.Principal.WindowsPrincipal]::new([Security.Principal.WindowsIdentity]::GetCurrent())
    if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Run this script from PowerShell as Administrator.'
    }
    $assigned = Get-NetIPAddress -AddressFamily IPv4 -IPAddress $ListenAddress -ErrorAction SilentlyContinue
    if (-not $assigned) { throw 'ListenAddress is not assigned to this Windows computer.' }

    # Windows PowerShell 5 treats WSL's benign proxy notice on stderr as an
    # error even with 2>$null. The native exit code remains authoritative.
    $nativePreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $route = (& wsl.exe -d $Distribution -- ip -4 route get 1.1.1.1 2>$null) -join ' '
        $wslExitCode = $LASTEXITCODE
    } finally { $ErrorActionPreference = $nativePreference }
    if ($wslExitCode -ne 0 -or $route -notmatch '\bsrc\s+([0-9.]+)') { throw 'Cannot determine the WSL IPv4 address.' }
    $linuxAddress = $Matches[1]
    $result.wslAddress = $linuxAddress

    $service = Get-Service iphlpsvc
    if ($service.Status -ne 'Running') { Start-Service iphlpsvc }
    & netsh.exe interface portproxy add v4tov4 "listenaddress=$ListenAddress" "listenport=$Port" "connectaddress=$linuxAddress" "connectport=$Port" protocol=tcp
    if ($LASTEXITCODE -ne 0) { throw 'Failed to configure the WSL port proxy.' }

    $ruleName = 'Codex-Smuta-WSL-' + $Port + '-' + $ListenAddress.Replace('.', '_')
    $rule = Get-NetFirewallRule -Name $ruleName -ErrorAction SilentlyContinue
    if ($rule) {
        Set-NetFirewallRule -Name $ruleName -Enabled True -Action Allow -Profile Any
        $rule | Get-NetFirewallPortFilter | Set-NetFirewallPortFilter -Protocol TCP -LocalPort $Port
        $rule | Get-NetFirewallAddressFilter | Set-NetFirewallAddressFilter -LocalAddress $ListenAddress -RemoteAddress LocalSubnet
    } else {
        New-NetFirewallRule -Name $ruleName -DisplayName "Smuta game: WSL port $Port, local subnet" -Direction Inbound -Action Allow -Enabled True -Protocol TCP -LocalPort $Port -LocalAddress $ListenAddress -RemoteAddress LocalSubnet -Profile Any | Out-Null
    }
    $result.ok = $true
    $result.url = "http://${ListenAddress}:$Port"
} catch {
    $result.error = $_.Exception.Message
} finally {
    New-Item -ItemType Directory -Path (Split-Path -Parent $resultPath) -Force | Out-Null
    $result | ConvertTo-Json | Set-Content -LiteralPath $resultPath -Encoding utf8
}
if (-not $result.ok) { throw $result.error }
