import sys
from pathlib import Path
server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import google_sheets_manager as gsm

tok = gsm.get_valid_access_token()
print("Google Access token:", "FOUND (len: " + str(len(tok)) + ")" if tok else "NOT FOUND")
