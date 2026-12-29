# -*- coding: utf-8 -*-
import sys, asyncio, json
from pathlib import Path

SERVER_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SERVER_DIR))
import zalo_cli

targets = [
    {'name': 'chị Chi Mai', 'uid': '8768588075144075045', 'phone': '0902158919', 'org': 'Ngân hàng Indovina'},
    {'name': 'chị Ánh', 'uid': '3564610986437597165', 'phone': '0932980790', 'org': 'Sunny Ngọc Ánh'},
    {'name': 'chị Trang', 'uid': '4640103356541057777', 'phone': '0914585839', 'org': 'Châu Bách Group'},
    {'name': 'chị Hằng', 'uid': '5713790205236157150', 'phone': '0979577727', 'org': 'ĐH KHXH&NV'},
    {'name': 'anh Huy', 'uid': '2691341156076511948', 'phone': '0932363000', 'org': 'Ô tô AMIKA'},
    {'name': 'anh Tùng', 'uid': '7259765524150175018', 'phone': '0965056668', 'org': 'Ba Độ Agency / Stywin Branding'},
    {'name': 'chị Thảo', 'uid': '3272289213256260348', 'phone': '0823570069', 'org': 'Học viện Báo chí'},
    {'name': 'chị Hà', 'uid': '3692140948087115944', 'phone': '0971451093', 'org': 'Master Media'},
    {'name': 'chị Phượng', 'uid': '3446410124505081153', 'phone': '0968522511', 'org': 'KICEA / Sao Ly Beauty'}
]

async def send_requests():
    conn = {'home': r'C:/Users/Admin/Desktop/Nova\server\connector-home\zalo-nguyen-hai-nam-5d4283'}
    results = []
    for t in targets:
        salutation = t['name']
        msg = f"Dạ em chào {salutation}, em là Tracky trợ lý anh Nam CEO Nova. Anh Nam gửi tặng mình gói quản trị Page AI 880k sau sự kiện Elite, em xin kết nối ạ"
        ok, out, err = await zalo_cli.run_cli(conn, ['friend', 'add', '-m', msg], [str(t['uid'])], timeout=20)
        results.append({
            'name': t['name'],
            'phone': t['phone'],
            'org': t['org'],
            'uid': t['uid'],
            'ok': ok,
            'out': out,
            'err': str(err or '')
        })
        print(f"Sent to {salutation} ({t['phone']}): ok={ok}, out={out}, err={err}")
        await asyncio.sleep(4)
    
    out_file = SERVER_DIR.parent / "data" / "elite_outreach_results.json"
    out_file.parent.mkdir(parents=True, exist_ok=True)
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print("Done all targets.")

if __name__ == '__main__':
    asyncio.run(send_requests())
