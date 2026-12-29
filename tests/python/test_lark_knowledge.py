"""Task 6: permission-aware, bounded internal knowledge retrieval."""
from _paths import ROOT, SERVER  # noqa: E402,F401

import tempfile
from pathlib import Path

import lark_knowledge as lark_knowledge_module
from lark_knowledge import KnowledgeHit, KnowledgeService, LarkPrincipal


service = KnowledgeService()
assert list(LarkPrincipal.__dataclass_fields__) == ["user_id", "role", "department"]


def write(root: Path, relative: str, content: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")
    return path


def hit_paths(hits):
    return [hit.path for hit in hits]


with tempfile.TemporaryDirectory(prefix="javis-lark-knowledge-") as tmp:
    vault = Path(tmp)
    write(vault, "wiki/shared.md", """---
access: internal
---
# Quy trình chung
Nhân viên gửi brief trước 17 giờ.
""")
    write(vault, "wiki/ads.md", """---
access: department
access_departments: [Ads]
---
# Báo cáo Ads
ROAS mục tiêu được duyệt theo từng khách hàng.
""")
    write(vault, "sources/heads.md", """---
access: role
access_roles: [department_head]
---
# Kế hoạch trưởng phòng
Nội dung chỉ dành cho trưởng phòng.
""")
    write(vault, "sources/admins.md", """---
access: role
access_roles: [admin]
---
# Sổ quản trị
Quản trị viên và cấp cao hơn được xem.
""")

    employee = LarkPrincipal("ou_example", "employee", "Ads")
    admin = LarkPrincipal("ou_admin", "admin", "AI")
    head = LarkPrincipal("ou_head", "department_head", "Media")

    # Internal is readable by every principal, including an unknown user.
    unknown = service.principal({"user_id": "ou_unknown"}, {"lark_ai": {"members": {}}})
    assert unknown.user_id == "ou_unknown"
    assert unknown.role == "employee" and unknown.department == ""
    assert hit_paths(service.search("brief", unknown, vault)) == ["wiki/shared.md"]

    # Department ACL is exact and admin does not bypass it.
    assert hit_paths(service.search("ROAS", employee, vault)) == ["wiki/ads.md"]
    assert service.search("ROAS", admin, vault) == []
    assert service.search("ROAS", head, vault) == []
    assert service.search("ROAS", unknown, vault) == []

    # Role hierarchy is employee < admin < department_head.
    assert service.search("trưởng phòng", employee, vault) == []
    assert service.search("trưởng phòng", admin, vault) == []
    assert hit_paths(service.search("trưởng phòng", head, vault)) == ["sources/heads.md"]
    assert service.search("Sổ quản trị", employee, vault) == []
    assert hit_paths(service.search("Sổ quản trị", admin, vault)) == ["sources/admins.md"]
    assert hit_paths(service.search("Sổ quản trị", head, vault)) == ["sources/admins.md"]
    assert service.search("Sổ quản trị", unknown, vault) == []

    # A present but malformed frontmatter/ACL must fail closed instead of becoming internal.
    write(vault, "wiki/unterminated.md", """---
access: department
access_departments: [Ads]
# missing closing delimiter
UNTERMINATED-ACL-SECRET
""")
    write(vault, "wiki/invalid-mode.md", """---
access: confidential
---
INVALID-MODE-SECRET
""")
    write(vault, "wiki/malformed-department.md", """---
access: department
access_departments: Ads
---
MALFORMED-DEPARTMENT-SECRET
""")
    write(vault, "sources/malformed-role.md", """---
access: role
access_roles: department_head
---
MALFORMED-ROLE-SECRET
""")
    write(vault, "wiki/empty-department.md", """---
access: department
access_departments: []
---
EMPTY-DEPARTMENT-SECRET
""")
    write(vault, "sources/empty-role.md", """---
access: role
access_roles: []
---
EMPTY-ROLE-SECRET
""")
    assert service.search("UNTERMINATED-ACL-SECRET", unknown, vault) == []
    assert service.search("INVALID-MODE-SECRET", unknown, vault) == []
    assert service.search("MALFORMED-DEPARTMENT-SECRET", employee, vault) == []
    assert service.search("MALFORMED-ROLE-SECRET", head, vault) == []
    assert service.search("EMPTY-DEPARTMENT-SECRET", employee, vault) == []
    assert service.search("EMPTY-ROLE-SECRET", head, vault) == []

    # A symlink resolving outside the vault must never be searchable.
    outside = vault.parent / (vault.name + "-outside.md")
    outside.write_text("# ESCAPED-SECRET\n", encoding="utf-8")
    escape_link = vault / "wiki" / "escape.md"
    try:
        escape_link.symlink_to(outside)
    except (OSError, NotImplementedError):
        print("SKIP: symlink regression (OS refused symlink creation)")
    else:
        try:
            assert service.search("ESCAPED-SECRET", unknown, vault) == []
        finally:
            escape_link.unlink(missing_ok=True)
    outside.unlink(missing_ok=True)

    # Principal resolution reads lark_ai.members and unknown role values fail closed.
    settings = {"lark_ai": {"members": {
        "ou_example": {"role": "employee", "department": "Ads"},
        "ou_admin": {"role": "admin", "department": "AI"},
        "ou_head": {"role": "department_head", "department": "Media"},
        "ou_bad": {"role": "owner", "department": "Finance"},
    }}}
    assert service.principal({"user_id": "ou_example"}, settings) == employee
    assert service.principal({"open_id": "ou_admin"}, settings) == admin
    assert service.principal({"sender_id": "ou_head"}, settings) == head
    bad = service.principal({"user_id": "ou_bad"}, settings)
    assert (bad.role, bad.department) == ("employee", "Finance")

with tempfile.TemporaryDirectory(prefix="javis-lark-bounds-") as tmp:
    vault = Path(tmp)
    # Missing access defaults to internal. A title match must outrank a body-only match.
    write(vault, "wiki/title.md", "# ROAS Handbook\nKhông có từ khóa trong thân bài.\n")
    write(vault, "sources/body.md", "# Ghi chú\nROAS nằm trong thân bài.\n")
    write(vault, "private.md", "# ROAS ngoài phạm vi\nKhông được quét.\n")
    write(vault, "wiki/not-markdown.txt", "# ROAS sai loại\n")
    write(vault, "wiki/oversized.md", "# ROAS quá lớn\n" + ("x" * (1024 * 1024)))
    long_path = write(vault, "sources/long.md", "# Long\n" + ("prefix " * 300) + "needle " + ("suffix " * 300))
    assert long_path.stat().st_size < 1024 * 1024

    for index in range(8):
        write(vault, f"wiki/many-{index}.md", f"# Common {index}\ncommon bounded result {index}\n")
    for index in range(9):
        write(vault, f"wiki/rank-{index:02d}.md", "# Ranking\n" + ("priority " * (index + 1)))

    principal = LarkPrincipal("ou_example", "employee", "Ads")
    ranked = service.search("ROAS", principal, vault, limit=6)
    assert hit_paths(ranked)[:2] == ["wiki/title.md", "sources/body.md"]
    assert all(hit.path not in ("private.md", "wiki/not-markdown.txt", "wiki/oversized.md") for hit in ranked)
    assert all(not Path(hit.path).is_absolute() and "\\" not in hit.path for hit in ranked)

    bounded = service.search("common", principal, vault, limit=99)
    assert len(bounded) == 6
    assert all(len(hit.excerpt) <= 1200 for hit in bounded)

    long_hit = service.search("needle", principal, vault)[0]
    assert len(long_hit.excerpt) <= 1200 and "needle" in long_hit.excerpt

    top_ranked = service.search("priority", principal, vault, limit=6)
    assert hit_paths(top_ranked) == [
        f"wiki/rank-{index:02d}.md" for index in range(8, 2, -1)
    ]
    bounded_store = lark_knowledge_module._BoundedTopHits(6)
    for index in range(20):
        bounded_store.add(KnowledgeHit(
            path=f"wiki/observed-{index}.md", title="", excerpt="", score=float(index)
        ))
        assert len(bounded_store) <= 6
    assert [hit.path for hit in bounded_store.values()] == [
        f"wiki/observed-{index}.md" for index in range(19, 13, -1)
    ]

    context = service.context(ranked)
    assert "[[wiki/title.md]]" in context
    assert "[[sources/body.md]]" in context
    assert "oversized" not in context

print("PASS: Lark permission-aware knowledge retrieval")
