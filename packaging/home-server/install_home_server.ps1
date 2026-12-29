#Requires -Version 5.1
<#
.SYNOPSIS
    Cài đặt Nova Server tự khởi động khi mở máy trên Windows (máy ở nhà).
.DESCRIPTION
    1. Kiểm tra Python & tạo .venv + cài requirements.txt (nếu chưa có).
    2. Chuẩn bị .env và gán NOVA_PRIMARY_HOST = tên máy hiện tại.
    3. Cài đặt Startup shortcut + Task Scheduler Watchdog (mỗi 1 phút + AtLogOn).
    4. Khởi động Nova Server và kiểm tra /health.
#>
$ErrorActionPreference = 'Stop'

$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$root = (Resolve-Path (Join-Path $scriptDir '..\..')).Path
Write-Host "=== CAI DAT NOVA SERVER CHO MAY O NHA ===" -ForegroundColor Cyan
Write-Host "Thu muc Nova : $root"
Write-Host "Ten may      : $env:COMPUTERNAME"

# 1. Kiem tra Python & .venv
$venvPy = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPy)) {
    Write-Host "`n[1/4] Dang tao moi truong Python (.venv) va cai thu vien..." -ForegroundColor Yellow
    $sysPy = Get-Command python -ErrorAction SilentlyContinue
    if (-not $sysPy) {
        throw "Khong tim thay Python trong PATH. Vui long cai Python 3.12+ (tich 'Add Python to PATH') roi chay lai."
    }
    & $sysPy.Source -m venv (Join-Path $root '.venv')
    & $venvPy -m pip install --upgrade pip
    $reqFile = Join-Path $root 'requirements.txt'
    if (Test-Path -LiteralPath $reqFile) {
        & $venvPy -m pip install -r $reqFile
    }
} else {
    Write-Host "`n[1/4] Da co san .venv: $venvPy" -ForegroundColor Green
}

# 2. Chuan bi .env va gan NOVA_PRIMARY_HOST cho may hien tai
Write-Host "`n[2/4] Dang cap nhat cau hinh .env cho may $env:COMPUTERNAME..." -ForegroundColor Yellow
$envFile = Join-Path $root '.env'
$envExample = Join-Path $root '.env.example'
if (-not (Test-Path -LiteralPath $envFile)) {
    if (Test-Path -LiteralPath $envExample) {
        Copy-Item -LiteralPath $envExample -Destination $envFile
    } else {
        Set-Content -LiteralPath $envFile -Value "JAVIS_HOST=127.0.0.1`r`nJAVIS_PORT=7788`r`n" -Encoding UTF8
    }
}

$lines = Get-Content -LiteralPath $envFile -Encoding UTF8
$hasHost = $false
$port = 7788
$newLines = foreach ($line in $lines) {
    if ($line -match '^\s*JAVIS_PORT\s*=\s*(\d+)') {
        $port = [int]$Matches[1]
    }
    if ($line -match '^\s*NOVA_PRIMARY_HOST\s*=') {
        $hasHost = $true
        "NOVA_PRIMARY_HOST=$env:COMPUTERNAME"
    } else {
        $line
    }
}
if (-not $hasHost) {
    $newLines = @($newLines) + "NOVA_PRIMARY_HOST=$env:COMPUTERNAME"
}
Set-Content -LiteralPath $envFile -Value $newLines -Encoding UTF8
Write-Host "Da gan NOVA_PRIMARY_HOST=$env:COMPUTERNAME (cong $port)." -ForegroundColor Green

# 3. Cai dat Startup VBS + Task Scheduler Watchdog
Write-Host "`n[3/4] Dang cai dat tu dong khoi dong khi mo may..." -ForegroundColor Yellow
$startScript = Join-Path $root 'tools\start_nova.ps1'
if (-not (Test-Path -LiteralPath $startScript)) {
    throw "Khong tim thay $startScript"
}

$startupDir = [Environment]::GetFolderPath('Startup')
$vbsPath = Join-Path $startupDir 'NovaCloudServer.vbs'
$vbsContent = @"
Set WshShell = CreateObject("WScript.Shell")
WshShell.Run "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File ""$startScript""", 0, False
"@
Set-Content -LiteralPath $vbsPath -Value $vbsContent -Encoding ASCII
Write-Host "Da tao Startup script: $vbsPath" -ForegroundColor Green

$taskName = 'NovaCloudWatchdog'
try {
    $action = New-ScheduledTaskAction -Execute 'wscript.exe' -Argument "`"$vbsPath`""
    $triggerLogon = New-ScheduledTaskTrigger -AtLogOn
    $triggerRepeat = New-ScheduledTaskTrigger -Once -At (Get-Date).AddMinutes(1) -RepetitionInterval (New-TimeSpan -Minutes 1)
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
    Register-ScheduledTask -TaskName $taskName -Action $action -Trigger @($triggerLogon, $triggerRepeat) -Settings $settings -Force | Out-Null
    Write-Host "Da dang ky Task Scheduler: $taskName (tu chay khi mo may + giu song moi phut)." -ForegroundColor Green
} catch {
    Write-Warning "Khong dang ky duoc Task Scheduler (co the can chay quyen Administrator): $($_.Exception.Message)"
    Write-Host "Startup folder ($vbsPath) van hoat dong binh thuong khi mo may." -ForegroundColor Yellow
}

# 4. Khoi dong va kiem tra /health
Write-Host "`n[4/4] Dang khoi dong Nova Server va kiem tra /health..." -ForegroundColor Yellow
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $startScript

$healthy = $false
for ($i = 1; $i -le 15; $i++) {
    Start-Sleep -Seconds 2
    try {
        $h = Invoke-RestMethod "http://127.0.0.1:$port/health" -TimeoutSec 3
        if ($h.status -eq 'ok') {
            $healthy = $true
            break
        }
    } catch {}
}

if ($healthy) {
    Write-Host "`n=== HOAN TAT! NOVA SERVER DANG CHAY ===" -ForegroundColor Green
    Write-Host "Truy cap tren may: http://127.0.0.1:$port" -ForegroundColor Cyan
    Write-Host "Tu gio cu mo may o nha la Nova Server se tu dong chay ngam." -ForegroundColor Cyan
} else {
    Write-Warning "Server dang khoi dong hoac chua phan hoi kip sau 30s. Kiem tra log tai: $root\server\nova_server_err.log"
}
