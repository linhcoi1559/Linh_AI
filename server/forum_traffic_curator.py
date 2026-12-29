"""
=============================================================================
FORUM TRAFFIC CURATOR - NOVA MEDIA AUTOMATION (NOVA AI VER 4.0)
=============================================================================
Module tự động biên tập và phân phối bài viết chuyên sâu trên các diễn đàn
(Tinh Tế, Spiderum, Nhật Tảo, Voz, Viblo, 5 Giây...) để kéo Social Referral Traffic
và chuyển đổi Lead Zalo về Thất Trụ 7 Website (SEO, GEO, AIO).

Triết lý vận hành:
1. Chuẩn Value-First 80/20: Trao 80% kiến thức thực chiến dùng được ngay trong bài,
   20% còn lại là tài nguyên bổ sung dẫn link về Website và Nhóm Zalo VIP.
2. Anti-AI Slop: Văn phong chuẩn người trong nghề chia sẻ kinh nghiệm,
   không sáo rỗng, không quảng cáo lộ liễu, không bị mod diễn đàn quét ban nick.
3. Tracking UTM đa tầng: Tự động gắn mã theo dõi chuẩn để đo lường số click
   và tỷ lệ chuyển đổi lead từ từng diễn đàn về từng website.
=============================================================================
"""
from __future__ import annotations

from nova_owner import OWNER_TELEGRAM_ID

import argparse
import datetime
import json
import os
import random
import re
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
TOOLS_DIR = ROOT_DIR / "tools"

sys.path.insert(0, str(SERVER_DIR))
sys.path.insert(0, str(TOOLS_DIR))

# Import công cụ xuất bản diễn đàn
try:
    import forum_publisher
except ImportError:
    forum_publisher = None

DEFAULT_TELEGRAM_CHAT_ID = OWNER_TELEGRAM_ID  # Sếp Nam (@trackynguyeneth)

# Danh mục bài viết chiến lược mẫu cho Thất Trụ 7 Website (80/20 Value-First)
STRATEGIC_FORUM_ARTICLES: Dict[str, Dict[str, Any]] = {
    "thuvienads_benchmark": {
        "target_site": "thuvienads",
        "target_url": "https://thuvienads.com/bang-benchmark-chi-phi-facebook-ads-24-nganh-hang",
        "title": "Bóc tách biến động CPM & Thuật toán Meta Ads cuối năm 2026: 3 kinh nghiệm sống còn khi scale ngân sách",
        "tags": "Facebook Ads, Digital Marketing, Meta Ads, Kinh doanh Online",
        "forum_targets": ["tinhte", "voz", "spiderum"],
        "content": """Chào anh em,

Giai đoạn cuối năm này thuật toán phân phối của Meta Ads đang có sự thay đổi khá mạnh. Nhiều anh em chạy ngân sách từ 15-50 triệu/ngày đều gặp tình trạng CPM tăng vọt, tin nhắn về đắt và tài khoản dễ bị checkpoint khi vít camp.

Sau khi đo lường số liệu thực tế trên dàn tài khoản chi tiêu lớn của bên mình trong tháng qua, mình đúc kết lại 3 bài học thực chiến quan trọng muốn chia sẻ cùng anh em:

1. Bỏ tư duy vít ngân sách dồn dập (Tránh giật ngưỡng bất thường):
- Thay vì tăng ngân sách 50% - 100% một lần khiến bot Meta quét rà soát máy học (Learning Phase), anh em nên chia nhỏ ngân sách theo quy tắc cuốn chiếu 15% - 20% mỗi 4 tiếng vào các khung giờ vàng (11h30 trưa và 19h30 tối).
- Khi nhân nhóm (Duplicate Adset), giữ nguyên tệp đối tượng gốc và chỉ thay đổi 1 biến thể Hook video duy nhất để thuật toán không tự cạnh tranh nội bộ (Auction Overlap).

2. Đầu tư vào Hook 3 giây đầu cho Video Reels:
- Hiện nay Meta ưu tiên phân phối mạnh cho định dạng 9:16 có Retention Rate cao trong 3 giây đầu.
- Câu hook không nên mở đầu bằng giới thiệu dài dòng. Vào thẳng con số nghịch lý, nỗi đau khách hàng hoặc so sánh trực diện (ví dụ: "3 sai lầm đốt tiền ads nhiều nhất", "Cách xử lý đơn vị vận chuyển giam tiền hàng").

3. Đa dạng hóa tệp tương tác ấm trước khi chạy chuyển đổi:
- Đừng chỉ chạy mỗi chiến dịch Tin nhắn hoặc Chuyển đổi trực tiếp. Hãy duy trì một chiến dịch Lượt xem video ngân sách nhỏ (50k - 100k/ngày) để nuôi tệp Custom Audience (người xem video trên 50%), sau đó mới Remarketing tệp này. Tỷ lệ chốt đơn sẽ cao gấp 2.5 lần so với chạy tệp lạnh hoàn toàn.

---
📌 Chi tiết bảng số liệu đo lường chi phí CPM, CTR, CPR thực tế của 24 ngành hàng anh em có thể xem và tải bản Excel tham khảo tại: https://thuvienads.com/bang-benchmark-chi-phi-facebook-ads-24-nganh-hang?utm_source=tinhte&utm_medium=forum_post&utm_campaign=seo_traffic

💬 Anh em đang chạy ngành nào và gặp vướng mắc gì về phân phối camp thì cứ bình luận bên dưới, mình sẽ giải đáp và cùng anh em gỡ rối nhé!""",
    },
    "thuvienprompt_master": {
        "target_site": "thuvienprompt",
        "target_url": "https://thuvienprompt.net/kho-prompt-ai-thuc-chien-2026",
        "title": "Chia sẻ bộ Master Prompt tối ưu quy trình Content & Marketing tự động không cần thuê ngoài",
        "tags": "AI, ChatGPT, Prompt Engineering, Tự động hóa, Marketing",
        "forum_targets": ["tinhte", "viblo", "spiderum"],
        "content": """Xin chào anh em cộng đồng công nghệ,

Đa số mọi người dùng ChatGPT hay Claude đều hay gặp tình trạng: văn phong trả về bị sáo rỗng, sặc mùi văn mẫu AI ("Không chỉ... mà còn...", "Bởi suy cho cùng..."), hoặc nội dung chung chung không áp dụng được vào công việc thực tế.

Nguyên nhân chính là do cấu trúc prompt thiếu 4 yếu tố cốt lõi: Role Constraint (Khóa vai), Context Boundary (Giới hạn ngữ cảnh), Few-shot Examples (Ví dụ mẫu chuẩn), và Negative Constraints (Danh sách từ cấm).

Dưới đây là cấu trúc Master Prompt 4 tầng mà bên mình đang ứng dụng để tự động hóa hơn 80% khâu biên tập nội dung:

1. Khóa vai chuyên gia và tệp độc giả:
"Bạn là chuyên gia Content Marketing với 8 năm kinh nghiệm thực chiến tại thị trường Việt Nam. Đối tượng người đọc là các chủ shop kinh doanh và marketer trẻ, cần ngôn ngữ ngắn gọn, thực tế, nói thẳng vào giải pháp."

2. Bộ lọc chống văn mẫu AI (Anti-AI Rule):
"Tuyệt đối cấm sử dụng các cụm từ sáo rỗng như: Trong bối cảnh, Hơn bao giờ hết, Không chỉ... mà còn, Cánh cửa mở ra, Chìa khóa vạn năng. Mỗi câu không quá 25 từ. Sử dụng câu chủ động, xưng hô anh/em hoặc mình/bạn gần gũi."

3. Công thức triển khai nội dung:
"Áp dụng cấu trúc Problem - Agitate - Solve (PAS). Đoạn 1 nêu đúng nỗi đau thực tế. Đoạn 2 chỉ ra lý do tại sao các cách làm cũ thất bại kèm số liệu. Đoạn 3 đưa ra 3 bước hành động cụ thể."

Anh em chỉ cần áp đúng bộ khung này vào thì chất lượng bài viết của AI sẽ cải thiện ngay lập tức từ 5 điểm lên 9 điểm.

---
📌 Toàn bộ kho hơn 50+ Master Prompt chuyên sâu cho từng nghiệp vụ (Viết bài Fanpage, Kịch bản TikTok, Viết email bán hàng, Phân tích số liệu) anh em có thể tra cứu miễn phí tại: https://thuvienprompt.net/kho-prompt-ai-thuc-chien-2026?utm_source=tinhte&utm_medium=forum_post&utm_campaign=seo_traffic

Chúc anh em tối ưu năng suất làm việc hiệu quả với AI!""",
    },
    "topcongcuai_sme": {
        "target_site": "topcongcuai",
        "target_url": "https://topcongcuai.net/top-cong-cu-ai-doanh-nghiep-2026",
        "title": "Đánh giá thực tế 5 công cụ AI tự động hóa quy trình giúp đội ngũ 3 người làm việc bằng 10 người",
        "tags": "Công nghệ, Phần mềm, AI Tools, Tự động hóa, Doanh nghiệp",
        "forum_targets": ["tinhte", "nhattao", "voz"],
        "content": """Chào anh em,

Năm 2026 này công nghệ AI không còn dừng lại ở việc tạo ảnh hay viết văn vui vẻ nữa mà đã đi sâu vào vận hành doanh nghiệp. Sau khi tự tay test và ứng dụng cho team của mình trong suốt 6 tháng qua, mình xin review nhanh 5 công cụ thực sự mang lại ROI (hiệu quả đầu tư) rõ ràng nhất:

1. Trợ lý AI giám sát & Trực tin nhắn tự động (Playwright + Local LLM):
- Giải quyết bài toán trực tin nhắn đa kênh (Zalo, Fanpage, Telegram) 24/7.
- Tốc độ phản hồi dưới 3 giây, tự động lọc số điện thoại và báo về quản lý. Giúp tiết kiệm ít nhất 2 nhân sự trực ca đêm.

2. Bộ công cụ tổng hợp giọng đọc AI chất lượng cao (CIT Voice / Vbee AIVoice):
- Sản xuất video thuyết minh, podcast và bài giảng nội bộ với chất giọng tự nhiên, ngắt nghỉ đúng ngữ điệu tiếng Việt 48kHz.
- Rút ngắn thời gian thu âm từ 2 ngày xuống còn 15 phút.

3. FlowKit & Video Automation Engine:
- Tự động đóng khung nhận diện thương hiệu, gắn Text Hook 3 giây đầu, chèn Sound Effect và tự động xuất bản video lên TikTok, Reels và Shorts cùng lúc.

4. N8N / Make (Workflow Automation tự host):
- Kết nối tự động dữ liệu từ Form đăng ký -> Google Sheets -> Bắn thông báo Zalo/Telegram -> Tạo hóa đơn. Không cần code phức tạp.

5. Grok 4 / Claude 3.7 cho Phân tích dữ liệu & Báo cáo:
- Tự động đọc file xuất báo cáo quảng cáo hàng ngày, phát hiện ngay các chiến dịch chi tiêu bất thường để cảnh báo kịp thời.

---
📌 Bảng so sánh chi tiết tính năng, mức giá và hướng dẫn cài đặt từng công cụ anh em có thể xem thêm tại: https://topcongcuai.net/top-cong-cu-ai-doanh-nghiep-2026?utm_source=tinhte&utm_medium=forum_post&utm_campaign=seo_traffic

Anh em đang dùng công cụ nào thấy mượt nhất thì chia sẻ thêm bên dưới nhé!""",
    },
}


def get_available_articles() -> List[Dict[str, Any]]:
    """Trả về danh sách các bài viết chiến lược sẵn có."""
    res = []
    for k, v in STRATEGIC_FORUM_ARTICLES.items():
        res.append({
            "key": k,
            "target_site": v["target_site"],
            "title": v["title"],
            "forum_targets": v["forum_targets"],
        })
    return res


def publish_article_to_forum(
    article_key: str,
    forum_id: str = "tinhte",
    chat_id: str = DEFAULT_TELEGRAM_CHAT_ID,
) -> bool:
    """Xuất bản một bài viết chiến lược lên diễn đàn cụ thể."""
    if article_key not in STRATEGIC_FORUM_ARTICLES:
        print(f"❌ Không tìm thấy bài viết [{article_key}].")
        return False

    art = STRATEGIC_FORUM_ARTICLES[article_key]
    title = art["title"]
    content = art["content"]
    target_site = art["target_site"]
    tags = art.get("tags")

    print(f"🚀 Bắt đầu xuất bản bài [{article_key}] lên diễn đàn [{forum_id}]...")

    import subprocess
    cmd = [
        str(ROOT_DIR / ".venv" / "Scripts" / "python.exe"),
        str(TOOLS_DIR / "forum_publisher.py"),
        "post",
        "--forum", forum_id,
        "--title", title,
        "--content", content,
        "--target-site", target_site,
        "--chat-id", chat_id,
    ]
    if tags:
        cmd.extend(["--tags", tags])

    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
        print(proc.stdout)
        if proc.stderr:
            print(f"[stderr] {proc.stderr}", file=sys.stderr)
        return proc.returncode == 0
    except Exception as e:
        print(f"❌ Lỗi thực thi forum_publisher: {e}")
        return False


def main():
    parser = argparse.ArgumentParser(description="Forum Traffic Curator - Nova")
    parser.add_argument("--list-articles", action="store_true", help="Xem danh sách bài viết chiến lược có sẵn")
    parser.add_argument("--publish", action="store_true", help="Xuất bản bài viết")
    parser.add_argument("--article", default="thuvienads_benchmark", help="Key bài viết cần đăng")
    parser.add_argument("--forum", default="tinhte", help="Diễn đàn mục tiêu (tinhte, nhattao, spiderum, voz)")
    parser.add_argument("--chat-id", default=DEFAULT_TELEGRAM_CHAT_ID, help="Telegram chat_id nhận báo cáo")

    args = parser.parse_args()

    if args.list_articles:
        print("=" * 68)
        print("📚 DANH MỤC BÀI VIẾT CHIẾN LƯỢC KÉO TRAFFIC DIỄN ĐÀN (80/20 VALUE-FIRST):")
        print("=" * 68)
        for a in get_available_articles():
            print(f"🔑 Key: [{a['key']}]")
            print(f"   - Tiêu đề: {a['title']}")
            print(f"   - Phễu đích: {a['target_site']}")
            print(f"   - Diễn đàn đề xuất: {', '.join(a['forum_targets'])}")
            print("-" * 68)
    elif args.publish:
        publish_article_to_forum(args.article, forum_id=args.forum, chat_id=args.chat_id)
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
