"""Read-only local evidence. Stored accounts do not prove current browser authentication."""
import datetime as dt
import json
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]


def read_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig")), None
    except (OSError, ValueError) as exc:
        return None, type(exc).__name__


def audit(root=ROOT):
    now = dt.datetime.now(ZoneInfo("Asia/Bangkok"))
    result = {"checked_at": now.isoformat(), "scope": "local evidence; no browser login probe",
              "accounts": {}, "report_schedule": [], "login_status": "not_verified_live"}
    for platform, filename in [("youtube", "youtube_pw_accounts.json"), ("tiktok", "tiktok_accounts.json")]:
        data, error = read_json(root / "data" / filename)
        if error:
            result["accounts"][platform] = {"error": error, "status": "unknown"}
            continue
        result["accounts"][platform] = [
            {"id": key, "configured": True, "stored_status": row.get("status"),
             "channel_name": row.get("channel_name"), "login_status": "not_verified_live"}
            for key, row in (data or {}).get("accounts", {}).items() if isinstance(row, dict)]
    mcp, error = read_json(root / "server" / "mcp_servers.json")
    result["mcp"] = {"error": error} if error else [
        {"id": c.get("id"), "label": c.get("label"), "enabled": c.get("enabled"),
         "runtime_status": "not_probed"} for c in (mcp or {}).get("connections", [])]
    env = root / ".env"
    live = root / "brains"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            if line.startswith("BRAINS_DIR="):
                live = Path(line.split("=", 1)[1].strip().strip("\"'"))
    result["configured_brains_dir"] = str(live)
    for base in dict.fromkeys([live, root / "brains"]):
        path = base / "Brain Default" / "Javis" / "reminders.json"
        data, error = read_json(path)
        matches = [x for x in (data or {}).get("reminders", [])
                   if x.get("script") == "daily_publish_summary_22h.py"]
        result["report_schedule"].append({"path": str(path), "error": error,
            "items": [{k: r.get(k) for k in ["id", "status", "cron", "due_at", "fired_at", "error"]}
                      for r in matches]})
    result["interpretation"] = (
        "MCP/API inventory is not browser publisher inventory. Missing Meta Ads/Graph API does not mean "
        "YouTube/TikTok/Facebook browser publishing is disconnected. Read current run logs or verify the "
        "correct existing browser profile before declaring a session healthy/expired. Ads reporting is retired.")
    return result


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
