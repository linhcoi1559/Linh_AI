
from nova_owner import OWNER_TELEGRAM_ID
import json
import os
import sys
import time
from pathlib import Path
import httpx

sys.path.insert(0, "C:/Users/Admin/Desktop/Nova/server")
import evnhanoi_news_radar as r

EVNHANOI_PAGE_ID = "163692607629149"
GRAPH_BASE = "https://graph.facebook.com/v21.0"
IMG_PATH = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\outputs\evnhanoi_radar_24h\sample_page_mau_1_culture.jpg")

CAPTION = """✨ KỶ LUẬT LÀ SỰ NGHIÊM TÚC VỚI CHÍNH MÌNH

“Kỷ luật không chỉ giúp chúng ta làm đúng, mà còn nhắc mỗi người phải có trách nhiệm sửa chữa khi chưa làm tốt.”

Phía sau mỗi ánh đèn rực sáng của Thủ đô là sự nỗ lực, trách nhiệm và tính kỷ luật thầm lặng của đội ngũ Người thợ điện áo cam. Từ phòng điều khiển trung tâm đến từng trạm biến áp, sự chuẩn xác trong từng thao tác luôn là nguyên tắc bất biến để giữ trọn niềm tin của nhân dân.

Mỗi ca trực an toàn hôm nay là lời cam kết bền bỉ cho dòng điện an toàn, liên tục và văn minh phục vụ sự phát triển của Thủ đô yêu dấu.

📥 Trải nghiệm hệ sinh thái chăm sóc khách hàng 24/7 tại: http://dl.evnhanoi.vn

#EVNHANOI #NguoiThoDienThuDo #VanHoaEVNHANOI #KyLuat #TrachNhiem #KenhTinTuc24H
-----------------
☎️ Hotline CSKH 24/7: 1900 1288 | 1558
🌐 Website: https://evnhanoi.vn"""

def main():
    print("=== BẮT ĐẦU ĐĂNG BÀI MẪU LÊN FANPAGE EVNHANOI ===")
    token = r.get_evnhanoi_page_token()
    if not token:
        print("[LỖI] Không lấy được Page Access Token của EVNHANOI")
        return

    if not IMG_PATH.exists():
        print(f"[LỖI] File ảnh không tồn tại: {IMG_PATH}")
        return

    print(f"- Ảnh: {IMG_PATH} ({IMG_PATH.stat().st_size} bytes)")
    print(f"- Page ID: {EVNHANOI_PAGE_ID}")

    clean_caption = r.clean_no_markdown(CAPTION).replace("—", "-").replace("–", "-")

    # 1. Đăng bài ảnh lên Feed
    post_id = ""
    photo_id = ""
    permalink_url = ""

    with httpx.Client(timeout=45.0, trust_env=False) as client:
        files = {"source": (IMG_PATH.name, IMG_PATH.read_bytes(), "image/jpeg")}
        data = {
            "caption": clean_caption,
            "published": "true",
            "access_token": token,
        }
        print("Đang gửi request đăng ảnh lên Meta Graph API...")
        res = client.post(f"{GRAPH_BASE}/{EVNHANOI_PAGE_ID}/photos", data=data, files=files)
        print("Meta Response Status:", res.status_code)
        if res.status_code != 200:
            print("[LỖI ĐĂNG BÀI]:", res.text)
            return

        res_json = res.json()
        photo_id = str(res_json.get("id") or "")
        post_id = str(res_json.get("post_id") or f"{EVNHANOI_PAGE_ID}_{photo_id}")
        print(f"[THÀNH CÔNG] Đã đăng bài! Photo ID: {photo_id} | Post ID: {post_id}")

        # Lấy permalink_url
        try:
            r_perm = client.get(
                f"{GRAPH_BASE}/{post_id}",
                params={"fields": "permalink_url", "access_token": token},
            )
            if r_perm.status_code == 200:
                permalink_url = str(r_perm.json().get("permalink_url") or "")
        except Exception as e:
            print("[Lưu ý permalink]:", e)

    if not permalink_url:
        permalink_url = f"https://www.facebook.com/{post_id}"
    print(f"🔗 Link bài đăng Facebook: {permalink_url}")

    # 2. Đăng Story 9:16
    print("Đang tạo và đăng Story 9:16 đồng bộ...")
    story_res = r.publish_evnhanoi_story_from_card(IMG_PATH, token)
    print("Story result:", story_res)

    # 3. Kích hoạt Seeding 2 chiều theo chủ đề Người thợ điện Thủ đô
    print("Đang kích hoạt Auto-Seeding 2 chiều...")
    seeding_script_pairs = [
        (
            "Mùa nắng nóng hay mưa bão nhìn các anh áo cam EVNHANOI dầm mưa dãi nắng khắc phục sự cố mới thấy trân quý sự tận tụy và kỷ luật của các anh.",
            "Dạ EVNHANOI - Kênh Tin Tức 24H trân trọng cảm ơn tình cảm và sự đồng hành của bạn ạ! Sự hài lòng và an toàn điện của nhân dân Thủ đô luôn là động lực lớn nhất của đội ngũ Người thợ điện áo cam.",
        ),
        (
            "Kỷ luật trong an toàn lao động ngành điện là điều quan trọng nhất, bảo vệ an toàn cho chính các anh thợ điện và cho toàn thể cộng đồng.",
            "Dạ đúng như bạn chia sẻ ạ, an toàn và tính kỷ luật thao tác luôn là nguyên tắc bất biến được đặt lên hàng đầu trong mọi ca trực của người thợ điện Thủ đô.",
        ),
        (
            "Cảm ơn đội ngũ thợ điện Thủ đô luôn trực chiến 24/7 để giữ dòng điện sáng và an toàn liên tục cho thành phố!",
            "Dạ trân trọng cảm ơn bạn rất nhiều! EVNHANOI luôn sẵn sàng phục vụ và tiếp nhận mọi yêu cầu về điện 24/7 qua Tổng đài CSKH 1900 1288 và App EVNHANOI ạ.",
        ),
    ]

    seeding_res = {}
    try:
        data = json.loads(r.SEEDING_PAGES_FILE.read_text(encoding="utf-8"))
        seeders = [
            p for p in data.get("pages", [])
            if p.get("enabled") is True and str(p.get("id") or "").strip() not in (EVNHANOI_PAGE_ID, "108997101726022") and p.get("token")
        ]
        import random
        random.shuffle(seeders)
        chosen_seeders = seeders[:3]

        comments_created = 0
        admin_replies = 0
        with httpx.Client(timeout=20.0, trust_env=False) as client:
            try:
                client.post(f"{GRAPH_BASE}/{post_id}/likes", data={"access_token": token})
            except Exception:
                pass

            for idx, seeder in enumerate(chosen_seeders):
                s_tok = str(seeder.get("token") or "").strip()
                s_name = str(seeder.get("name") or "")
                cmt_text, reply_text = seeding_script_pairs[idx % len(seeding_script_pairs)]
                try:
                    client.post(f"{GRAPH_BASE}/{post_id}/likes", data={"access_token": s_tok})
                    r_c = client.post(
                        f"{GRAPH_BASE}/{post_id}/comments",
                        data={"message": cmt_text, "access_token": s_tok},
                    )
                    if r_c.status_code == 200:
                        comments_created += 1
                        cid = str(r_c.json().get("id") or "")
                        print(f"  + Seeder [{s_name}] đã bình luận thành công (ID: {cid})")
                        if cid:
                            time.sleep(1.5)
                            client.post(f"{GRAPH_BASE}/{cid}/likes", data={"access_token": token})
                            r_rep = client.post(
                                f"{GRAPH_BASE}/{cid}/comments",
                                data={"message": reply_text, "access_token": token},
                            )
                            if r_rep.status_code == 200:
                                admin_replies += 1
                                print(f"  + Page EVNHANOI đã reply bình luận {cid}")
                    else:
                        print(f"  - Seeder [{s_name}] lỗi: {r_c.text}")
                except Exception as ex:
                    print(f"  - Lỗi khi seeding seeder {s_name}: {ex}")

        seeding_res = {"ok": True, "seeder_comments": comments_created, "admin_replies": admin_replies}
    except Exception as e:
        seeding_res = {"ok": False, "error": str(e)}

    print("Kết quả Seeding:", seeding_res)

    # 4. Gửi thông báo về Telegram anh Vincent
    print("Đang gửi báo cáo về Telegram...")
    tg_report = (
        f"⚡ ĐÃ XUẤT BẢN THÀNH CÔNG LÊN FANPAGE EVNHANOI!\n\n"
        f"📌 Tuyến nội dung: Văn hóa EVNHANOI & Người thợ điện Thủ đô\n"
        f"📸 Tiêu chuẩn: Template 1 (Vuông 1:1, ảnh máy Canon thật, typography chuẩn, triệt tiêu rớt chữ)\n"
        f"🆔 Post ID: {post_id}\n"
        f"🔗 Link Facebook: {permalink_url}\n\n"
        f"✨ Trạng thái đồng bộ:\n"
        f"- Story 9:16: {'Thành công' if story_res.get('ok') else 'Bỏ qua/Đang xử lý'}\n"
        f"- Auto-Seeding 2 chiều: {seeding_res.get('seeder_comments', 0)} bình luận vệ tinh + {seeding_res.get('admin_replies', 0)} phản hồi Admin Page chính\n\n"
        f"Em kính báo anh Phan Anh kiểm tra trên Fanpage ạ!"
    )

    try:
        r_tg = httpx.post(
            "http://127.0.0.1:7777/telegram/send-file",
            json={
                "path": str(IMG_PATH),
                "caption": tg_report,
                "chat_id": OWNER_TELEGRAM_ID,
            },
            timeout=30.0,
        )
        print("Gửi Telegram thành công:", r_tg.status_code, r_tg.text)
    except Exception as e:
        print("Lỗi gửi Telegram:", e)

    output_result = {
        "ok": True,
        "post_id": post_id,
        "photo_id": photo_id,
        "permalink_url": permalink_url,
        "story": story_res,
        "seeding": seeding_res,
    }
    out_json_path = Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\outputs\last_evnhanoi_published.json")
    out_json_path.parent.mkdir(parents=True, exist_ok=True)
    with open(out_json_path, "w", encoding="utf-8") as f:
        json.dump(output_result, f, ensure_ascii=False, indent=2)
    print("=== HOÀN TẤT ĐĂNG BÀI ===")

if __name__ == "__main__":
    main()
