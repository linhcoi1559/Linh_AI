# ============================================================
# NOVA OS - THIẾT LẬP MÔI TRƯỜNG PHÁT TRIỂN (DÀNH CHO NHÂN SỰ MỚI)
# Tự động hóa 100% cho AI Agent hoặc Lập trình viên mới
# ============================================================
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$Root = Split-Path -Parent $PSScriptRoot

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "🚀 ĐANG KHỞI TẠO MÔI TRƯỜNG PHÁT TRIỂN NOVA OS (DEV SETUP)..." -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

# ------------------------------------------------------------
# 1. Kích hoạt Git Guard (Pre-push Hook)
# ------------------------------------------------------------
Write-Host "[1/6] Kích hoạt chốt chặn bảo vệ nhánh (Git Guard)..." -ForegroundColor Yellow
try {
    & git -C $Root config core.hooksPath ".githooks"
    $existingRole = & git -C $Root config nova.role
    if ($existingRole -eq "admin") {
        Write-Host "  -> Giữ nguyên quyền 'admin' cho máy hiện tại." -ForegroundColor Green
    } else {
        & git -C $Root config nova.role "member"
        Write-Host "  -> Thành công: Đã bật Pre-push hook! Nhánh 'nova' và 'main' đã được bảo vệ (role: member)." -ForegroundColor Green
    }
} catch {
    Write-Host "  -> Lỗi khi thiết lập Git config: $_" -ForegroundColor Red
}

# ------------------------------------------------------------
# 2. Khởi tạo file cấu hình .env an toàn
# ------------------------------------------------------------
Write-Host "[2/6] Kiểm tra file cấu hình môi trường .env..." -ForegroundColor Yellow
$envFile = Join-Path $Root ".env"
$envExample = Join-Path $Root ".env.example"

if (-not (Test-Path $envFile)) {
    if (Test-Path $envExample) {
        Copy-Item $envExample $envFile
        Write-Host "  -> Đã tạo mới file .env từ .env.example (mặc định LARK_BOT_ENABLED=0 an toàn)." -ForegroundColor Green
    } else {
        Write-Host "  -> Cảnh báo: Không tìm thấy .env.example" -ForegroundColor DarkYellow
    }
} else {
    Write-Host "  -> File .env đã tồn tại trên máy, giữ nguyên cấu hình hiện tại." -ForegroundColor Green
}

# ------------------------------------------------------------
# 3. Đồng bộ tri thức & kỹ năng công ty (Company Knowledge Base)
# ------------------------------------------------------------
Write-Host "[3/6] Đồng bộ tri thức công ty vào Brain Default..." -ForegroundColor Yellow
$tmplDir = Join-Path $Root "templates\company_knowledge"
$brainDefault = Join-Path $Root "brains\Brain Default"

try {
    if (-not (Test-Path $brainDefault)) {
        New-Item -ItemType Directory -Path $brainDefault -Force | Out-Null
    }

    if (Test-Path $tmplDir) {
        # 1. Wiki công ty (SOP, tài liệu, chính sách)
        if (Test-Path "$tmplDir\wiki") {
            New-Item -ItemType Directory -Path "$brainDefault\wiki" -Force | Out-Null
            Copy-Item -Path "$tmplDir\wiki\*" -Destination "$brainDefault\wiki\" -Recurse -Force
        }
        # 2. Nguồn tài liệu gốc (sources)
        if (Test-Path "$tmplDir\sources") {
            New-Item -ItemType Directory -Path "$brainDefault\sources" -Force | Out-Null
            Copy-Item -Path "$tmplDir\sources\*" -Destination "$brainDefault\sources\" -Recurse -Force
        }
        # 3. Hướng dẫn kiến trúc Brain (AGENTS.md & CLAUDE.md)
        if (Test-Path "$tmplDir\AGENTS.md") {
            Copy-Item -Path "$tmplDir\AGENTS.md" -Destination "$brainDefault\AGENTS.md" -Force
        }
        if (Test-Path "$tmplDir\CLAUDE.md") {
            Copy-Item -Path "$tmplDir\CLAUDE.md" -Destination "$brainDefault\CLAUDE.md" -Force
        }
        if (Test-Path "$tmplDir\00 - Dashboard") {
            New-Item -ItemType Directory -Path "$brainDefault\00 - Dashboard" -Force | Out-Null
            Copy-Item -Path "$tmplDir\00 - Dashboard\*" -Destination "$brainDefault\00 - Dashboard\" -Recurse -Force
        }
        Write-Host "  -> Đã nạp thành công bộ Tri Thức Công Ty (Wiki, Sources, Dashboard) vào Brain Default." -ForegroundColor Green
    }

    # 5. Dàn kỹ năng công ty (.agents/skills)
    $agentSkills = Join-Path $Root ".agents\skills"
    if (Test-Path $agentSkills) {
        New-Item -ItemType Directory -Path "$brainDefault\skills" -Force | Out-Null
        Copy-Item -Path "$agentSkills\*" -Destination "$brainDefault\skills\" -Recurse -Force
        Write-Host "  -> Đã đồng bộ dàn Kỹ Năng chuyên môn (.agents/skills) vào Brain Default." -ForegroundColor Green
    }
} catch {
    Write-Host "  -> Cảnh báo khi đồng bộ tri thức: $_" -ForegroundColor DarkYellow
}

# ------------------------------------------------------------
# 4. Khởi tạo phím tắt Desktop truy cập nhanh (Desktop Shortcuts)
# ------------------------------------------------------------
Write-Host "[4/6] Khởi tạo phím tắt Desktop (Desktop Shortcuts)..." -ForegroundColor Yellow
try {
    $desktop = [Environment]::GetFolderPath("Desktop")
    if (Test-Path $desktop) {
        $wsh = New-Object -ComObject WScript.Shell

        # 1. Shortcut: Nova OS
        $novaLnk = Join-Path $desktop "Nova OS.lnk"
        $sc1 = $wsh.CreateShortcut($novaLnk)
        $batNova = Join-Path $Root "JAVIS OS.bat"
        $sc1.TargetPath = "$env:SystemRoot\System32\cmd.exe"
        $sc1.Arguments = "/c `"`"$batNova`"`""
        $sc1.WorkingDirectory = $Root
        # Sao chép icon vào AppData để đảm bảo đường dẫn ASCII thuần túy không bị lỗi tiếng Việt
        $safeIconDir = Join-Path $env:LocalAppData "Javis"
        if (-not (Test-Path $safeIconDir)) { New-Item -ItemType Directory -Path $safeIconDir -Force | Out-Null }
        $safeIconPath = Join-Path $safeIconDir "app_icon.ico"
        $iconApp = Join-Path $Root "dashboard\app_icon.ico"
        if (Test-Path $iconApp) {
            Copy-Item $iconApp $safeIconPath -Force
            $sc1.IconLocation = "$safeIconPath, 0"
        }
        $sc1.Description = "Khởi chạy Nova OS - Trợ lý AI thông minh Nova"
        $sc1.Save()
        Write-Host "  -> Đã tạo shortcut: 'Nova OS' với icon ứng dụng trên Desktop." -ForegroundColor Green

        # 2. Shortcut: Cập nhật Nova (tên Unicode tiếng Việt)
        $tempUpdateLnk = Join-Path $desktop "temp_update_nova.lnk"
        $finalUpdateLnk = Join-Path $desktop "Cập nhật Nova.lnk"
        $sc2 = $wsh.CreateShortcut($tempUpdateLnk)
        $batUpdate = Join-Path $Root "update-nova.bat"
        $sc2.TargetPath = "$env:SystemRoot\System32\cmd.exe"
        $sc2.Arguments = "/c `"`"$batUpdate`"`""
        $sc2.WorkingDirectory = $Root
        $sc2.IconLocation = "$env:SystemRoot\System32\shell32.dll, 238"
        $sc2.Description = "Cập nhật mã nguồn và tri thức Nova OS mới nhất từ GitHub"
        $sc2.Save()

        Move-Item -LiteralPath $tempUpdateLnk -Destination $finalUpdateLnk -Force
        Write-Host "  -> Đã tạo shortcut: 'Cập nhật Nova' trên Desktop." -ForegroundColor Green
    }
} catch {
    Write-Host "  -> Cảnh báo khi tạo shortcut Desktop: $_" -ForegroundColor DarkYellow
}

# ------------------------------------------------------------
# 5. Kiểm tra môi trường Python (.venv)
# ------------------------------------------------------------
Write-Host "[5/6] Kiểm tra môi trường ảo Python (.venv)..." -ForegroundColor Yellow
$venvDir = Join-Path $Root ".venv"
if (-not (Test-Path $venvDir)) {
    Write-Host "  -> Chưa có thư mục .venv, đang khởi tạo môi trường Python..." -ForegroundColor Cyan
    try {
        & python -m venv $venvDir
        Write-Host "  -> Đã tạo thành công .venv!" -ForegroundColor Green
    } catch {
        Write-Host "  -> Vui lòng cài đặt Python 3.11 hoặc 3.12 trên máy trước." -ForegroundColor Red
    }
} else {
    Write-Host "  -> Thư mục .venv đã sẵn sàng." -ForegroundColor Green
}

# ------------------------------------------------------------
# 6. Kiểm tra danh tính Git cá nhân
# ------------------------------------------------------------
Write-Host "[6/6] Kiểm tra danh tính lập trình viên Git..." -ForegroundColor Yellow
$currentName = & git -C $Root config user.name
$currentEmail = & git -C $Root config user.email

if (-not $currentName -or $currentName -eq "Codex" -or $currentName -eq "Admin") {
    Write-Host "  -> Lưu ý: Git chưa có tên định danh cá nhân của bạn." -ForegroundColor DarkYellow
    Write-Host "     Gợi ý lệnh cấu hình: git config --global user.name 'Ho Va Ten'" -ForegroundColor Gray
    Write-Host "     Gợi ý lệnh cấu hình: git config --global user.email 'email@novamedia.com'" -ForegroundColor Gray
} else {
    Write-Host "  -> Danh tính hiện tại: $currentName <$currentEmail>" -ForegroundColor Green
}

# ------------------------------------------------------------
# Tóm tắt quy định làm việc cốt lõi
# ------------------------------------------------------------
Write-Host ""
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "🎉 MÔI TRƯỜNG PHÁT TRIỂN ĐÃ SẴN SÀNG! QUY TẮC BẮT BUỘC:" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "1. VÙNG PHÁT TRIỂN: Chỉ viết tính năng vào .agents/skills/ hoặc tools/" -ForegroundColor White
Write-Host "2. VÙNG CẤM: Không tự ý sửa thư mục lõi server/ để giữ luồng update Javis gốc" -ForegroundColor White
Write-Host "3. TẠO NHÁNH CON: git checkout -b feat/<ten-ban>-<ten-tinh-nang>" -ForegroundColor White
Write-Host "4. NỘP BÀI: git push origin feat/... và mở Pull Request trên GitHub cho Admin" -ForegroundColor White
Write-Host "5. CẤM PUSH TRỰC TIẾP: Lệnh push vào 'nova' hoặc 'main' sẽ bị chặn tự động" -ForegroundColor White
Write-Host "6. PHÍM TẮT: Sử dụng icon 'Nova OS' và 'Cập nhật Nova' ngay trên Desktop" -ForegroundColor White
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""
