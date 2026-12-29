from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ADR = ROOT / "docs" / "architecture" / "ADR-0001-cloudflare-paid-production.md"
ADR2 = ROOT / "docs" / "architecture" / "ADR-0002-windows-production-server.md"
WINDOWS_SPEC = ROOT / "docs" / "superpowers" / "specs" / "2026-10-03-windows-production-server-design.md"
AGENTS = ROOT / "AGENTS.md"
CLAUDE = ROOT / "CLAUDE.md"
SPEC = ROOT / "docs" / "superpowers" / "specs" / "2026-09-29-javis-agency-cloudflare-design.md"
PR_TEMPLATE = ROOT / ".github" / "pull_request_template.md"

assert ADR.is_file(), "Missing canonical Cloudflare architecture ADR"
adr = ADR.read_text(encoding="utf-8")
assert "Status: ACCEPTED" in adr
assert "2026-10-03" in adr
assert "Cloudflare Workers Paid + Containers" in adr
assert "feature/cloudflare-p1-pilot" in adr
assert "P1A" in adr and "P1B" in adr and "P1C" in adr
assert "interim" in adr.lower()
assert "ADR mới" in adr and "chủ dự án" in adr

for path in (AGENTS, CLAUDE):
    text = path.read_text(encoding="utf-8")
    assert "ADR-0001-cloudflare-paid-production.md" in text, f"Missing ADR link in {path.name}"
    assert "không được tự thiết kế lại" in text.lower(), f"Missing architecture guard in {path.name}"

spec = SPEC.read_text(encoding="utf-8")
assert "CANONICAL - ACCEPTED ARCHITECTURE" in spec
assert "ADR-0001-cloudflare-paid-production.md" in spec

pr = PR_TEMPLATE.read_text(encoding="utf-8")
assert "Tuân thủ ADR-0001" in pr
assert "ADR thay thế" in pr

assert ADR2.is_file(), "Missing current Windows production architecture ADR"
adr2 = ADR2.read_text(encoding="utf-8")
assert "Status: ACCEPTED" in adr2
assert "2026-10-03" in adr2
assert "Windows Production Server" in adr2
assert "Cloudflare Tunnel" in adr2
assert "interim" in adr2.lower()
assert "ADR-0001" in adr2
assert "release" in adr2.lower() and "rollback" in adr2.lower()

assert WINDOWS_SPEC.is_file(), "Missing Windows Production Kit design spec"
windows_spec = WINDOWS_SPEC.read_text(encoding="utf-8")
for required in (
    "Development machine",
    "Production machine",
    "LARK_PRODUCTION_ENABLED=0",
    "JAVIS_STATE_DIR",
    "BRAINS_DIR",
    "Update Javis Server",
    "rollback",
):
    assert required in windows_spec, f"Missing Windows production design contract: {required}"

for path in (AGENTS, CLAUDE):
    text = path.read_text(encoding="utf-8")
    assert "ADR-0002-windows-production-server.md" in text, f"Missing ADR-0002 link in {path.name}"

print("OK - canonical Cloudflare paid and Windows production architecture decisions are enforced")
