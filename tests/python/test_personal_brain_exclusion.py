"""Kiểm tra loại trừ Second Brain cá nhân (Phan Anh) khỏi luồng sao lưu/đồng bộ Git Brain.
Đảm bảo dữ liệu cá nhân không bao giờ lọt vào mirror, không commit và không push.
"""
from _paths import ROOT, SERVER  # noqa: E402,F401
import os
from pathlib import Path
import git_brain


def _w(path, data=b"x"):
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_bytes(data if isinstance(data, bytes) else data.encode("utf-8"))


def test_backup_skip_phan_anh():
    """Đảm bảo mọi file trong Brain Phan Anh đều bị loại trừ."""
    skip = git_brain._backup_skip
    assert skip("Phan Anh/memory/MEMORY.md") is True
    assert skip("Phan Anh/wiki/index.md") is True
    assert skip("Phan Anh/notes/ke-hoach.md") is True
    assert skip("Phan Anh/attachments/anh.jpg", sync_images=True) is True

    # Brain Default vẫn được đồng bộ bình thường
    assert skip("Brain Default/memory/MEMORY.md") is False
    assert skip("Brain Default/wiki/index.md") is False


def test_sync_mirror_loai_tru_phan_anh(tmp_path):
    """Đảm bảo _sync_mirror chép Brain Default nhưng bỏ qua hoàn toàn Phan Anh."""
    src = tmp_path / "brains"
    mirror = tmp_path / "mirror"

    # Tạo file trong Brain Default
    _w(src / "Brain Default" / "wiki" / "quy-trinh.md", "# Quy trình chung")
    _w(src / "Brain Default" / "memory" / "MEMORY.md", "# Memory chung")

    # Tạo file trong Brain cá nhân Phan Anh
    _w(src / "Phan Anh" / ".nosync", "no sync")
    _w(src / "Phan Anh" / ".personal", "personal")
    _w(src / "Phan Anh" / "memory" / "MEMORY.md", "# Bi mat ca nhan")
    _w(src / "Phan Anh" / "notes" / "du-an-rieng.md", "# Du an rieng")

    res = git_brain._sync_mirror(str(src), str(mirror))

    # Kiểm tra: Brain Default phải có trong mirror
    assert (mirror / "Brain Default" / "wiki" / "quy-trinh.md").exists()
    assert (mirror / "Brain Default" / "memory" / "MEMORY.md").exists()

    # Kiểm tra: Phan Anh TUYỆT ĐỐI không có trong mirror
    assert not (mirror / "Phan Anh").exists()
    assert not (mirror / "Phan Anh" / "memory" / "MEMORY.md").exists()
    assert not (mirror / "Phan Anh" / "notes" / "du-an-rieng.md").exists()


def test_backup_skip_phan_anh_trong_brain_default(tmp_path):
    """Đảm bảo thư mục Phan Anh nằm trong Brain Default cũng bị loại trừ 100%."""
    skip = git_brain._backup_skip
    assert skip("Brain Default/Phan Anh/README.md") is True
    assert skip("Brain Default/Phan Anh/Hồ Sơ Anh Phan Anh.md") is True
    assert skip("Brain Default/Phan Anh/Dự Án Riêng/Kế Hoạch Cá Nhân.md") is True

    src = tmp_path / "brains"
    mirror = tmp_path / "mirror"

    _w(src / "Brain Default" / "wiki" / "quy-trinh.md", "# Quy trình chung")
    _w(src / "Brain Default" / "Phan Anh" / "README.md", "# Vung rieng")
    _w(src / "Brain Default" / "Phan Anh" / "du-an.md", "# Du an")

    git_brain._sync_mirror(str(src), str(mirror))

    assert (mirror / "Brain Default" / "wiki" / "quy-trinh.md").exists()
    assert not (mirror / "Brain Default" / "Phan Anh").exists()
    assert not (mirror / "Brain Default" / "Phan Anh" / "README.md").exists()
