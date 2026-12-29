$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$rootItem = Get-Item -LiteralPath $root
if ($rootItem.LinkType -eq 'Junction') { $root = [string]$rootItem.Target }
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $python)) { throw 'Nova Python runtime is missing.' }
$port = 7788
$envFile = Join-Path $root '.env'
if (Test-Path -LiteralPath $envFile) {
    foreach ($line in Get-Content -LiteralPath $envFile) {
        if ($line -match '^\s*JAVIS_PORT\s*=\s*(\d+)') { $port = [int]$Matches[1] }
        if ($line -match '^\s*NOVA_PRIMARY_HOST\s*=\s*(\S+)') {
            if ($Matches[1] -ne $env:COMPUTERNAME) { throw 'Nova belongs to another host.' }
        }
    }
}
try { $health = Invoke-RestMethod "http://127.0.0.1:$port/health" -TimeoutSec 3 } catch { $health = $null }
if ($health) {
    if ($health.cwd.TrimEnd('\','/') -ne $root.TrimEnd('\','/')) {
        throw 'Port is occupied by a different installation. No second server was started.'
    }
    Write-Output 'Nova is already running.'
    exit 0
}
$existing = Get-CimInstance Win32_Process -Filter "Name='python.exe'" |
    Where-Object { $_.CommandLine -like "*$root*" -and $_.CommandLine -match 'server[/\\]main\.py' }
if ($existing) { Write-Output 'Nova is starting.'; exit 0 }
Start-Process -FilePath $python -ArgumentList '-X','utf8','-u','server/main.py' `
    -WorkingDirectory $root -WindowStyle Hidden `
    -RedirectStandardOutput (Join-Path $root 'server\nova_server.log') `
    -RedirectStandardError (Join-Path $root 'server\nova_server_err.log')
Write-Output 'Nova startup requested.'
