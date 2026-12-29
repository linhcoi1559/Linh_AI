"""
Module Xuất Bản Tự Động Content 1 Ngày 3 Bài & Kéo Traffic Tự Nhiên Về Website https://nguyenhainam.net
Cho Hệ Thống 5 Fanpage Thương Hiệu Nguyễn Hải Nam:
  1. Nguyễn Hải Nam - Chuyên gia đào tạo Digital Marketing (110372860388496 - @nguyenhainam.masterdigi)
  2. Dịch Vụ Quảng Cáo Online - Nguyễn Hải Nam Team (222603464795905 - @dichvuquangcaoonline.nguyenhainamteam)
  3. Làm Chủ AI Cùng Nguyễn Hải Nam (104417266090262)
  4. Học AI cùng Nguyễn Hải Nam (1294822267042271)
  5. Nguyễn Hải Nam (1466842436505498)

Mục tiêu kép:
  - Tối ưu SEO Tìm kiếm trên Facebook (Facebook Search Optimization) với 3 cụm từ khóa mũi nhọn:
    1. đào tạo facebook ads (Ca Sáng 08:30)
    2. đào tạo tiktok ads (Ca Trưa 12:00)
    3. đào tạo và tư vấn ứng dụng AI (Ca Tối 19:30)
  - Kéo Traffic tự nhiên (Organic Traffic) về https://nguyenhainam.net thông qua:
    + Ảnh Key Visual 1200x1200 & Video Reels 9:16 (1080x1920) đóng khung thương hiệu + Callout NGUYENHAINAM.NET
    + Tự động chia sẻ đồng thời lên Story Page (Photo Story & Video Story 1080x1920)
    + Tự động ghim Bình luận đầu tiên (Top Comment) chứa link trực tiếp tới chuyên trang trên https://nguyenhainam.net
    + Tự động kích hoạt Seeding 2 chiều (Like + Reply vào chính bình luận chứa link) để đẩy link web lên Top 1 hiển thị
"""
from __future__ import annotations

import argparse
import json
import os
import random
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
FONTS_DIR = DATA_DIR / "fonts"
ASSETS_DIR = ROOT_DIR / "brains" / "Brain Default" / "exports" / "nguyenhainam-assets"
OUT_MEDIA_DIR = DATA_DIR / "nguyenhainam_media"
HISTORY_FILE = DATA_DIR / "nguyenhainam_content_history.json"

OUT_MEDIA_DIR.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(SERVER_DIR))

from fb_story_publisher import publish_page_story
from topic_blueprint_renderer import build_editorial_canvas, render_topic_blueprint_panel

GRAPH_VERSION = "v21.0"
GRAPH_URL = f"https://graph.facebook.com/{GRAPH_VERSION}"
GRAPH_VIDEO_URL = f"https://graph-video.facebook.com/{GRAPH_VERSION}"

# Bộ ảnh chân dung studio mới 9 dáng của CEO Nguyễn Hải Nam (11/2026)
STUDIO_PORTRAITS_2026 = [
    "nhn-portrait-2026-01-cross.jpg",       # Chính diện khoanh tay tự tin
    "nhn-portrait-2026-02-like.jpg",        # Giơ like thân thiện
    "nhn-portrait-2026-03-cross-right.jpg", # Khoanh tay góc nghiêng phải
    "nhn-portrait-2026-04-like-active.jpg", # Giơ like cười tươi năng động
    "nhn-portrait-2026-05-cross-left.jpg",  # Khoanh tay góc nghiêng trái
    "nhn-portrait-2026-06-standing-front.jpg", # Đứng thẳng chính diện profile
    "nhn-portrait-2026-07-hand-chin.jpg",   # Chạm cằm công nghệ AI
    "nhn-portrait-2026-08-thought-leader.jpg", # Tay dưới cằm suy tư chiến lược
    "nhn-portrait-2026-09-cufflink.jpg",    # Chỉnh khuy măng sét doanh nhân
]

# Danh sách 5 Fanpage thương hiệu Nguyễn Hải Nam
NHN_PAGES: List[Dict[str, str]] = [
    {
        "page_id": "110372860388496",
        "name": "Nguyễn Hải Nam - Chuyên gia đào tạo Digital Marketing",
        "username": "nguyenhainam.masterdigi",
        "focus": "all",
    },
    {
        "page_id": "222603464795905",
        "name": "Dịch Vụ Quảng Cáo Online - Nguyễn Hải Nam Team",
        "username": "dichvuquangcaoonline.nguyenhainamteam",
        "focus": "ads",
    },
    {
        "page_id": "104417266090262",
        "name": "Làm Chủ AI Cùng Nguyễn Hải Nam",
        "username": "",
        "focus": "ai",
    },
    {
        "page_id": "1294822267042271",
        "name": "Học AI cùng Nguyễn Hải Nam",
        "username": "",
        "focus": "ai",
    },
    {
        "page_id": "1466842436505498",
        "name": "Nguyễn Hải Nam",
        "username": "",
        "focus": "all",
    },
]

# Kho chủ đề 3 ca/ngày theo Ma trận 80% Chia sẻ Kiến thức & Tài nguyên thực chiến - 15% Phân tích Case Study - 5% Giới thiệu Giải pháp
CONTENT_PILLARS: Dict[str, List[Dict[str, Any]]] = {
    "morning_fb_ads": [
        {
            "id": "fb_01_12_metrics",
            "allow_personal_photo": False,
            "pillar_badge": "CẨM NANG PHÂN TÍCH CHỈ SỐ META ADS",
            "hook_line_1": "CÁCH ĐỌC 12 CHỈ SỐ FACEBOOK ADS",
            "hook_line_2": "BẮT ĐÚNG ĐIỂM NGHẼN ĐẮT MESS TRONG 5 PHÚT",
            "reel_bullets": [
                "1. Tách bạch CPM, CTR (All) và CTR (Link Click)",
                "2. Phân biệt lỗi do Hook 3 giây đầu hay do Kịch bản Inbox",
                "3. Quy tắc tăng ngân sách +25%/ngày giữ ổn định máy học",
            ],
            "target_url": "https://nguyenhainam.net/cong-cu/tinh-diem-hoa-von-roas-tiktok-shop-va-chan-doan-facebook-ads",
            "deep_article_url": "https://nguyenhainam.net/kien-thuc/cach-toi-uu-facebook-ads-giam-gia-mess-vit-ngan-sach-2026",
            "caption": (
                "📊 GÓC CHIA SẺ KIẾN THỨC: Cách đọc 12 chỉ số Facebook Ads theo 3 tầng để biết chính xác chiến dịch đắt tin nhắn do nội dung, do tệp hay do khâu trả lời khách\n\n"
                "📌 Sai lầm phổ biến nhất khi kiểm tra tài khoản quảng cáo mỗi sáng là chỉ nhìn vào 2 con số: Tổng tiền đã tiêu và Số tin nhắn thu về. Khi chi phí mỗi tin nhắn tăng cao, nếu tắt bật chiến dịch theo cảm tính thì máy học sẽ phải học lại từ đầu.\n\n"
                "🔸 Để bắt đúng nguyên nhân gốc rễ, anh em hãy chia bảng báo cáo thành 3 tầng chỉ số tách biệt:\n\n"
                "💡 1. Tầng Thu hút (CPM, Tần suất, Tỷ lệ giữ chân 3 giây đầu, Thời lượng xem trung bình): Nếu tỷ lệ giữ chân 3 giây đầu dưới 25%, điểm nghẽn nằm ở câu mở đầu video hoặc hình ảnh đầu tiên chưa đủ rõ vấn đề của người xem. Lúc này cần thay 3 giây đầu chứ không phải đổi tệp.\n\n"
                "💡 2. Tầng Tương tác & Chuyển đổi trên bài (CTR tất cả, CTR nhấp liên kết, Tỷ lệ bấm gửi tin nhắn): Nếu CTR tất cả cao trên 4% nhưng tỷ lệ bấm gửi tin nhắn dưới 0.8%, nghĩa là nội dung gây tò mò tốt nhưng thiếu lý do cụ thể để khách phải nhắn tin ngay.\n\n"
                "💡 3. Tầng Hiệu suất tại Hộp thư (Tốc độ phản hồi dưới 5 phút, Tỷ lệ khách để lại SĐT, Chi phí trên mỗi đơn thành công): Quảng cáo chỉ làm nhiệm vụ đưa khách vào hộp thư, còn lợi nhuận ròng quyết định ở 5 phút phản hồi đầu tiên.\n\n"
                "👉 Mình có để sẵn công cụ trực tuyến tự động chẩn đoán 12 chỉ số Facebook Ads hoàn toàn miễn phí trên trang nguyenhainam.net (Link mở công cụ mình để ở bình luận đầu tiên để anh em tiện nhập số kiểm tra ngay).\n\n"
                "#ChiaSeKienThuc #DigitalMarketing #PhanTichChiSoAds #ToiUuQuangCao #QuanTriMarketing #NguyenHaiNam"
            ),
            "top_comment": (
                "📌 [CÔNG CỤ CHẨN ĐOÁN 12 CHỈ SỐ & BÀI PHÂN TÍCH CHI TIẾT MIỄN PHÍ]\n"
                "Anh/chị có thể nhập trực tiếp số liệu chiến dịch vào công cụ tính toán miễn phí hoặc đọc bài hướng dẫn chi tiết tại đây nhé:\n"
                "👉 Công cụ tính Điểm hòa vốn ROAS & Chẩn đoán 12 chỉ số miễn phí: https://nguyenhainam.net/cong-cu/tinh-diem-hoa-von-roas-tiktok-shop-va-chan-doan-facebook-ads\n"
                "👉 Bài viết phân tích chuyên sâu cách đọc chỉ số: https://nguyenhainam.net/kien-thuc/cach-toi-uu-facebook-ads-giam-gia-mess-vit-ngan-sach-2026"
            ),
            "seeder_replies": [
                "Cách chia 3 tầng chỉ số này dễ hiểu thật sự, trước giờ mình cứ thấy đắt Mess là xóa nhóm làm lại từ đầu.",
                "Mình vừa thử nhập thông số vào công cụ miễn phí ở link trên, nó chỉ ra ngay lỗi tụt CTR Link ở tầng 2 luôn, cảm ơn anh đã chia sẻ.",
            ],
        },
        {
            "id": "fb_02_spa_case_study",
            "allow_personal_photo": False,
            "pillar_badge": "PHÂN TÍCH CHIẾN LƯỢC CONTENT & CREATIVE",
            "hook_line_1": "4 CẤU TRÚC NỘI DUNG AN TOÀN CHÍNH SÁCH",
            "hook_line_2": "GIÚP HẠ 42% CHI PHÍ TIN NHẮN NGÀNH DỊCH VỤ",
            "reel_bullets": [
                "1. Mở đầu bằng phân tích nguyên nhân gốc rễ trong 15 giây",
                "2. Bố cục Album 4 ảnh quy trình thực tế (dưới 20% chữ trên ảnh)",
                "3. Đồng bộ câu hỏi đầu tiên trong hộp thư với nội dung bài đăng",
            ],
            "target_url": "https://nguyenhainam.net/du-an/case-study-facebook-ads-tham-my-spa",
            "deep_article_url": "https://nguyenhainam.net/kien-thuc/kiem-toan-ro-ri-ngan-sach-quang-cao-va-tai-cau-truc-phong-marketing-ai-2026",
            "caption": (
                "📝 BÀI HỌC KINH NGHIỆM: 4 cấu trúc làm nội dung hình ảnh & video giúp các ngành dịch vụ điều trị, sức khỏe, làm đẹp vừa an toàn chính sách nền tảng vừa giữ chi phí tin nhắn ổn định\n\n"
                "📌 Những ngành có điều kiện kiểm duyệt khắt khe (như nha khoa, da liễu, phòng khám, dược mỹ phẩm) thường gặp thế khó: viết chung chung thì người xem lướt qua, nhưng dùng từ ngữ cam kết mạnh hoặc ảnh đặc tả cận cảnh thì tài khoản dễ bị gắn cờ.\n\n"
                "🔸 Dưới đây là 4 nguyên tắc xây dựng nội dung giúp vượt qua bộ lọc tự động mà vẫn tạo độ tin cậy cao với người đọc:\n\n"
                "💡 1. Thay lời quảng cáo bằng kiến thức giải thích nguyên nhân: Dành 15 giây đầu tiên của video để giải thích vì sao khách hàng áp dụng các cách thông thường ở nhà lại không hiệu quả.\n\n"
                "💡 2. Bố cục Album 4 ảnh kể chuyện (Storytelling Layout): Ảnh 1 là tiêu đề vấn đề (tỷ lệ chữ dưới 20% diện tích ảnh), 3 ảnh tiếp theo là không gian thực tế, quy trình chuẩn bị và bước hướng dẫn chăm sóc.\n\n"
                "💡 3. Ưu tiên góc quay trải nghiệm tự nhiên (UGC): Các đoạn video ngắn quay bằng điện thoại ở góc nhìn khách hàng thực tế luôn có tỷ lệ giữ chân tự nhiên cao hơn video dựng hiệu ứng quá đà.\n\n"
                "💡 4. Khớp nối câu hỏi mở đầu trong hộp thư: Khi khách bấm vào bài viết nói về chủ đề nào, tin nhắn chào tự động cần gửi đúng bảng thông tin của chủ đề đó thay vì hỏi lại từ đầu.\n\n"
                "👉 Bài phân tích chi tiết số liệu trước và sau khi áp dụng 4 cấu trúc này mình để ở phần bình luận đầu tiên để anh em tham khảo thêm.\n\n"
                "#KienThucMarketing #ContentChuyenDoi #ToiUuCreative #ChinhSachQuangCao #QuanTriHieuSuat #NguyenHaiNam"
            ),
            "top_comment": (
                "📌 [TÀI LIỆU THAM KHẢO: BÀI PHÂN TÍCH CASE STUDY & BẢNG KIỂM TOÁN NGÂN SÁCH]\n"
                "Anh/chị xem thêm bài phân tích số liệu thực tế và bảng kiểm toán 5 điểm rò rỉ ngân sách tại đây:\n"
                "👉 Phân tích Case Study tối ưu phễu nội dung: https://nguyenhainam.net/du-an/case-study-facebook-ads-tham-my-spa\n"
                "👉 Cẩm nang kiểm toán 5 điểm rò rỉ ngân sách quảng cáo: https://nguyenhainam.net/kien-thuc/kiem-toan-ro-ri-ngan-sach-quang-cao-va-tai-cau-truc-phong-marketing-ai-2026"
            ),
            "seeder_replies": [
                "Nguyên tắc số 2 giữ chữ dưới 20% diện tích ảnh và dùng album 4 ảnh quy trình thực tế rất chuẩn, áp dụng xong điểm chất lượng bài tăng hẳn.",
                "Cảm ơn bài chia sẻ rất chi tiết, phần khớp nối câu hỏi mở đầu trong hộp thư với nội dung bài viết giúp giữ khách tốt hơn nhiều.",
            ],
        },
        {
            "id": "pillar_1_fb_ads_andromeda",
            "allow_personal_photo": False,
            "pillar_badge": "GIẢI MÃ THUẬT TOÁN PHÂN PHỐI 2026",
            "hook_line_1": "CƠ CHẾ AI RETRIEVAL CỦA META ANDROMEDA",
            "hook_line_2": "VÌ SAO NỘI DUNG VIDEO QUYẾT ĐỊNH 85% TỆP KHÁCH",
            "reel_bullets": [
                "1. Thuật toán đọc trực tiếp khung hình và lời thoại video",
                "2. Dùng 5 góc kịch bản khác nhau để tự lọc 5 nhóm người mua",
                "3. Gom dữ liệu về chiến dịch hợp nhất để thoát máy học nhanh",
            ],
            "target_url": "https://daotaodigitalmarketing101.com/kien-thuc/thuat-toan-meta-andromeda-va-tiktok-gmv-max-2026-cong-thuc-creative-ai",
            "deep_article_url": "https://nguyenhainam.net/cong-cu/tinh-diem-hoa-von-roas-tiktok-shop-va-chan-doan-facebook-ads",
            "caption": (
                "🔍 PHÂN TÍCH KỸ THUẬT: Cơ chế truy xuất AI của Meta Andromeda năm 2026 đã thay đổi hoàn toàn cách quảng cáo tìm kiếm khách hàng như thế nào?\n\n"
                "📌 Trước đây, người chạy quảng cáo thường dành nhiều giờ để chọn từng mục sở thích thủ công. Tuy nhiên với kiến trúc truy xuất AI thế hệ mới (Meta Andromeda), hệ thống không còn phụ thuộc nhiều vào nhãn sở thích tĩnh mà phân tích trực tiếp tín hiệu từ chính mẫu nội dung (Creative Signal).\n\n"
                "🔸 Ba thay đổi cốt lõi mà đội ngũ làm nội dung và chạy quảng cáo cần nắm rõ:\n\n"
                "💡 1. Nội dung chính là bộ lọc tệp khách hàng (Creative is the new Targeting): Hệ thống AI quét từng khung hình video, phụ đề trên màn hình và bản gỡ băng giọng nói để dự đoán ai sẽ dừng lại xem. Câu mở đầu 3 giây đầu tiên gọi tên đúng đối tượng nào thì thuật toán sẽ ưu tiên phân phối tới tệp người xem tương tự.\n\n"
                "💡 2. Tránh chia nhỏ quá nhiều nhóm quảng cáo trùng lặp: Việc tách hàng chục nhóm nhỏ làm phân mảnh dữ liệu chuyển đổi, khiến chiến dịch bị kẹt ở giai đoạn máy học lâu hơn.\n\n"
                "💡 3. Đa dạng hóa góc tiếp cận (Creative Angles) thay vì chỉ sửa vài chữ: Để mở rộng quy mô tệp, cần chuẩn bị 4 đến 5 góc nội dung hoàn toàn khác nhau (góc giải quyết nỗi đau, góc so sánh kinh tế, góc hướng dẫn sử dụng, góc câu chuyện thực tế).\n\n"
                "👉 Bài phân tích chi tiết kèm bảng so sánh kỹ thuật mình đã tổng hợp đầy đủ tại link dưới phần bình luận cho anh em đọc sâu hơn.\n\n"
                "#MetaAndromeda #ThuatToanQuangCao #KienThucDigitalMarketing #CreativeStrategy #MarketingThucChien #NguyenHaiNam"
            ),
            "top_comment": (
                "📌 [BÀI VIẾT PHÂN TÍCH KỸ THUẬT: THUẬT TOÁN META ANDROMEDA & TIKTOK GMV MAX 2026]\n"
                "Đọc toàn văn bài giải phẫu thuật toán và bảng đối sánh kỹ thuật tại đây:\n"
                "👉 Bài phân tích chuyên sâu: https://daotaodigitalmarketing101.com/kien-thuc/thuat-toan-meta-andromeda-va-tiktok-gmv-max-2026-cong-thuc-creative-ai\n"
                "👉 Công cụ tính ROAS hòa vốn & kiểm tra chỉ số miễn phí: https://nguyenhainam.net/cong-cu/tinh-diem-hoa-von-roas-tiktok-shop-va-chan-doan-facebook-ads"
            ),
            "seeder_replies": [
                "Bài phân tích về Creative Signal trong thuật toán Andromeda rất sát thực tế, giờ làm 5 góc video khác nhau hiệu quả hơn hẳn chia nhỏ nhóm target.",
                "Đã lưu bài viết để gửi cho team Content đọc hiểu vì sao 3 giây đầu lại quyết định tệp phân phối của quảng cáo.",
            ],
        },
    ],
    "noon_tiktok_ads": [
        {
            "id": "tt_01_roas_gmv_max",
            "allow_personal_photo": False,
            "pillar_badge": "BẢNG CÔNG THỨC TÀI CHÍNH THƯƠNG MẠI ĐIỆN TỬ",
            "hook_line_1": "CÔNG THỨC TÍNH ĐIỂM HÒA VỐN ROAS",
            "hook_line_2": "TRƯỚC KHI BẬT CHIẾN DỊCH ĐỂ BẢO VỆ LỢI NHUẬN RÒNG",
            "reel_bullets": [
                "1. Công thức ROAS Hòa vốn = 1 / Biên lợi nhuận ròng thực tế",
                "2. Trừ đủ phí sàn, thanh toán, hoàn hủy và hoa hồng tiếp thị",
                "3. Kiểm soát ngưỡng chi phí quảng cáo tối đa cho 1 đơn hàng",
            ],
            "target_url": "https://nguyenhainam.net/cong-cu/tinh-diem-hoa-von-roas-tiktok-shop-va-chan-doan-facebook-ads",
            "deep_article_url": "https://nguyenhainam.net/kien-thuc/cach-chay-quang-cao-tiktok-ads-gmv-max-ra-don-2026",
            "caption": (
                "🧮 CẨM NANG TÀI CHÍNH KINH DOANH: Công thức tính chính xác Điểm hòa vốn ROAS (Break-Even ROAS) trên sàn Thương mại điện tử để tránh cảnh doanh số cao nhưng cuối tháng âm tiền mặt\n\n"
                "📌 Khi vận hành gian hàng trên sàn hoặc chạy quảng cáo chuyển đổi, nếu chỉ lấy Doanh thu chia cho Chi phí quảng cáo rồi thấy ROAS đạt 3.0 hay 4.0 đã vội mừng thì rất dễ rơi vào bẫy lỗ ngầm sau khi đối soát.\n\n"
                "🔸 Trước khi quyết định tăng ngân sách cho bất kỳ mã sản phẩm nào, chủ shop cần tính rõ 3 bước sau:\n\n"
                "💡 1. Tính Biên lợi nhuận ròng trước quảng cáo: Lấy Giá bán thực thu trừ đi (Giá vốn hàng hóa + Phí cố định sàn + Phí thanh toán + Chi phí đóng gói vận chuyển + Tỷ lệ đơn hoàn hủy trung bình + Hoa hồng tiếp thị liên kết).\n\n"
                "💡 2. Áp dụng công thức Điểm hòa vốn: ROAS Hòa Vốn = 1 chia cho Biên lợi nhuận ròng (%). Ví dụ sau khi trừ hết các khoản phí trên, biên lợi nhuận còn lại là 25% (tức 0.25), thì ROAS Hòa Vốn bắt buộc phải đạt 1 / 0.25 = 4.0. Mọi chiến dịch có ROAS thấp hơn 4.0 đều đang ăn vào vốn.\n\n"
                "💡 3. Xác định Trần chi phí cho 1 đơn hàng (Max CPA): Là số tiền quảng cáo tối đa được phép chi để vẫn giữ được mức lãi mục tiêu trên mỗi sản phẩm bán ra.\n\n"
                "👉 Để anh em không phải tính nhẩm thủ công, mình đã lập sẵn Bảng tính Điểm hòa vốn ROAS tự động trên web nguyenhainam.net (Mình để link dùng miễn phí ngay dưới bình luận đầu tiên nhé).\n\n"
                "#KienThucKinhDoanh #TaiChinhThuongMaiDienTu #ROASHoaVon #TikTokShop #QuanTriDongTien #NguyenHaiNam"
            ),
            "top_comment": (
                "📌 [MÁY TÍNH ĐIỂM HÒA VỐN ROAS TRỰC TUYẾN MIỄN PHÍ]\n"
                "Anh/chị mở link dưới đây, điền Giá bán, Giá vốn và % Phí sàn để hệ thống tự động tính ra ngay ngưỡng ROAS Hòa Vốn và Max CPA nhé:\n"
                "👉 Máy tính Điểm hòa vốn ROAS miễn phí: https://nguyenhainam.net/cong-cu/tinh-diem-hoa-von-roas-tiktok-shop-va-chan-doan-facebook-ads\n"
                "👉 Bài viết hướng dẫn chi tiết công thức quản trị chỉ số GMV Max: https://nguyenhainam.net/kien-thuc/cach-chay-quang-cao-tiktok-ads-gmv-max-ra-don-2026"
            ),
            "seeder_replies": [
                "Công thức 1 chia cho biên lợi nhuận ròng sau khi trừ phí sàn và hoàn hủy rất chuẩn, nhiều người quên tính phí đơn hoàn nên cứ tưởng đang lãi.",
                "Bảng tính tự động trên trang nguyenhainam.net tiện quá, nhập số vào là ra ngay mức ROAS tối thiểu cần đạt cho từng mã hàng.",
            ],
        },
        {
            "id": "pillar_2_tiktok_ads_gmv_max",
            "allow_personal_photo": False,
            "pillar_badge": "CẨM NANG SẢN XUẤT VIDEO NGẮN CHUYỂN ĐỔI",
            "hook_line_1": "CẤU TRÚC KỊCH BẢN VIDEO 18 GIÂY",
            "hook_line_2": "VƯỢT NGƯỠNG GIỮ CHÂN 35% Ở 3 GIÂY ĐẦU TIÊN",
            "reel_bullets": [
                "1. Giây 00-03: Hình ảnh kết quả trực diện + Câu gọi đúng đối tượng",
                "2. Giây 03-13: Giải quyết 1 vấn đề cụ thể kèm bằng chứng trực quan",
                "3. Nhân bản 5 câu mở đầu khác nhau trên cùng 1 phần thân video",
            ],
            "target_url": "http://127.0.0.1:7788",
            "deep_article_url": "https://nguyenhainam.net/kien-thuc/cach-chay-quang-cao-tiktok-ads-gmv-max-ra-don-2026",
            "caption": (
                "🎬 KINH NGHIỆM LÀM NỘI DUNG VIDEO NGẮN: Công thức chia nhịp kịch bản 18 giây và kỹ thuật làm 10 biến thể mở đầu (Modular Hook) mà không cần quay lại từ đầu\n\n"
                "📌 Khi làm video ngắn trên Reels, TikTok hay Shorts, thử thách lớn nhất là tốc độ bão hòa nội dung rất nhanh: một video hiệu quả thường chỉ giữ được chỉ số tốt trong 4 đến 6 ngày đầu trước khi người xem quen mặt.\n\n"
                "🔸 Thay vì mỗi lần lại phải lên kịch bản và quay mới toàn bộ từ đầu đến cuối, anh em có thể áp dụng phương pháp lắp ghép mô-đun (Modular Video):\n\n"
                "💡 1. Tách cấu trúc video thành 3 phần độc lập: Phần Mở đầu (Hook: 0 - 3 giây), Phần Thân chứng minh giá trị (Body: 3 - 14 giây), và Phần Kêu gọi hành động (CTA: 14 - 18 giây).\n\n"
                "💡 2. Giữ nguyên Phần Thân và Phần Cuối chuẩn, chỉ thay đổi 5 đến 10 câu Mở đầu 3 giây đầu tiên theo các góc tâm lý khác nhau (góc cảnh báo sai lầm, góc so sánh chi phí, góc câu hỏi tình huống, góc trải nghiệm thực tế).\n\n"
                "💡 3. Theo dõi chỉ số giữ chân 2 giây và 3 giây đầu (Thumb-Stop Rate): Những biến thể đạt tỷ lệ người dừng lại xem trên 35% sẽ giúp kéo giảm đáng kể chi phí phân phối trên mỗi nghìn lượt hiển thị.\n\n"
                "👉 Khung kịch bản mẫu theo từng giây mình đã trình bày chi tiết trong bài viết ở dưới phần bình luận để anh em lưu về làm tài liệu cho đội nội dung.\n\n"
                "#KichBanVideoNgan #ContentCreator #VideoMarketing #SanXuatNoiDung #KienThucThucChien #NguyenHaiNam"
            ),
            "top_comment": (
                "📌 [BÀI VIẾT HƯỚNG DẪN: KHUNG KỊCH BẢN VIDEO 18 GIÂY & PHƯƠNG PHÁP MODULAR VIDEO]\n"
                "Anh/chị xem chi tiết bảng phân bổ nhịp kịch bản theo từng giây tại đây nhé:\n"
                "👉 Khung kịch bản 18 giây & ứng dụng công nghệ Video AI: http://127.0.0.1:7788"
                "👉 Cẩm nang tối ưu chỉ số giữ chân video trên TikTok GMV Max: https://nguyenhainam.net/kien-thuc/cach-chay-quang-cao-tiktok-ads-gmv-max-ra-don-2026"
            ),
            "seeder_replies": [
                "Phương pháp tách riêng 3 giây đầu làm 5-10 bản Hook trên cùng 1 phần thân video giúp tiết kiệm rất nhiều thời gian quay dựng cho team.",
                "Cảm ơn anh Nam, chỉ số giữ chân 3 giây trên 35% đúng là mốc quan trọng nhất để biết video có nên giữ lại hay không.",
            ],
        },
    ],
    "evening_ai_consulting": [
        {
            "id": "ai_01_setup_department",
            "allow_personal_photo": False,
            "pillar_badge": "THƯ VIỆN PROMPT & QUY TRÌNH ỨNG DỤNG AI",
            "hook_line_1": "5 NGUYÊN TẮC VIẾT PROMPT CHỐNG VĂN MẪU AI",
            "hook_line_2": "ĐỂ BÀI VIẾT TỰ NHIÊN, SẮC SẢO VÀ ĐÚNG CHUYÊN MÔN",
            "reel_bullets": [
                "1. Cung cấp dữ liệu thực tế & con số cụ thể trước khi ra lệnh",
                "2. Khóa danh sách các từ sáo rỗng bị cấm tuyệt đối",
                "3. Quy định cấu trúc đoạn ngắn và giọng văn theo đúng tệp đọc",
            ],
            "target_url": "https://nguyenhainam.net/kien-thuc/bo-25-prompt-chatgpt-marketing-sale-chong-van-mau-ai-2026",
            "deep_article_url": "https://nguyenhainam.net/cong-cu/trai-nghiem-mien-phi-bo-cong-cu-ai-marketing-sale-nova",
            "caption": (
                "🤖 KINH NGHIỆM ỨNG DỤNG AI: 5 nguyên tắc thiết lập câu lệnh (Prompt) giúp xóa bỏ hoàn toàn mùi 'văn mẫu công nghiệp' khi dùng ChatGPT, Claude hay Gemini để viết bài chuyên môn\n\n"
                "📌 Rất nhiều bạn dùng AI viết bài chỉ gõ một câu ngắn gọn như 'Hãy viết bài giới thiệu sản phẩm X'. Kết quả trả về luôn lặp đi lặp lại những cụm từ sáo rỗng kiểu 'Trong kỷ nguyên số bùng nổ...', 'Chìa khóa vàng...', khiến người đọc nhận ra ngay văn máy móc và lướt bỏ.\n\n"
                "🔸 Để AI viết ra nội dung tự nhiên, giàu thông tin và đi thẳng vào trọng tâm, câu lệnh đầu vào cần đủ 5 thành phần sau:\n\n"
                "💡 1. Nạp dữ liệu gốc (Context & Facts): Luôn đưa vào thông số thật, tình huống cụ thể của khách hàng và kết quả đo đếm được thay vì để AI tự suy diễn chung chung.\n\n"
                "💡 2. Thiết lập danh sách từ cấm (Negative Constraints): Yêu cầu rõ trong câu lệnh không được dùng các từ hoa mỹ sáo rỗng, không dùng câu cảm thán giả tạo và không dùng dấu gạch ngang dài.\n\n"
                "💡 3. Định hình nhịp điệu câu văn: Yêu cầu kết hợp câu ngắn dứt khoát với câu phân tích có dẫn chứng, mỗi đoạn không quá 3 đến 4 dòng để dễ đọc trên màn hình điện thoại.\n\n"
                "💡 4. Đặt góc nhìn người thực hành: Thay vì viết lý thuyết khái quát, hãy yêu cầu AI trình bày theo dạng các bước kiểm tra thực tế hoặc bảng đối chiếu lỗi thường gặp.\n\n"
                "💡 5. Luôn có bước biên tập lại (Human-in-the-loop): Kiểm tra lại độ chính xác của số liệu và thuật ngữ ngành trước khi xuất bản.\n\n"
                "👉 Mình đã tổng hợp sẵn Bộ 25 mẫu câu lệnh (Prompt) đã tinh chỉnh chống văn mẫu cho công việc Nội dung, Phân tích dữ liệu và Chăm sóc khách hàng trên trang nguyenhainam.net (Link mở xem và sao chép miễn phí ở bình luận đầu tiên nhé).\n\n"
                "#UngDungAI #PromptEngineering #KienThucAI #ChatGPTThucChien #VietBaiChuyenNghiep #NguyenHaiNam"
            ),
            "top_comment": (
                "📌 [THƯ VIỆN 25 MẪU CÂU LỆNH (PROMPT) CHỐNG VĂN MẪU AI SAO CHÉP DÙNG NGAY]\n"
                "Anh/chị mở trực tiếp bài viết dưới đây để sao chép toàn bộ 25 mẫu câu lệnh miễn phí áp dụng cho công việc hàng ngày nhé:\n"
                "👉 Bộ 25 Prompt chống văn mẫu AI: https://nguyenhainam.net/kien-thuc/bo-25-prompt-chatgpt-marketing-sale-chong-van-mau-ai-2026\n"
                "👉 Cẩm nang kiểm toán quy trình làm việc bằng AI: https://nguyenhainam.net/kien-thuc/kiem-toan-ro-ri-ngan-sach-quang-cao-va-tai-cau-truc-phong-marketing-ai-2026"
            ),
            "seeder_replies": [
                "Phần thêm danh sách từ cấm (Negative Constraints) vào Prompt cực kỳ hiệu quả, bỏ hẳn được mấy câu mở đầu 'Trong kỷ nguyên số...' quen thuộc.",
                "Mình vừa vào link trên lưu lại bộ 25 Prompt mẫu, áp dụng cho việc tóm tắt báo cáo và viết bài chia sẻ kiến thức nhanh hơn rất nhiều.",
            ],
        },
    ],
}


def _load_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont:
    candidates = [
        FONTS_DIR / ("BeVietnamPro-ExtraBold.ttf" if bold else "BeVietnamPro-SemiBold.ttf"),
        FONTS_DIR / ("BeVietnamPro-Bold.ttf" if bold else "BeVietnamPro-Medium.ttf"),
        Path(r"C:\Windows\Fonts\arialbd.ttf" if bold else r"C:\Windows\Fonts\arial.ttf"),
        Path(r"C:\Windows\Fonts\segoeuib.ttf" if bold else r"C:\Windows\Fonts\segoeui.ttf"),
    ]
    for c in candidates:
        if c.exists():
            try:
                return ImageFont.truetype(str(c), size=size)
            except Exception:
                pass
    return ImageFont.load_default()


def _fit_single_line_font(draw: ImageDraw.ImageDraw, text: str, max_width: int, start_size: int = 44, min_size: int = 24) -> ImageFont.FreeTypeFont:
    for sz in range(start_size, min_size - 1, -2):
        f = _load_font(sz, bold=True)
        bbox = draw.textbbox((0, 0), text, font=f)
        if (bbox[2] - bbox[0]) <= max_width:
            return f
    return _load_font(min_size, bold=True)


def get_page_token(page_id: str) -> str:
    for store_path in [
        SERVER_DIR / "fb_seeding_pages.json",
        DATA_DIR / "clients" / "client_pages_tokens.json",
        DATA_DIR / "fb_via_phuong_que_tokens.json",
    ]:
        if not store_path.exists():
            continue
        try:
            data = json.loads(store_path.read_text(encoding="utf-8"))
            items = data.get("pages", data) if isinstance(data, dict) else data
            if isinstance(items, dict):
                items = list(items.values())
            for it in items:
                if not isinstance(it, dict):
                    continue
                pid = str(it.get("page_id") or it.get("id") or "")
                tok = str(it.get("access_token") or it.get("token") or "")
                if pid == str(page_id) and tok:
                    return tok
        except Exception:
            pass
    return ""


def get_seeder_pages(exclude_page_id: str) -> List[Dict[str, str]]:
    seeders: List[Dict[str, str]] = []
    store_path = SERVER_DIR / "fb_seeding_pages.json"
    if not store_path.exists():
        return seeders
    try:
        data = json.loads(store_path.read_text(encoding="utf-8"))
        for p in data.get("pages", []):
            pid = str(p.get("page_id") or p.get("id") or "")
            tok = str(p.get("access_token") or p.get("token") or "")
            name = str(p.get("name") or p.get("page_name") or "")
            if pid and tok and pid != str(exclude_page_id):
                if p.get("role") == "personal_seeder" or "hải nam" in name.lower() or "nova" in name.lower():
                    seeders.append({"id": pid, "name": name, "token": tok})
    except Exception:
        pass
    return seeders


TOPIC_CLEAN_CARDS_DATA: Dict[str, Dict[str, Any]] = {
    "ai_01_setup_department": {
        "pillar_badge": "THƯ VIỆN PROMPT & QUY TRÌNH ỨNG DỤNG AI • NGUYENHAINAM.NET",
        "kicker": "NGUYENHAINAM.NET  •  BẢNG CHẨN ĐOÁN & QUY TRÌNH PROMPT AI",
        "title": "5 NGUYÊN TẮC VIẾT PROMPT CHỐNG VĂN MẪU AI",
        "subtitle": "Định hình câu lệnh chuyên sâu để bài viết tự nhiên, sắc sảo và đúng chuyên môn",
        "formula_tag": "NGUYÊN TẮC VÀNG CHO PROMPT CHUYÊN GIA",
        "formula_left": "PROMPT HIỆU QUẢ",
        "formula_right": "DỮ LIỆU THẬT  +  TỪ CẤM  +  NGHIỆP VỤ",
        "ex_title": "Ví dụ thực chiến:",
        "ex_desc": "Thêm từ cấm (Negative Constraints) & thông số thực tế  ->  Xóa 100% văn sáo rỗng",
        "ex_sub": "* Tuyệt đối không để AI tự bịa số liệu hay viết câu cảm thán chung chung không có giá trị thực tế.",
        "columns": [
            {
                "num": "01",
                "title": "NẠP DỮ LIỆU GỐC",
                "kpi": "DỮ LIỆU THẬT 100%",
                "badge_col": (78, 187, 98),
                "points": [
                    "Đưa thông số thật, tình huống cụ thể của khách hàng vào Prompt.",
                    "Cung cấp dữ liệu đo đếm được thay vì để AI suy diễn chung chung.",
                    "Xác định rõ vai trò chuyên môn và mục tiêu của bài viết."
                ],
            },
            {
                "num": "02",
                "title": "KHÓA TỪ CẤM SÁO RỖNG",
                "kpi": "XÓA 100% VĂN MẪU",
                "badge_col": (56, 189, 248),
                "points": [
                    "Cấm từ hoa mỹ: 'kỷ nguyên số', 'chìa khóa vàng', 'bùng nổ'...",
                    "Khóa câu cảm thán giả tạo và loại bỏ hoàn toàn dấu gạch dài.",
                    "Quy định đoạn ngắn 3-4 dòng, câu dứt khoát dễ đọc trên mobile."
                ],
            },
            {
                "num": "03",
                "title": "KIỂM TOÁN CHUYÊN MÔN",
                "kpi": "CHUẨN GIỌNG CHUYÊN GIA",
                "badge_col": (245, 158, 11),
                "points": [
                    "Trình bày dưới dạng các bước thực hành hoặc bảng đối chiếu lỗi.",
                    "Luôn có bước rà soát (Human-in-the-loop) số liệu trước khi đăng.",
                    "Lưu 25 Prompt mẫu chuẩn vào quy trình vận hành để tái sử dụng."
                ],
            },
        ],
        "footer_title": "THƯ VIỆN 25 PROMPT CHỐNG VĂN MẪU AI MIỄN PHÍ",
        "footer_sub": "Sao chép bộ câu lệnh chuẩn hóa cho Content, Phân tích dữ liệu & CSKH tại nguyenhainam.net",
    },
    "fb_01_12_metrics": {
        "pillar_badge": "CẨM NANG PHÂN TÍCH CHỈ SỐ META ADS • NGUYENHAINAM.NET",
        "kicker": "NGUYENHAINAM.NET  •  BẢNG CHẨN ĐOÁN & QUẢN TRỊ HIỆU SUẤT ADS",
        "title": "CÁCH ĐỌC 12 CHỈ SỐ FACEBOOK ADS",
        "subtitle": "Bắt đúng điểm nghẽn đắt Mess theo 3 tầng chỉ số thu hút, chuyển đổi & hộp thư",
        "formula_tag": "CÔNG THỨC QUẢN TRỊ 3 TẦNG CHỈ SỐ",
        "formula_left": "ROAS THỰC",
        "formula_right": "TẦNG THU HÚT  +  TẦNG CHUYỂN ĐỔI  +  TẦNG HỘP THƯ",
        "ex_title": "Ví dụ thực chiến:",
        "ex_desc": "Hook 3s < 25%: Sửa video mở đầu  ->  CTR Link tụt: Bổ sung ưu đãi mồi & CTA rõ",
        "ex_sub": "* Tuyệt đối không tắt bật nhóm cảm tính khiến máy học AI bị gián đoạn và đắt thêm.",
        "columns": [
            {
                "num": "01",
                "title": "TẦNG THU HÚT",
                "kpi": "HOOK RATE > 28%",
                "badge_col": (78, 187, 98),
                "points": [
                    "Kiểm soát CPM, tần suất hiển thị và tỷ lệ giữ chân 3 giây đầu.",
                    "Nếu Hold 3s < 25%: Thay ngay 3 giây mở đầu thay vì đổi tệp target.",
                    "Tập trung giật ngón tay người xem bằng vấn đề nhức nhối nhất."
                ],
            },
            {
                "num": "02",
                "title": "TẦNG CHUYỂN ĐỔI",
                "kpi": "GIẢM 35% GIÁ MESS",
                "badge_col": (56, 189, 248),
                "points": [
                    "Đo lường CTR tất cả, CTR nhấp liên kết và tỷ lệ bấm gửi tin nhắn.",
                    "Nếu CTR > 4% nhưng ít người nhắn: Cải thiện ưu đãi và lời kêu gọi.",
                    "Giữ chữ trên ảnh dưới 20% để duy trì điểm phân phối cao nhất."
                ],
            },
            {
                "num": "03",
                "title": "TẦNG HỘP THƯ",
                "kpi": "TỐI ƯU ROAS THỰC",
                "badge_col": (245, 158, 11),
                "points": [
                    "Tốc độ phản hồi dưới 5 phút đầu quyết định 80% tỷ lệ chốt.",
                    "Khóa kịch bản xin SĐT > 35% trước khi vít ngân sách lớn.",
                    "Đồng bộ thông điệp từ bài viết vào câu chào tự động của Fanpage."
                ],
            },
        ],
        "footer_title": "CÔNG CỤ CHẨN ĐOÁN 12 CHỈ SỐ ADS MIỄN PHÍ",
        "footer_sub": "Nhập số liệu chiến dịch để phát hiện điểm rò rỉ ngân sách tự động trong 30 giây.",
    },
    "fb_02_spa_case_study": {
        "pillar_badge": "PHÂN TÍCH CHIẾN LƯỢC CONTENT & CREATIVE • NGUYENHAINAM.NET",
        "kicker": "NGUYENHAINAM.NET  •  CASE STUDY CHUYỂN ĐỔI NGÀNH DỊCH VỤ",
        "title": "4 CẤU TRÚC NỘI DUNG AN TOÀN CHÍNH SÁCH",
        "subtitle": "Hạ 42% chi phí tin nhắn cho ngành Thẩm mỹ, Spa, Phòng khám & Dịch vụ chuyên môn",
        "formula_tag": "NGUYÊN TẮC VÀNG VƯỢT BỘ LỌC CHÍNH SÁCH",
        "formula_left": "NỘI DUNG AN TOÀN",
        "formula_right": "KỂ CHUYỆN THỰC TẾ  +  0% CAM KẾT ẢO",
        "ex_title": "Ví dụ thực chiến:",
        "ex_desc": "Dùng Album 4 ảnh thực tế & 15s mở đầu bóc tách nguyên nhân  ->  0% vi phạm chính sách",
        "ex_sub": "* Thay lời quảng cáo bằng kiến thức chuyên môn giúp điểm chất lượng quảng cáo luôn ở mức cao.",
        "columns": [
            {
                "num": "01",
                "title": "BÓC TÁCH NGUYÊN NHÂN",
                "kpi": "TĂNG 60% ĐỘ TIN CẬY",
                "badge_col": (78, 187, 98),
                "points": [
                    "Dành 15 giây đầu giải thích vì sao cách làm tại nhà không hiệu quả.",
                    "Tránh dùng từ ngữ cam kết tuyệt đối, tránh đặc tả cận cảnh phản cảm.",
                    "Tập trung vào cơ chế khoa học để xây dựng uy tín chuyên môn."
                ],
            },
            {
                "num": "02",
                "title": "ALBUM 4 ẢNH CHUẨN META",
                "kpi": "0% HẠN CHẾ TÀI KHOẢN",
                "badge_col": (56, 189, 248),
                "points": [
                    "Ảnh 1 là tiêu đề vấn đề (chữ dưới 20% diện tích ảnh).",
                    "3 ảnh sau là không gian thực tế, quy trình chuẩn bị và hướng dẫn.",
                    "Sử dụng ảnh chụp thực tế tại cơ sở, màu sắc tự nhiên, thông thoáng."
                ],
            },
            {
                "num": "03",
                "title": "KHÓA KỊCH BẢN HỘP THƯ",
                "kpi": "GIẢM 42% GIÁ MESS",
                "badge_col": (245, 158, 11),
                "points": [
                    "Khớp nối câu hỏi đầu tiên trong hộp thư với nội dung bài viết.",
                    "Gửi ngay bảng thông tin và giải pháp phù hợp khi khách vừa nhắn.",
                    "Chốt cuộc hẹn hoặc tư vấn 1-1 trong 5 phút đầu tiên."
                ],
            },
        ],
        "footer_title": "BÀI PHÂN TÍCH CASE STUDY & BẢNG KIỂM TOÁN NGÂN SÁCH",
        "footer_sub": "Đọc chi tiết phương pháp tối ưu phễu nội dung và cẩm nang kiểm toán rò rỉ ngân sách.",
    },
    "pillar_1_fb_ads_andromeda": {
        "pillar_badge": "GIẢI MÃ THUẬT TOÁN PHÂN PHỐI 2026 • NGUYENHAINAM.NET",
        "kicker": "NGUYENHAINAM.NET  •  PHÂN TÍCH KỸ THUẬT META ANDROMEDA",
        "title": "CƠ CHẾ AI RETRIEVAL CỦA META ANDROMEDA",
        "subtitle": "Vì sao mẫu nội dung (Creative Signal) quyết định đến 85% tệp khách hàng mục tiêu",
        "formula_tag": "QUY TẮC MỚI CỦA THUẬT TOÁN TRUY XUẤT AI",
        "formula_left": "CREATIVE SIGNAL",
        "formula_right": "3 GIÂY ĐẦU  +  LỜI THOẠI  +  5 GÓC MẪU",
        "ex_title": "Ví dụ thực chiến:",
        "ex_desc": "AI quét khung hình & âm thanh để tìm người xem  ->  5 góc tiếp cận bắt trúng 5 tệp",
        "ex_sub": "* Tránh chia nhỏ nhóm quảng cáo trùng lặp làm phân mảnh dữ liệu và kẹt máy học dài hạn.",
        "columns": [
            {
                "num": "01",
                "title": "TÍN HIỆU 3 GIÂY ĐẦU",
                "kpi": "HOOK RATE > 28%",
                "badge_col": (78, 187, 98),
                "points": [
                    "AI phân tích giọng nói và chữ trên màn hình để dự đoán người xem.",
                    "Câu mở đầu 3 giây gọi tên đúng ai thì thuật toán phân phối tới người đó.",
                    "Không nhân bản nhóm quảng cáo chỉ để thay đổi tệp sở thích tĩnh."
                ],
            },
            {
                "num": "02",
                "title": "5 GÓC NỘI DUNG ĐỘC LẬP",
                "kpi": "MỞ RỘNG TỆP TỰ NHIÊN",
                "badge_col": (56, 189, 248),
                "points": [
                    "Góc giải quyết nỗi đau, góc so sánh chi phí, góc case study thực tế.",
                    "Mỗi góc video tiếp cận một nhóm khách hàng có động cơ mua khác nhau.",
                    "Đa dạng hóa định dạng ảnh đơn, album và video ngắn 9:16."
                ],
            },
            {
                "num": "03",
                "title": "CHIẾN DỊCH HỢP NHẤT",
                "kpi": "THOÁT MÁY HỌC DƯỚI 50 CONV",
                "badge_col": (245, 158, 11),
                "points": [
                    "Gom ngân sách về ít chiến dịch lớn để dồn chuyển đổi cho AI học.",
                    "Tránh tình trạng cạnh tranh nội bộ (Auction Overlap) giữa các nhóm.",
                    "Vít ngân sách đều đặn +20% mỗi 48 giờ khi chỉ số giữ chân ổn định."
                ],
            },
        ],
        "footer_title": "BÀI GIẢI MÃ THUẬT TOÁN ANDROMEDA & GMV MAX MIỄN PHÍ",
        "footer_sub": "Xem toàn văn phân tích kỹ thuật và bảng đối sánh tín hiệu Creative tại nguyenhainam.net",
    },
    "tt_01_roas_gmv_max": {
        "pillar_badge": "TIKTOK SHOP GMV MAX  •  CHỐNG LỖ NGƯỢC",
        "kicker": "NGUYENHAINAM.NET  •  BẢNG CHẨN ĐOÁN & QUẢN TRỊ TÀI CHÍNH ADS",
        "title": "CÔNG THỨC TÍNH ROAS HÒA VỐN",
        "subtitle": "Nguyên tắc sống còn để bảo vệ dòng tiền trước khi bật chiến dịch TikTok Shop GMV Max & Meta Ads",
        "formula_tag": "CÔNG THỨC ĐIỂM HÒA VỐN (BREAK-EVEN)",
        "formula_left": "ROAS HÒA VỐN",
        "formula_right": "1  ÷  BIÊN LÃI RÒNG",
        "ex_title": "Ví dụ thực chiến:",
        "ex_desc": "Biên lãi ròng còn 25% (sau trừ giá vốn, phí sàn, hoàn hủy, affiliate)  ->  ROAS Hòa Vốn = 4.0",
        "ex_sub": "* Chạy GMV Max dưới mức ROAS 4.0 này đồng nghĩa với việc bán càng nhiều đơn càng lỗ sâu.",
        "columns": [
            {
                "num": "01",
                "title": "KỊCH BẢN HOOK 3 GIÂY",
                "kpi": "MỤC TIÊU: GIỮ CHÂN > 35%",
                "badge_col": (78, 187, 98),
                "points": [
                    "Mở đầu bằng kết quả trực diện hoặc nỗi đau lớn nhất của tệp khách.",
                    "Tập trung giật ngón tay trong 3 giây đầu để giảm 40% chi phí CPM.",
                    "Tuyệt đối không rào đón, giải thích dông dài ở đoạn đầu video."
                ],
            },
            {
                "num": "02",
                "title": "MA TRẬN 5 VIDEO MỒI",
                "kpi": "TRÁNH BÃO HÒA TỆP",
                "badge_col": (56, 189, 248),
                "points": [
                    "Nuôi thuật toán GMV Max bằng 5 góc tiếp cận sáng tạo độc lập mỗi tuần.",
                    "A/B Testing liên tục kịch bản chuyên gia, feedback và mở hộp thực tế.",
                    "Chỉ vít ngân sách vào video có tỷ lệ xem hết (Hold 15s) trên 18%."
                ],
            },
            {
                "num": "03",
                "title": "KIỂM SOÁT PHÒNG LIVE",
                "kpi": "KHÓA 5 CHỈ SỐ SỐNG CÒN",
                "badge_col": (245, 158, 11),
                "points": [
                    "Kiểm soát sát sao chỉ số GPM (Doanh thu trên 1.000 lượt hiển thị).",
                    "Đo lường tỷ lệ nhấp giỏ hàng và thanh toán thành công theo thời gian thực.",
                    "Tự động điều chỉnh kịch bản khi tỷ lệ chuyển đổi phòng Live tụt dốc."
                ],
            },
        ],
        "footer_title": "CÔNG CỤ TÍNH ĐIỂM HÒA VỐN ROAS TRỰC TUYẾN MIỄN PHÍ",
        "footer_sub": "Nhập giá bán, giá vốn và % phí sàn để nhận kết quả phân tích ngưỡng hòa vốn tự động trong 3 giây.",
    },
    "pillar_2_tiktok_ads_gmv_max": {
        "pillar_badge": "CẨM NANG SẢN XUẤT VIDEO NGẮN CHUYỂN ĐỔI • NGUYENHAINAM.NET",
        "kicker": "NGUYENHAINAM.NET  •  CÔNG THỨC KỊCH BẢN VIDEO DỌC TIKTOK ADS",
        "title": "CẤU TRÚC KỊCH BẢN VIDEO 18 GIÂY",
        "subtitle": "Vượt ngưỡng giữ chân 35% ở 3 giây đầu và kéo tỷ lệ xem hết (Hold 15s) trên 18%",
        "formula_tag": "CÔNG THỨC GIỮ CHÂN VIDEO NGẮN",
        "formula_left": "TỶ LỆ XEM HẾT > 18%",
        "formula_right": "VISUAL HOOK  +  NỖI ĐAU THẬT  +  CTA RÕ",
        "ex_title": "Ví dụ thực chiến:",
        "ex_desc": "Tách 1 thân video ghép với 5-10 bản Hook 3s  ->  Test nhanh tệp thắng chỉ trong 24 giờ",
        "ex_sub": "* Chỉ vít ngân sách vào video có tỷ lệ xem hết trên 18% để đảm bảo điểm phân phối cao nhất.",
        "columns": [
            {
                "num": "01",
                "title": "MỞ ĐẦU 3 GIÂY ĐẦU",
                "kpi": "HOOK RATE > 35%",
                "badge_col": (78, 187, 98),
                "points": [
                    "Đưa ngay kết quả hoặc nghịch lý gây chú ý trong 3 giây đầu tiên.",
                    "Sử dụng hiệu ứng âm thanh và chuyển động thị giác rõ nét.",
                    "Nói thẳng vào nỗi đau mà người mua đang tìm kiếm giải pháp."
                ],
            },
            {
                "num": "02",
                "title": "PHÂN CẢNH 12 GIÂY THÂN",
                "kpi": "HOLD RATE > 45%",
                "badge_col": (56, 189, 248),
                "points": [
                    "Minh họa 1 đến 2 tính năng nổi bật nhất giải quyết nỗi đau trên.",
                    "Góc quay sản phẩm thật, ánh sáng rõ ràng, chân thực không màu mè.",
                    "Lồng ghép phản hồi thực tế của khách hàng đã sử dụng."
                ],
            },
            {
                "num": "03",
                "title": "KÊU GỌI HÀNH ĐỘNG",
                "kpi": "TĂNG 38% CHUYỂN ĐỔI",
                "badge_col": (245, 158, 11),
                "points": [
                    "Chỉ dẫn người xem bấm vào góc trái màn hình để nhận ưu đãi.",
                    "Giới hạn số lượng quà tặng hoặc thời gian áp dụng giá tốt.",
                    "Khóa kịch bản kết thúc dứt khoát, không kéo dài thừa thãi."
                ],
            },
        ],
        "footer_title": "BỘ KHUNG KỊCH BẢN 18 GIÂY & CÔNG CỤ TÍNH ROAS MIỄN PHÍ",
        "footer_sub": "Tải ngay mẫu kịch bản chuyển đổi cao và quy trình tối ưu video trên nguyenhainam.net",
    },
}


def render_executive_photo_card_1200(item: Dict[str, Any], out_path: Optional[Path] = None) -> Path:
    """
    Thiết kế ấn phẩm chuẩn Executive 1200x1200px cho Fanpage Nguyễn Hải Nam (nguyenhainam.net):
    - Tone màu Deep Navy Executive (#08162A) sang trọng, chiều sâu ánh sáng tinh tế, xóa sạch 100% cảm giác mẫu AI.
    - Khung Logo NOVA bản gốc (nova_logo_official_transparent.png) trong badge trắng chuẩn tỷ lệ, đệm thoáng,
      tách bạch hoàn toàn khỏi đường kẻ phân cách (cách 20px, tuyệt đối không chạm đè vạch).
    - Cấu trúc 1 trang thống nhất: Header -> Kicker + Tiêu đề + Phụ đề -> Hero Formula Card -> 3 Cột Takeaway -> Footer Callout WEB.
    - Không nhồi nhét 2 hộp nội dung chồng chéo, tạo không gian thở thoáng đãng, phân cấp thị giác rõ ràng.
    """
    if out_path is None:
        out_path = OUT_MEDIA_DIR / f"nhn_card_{item['id']}_{int(time.time())}.jpg"

    item_id = str(item.get("id") or "fb_01_12_metrics")
    data = TOPIC_CLEAN_CARDS_DATA.get(item_id)
    if not data:
        # Fallback dữ liệu chuẩn hóa linh hoạt từ item nếu có chủ đề mới
        data = {
            "pillar_badge": f"{item.get('pillar_badge', 'CHUYÊN ĐỀ DIGITAL MARKETING')} • NGUYENHAINAM.NET",
            "kicker": f"NGUYENHAINAM.NET  •  {item.get('pillar_badge', 'CHUYÊN ĐỀ')}",
            "title": item.get("hook_line_1") or "CHIẾN LƯỢC TỐI ƯU DIGITAL MARKETING",
            "subtitle": item.get("hook_line_2") or "Quy trình thực chiến giúp gia tăng hiệu quả chuyển đổi và bảo vệ dòng tiền",
            "formula_tag": "NGUYÊN TẮC CỐT LÕI",
            "formula_left": "HIỆU QUẢ THỰC",
            "formula_right": "CHIẾN LƯỢC  +  THỰC THI  +  ĐO LƯỜNG",
            "ex_title": "Ví dụ thực chiến:",
            "ex_desc": "Áp dụng quy trình chuẩn hóa giúp tối ưu chi phí và tăng trưởng bền vững.",
            "ex_sub": "* Xem tài liệu và công cụ hướng dẫn chi tiết tại website NGUYENHAINAM.NET",
            "columns": [
                {
                    "num": "01",
                    "title": "BƯỚC ĐẦU VÀO",
                    "kpi": "TỐI ƯU TÍN HIỆU",
                    "badge_col": (78, 187, 98),
                    "points": ["Kiểm soát tín hiệu đầu vào và chất lượng thông điệp truyền tải.", "Tối ưu hóa các điểm tiếp xúc khách hàng đầu tiên."],
                },
                {
                    "num": "02",
                    "title": "BƯỚC CHUYỂN HÓA",
                    "kpi": "TĂNG TỶ LỆ CHUYỂN ĐỔI",
                    "badge_col": (56, 189, 248),
                    "points": ["Xây dựng các kịch bản tương tác và giải quyết nỗi đau trực tiếp.", "Đo lường chỉ số giữ chân và phản hồi của người xem."],
                },
                {
                    "num": "03",
                    "title": "BƯỚC CHỐT GIÁ TRỊ",
                    "kpi": "BẢO VỆ DÒNG TIỀN",
                    "badge_col": (245, 158, 11),
                    "points": ["Đồng bộ kịch bản chốt đơn và chăm sóc khách hàng tự động.", "Kiểm soát chi phí trên mỗi đơn hàng thành công."],
                },
            ],
            "footer_title": "CÔNG CỤ & TÀI LIỆU THỰC CHIẾN MIỄN PHÍ",
            "footer_sub": "Truy cập nguyenhainam.net để dùng ngay các công cụ tính toán và nhận tài liệu độc quyền.",
        }

    W, H = 1200, 1200
    canvas = Image.new("RGB", (W, H), (8, 22, 42))
    draw = ImageDraw.Draw(canvas)

    # 1. Chiều sâu ánh sáng Radial tinh tế
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    gdraw.ellipse([-200, -200, 800, 600], fill=(12, 56, 91, 55))
    gdraw.ellipse([600, 600, 1500, 1500], fill=(78, 187, 98, 25))
    canvas.paste(glow, (0, 0), glow)

    # 2. Khung Badge Logo NOVA bản gốc (Tỷ lệ toán học chuẩn, padding rộng rãi, không đè vạch)
    nova_logo_path = SERVER_DIR / "assets" / "nova_logo_official_transparent.png"
    if not nova_logo_path.exists():
        nova_logo_path = SERVER_DIR / "assets" / "nova_logo_official.jpg"

    pill_x = 60
    pill_y = 48
    pill_w = 221
    pill_h = 90
    pad_left = 18
    pad_top = 12

    if nova_logo_path.exists():
        try:
            im_logo_raw = Image.open(nova_logo_path).convert("RGBA")
            target_lw = 185
            target_lh = int(target_lw * (im_logo_raw.size[1] / im_logo_raw.size[0]))

            # Bóng mờ mềm dưới badge logo
            shadow_pill = Image.new("RGBA", (pill_w + 16, pill_h + 16), (0, 0, 0, 0))
            sp_draw = ImageDraw.Draw(shadow_pill)
            sp_draw.rounded_rectangle([4, 4, pill_w + 12, pill_h + 12], radius=16, fill=(0, 0, 0, 45))
            canvas.paste(shadow_pill, (pill_x - 4, pill_y - 2), shadow_pill)

            # Badge nền trắng sang trọng
            draw.rounded_rectangle(
                [pill_x, pill_y, pill_x + pill_w, pill_y + pill_h],
                radius=14,
                fill=(255, 255, 255),
                outline=(226, 232, 240),
                width=1,
            )
            im_logo_res = im_logo_raw.resize((target_lw, target_lh), Image.Resampling.LANCZOS)
            canvas.paste(im_logo_res, (pill_x + pad_left, pill_y + pad_top), im_logo_res)
        except Exception:
            pass

    # 3. Badge Chuyên mục bên phải (Căn đối xứng trục ngang với Logo)
    badge_txt = data["pillar_badge"]
    f_badge = _fit_single_line_font(draw, badge_txt, max_width=680, start_size=15, min_size=12)
    b_box = draw.textbbox((0, 0), badge_txt, font=f_badge)
    bw = (b_box[2] - b_box[0]) + 52
    bh = 44
    bx = W - 60 - bw
    by = pill_y + (pill_h - bh) // 2
    draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=22, fill=(14, 34, 61), outline=(30, 62, 102), width=1)
    draw.ellipse([bx + 18, by + 17, bx + 28, by + 27], fill=(78, 187, 98))
    draw.text((bx + 36, by + 12), badge_txt, fill=(226, 232, 240), font=f_badge)

    # 4. Đường kẻ phân cách Header - Cách đáy badge logo đúng 20px (y = 158), TUYỆT ĐỐI KHÔNG CHẠM ĐÈ VẠCH
    y_div = pill_y + pill_h + 20  # 158
    draw.line([(60, y_div), (W - 60, y_div)], fill=(22, 44, 74), width=1)

    # 5. Khu vực Tiêu đề (Headline Area) bám trục x = 60
    f_kicker = _fit_single_line_font(draw, data["kicker"], max_width=W - 120, start_size=16, min_size=13)
    draw.text((60, y_div + 18), data["kicker"], fill=(78, 187, 98), font=f_kicker)

    f_title = _fit_single_line_font(draw, data["title"], max_width=W - 120, start_size=38, min_size=24)
    draw.text((60, y_div + 48), data["title"], fill=(248, 250, 252), font=f_title)

    f_sub = _fit_single_line_font(draw, data["subtitle"], max_width=W - 120, start_size=18, min_size=14)
    draw.text((60, y_div + 102), data["subtitle"], fill=(148, 163, 184), font=f_sub)

    # 6. KHUNG HERO FOCAL POINT (Thẻ công thức cốt lõi)
    box_x = 60
    box_y = y_div + 150  # 308
    box_w = W - 120      # 1080
    box_h = 265
    draw.rounded_rectangle([box_x, box_y, box_x + box_w, box_y + box_h], radius=20, fill=(13, 33, 59), outline=(30, 66, 111), width=2)

    # Thẻ Tag bên trong Hero box
    f_ftag = _fit_single_line_font(draw, data["formula_tag"], max_width=500, start_size=13, min_size=11)
    ftag_box = draw.textbbox((0, 0), data["formula_tag"], font=f_ftag)
    ftag_w = (ftag_box[2] - ftag_box[0]) + 32
    draw.rounded_rectangle([box_x + 28, box_y + 22, box_x + 28 + ftag_w, box_y + 50], radius=8, fill=(8, 22, 42), outline=(29, 58, 95), width=1)
    draw.text((box_x + 44, box_y + 27), data["formula_tag"], fill=(78, 187, 98), font=f_ftag)

    # Dòng công thức nổi bật (Co giãn tự động chống tràn viền)
    eq_left = data["formula_left"]
    eq_right = data["formula_right"]
    eq_full = f"{eq_left}  =  {eq_right}"
    max_eq_w = box_w - 60

    f_form_title = _fit_single_line_font(draw, eq_full, max_width=max_eq_w, start_size=38, min_size=20)
    bbox_eq = draw.textbbox((0, 0), eq_full, font=f_form_title)
    eq_w = bbox_eq[2] - bbox_eq[0]
    eq_x = box_x + (box_w - eq_w) // 2

    draw.text((eq_x, box_y + 82), eq_left, fill=(248, 250, 252), font=f_form_title)
    w_part1 = draw.textbbox((0, 0), f"{eq_left}  ", font=f_form_title)[2]
    draw.text((eq_x + w_part1, box_y + 82), "=", fill=(100, 116, 139), font=f_form_title)
    w_part2 = draw.textbbox((0, 0), f"{eq_left}  =  ", font=f_form_title)[2]
    draw.text((eq_x + w_part2, box_y + 82), eq_right, fill=(78, 187, 98), font=f_form_title)

    # Dải giải thích / Ví dụ thực chiến bên trong Hero card
    strip_y = box_y + 168
    strip_h = 72
    strip_w = box_w - 56
    strip_x = box_x + 28
    draw.rounded_rectangle([strip_x, strip_y, strip_x + strip_w, strip_y + strip_h], radius=12, fill=(6, 17, 34), outline=(22, 44, 74), width=1)

    f_ex1 = _fit_single_line_font(draw, data["ex_title"], max_width=200, start_size=17, min_size=14)
    f_ex2 = _fit_single_line_font(draw, data["ex_desc"], max_width=strip_w - 180, start_size=16, min_size=12)
    draw.text((strip_x + 22, strip_y + 15), data["ex_title"], fill=(245, 158, 11), font=f_ex1)
    draw.text((strip_x + 175, strip_y + 16), data["ex_desc"], fill=(226, 232, 240), font=f_ex2)

    f_ex_sub = _fit_single_line_font(draw, data["ex_sub"], max_width=strip_w - 44, start_size=14, min_size=11)
    draw.text((strip_x + 22, strip_y + 42), data["ex_sub"], fill=(148, 163, 184), font=f_ex_sub)

    # 7. 3 CỘT TAKEAWAY PILLARS
    cols_y = 598
    cols_h = 368
    col_gap = 24
    col_w = (box_w - col_gap * 2) // 3

    for idx, col in enumerate(data["columns"]):
        cx = box_x + idx * (col_w + col_gap)
        col_color = col.get("badge_col", (78, 187, 98))
        draw.rounded_rectangle([cx, cols_y, cx + col_w, cols_y + cols_h], radius=16, fill=(12, 31, 56), outline=(26, 56, 94), width=1)

        # Thẻ bước BƯỚC XX
        f_cnum = _fit_single_line_font(draw, f"BƯỚC {col['num']}", max_width=80, start_size=13, min_size=11)
        draw.rounded_rectangle([cx + 20, cols_y + 18, cx + 105, cols_y + 44], radius=6, fill=(8, 22, 42), outline=col_color, width=1)
        draw.text((cx + 32, cols_y + 24), f"BƯỚC {col['num']}", fill=col_color, font=f_cnum)

        # Tiêu đề cột
        f_ctitle = _fit_single_line_font(draw, col["title"], max_width=col_w - 40, start_size=18, min_size=14)
        draw.text((cx + 20, cols_y + 58), col["title"], fill=(248, 250, 252), font=f_ctitle)

        # Đường kẻ phân cách nhỏ trong cột
        draw.line([(cx + 20, cols_y + 92), (cx + col_w - 20, cols_y + 92)], fill=(23, 46, 76), width=1)

        # Các gạch đầu dòng bullet points
        f_pt = _fit_single_line_font(draw, "Kiểm tra độ dài", max_width=col_w - 55, start_size=14, min_size=12)
        py = cols_y + 106
        for pt in col["points"]:
            draw.ellipse([cx + 20, py + 5, cx + 25, py + 10], fill=col_color)
            words = pt.split(" ")
            lines = []
            cur_line = ""
            for w in words:
                test_line = (cur_line + " " + w).strip()
                if draw.textbbox((0, 0), test_line, font=f_pt)[2] < (col_w - 55):
                    cur_line = test_line
                else:
                    lines.append(cur_line)
                    cur_line = w
            if cur_line:
                lines.append(cur_line)
            for ln in lines:
                draw.text((cx + 34, py), ln, fill=(203, 213, 225), font=f_pt)
                py += 22
            py += 10

        # Thẻ KPI chốt ở đáy cột
        f_kpi = _fit_single_line_font(draw, col["kpi"], max_width=col_w - 50, start_size=13, min_size=11)
        draw.rounded_rectangle([cx + 20, cols_y + cols_h - 46, cx + col_w - 20, cols_y + cols_h - 16], radius=8, fill=(7, 19, 36), outline=(27, 53, 86), width=1)
        draw.text((cx + (col_w // 2), cols_y + cols_h - 31), col["kpi"], fill=col_color, font=f_kpi, anchor="mm")

    # 8. THANH FOOTER CALLOUT Ở ĐÁY HỘP
    foot_y = 990
    foot_h = 135
    foot_w = box_w
    foot_x = 60
    draw.rounded_rectangle([foot_x, foot_y, foot_x + foot_w, foot_y + foot_h], radius=16, fill=(7, 21, 39), outline=(24, 50, 82), width=1)

    # Thẻ WEB bên trái
    draw.rounded_rectangle([foot_x + 24, foot_y + 24, foot_x + 104, foot_y + 110], radius=12, fill=(12, 35, 63), outline=(78, 187, 98), width=1)
    f_web = _fit_single_line_font(draw, "WEB", max_width=60, start_size=20, min_size=16)
    draw.text((foot_x + 64, foot_y + 67), "WEB", fill=(78, 187, 98), font=f_web, anchor="mm")

    f_callout = _fit_single_line_font(draw, data["footer_title"], max_width=foot_w - 420, start_size=17, min_size=14)
    f_callout_sub = _fit_single_line_font(draw, data["footer_sub"], max_width=foot_w - 420, start_size=15, min_size=12)
    draw.text((foot_x + 124, foot_y + 36), data["footer_title"], fill=(248, 250, 252), font=f_callout)
    draw.text((foot_x + 124, foot_y + 68), data["footer_sub"], fill=(148, 163, 184), font=f_callout_sub)

    # Nút bấm hành động bên phải dẫn về Website
    btn_w = 260
    btn_h = 50
    btn_x = foot_x + foot_w - btn_w - 24
    btn_y = foot_y + (foot_h - btn_h) // 2
    draw.rounded_rectangle([btn_x, btn_y, btn_x + btn_w, btn_y + btn_h], radius=10, fill=(78, 187, 98))

    btn_font = _fit_single_line_font(draw, "NGUYENHAINAM.NET", max_width=btn_w - 50, start_size=15, min_size=12)
    btn_label = "NGUYENHAINAM.NET"
    b_bbox = draw.textbbox((0, 0), btn_label, font=btn_font)
    bw_text = b_bbox[2] - b_bbox[0]
    bx_text = btn_x + (btn_w - bw_text - 18) // 2
    by_text = btn_y + (btn_h - (b_bbox[3] - b_bbox[1])) // 2 - 2

    draw.text((bx_text, by_text), btn_label, fill=(8, 22, 42), font=btn_font)
    arrow_x = bx_text + bw_text + 10
    arrow_y = btn_y + btn_h // 2
    draw.line([(arrow_x, arrow_y - 6), (arrow_x + 6, arrow_y), (arrow_x, arrow_y + 6)], fill=(8, 22, 42), width=3)

    # Dòng bản quyền tinh tế
    f_copy = _fit_single_line_font(draw, "BẢN QUYỀN", max_width=600, start_size=13, min_size=11)
    draw.text((W // 2, H - 32), "BẢN QUYỀN NỘI DUNG & THIẾT KẾ THUỘC VỀ NOVA MEDIA & NGUYỄN HẢI NAM © 2026", fill=(71, 85, 105), font=f_copy, anchor="mm")

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    canvas.save(str(out_path), format="JPEG", quality=95)
    return out_path



def render_executive_reel_1080x1920(item: Dict[str, Any], out_video_path: Optional[Path] = None) -> Path:
    """
    Tạo Video Reels dọc 9:16 (1080x1920, 30fps, dài ~15 giây) từ bộ Infographic / Visual Blueprint theo chủ đề:
    - Chuyển cảnh mượt giữa 3 slide thực chiến làm sáng từng bước (active_idx) + hiệu ứng Zoom nhẹ
    - Hiển thị rõ 3 điểm cốt lõi (Bullets) và thanh điều hướng về NGUYENHAINAM.NET
    - Kèm nhạc nền công nghệ/doanh nghiệp hiện đại (hoặc sóng âm chuẩn stereo) để tương thích 100% cả Reels lẫn Video Story.
    """
    if out_video_path is None:
        out_video_path = OUT_MEDIA_DIR / f"nhn_reel_{item['id']}_{int(time.time())}.mp4"

    W, H = 1080, 1920
    bullets = item.get("reel_bullets") or [
        "1. Đọc đúng chỉ số chuyển đổi thực tế",
        "2. Tối ưu kịch bản Hook 3 giây đầu",
        "3. Xem tài liệu đầy đủ tại nguyenhainam.net",
    ]

    slide_paths: List[Path] = []
    for idx in range(3):
        canvas = build_editorial_canvas(W, H, str(item.get("id") or "fb_01_12_metrics"))
        draw = ImageDraw.Draw(canvas)

        # Header Safe Zone (y = 180..390)
        badge_txt = f"{item['pillar_badge']} • NGUYENHAINAM.NET"
        f_badge = _fit_single_line_font(draw, badge_txt, max_width=920, start_size=28, min_size=20)
        bb = draw.textbbox((0, 0), badge_txt, font=f_badge)
        bw = (bb[2] - bb[0]) + 56
        bh = 58
        bx = (W - bw) // 2
        by = 185
        draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=29, fill=(212, 152, 20, 255))
        draw.text((W // 2, by + bh // 2), badge_txt, font=f_badge, fill=(10, 18, 36, 255), anchor="mm")

        f_h1 = _fit_single_line_font(draw, item["hook_line_1"], max_width=960, start_size=44, min_size=26)
        f_h2 = _fit_single_line_font(draw, item["hook_line_2"], max_width=960, start_size=36, min_size=22)
        draw.text((W // 2, 295), item["hook_line_1"], font=f_h1, fill=(255, 215, 80, 255), anchor="mm")
        draw.text((W // 2, 355), item["hook_line_2"], font=f_h2, fill=(255, 255, 255, 255), anchor="mm")

        # Bảng Visual Blueprint ở tâm (x = 54..1026, y = 415..1135 -> 972x720)
        fx, fy, fw, fh = 54, 415, 972, 720
        render_topic_blueprint_panel(canvas, item, box=(fx, fy, fw, fh), active_idx=idx)

        # Khối 3 bước trọng tâm (y = 1175..1545) - Làm sáng bước hiện tại idx
        by_cur = 1175
        for b_i, b_text in enumerate(bullets[:3]):
            is_active = (b_i == idx)
            fill_col = (24, 119, 242, 245) if is_active else (18, 36, 68, 225)
            out_col = (255, 215, 80, 255) if is_active else (255, 255, 255, 80)
            draw.rounded_rectangle([54, by_cur, 1026, by_cur + 104], radius=22, fill=fill_col, outline=out_col, width=3 if is_active else 1)
            f_bul = _fit_single_line_font(draw, b_text, max_width=910, start_size=28, min_size=18)
            draw.text((W // 2, by_cur + 52), b_text, font=f_bul, fill=(255, 255, 255, 255), anchor="mm")
            by_cur += 120

        # Thanh CTA Website ở vùng Safe Zone dưới đáy (y = 1565..1695)
        draw.rounded_rectangle([54, 1565, 1026, 1695], radius=30, fill=(212, 152, 20, 255), outline=(255, 255, 255, 230), width=3)
        cta_t1 = "TẢI BIỂU MẪU & DÙNG CÔNG CỤ TÍNH ROAS MIỄN PHÍ TẠI:"
        cta_t2 = "HTTPS://NGUYENHAINAM.NET (LINK Ở BÌNH LUẬN ĐẦU)"
        f_c1 = _fit_single_line_font(draw, cta_t1, max_width=900, start_size=25, min_size=18)
        f_c2 = _fit_single_line_font(draw, cta_t2, max_width=900, start_size=29, min_size=19)
        draw.text((W // 2, 1605), cta_t1, font=f_c1, fill=(10, 20, 38, 255), anchor="mm")
        draw.text((W // 2, 1652), cta_t2, font=f_c2, fill=(10, 20, 38, 255), anchor="mm")

        sp = OUT_MEDIA_DIR / f"_tmp_slide_{item['id']}_{idx}.jpg"
        canvas.convert("RGB").save(str(sp), format="JPEG", quality=94)
        slide_paths.append(sp)

    # Tìm nhạc nền có sẵn hoặc tạo âm thanh ambient nhẹ nhàng
    bgm_candidates = list((DATA_DIR).rglob("*.mp3")) + list((ROOT_DIR / "brains" / "Brain Default" / "attachments").glob("*.mp3"))
    bgm_file = None
    for cand in bgm_candidates:
        if "bgm" in cand.name.lower() or "music" in cand.name.lower():
            bgm_file = cand
            break

    # Render video 15s (5s mỗi slide, có hiệu ứng zoom nhẹ nhàng)
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-t", "5", "-i", str(slide_paths[0]),
        "-loop", "1", "-t", "5", "-i", str(slide_paths[1]),
        "-loop", "1", "-t", "5", "-i", str(slide_paths[2]),
    ]
    if bgm_file and bgm_file.exists():
        cmd += ["-stream_loop", "-1", "-i", str(bgm_file)]
        filter_complex = (
            "[0:v]scale=1140:2026,zoompan=z='min(zoom+0.0004,1.05)':d=150:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,format=yuv420p[v0];"
            "[1:v]scale=1140:2026,zoompan=z='min(zoom+0.0004,1.05)':d=150:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,format=yuv420p[v1];"
            "[2:v]scale=1140:2026,zoompan=z='min(zoom+0.0004,1.05)':d=150:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,format=yuv420p[v2];"
            "[v0][v1][v2]concat=n=3:v=1:a=0[vout];"
            "[3:a]volume=0.18,atrim=0:15,afade=t=out:st=13:d=2[aout]"
        )
        cmd += [
            "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", "[aout]",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-c:a", "aac", "-b:a", "128k", "-shortest",
            "-movflags", "+faststart", str(out_video_path),
        ]
    else:
        filter_complex = (
            "[0:v]scale=1140:2026,zoompan=z='min(zoom+0.0004,1.05)':d=150:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,format=yuv420p[v0];"
            "[1:v]scale=1140:2026,zoompan=z='min(zoom+0.0004,1.05)':d=150:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,format=yuv420p[v1];"
            "[2:v]scale=1140:2026,zoompan=z='min(zoom+0.0004,1.05)':d=150:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,format=yuv420p[v2];"
            "[v0][v1][v2]concat=n=3:v=1:a=0[vout]"
        )
        cmd += [
            "-f", "lavfi", "-t", "15", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-filter_complex", filter_complex,
            "-map", "[vout]", "-map", "3:a",
            "-c:v", "libx264", "-preset", "fast", "-crf", "22",
            "-c:a", "aac", "-b:a", "128k", "-shortest",
            "-movflags", "+faststart", str(out_video_path),
        ]

    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)
    return out_video_path


def _is_item_already_published(page_id: str, item_id: str) -> bool:
    """Kiểm tra xem bài mẫu item_id đã từng được xuất bản trên page_id hay chưa (chống lặp bài tĩnh)."""
    try:
        if not HISTORY_FILE.exists():
            return False
        data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        for entry in data.get("posts", []):
            if (
                str(entry.get("page_id")) == str(page_id)
                and str(entry.get("item_id")) == str(item_id)
                and entry.get("ok")
            ):
                return True
    except Exception:
        pass
    return False


def publish_post_and_drive_traffic(
    page_id: str,
    page_name: str,
    item: Dict[str, Any],
    post_format: str = "photo",
    share_story: bool = True,
    do_seeding: bool = True,
) -> Dict[str, Any]:
    """
    Thực thi trọn gói 4 bước trên 1 Fanpage Nguyễn Hải Nam:
      1. Xuất bản bài đăng chính (Ảnh 1200x1200 hoặc Video Reels 1080x1920)
      2. Đăng ngay Bình luận đầu tiên (Top Comment) chứa link https://nguyenhainam.net/...
      3. Kích hoạt Seeding 2 chiều (Like bài + Like bình luận chứa link + Reply vào bình luận chứa link để đẩy lên Top 1)
      4. Chia sẻ đồng thời lên Story Page (Photo Story hoặc Video Story 9:16)
    """
    if _is_item_already_published(page_id, item["id"]):
        return {
            "ok": False,
            "skipped": True,
            "page_id": page_id,
            "page_name": page_name,
            "item_id": item["id"],
            "reason": f"Bài mẫu '{item['id']}' đã từng xuất bản trên Page {page_name}, khóa chặn đăng lặp lại.",
        }

    token = get_page_token(page_id)
    if not token:
        return {"ok": False, "page_id": page_id, "error": "Không tìm thấy Page Access Token"}

    result: Dict[str, Any] = {
        "ok": False,
        "page_id": page_id,
        "page_name": page_name,
        "format": post_format,
        "item_id": item["id"],
        "target_url": item["target_url"],
    }

    with httpx.Client(timeout=180.0, trust_env=False) as client:
        post_id = ""
        media_file: Optional[Path] = None

        if post_format == "reels":
            media_file = render_executive_reel_1080x1920(item)
            with open(media_file, "rb") as vf:
                files = {"source": (media_file.name, vf, "video/mp4")}
                r_pub = client.post(
                    f"{GRAPH_VIDEO_URL}/{page_id}/videos",
                    data={
                        "title": f"{item['pillar_badge']}: {item['hook_line_1']}",
                        "description": item["caption"],
                        "access_token": token,
                    },
                    files=files,
                )
            j_pub = r_pub.json()
            vid_id = str(j_pub.get("id") or "")
            if vid_id:
                post_id = f"{page_id}_{vid_id}"
                result["video_id"] = vid_id
                result["post_id"] = post_id
                result["post_url"] = f"https://www.facebook.com/{page_id}/videos/{vid_id}"
                result["ok"] = True
            else:
                result["error"] = f"Lỗi đăng Video Reels: {j_pub}"
                return result
        else:
            media_file = render_executive_photo_card_1200(item)
            with open(media_file, "rb") as pf:
                files = {"source": (media_file.name, pf, "image/jpeg")}
                r_pub = client.post(
                    f"{GRAPH_URL}/{page_id}/photos",
                    data={
                        "message": item["caption"],
                        "access_token": token,
                    },
                    files=files,
                )
            j_pub = r_pub.json()
            photo_id = str(j_pub.get("id") or "")
            post_id = str(j_pub.get("post_id") or (f"{page_id}_{photo_id}" if photo_id else ""))
            if post_id:
                result["photo_id"] = photo_id
                result["post_id"] = post_id
                result["post_url"] = f"https://www.facebook.com/{post_id}"
                result["ok"] = True
            else:
                result["error"] = f"Lỗi đăng Ảnh: {j_pub}"
                return result

        # Bước 2: Đăng Bình luận đầu tiên (Top Comment) chứa link https://nguyenhainam.net/...
        comment_targets = [post_id]
        if result.get("video_id"):
            comment_targets.insert(0, str(result["video_id"]))
        if result.get("photo_id") and str(result["photo_id"]) not in comment_targets:
            comment_targets.append(str(result["photo_id"]))

        top_comment_id = ""
        for c_target in comment_targets:
            r_cmt = client.post(
                f"{GRAPH_URL}/{c_target}/comments",
                data={
                    "message": item["top_comment"],
                    "access_token": token,
                },
            )
            j_cmt = r_cmt.json()
            if j_cmt.get("id"):
                top_comment_id = str(j_cmt["id"])
                break

        result["top_comment_id"] = top_comment_id

        # Bước 3: Seeding đẩy bình luận chứa link nguyenhainam.net lên Top 1
        seeding_actions: List[str] = []
        if do_seeding:
            seeders = get_seeder_pages(page_id)
            random.shuffle(seeders)
            replies_pool = list(item.get("seeder_replies") or [])
            for idx_s, s_page in enumerate(seeders[:2]):
                s_tok = s_page["token"]
                s_name = s_page["name"]
                # Like bài viết chính
                try:
                    client.post(f"{GRAPH_URL}/{post_id}/likes", data={"access_token": s_tok})
                except Exception:
                    pass
                # Like và Reply vào chính Top Comment chứa link website để ghim lên Top 1
                if top_comment_id:
                    try:
                        client.post(f"{GRAPH_URL}/{top_comment_id}/likes", data={"access_token": s_tok})
                    except Exception:
                        pass
                    if idx_s < len(replies_pool):
                        try:
                            r_rep = client.post(
                                f"{GRAPH_URL}/{top_comment_id}/comments",
                                data={"message": replies_pool[idx_s], "access_token": s_tok},
                            )
                            if r_rep.json().get("id"):
                                seeding_actions.append(f"{s_name} đã Like & Reply đẩy link web")
                        except Exception:
                            pass
        result["seeding"] = seeding_actions

        # Bước 4: Chia sẻ đồng thời lên Story Page (Photo Story hoặc Video Story 9:16)
        if share_story and media_file and media_file.exists():
            story_type = "video" if post_format == "reels" else "photo"
            story_res = publish_page_story(
                page_id=page_id,
                page_token=token,
                media_path=media_file,
                media_type=story_type,
                caption=item["caption"],
                source_post_id=post_id,
            )
            result["story_result"] = story_res

    _record_history(result)
    return result


def _record_history(entry: Dict[str, Any]) -> None:
    try:
        data = {"posts": []}
        if HISTORY_FILE.exists():
            data = json.loads(HISTORY_FILE.read_text(encoding="utf-8"))
        if "posts" not in data or not isinstance(data["posts"], list):
            data["posts"] = []
        entry["published_at"] = datetime.now().isoformat()
        data["posts"].append(entry)
        data["posts"] = data["posts"][-300:]
        HISTORY_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass


def run_slot(slot: str, pages_filter: Optional[List[str]] = None, test_both_formats: bool = False) -> List[Dict[str, Any]]:
    """
    Chạy 1 ca đăng bài theo khung giờ:
      - morning (08:30): Đào tạo Facebook Ads
      - noon (12:00): Đào tạo TikTok Ads
      - evening (19:30): Đào tạo và tư vấn ứng dụng AI
    """
    slot_map = {
        "morning": ("morning_fb_ads", "photo"),
        "noon": ("noon_tiktok_ads", "reels"),
        "evening": ("evening_ai_consulting", "photo"),
    }
    pillar_key, default_format = slot_map.get(slot, ("morning_fb_ads", "photo"))
    items = CONTENT_PILLARS[pillar_key]
    day_idx = datetime.now().timetuple().tm_yday
    item = items[day_idx % len(items)]

    results: List[Dict[str, Any]] = []
    target_pages = NHN_PAGES
    if pages_filter:
        target_pages = [p for p in NHN_PAGES if p["page_id"] in pages_filter]

    for idx, page in enumerate(target_pages):
        # Chọn bài chưa từng đăng trên Page này (nếu tất cả bài mẫu tĩnh đã đăng thì hàm publish sẽ tự chặn lặp)
        selected_item = item
        for candidate in items:
            if not _is_item_already_published(page["page_id"], candidate["id"]):
                selected_item = candidate
                break
        # Nếu test_both_formats=True, luân phiên đăng cả Photo và Video Reels để kiểm thử đủ định dạng
        fmt = ("reels" if idx % 2 == 1 else "photo") if test_both_formats else default_format
        res = publish_post_and_drive_traffic(
            page_id=page["page_id"],
            page_name=page["name"],
            item=selected_item,
            post_format=fmt,
            share_story=True,
            do_seeding=True,
        )
        results.append(res)
    return results


def run_nguyen_hai_nam_daily_cycle(force_publish: bool = False) -> Dict[str, Any]:
    """
    Chu kỳ tự động kiểm tra và đăng 3 bài/ngày (08:30 Sáng, 12:00 Trưa, 19:30 Tối)
    cho hệ thống 5 Fanpage Nguyễn Hải Nam + 4 cử/ngày (08:30, 12:15, 16:30, 21:00)
    trên kênh Threads @nhn.novamedia2025 (gắn kèm trong fb_group_curator_bot.py 24/7).
    """
    threads_res: Dict[str, Any] = {}
    try:
        import importlib
        import nova_threads_curator
        importlib.reload(nova_threads_curator)
        threads_res = nova_threads_curator.run_threads_daily_cycle(force_publish=False)
    except Exception as e:
        threads_res = {"ok": False, "error": str(e)}

    now = datetime.now()
    today_str = now.strftime("%Y-%m-%d")
    hm = now.hour * 60 + now.minute

    target_slot = ""
    if force_publish:
        target_slot = "morning"
    elif 8 * 60 + 25 <= hm <= 9 * 60 + 30:
        target_slot = "morning"
    elif 11 * 60 + 55 <= hm <= 13 * 60 + 0:
        target_slot = "noon"
    elif 19 * 60 + 25 <= hm <= 20 * 60 + 30:
        target_slot = "evening"

    if not target_slot:
        return {"ok": bool(threads_res.get("ok")), "skipped": not bool(threads_res.get("ok")), "reason": "Ngoài khung giờ 08:30, 12:00, 19:30", "threads": threads_res}

    state_file = DATA_DIR / "nguyenhainam_daily_slots_state.json"
    state_data: Dict[str, Any] = {}
    if state_file.exists():
        try:
            state_data = json.loads(state_file.read_text(encoding="utf-8"))
        except Exception:
            state_data = {}

    slot_key = f"{today_str}_{target_slot}"
    if not force_publish and state_data.get(slot_key):
        return {"ok": False, "skipped": True, "reason": f"Đã xuất bản ca {slot_key}"}

    # Khóa trạng thái ca đăng ngay trước khi chạy để chống trùng lặp nếu chu kỳ quét lặp lại
    state_data[slot_key] = {
        "published_at": now.isoformat(),
        "status": "running",
    }
    try:
        state_file.write_text(json.dumps(state_data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

    res_list = run_slot(target_slot, test_both_formats=True)
    state_data[slot_key] = {
        "published_at": now.isoformat(),
        "status": "done",
        "count": sum(1 for r in res_list if r.get("ok")),
    }
    try:
        state_file.write_text(json.dumps(state_data, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass

    return {"ok": True, "slot": target_slot, "results": res_list}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Hệ thống xuất bản 3 bài/ngày & kéo traffic về nguyenhainam.net")
    parser.add_argument("--slot", default="morning", choices=["morning", "noon", "evening", "test_3_pillars"])
    parser.add_argument("--pages", default="", help="Danh sách page_id cách nhau dấu phẩy")
    args = parser.parse_args()

    p_filter = [x.strip() for x in args.pages.split(",") if x.strip()] if args.pages else None

    if args.slot == "test_3_pillars":
        # Chạy kiểm thử thực tế cả 3 trụ cột (Facebook Ads, TikTok Ads, Ứng dụng AI) với cả 2 định dạng Ảnh + Video Reels + Chia sẻ Story Page
        all_res: List[Dict[str, Any]] = []
        # 1. Page chính Nguyễn Hải Nam - Chuyên gia đào tạo Digital Marketing (110372860388496):
        #    - Bài 1 (Ảnh 1200x1200 + Photo Story): Đào tạo Facebook Ads
        #    - Bài 2 (Video Reels 9:16 + Video Story): Đào tạo TikTok Ads
        all_res.append(
            publish_post_and_drive_traffic(
                page_id="110372860388496",
                page_name="Nguyễn Hải Nam - Chuyên gia đào tạo Digital Marketing",
                item=CONTENT_PILLARS["morning_fb_ads"][0],
                post_format="photo",
                share_story=True,
                do_seeding=True,
            )
        )
        all_res.append(
            publish_post_and_drive_traffic(
                page_id="110372860388496",
                page_name="Nguyễn Hải Nam - Chuyên gia đào tạo Digital Marketing",
                item=CONTENT_PILLARS["noon_tiktok_ads"][0],
                post_format="reels",
                share_story=True,
                do_seeding=True,
            )
        )
        # 2. Page Dịch Vụ Quảng Cáo Online - Nguyễn Hải Nam Team (222603464795905):
        #    - Bài Ảnh 1200x1200 + Photo Story: Đào tạo Facebook Ads Case Study
        all_res.append(
            publish_post_and_drive_traffic(
                page_id="222603464795905",
                page_name="Dịch Vụ Quảng Cáo Online - Nguyễn Hải Nam Team",
                item=CONTENT_PILLARS["morning_fb_ads"][1],
                post_format="photo",
                share_story=True,
                do_seeding=True,
            )
        )
        # 3. Page Làm Chủ AI Cùng Nguyễn Hải Nam (104417266090262):
        #    - Bài Ảnh 1200x1200 + Photo Story: Đào tạo và tư vấn ứng dụng AI
        all_res.append(
            publish_post_and_drive_traffic(
                page_id="104417266090262",
                page_name="Làm Chủ AI Cùng Nguyễn Hải Nam",
                item=CONTENT_PILLARS["evening_ai_consulting"][0],
                post_format="photo",
                share_story=True,
                do_seeding=True,
            )
        )
        # 4. Page Học AI cùng Nguyễn Hải Nam (1294822267042271):
        #    - Bài Video Reels 9:16 + Video Story: Đào tạo và tư vấn ứng dụng AI
        all_res.append(
            publish_post_and_drive_traffic(
                page_id="1294822267042271",
                page_name="Học AI cùng Nguyễn Hải Nam",
                item=CONTENT_PILLARS["evening_ai_consulting"][0],
                post_format="reels",
                share_story=True,
                do_seeding=True,
            )
        )
        # 5. Page Nguyễn Hải Nam (1466842436505498):
        #    - Bài Ảnh 1200x1200 + Photo Story: Đào tạo và tư vấn ứng dụng AI
        all_res.append(
            publish_post_and_drive_traffic(
                page_id="1466842436505498",
                page_name="Nguyễn Hải Nam",
                item=CONTENT_PILLARS["evening_ai_consulting"][0],
                post_format="photo",
                share_story=True,
                do_seeding=True,
            )
        )
        print(json.dumps(all_res, ensure_ascii=False, indent=2))
    else:
        res = run_slot(args.slot, pages_filter=p_filter)
        print(json.dumps(res, ensure_ascii=False, indent=2))
