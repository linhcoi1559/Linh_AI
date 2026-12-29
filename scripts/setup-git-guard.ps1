# Setup Nova Git Guard hooks
$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
git -C $RepoRoot config core.hooksPath scripts/git-hooks
$HostName = ($env:COMPUTERNAME).ToUpper()
if (($HostName -eq "DESKTOP-888H60D") -or ($HostName -eq "DESKTOP-9J22EEU")) {
    Write-Host "[NOVA GIT GUARD] Da kich hoat che do MAY ADMIN ($HostName): Cho phep auto-sync nhanh 'nova', khoa nhanh 'main'." -ForegroundColor Green
} else {
    Write-Host "[NOVA GIT GUARD] Da kich hoat che do MAY NHAN SU ($HostName): Khoa push truc tiep vao 'main' va 'nova'. Vui long push qua nhanh 'feat/...'." -ForegroundColor Yellow
}
