import urllib.request
import re

url = 'https://drive.google.com/drive/folders/10f2ro22vEYQhMDfIu0OuXu6FgrezfjRY'
req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'})
try:
    with urllib.request.urlopen(req) as resp:
        html = resp.read().decode('utf-8', errors='ignore')
        print(f"Loaded HTML length: {len(html)}")
        
        # Look for drive items pattern
        # Usually contains file names, IDs
        with open("C:/Users/Admin/Desktop/Mybis/gdrive_page.html", "w", encoding="utf-8") as f:
            f.write(html)
        print("Saved gdrive_page.html")
except Exception as e:
    print(f"Error: {e}")
