import os
import httpx
from pathlib import Path
from dotenv import dotenv_values

cfg_path = Path("C:/Users/Admin/Desktop/Nova/lark_bot_config.env")
cfg = dotenv_values(cfg_path)
app_id = cfg.get("LARK_APP_ID")
app_secret = cfg.get("LARK_APP_SECRET")
domain = cfg.get("LARK_DOMAIN", "https://open.larksuite.com")

print(f"App ID: {app_id}, Domain: {domain}")

# Get tenant access token
resp = httpx.post(
    f"{domain}/open-apis/auth/v3/tenant_access_token/internal",
    json={"app_id": app_id, "app_secret": app_secret},
    timeout=10.0
)
print("Auth resp status:", resp.status_code)
auth_data = resp.json()
print("Auth code:", auth_data.get("code"), "msg:", auth_data.get("msg"))
token = auth_data.get("tenant_access_token")
if token:
    print("Token fetched successfully (len:", len(token), ")")
    # Test docx create
    test_create = httpx.post(
        f"{domain}/open-apis/docx/v1/documents",
        headers={"Authorization": f"Bearer {token}"},
        json={"title": "Test Docx Report"},
        timeout=10.0
    )
    print("Docx create status:", test_create.status_code, test_create.text[:200])
