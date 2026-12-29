import sys
import httpx
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import google_sheets_manager as gsm

token = gsm.get_valid_access_token()
doc_id = "1oltu9Dkjz8NZFZRVJOv8TYuK8XdRALPFvCrh6OWpxbs"

# Test batchUpdate to insert text
requests = [
    {
        "insertText": {
            "location": {"index": 1},
            "text": "BÁO CÁO TỶ LỆ TƯƠNG TÁC FANPAGE MINH THƯ (ĐỒ TÂM LINH SHIP MỸ)\n\n"
        }
    }
]

resp = httpx.post(
    f"https://docs.googleapis.com/v1/documents/{doc_id}:batchUpdate",
    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    json={"requests": requests},
    timeout=15.0
)
print("Docs API update status:", resp.status_code)
if resp.status_code != 200:
    print("Error:", resp.text)
else:
    print("Successfully updated Google Doc!")
