import sys
import json
from pathlib import Path
from datetime import datetime

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
sys.path.insert(0, str(SERVER_DIR))

import van_dam_trung_hoa_curator as vd

def main():
    print("[1] Preparing assets for publishing to Fanpage Vạn Dặm Trung Hoa...", flush=True)
    video_path = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/attachments/vandam_reel_vuong_quoc_ty_hon_con_minh.mp4")
    thumb_path = Path("C:/Users/Admin/Desktop/Nova/brains/Brain Default/attachments/vandam_drive_thumb_auto_101piazu_1794739736.jpg")
    
    if not video_path.exists():
        print(f"Error: Video file not found: {video_path}", flush=True)
        return
    if not thumb_path.exists():
        print(f"Warning: Thumbnail file not found: {thumb_path}", flush=True)
        thumb_path = None

    title = "KHÁM PHÁ VƯƠNG QUỐC TÝ HON CÔN MINH VỚI LÂU ĐÀI NÚI ĐÁ VÀ LÀNG NẤM CỔ TÍCH | VẠN DẶM TRUNG HOA"
    highlight_tag = "KỲ QUAN TRUNG HOA :"
    line1 = "CÔN MINH VƯƠNG QUỐC TÝ HON"
    line2 = "LÂU ĐÀI NÚI ĐÁ LÀNG CỔ TÍCH"
    pillar = "scenic_destination"
    source_video_id = "101piazumyl8kzRrDP0P4bjk6Quq0mtjB"
    drive_folder_path = "Vân nam / Côn Minh / VƯƠNG QUỐC TÝ HON"
    drive_source_ids = [
        "101piazumyl8kzRrDP0P4bjk6Quq0mtjB",
        "1rqlBYQyQDi0-4sPRT2r0QkyYDG99lF9C",
        "1Hs3AHl1KJmrnKVYgnwPFo6yR6yavG-h4",
    ]

    caption = (
        f"{title}\n\n"
        f"🔥 Tọa lạc tại ngoại ô Côn Minh (Vân Nam), Vương Quốc Tý Hon như một thế giới cổ tích bước ra đời thực với tòa lâu đài núi đá khổng lồ vươn cao giữa mây trời, những cổng vòm sa thạch kỳ ảo và triền đồi làng nấm rực rỡ sắc màu san sát nhau. Nơi đây quy tụ hơn 100 cư dân tí hon sinh sống và biểu diễn những tiết mục nghệ thuật đặc sắc, tạo nên một điểm đến vừa nhiệm màu vừa độc đáo mà bạn không thể bỏ lỡ khi ghé thăm Vân Nam.\n\n"
        f"📌 Đồng hành cùng Vạn Dặm Trung Hoa, bạn sẽ được tư vấn lịch trình tối ưu nhất, điểm check-in đắt giá và dịch vụ trọn gói uy tín hàng đầu.\n\n"
        f"👉 Follow kênh và nhắn tin ngay cho Vạn Dặm Trung Hoa để nhận lịch trình tour đẹp nhất mùa này nhé!\n\n"
        f"#vandamtrunghoa #dulichtrungquoc #tourtrungquoc #khamphatrunghoa #conminh #vannam #vuongquoctyhon"
    )

    print(f"[2] Calling publish_video_to_van_dam_trung_hoa...", flush=True)
    res = vd.publish_video_to_van_dam_trung_hoa(
        video_path=video_path,
        thumb_path=thumb_path,
        title=title,
        caption=caption,
        pillar=pillar,
        highlight_tag=highlight_tag,
        line1=line1,
        line2=line2,
        enforce_quota=True,
        source_video_id=source_video_id,
        drive_folder_path=drive_folder_path,
        drive_source_ids=drive_source_ids,
        approved_by="Anh Vincent (Duyệt qua Telegram)",
    )

    print(f"[3] Result: {json.dumps(res, ensure_ascii=False, indent=2)}", flush=True)
    if res.get("ok"):
        vid_id = res.get("video_id")
        pub_url = res.get("url")
        print(f"\n[SUCCESS] Published video {vid_id} at {pub_url}", flush=True)

if __name__ == "__main__":
    main()
