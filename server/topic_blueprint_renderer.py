"""
Bộ thiết kế Infographic & Visual Blueprint theo Chủ Đề Bài Đăng (Topic-Specific Visual Blueprint Renderer)
Dành cho hệ thống Fanpage Nova, Nguyễn Hải Nam và kênh Threads @nhn.novamedia2025.

Nguyên tắc cốt lõi (Chỉ đạo của CEO Nguyễn Hải Nam):
- TUYỆT ĐỐI KHÔNG lạm dụng ảnh chân dung cá nhân của CEO Nguyễn Hải Nam vào mọi bài đăng khi nội dung bài viết là kiến thức chuyên môn, công thức quảng cáo, case study hoặc giải pháp dịch vụ.
- Mỗi bài đăng phải sử dụng Thiết kế Đồ họa / Infographic / Sơ đồ Hệ thống / Bảng Chỉ số bám sát 100% chủ đề bài viết để thu hút đúng tệp khách hàng mục tiêu và tăng tính chuyên nghiệp.
- Chỉ sử dụng ảnh cá nhân khi bài đăng được đánh dấu rõ `allow_personal_photo=True` (bài kể chuyện cá nhân, sự kiện trực tiếp của cá nhân).
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from PIL import Image, ImageDraw, ImageFont

SERVER_DIR = Path(__file__).resolve().parent
ROOT_DIR = SERVER_DIR.parent
DATA_DIR = ROOT_DIR / "data"
FONTS_DIR = DATA_DIR / "fonts"


def load_vn_font(size: int, bold: bool = True) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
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


def fit_single_line_font(
    draw: ImageDraw.ImageDraw,
    text: str,
    max_width: int,
    start_size: int = 40,
    min_size: int = 15,
    bold: bool = True,
) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for sz in range(start_size, min_size - 1, -2):
        f = load_vn_font(sz, bold=bold)
        bbox = draw.textbbox((0, 0), text, font=f)
        if (bbox[2] - bbox[0]) <= max_width:
            return f
    return load_vn_font(min_size, bold=bold)


def wrap_text_lines(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.FreeTypeFont | ImageFont.ImageFont,
    max_width: int,
    max_lines: int = 2,
) -> List[str]:
    words = text.split()
    if not words:
        return []
    lines: List[str] = []
    cur = words[0]
    for w in words[1:]:
        cand = f"{cur} {w}"
        bbox = draw.textbbox((0, 0), cand, font=font)
        if (bbox[2] - bbox[0]) <= max_width:
            cur = cand
        else:
            lines.append(cur)
            cur = w
    lines.append(cur)
    if len(lines) > max_lines:
        lines = lines[:max_lines]
    return lines


TOPIC_BLUEPRINTS: Dict[str, Dict[str, Any]] = {
    "fb_01_12_metrics": {
        "theme_bg": (8, 18, 38),
        "accent_primary": (0, 224, 255),
        "accent_secondary": (255, 208, 64),
        "header_title": "BẢNG CHẨN ĐOÁN 12 CHỈ SỐ FACEBOOK ADS THEO 3 TẦNG",
        "header_badge": "CHUẨN TỐI ƯU 2026",
        "layout": "tiers_3",
        "tiers": [
            {
                "step": "TẦNG 01",
                "title": "CHỈ SỐ THU HÚT (CPM • TẦN SUẤT • HOOK 3S • HOLD 15S)",
                "desc": "Nếu giữ chân 3 giây đầu < 25%: Sửa ngay 3 giây mở đầu Video hoặc bố cục Ảnh chính",
                "kpi": "MỤC TIÊU: HOOK > 28%",
                "color": (0, 210, 255),
            },
            {
                "step": "TẦNG 02",
                "title": "CHỈ SỐ CHUYỂN ĐỔI (CTR ALL • CTR LINK • TỶ LỆ GỬI MESS)",
                "desc": "Nếu CTR All > 4% nhưng ít người bấm gửi Mess: Bổ sung Ưu Đãi Mồi & lời kêu gọi CTA rõ",
                "kpi": "GIẢM 35% GIÁ MESS",
                "color": (255, 204, 56),
            },
            {
                "step": "TẦNG 03",
                "title": "CHỈ SỐ CHỐT ĐƠN INBOX (PHẢN HỒI < 5P • XIN SĐT • ROAS)",
                "desc": "Khóa quy trình phản hồi trong 5 phút đầu • Xin SĐT > 35% trước khi vít ngân sách lớn",
                "kpi": "TỐI ĐA HÓA ROAS THỰC",
                "color": (16, 216, 142),
            },
        ],
        "footer_metrics": [
            ("12 CHỈ SỐ", "Kiểm toán mỗi sáng"),
            ("3 TẦNG LỌC", "Bắt đúng điểm nghẽn"),
            ("+25% / NGÀY", "Quy tắc vít ngân sách"),
        ],
    },
    "fb_02_spa_case_study": {
        "theme_bg": (9, 26, 34),
        "accent_primary": (16, 216, 150),
        "accent_secondary": (255, 210, 72),
        "header_title": "MA TRẬN 4 BỐ CỤC CREATIVE NGÀNH SPA • THẨM MỸ • PHÒNG KHÁM",
        "header_badge": "CASE STUDY ROAS 1:11",
        "layout": "grid_2x2",
        "cards": [
            {
                "num": "01",
                "title": "VIDEO CHUYÊN GIA 15 GIÂY ĐẦU",
                "desc": "Bóc tách đúng 1 nguyên nhân gốc rễ khiến khách tốn tiền ở nơi khác mà không hiệu quả",
                "tag": "TĂNG 60% ĐỘ TIN CẬY",
                "color": (16, 216, 150),
            },
            {
                "num": "02",
                "title": "ALBUM 4 ẢNH EDITORIAL CHUẨN META",
                "desc": "1 Ảnh chủ đạo (<20% Text) + 3 Ảnh quy trình thực tế tại cơ sở, an toàn tuyệt đối",
                "tag": "0% HẠN CHẾ TÀI KHOẢN",
                "color": (0, 210, 255),
            },
            {
                "num": "03",
                "title": "PHẢN HỒI THỰC TẾ (UGC REVIEW)",
                "desc": "Quay tự nhiên tại quầy lễ tân giúp điểm chất lượng Ads luôn đạt mức Trên Trung Bình",
                "tag": "GIẢM 42% GIÁ MESS",
                "color": (255, 204, 56),
            },
            {
                "num": "04",
                "title": "KỊCH BẢN TRỰC PAGE 5 PHÚT VÀNG",
                "desc": "Khớp nối thông điệp từ bài Ads vào kịch bản Inbox để xin SĐT và khóa lịch hẹn Zalo",
                "tag": "CHỐT LỊCH HẸN 38%",
                "color": (255, 138, 76),
            },
        ],
        "footer_summary": "KẾT QUẢ THỰC CHIẾN: GIẢM 42% CHI PHÍ TIN NHẮN • ĐẠT ROAS 1:11 BỀN VỮNG",
    },
    "tt_01_roas_gmv_max": {
        "theme_bg": (12, 16, 32),
        "accent_primary": (0, 242, 254),
        "accent_secondary": (255, 58, 102),
        "header_title": "CÔNG THỨC TÍNH ROAS HÒA VỐN & VẬN HÀNH TIKTOK SHOP GMV MAX",
        "header_badge": "CHỐNG LỖ NGƯỢC",
        "layout": "formula_plus_3",
        "formula_box": {
            "label": "CÔNG THỨC SỐNG CÒN TRƯỚC KHI BẬT GMV MAX",
            "equation": "ROAS HÒA VỐN  =  1  /  BIÊN LỢI NHUẬN RÒNG",
            "example": "Ví dụ: Biên ròng còn 25% (sau khi trừ giá vốn, phí sàn, hoàn hủy, Affiliate)  =>  ROAS Hòa Vốn = 4.0",
        },
        "columns": [
            {
                "step": "BƯỚC 01",
                "title": "KỊCH BẢN HOOK 3 GIÂY",
                "desc": "Mở đầu bằng cảnh kết quả trực diện + Câu hỏi chạm đúng nỗi đau",
                "kpi": "GIỮ CHÂN > 35%",
                "color": (0, 242, 254),
            },
            {
                "step": "BƯỚC 02",
                "title": "MA TRẬN 5 VIDEO MỒI",
                "desc": "Nuôi thuật toán GMV Max bằng 5 góc tiếp cận khác biệt mỗi tuần",
                "kpi": "TRÁNH BÃO HÒA TỆP",
                "color": (255, 208, 64),
            },
            {
                "step": "BƯỚC 03",
                "title": "5 CHỈ SỐ PHÒNG LIVE",
                "desc": "Theo dõi sát GPM, CTR vào Live, Avg Watch, Click Giỏ hàng & PCV",
                "kpi": "ĐẠT ROAS MỤC TIÊU",
                "color": (16, 216, 142),
            },
        ],
    },
    "ai_01_setup_department": {
        "theme_bg": (10, 20, 44),
        "accent_primary": (56, 189, 248),
        "accent_secondary": (255, 210, 72),
        "header_title": "KIẾN TRÚC 4 HỆ THỐNG PHÒNG SALE - MARKETING ỨNG DỤNG AI",
        "header_badge": "4 NHÂN SỰ = 12 NGƯỜI",
        "layout": "grid_2x2",
        "cards": [
            {
                "num": "01",
                "title": "BỘ NÃO THƯƠNG HIỆU (BRAND BRAIN)",
                "desc": "Nạp hồ sơ sản phẩm, chân dung khách hàng & 25 Prompt xóa 100% mùi văn mẫu AI",
                "tag": "CHUẨN GIỌNG CHUYÊN GIA",
                "color": (56, 189, 248),
            },
            {
                "num": "02",
                "title": "DÂY CHUYỀN CREATIVE AI ĐA KÊNH",
                "desc": "Sản xuất 10 phiên bản Ảnh & Video Ads đa góc tiếp cận chỉ trong 2 giờ làm việc",
                "tag": "TIẾT KIỆM 80% CHI PHÍ",
                "color": (255, 208, 64),
            },
            {
                "num": "03",
                "title": "AI SALES COPILOT TRỰC CHIẾN 24/7",
                "desc": "Đọc hiểu ngữ cảnh Inbox, phản hồi trong 5 phút đầu & tự động Follow-up khách",
                "tag": "+38% TỶ LỆ CHỐT ĐƠN",
                "color": (16, 216, 150),
            },
            {
                "num": "04",
                "title": "KIỂM TOÁN BÁO CÁO ADS TỰ ĐỘNG",
                "desc": "Phân tích bảng dữ liệu chiến dịch và phát hiện điểm rò rỉ ngân sách trong 30 giây",
                "tag": "GIẢM 70% GIỜ CÔNG",
                "color": (168, 130, 255),
            },
        ],
        "footer_summary": "HIỆU SUẤT THỰC TẾ: GIẢM 70% GIỜ CÔNG THỦ CÔNG • TĂNG 38% TỶ LỆ CHỐT ĐƠN TỰ ĐỘNG",
    },
    "pillar_1_fb_ads_andromeda": {
        "theme_bg": (8, 18, 38),
        "accent_primary": (0, 224, 255),
        "accent_secondary": (255, 208, 64),
        "header_title": "CẤU TRÚC CHIẾN DỊCH META ANDROMEDA & TỐI ƯU CHUYỂN ĐỔI",
        "header_badge": "GIẢM 38% GIÁ MESS",
        "layout": "tiers_3",
        "tiers": [
            {
                "step": "TRỤ CỘT 01",
                "title": "TÍN HIỆU CREATIVE ĐẦU VÀO (3 GIÂY ĐẦU & BỐ CỤC VISUAL)",
                "desc": "80% hiệu quả phân phối của AI Andromeda nằm ở tín hiệu giữ chân người xem 3 giây đầu",
                "kpi": "HOOK RATE > 28%",
                "color": (0, 210, 255),
            },
            {
                "step": "TRỤ CỘT 02",
                "title": "NHÂN BẢN 5 GÓC TIẾP CẬN (5 CREATIVE ANGLES KHÁC BIỆT)",
                "desc": "Không nhân nhóm trùng lặp • Nuôi máy học bằng 5 kịch bản giải quyết 5 nỗi đau riêng",
                "kpi": "HOLD RATE > 15S",
                "color": (255, 204, 56),
            },
            {
                "step": "TRỤ CỘT 03",
                "title": "KHỚP NỐI PHỄU CHỐT ĐƠN INBOX & VÍT NGÂN SÁCH AN TOÀN",
                "desc": "Đồng bộ thông điệp từ bài Ads vào kịch bản trực Page 5 phút đầu • Tăng +25% ngân sách/ngày",
                "kpi": "ROAS TĂNG BỀN VỮNG",
                "color": (16, 216, 142),
            },
        ],
        "footer_metrics": [
            ("ANDROMEDA AI", "Phân phối theo Creative"),
            ("5 GÓC CONTENT", "Mở rộng tệp tự nhiên"),
            ("-38% GIÁ MESS", "Tối ưu chi phí thực"),
        ],
    },
    "pillar_2_tiktok_ads_gmv_max": {
        "theme_bg": (12, 16, 32),
        "accent_primary": (0, 242, 254),
        "accent_secondary": (255, 58, 102),
        "header_title": "HỆ THỐNG TIKTOK SHOP GMV MAX & CÔNG THỨC ROAS HÒA VỐN",
        "header_badge": "Bứt Phá Doanh Thu Sàn",
        "layout": "formula_plus_3",
        "formula_box": {
            "label": "NGUYÊN TẮC SỐ 1 KHI VẬN HÀNH TIKTOK SHOP GMV MAX",
            "equation": "ROAS HÒA VỐN  =  1  /  BIÊN LỢI NHUẬN RÒNG THỰC TẾ",
            "example": "Trừ đủ Giá vốn + Phí sàn + Phí thanh toán + Tỷ lệ hoàn hủy + Affiliate trước khi vít Ads",
        },
        "columns": [
            {
                "step": "TRỤ CỘT 01",
                "title": "KỊCH BẢN HOOK 3 GIÂY",
                "desc": "Mở đầu bằng cảnh kết quả trực diện giữ chân > 35% người xem",
                "kpi": "3S HOOK > 35%",
                "color": (0, 242, 254),
            },
            {
                "step": "TRỤ CỘT 02",
                "title": "MA TRẬN VIDEO MỒI",
                "desc": "Bơm đều 5-10 video đa góc tiếp cận mỗi tuần để nuôi thuật toán",
                "kpi": "MỞ RỘNG TỆP MUA",
                "color": (255, 208, 64),
            },
            {
                "step": "TRỤ CỘT 03",
                "title": "ĐỒNG BỘ PHÒNG LIVE",
                "desc": "Khớp nhịp tung Deal của Host với thời điểm bơm ngân sách LIVE Ads",
                "kpi": "TỐI ĐA HÓA GPM",
                "color": (16, 216, 142),
            },
        ],
    },
    "pillar_3_livestream_ads_ops": {
        "theme_bg": (14, 18, 42),
        "accent_primary": (255, 120, 56),
        "accent_secondary": (0, 224, 255),
        "header_title": "QUY TRÌNH VẬN HÀNH LIVESTREAM ĐA KÊNH CHU KỲ 15 PHÚT",
        "header_badge": "TỐI ƯU GPM & PCV",
        "layout": "grid_2x2",
        "cards": [
            {
                "num": "01",
                "title": "PHÚT 00 - 03: TUNG SẢN PHẨM MỒI",
                "desc": "Kéo mắt xem thực (PCV) và kích hoạt tương tác bình luận rầm rộ ngay đầu phiên Live",
                "tag": "ĐẨY PCV LÊN ĐỈNH",
                "color": (0, 224, 255),
            },
            {
                "num": "02",
                "title": "PHÚT 03 - 10: BƠM LIVE ADS MẠNH",
                "desc": "Tập trung ngân sách quảng cáo đúng lúc Host lên Sản Phẩm Chủ Lực (Hero SKU)",
                "tag": "BÙNG NỔ DOANH THU",
                "color": (255, 208, 64),
            },
            {
                "num": "03",
                "title": "PHÚT 10 - 15: FLASH DEAL GIỮ CHÂN",
                "desc": "Tung mã giảm giá giới hạn thời gian để khóa đơn hàng ngay trên sóng Livestream",
                "tag": "TỶ LỆ CHỐT ĐƠN CAO",
                "color": (16, 216, 150),
            },
            {
                "num": "04",
                "title": "ĐỌC 5 CHỈ SỐ REALTIME 60 GIÂY",
                "desc": "Kiểm soát GPM, CTR vào phòng Live, Thời lượng xem và Tỷ lệ bấm Giỏ hàng liên tục",
                "tag": "CẮT LỖ TỨC THỜI",
                "color": (255, 120, 56),
            },
        ],
        "footer_summary": "ĐỒNG BỘ KỊCH BẢN HOST + ĐIỀU TIẾT NGÂN SÁCH REALTIME THEO TỪNG NHỊP 15 PHÚT",
    },
    "pillar_4_ai_consulting_sme_setup": {
        "theme_bg": (10, 20, 44),
        "accent_primary": (56, 189, 248),
        "accent_secondary": (255, 210, 72),
        "header_title": "LỘ TRÌNH SETUP PHÒNG SALE - MARKETING AI TỰ ĐỘNG HÓA",
        "header_badge": "TIẾT KIỆM 70% GIỜ CÔNG",
        "layout": "grid_2x2",
        "cards": [
            {
                "num": "01",
                "title": "BỘ NÃO THƯƠNG HIỆU (BRAND BRAIN)",
                "desc": "Nạp hồ sơ sản phẩm, chân dung khách hàng & 25 Prompt xóa 100% mùi văn mẫu AI",
                "tag": "CHUẨN GIỌNG CHUYÊN GIA",
                "color": (56, 189, 248),
            },
            {
                "num": "02",
                "title": "DÂY CHUYỀN CONTENT & CREATIVE AI",
                "desc": "Tự động hóa sản xuất kịch bản, bài viết SEO và 10 biến thể hình ảnh quảng cáo/ngày",
                "tag": "10X TỐC ĐỘ SẢN XUẤT",
                "color": (255, 208, 64),
            },
            {
                "num": "03",
                "title": "AI SALES COPILOT PHẢN HỒI 5 PHÚT",
                "desc": "Tư vấn tự nhiên 24/7 trên Fanpage/Zalo, phân loại khách nóng và báo Sale chốt đơn",
                "tag": "+38% TỶ LỆ CHỐT ĐƠN",
                "color": (16, 216, 150),
            },
            {
                "num": "04",
                "title": "BÁO CÁO HIỆU SUẤT REALTIME",
                "desc": "Tự động kiểm toán chi phí Ads, doanh thu và hiệu suất nhân sự trong 30 giây mỗi sáng",
                "tag": "QUẢN TRỊ BẰNG SỐ LIỆU",
                "color": (168, 130, 255),
            },
        ],
        "footer_summary": "GIẢI PHÁP ĐÀO TẠO IN-HOUSE & CHUYỂN GIAO QUY TRÌNH AI THỰC CHIẾN CHO DOANH NGHIỆP",
    },
    "pillar_5_ai_video_production": {
        "theme_bg": (11, 19, 38),
        "accent_primary": (6, 214, 240),
        "accent_secondary": (255, 196, 56),
        "header_title": "DÂY CHUYỀN SẢN XUẤT VIDEO QUẢNG CÁO & TVC THƯƠNG MẠI BẰNG AI",
        "header_badge": "TIẾT KIỆM 70% CHI PHÍ",
        "layout": "grid_2x2",
        "cards": [
            {
                "num": "01",
                "title": "KỊCH BẢN PHÂN CẢNH 3 GIÂY ĐẦU",
                "desc": "Thiết kế đa biến thể Visual Hook & Thông điệp chạm trúng tử huyệt tâm lý người mua",
                "tag": "HOOK RATE > 32%",
                "color": (6, 214, 240),
            },
            {
                "num": "02",
                "title": "ĐỒNG NHẤT NHÂN VẬT & SẢN PHẨM",
                "desc": "Giữ nguyên 100% nhận diện bao bì, ánh sáng Studio cao cấp và chuyển động mượt mà",
                "tag": "CHUẨN ĐIỆN ẢNH FULL HD",
                "color": (255, 196, 56),
            },
            {
                "num": "03",
                "title": "VOICEOVER & SOUND DESIGN ĐA LỚP",
                "desc": "Giọng đọc tự nhiên giàu cảm xúc kết hợp hệ thống âm thanh SFX giữ nhịp người xem",
                "tag": "HOLD RATE > 45%",
                "color": (16, 216, 150),
            },
            {
                "num": "04",
                "title": "NHÂN BẢN A/B TESTING ĐA KÊNH",
                "desc": "Xuất bản đồng loạt tỷ lệ 9:16 (Reels/TikTok) & 1:1 (Feed) để vít ngân sách camp thắng",
                "tag": "10X TỐC ĐỘ RA VIDEO",
                "color": (255, 120, 86),
            },
        ],
        "footer_summary": "STUDIO SẢN XUẤT VIDEO AI THƯƠNG MẠI NOVA MEDIA • CHUYỂN ĐỔI CAO CHO ADS & ĐA KÊNH",
    },
    "pillar_6_openmontage_ai_director": {
        "theme_bg": (9, 18, 36),
        "accent_primary": (0, 224, 255),
        "accent_secondary": (255, 208, 64),
        "header_title": "KIẾN TRÚC ĐẠO DIỄN VIDEO AI OPENMONTAGE 13 PIPELINES",
        "header_badge": "1 AGENT = EKIP 8 NGƯỜI",
        "layout": "grid_2x2",
        "cards": [
            {
                "num": "01",
                "title": "REFERENCE-DRIVEN DECONSTRUCTOR",
                "desc": "Tự động bóc tách nhịp cắt 3 giây đầu, cấu trúc giữ chân và CTA từ video triệu view",
                "tag": "NHÂN BẢN VIDEO THẮNG",
                "color": (0, 224, 255),
            },
            {
                "num": "02",
                "title": "13 PIPELINES & 155 CÔNG CỤ AI",
                "desc": "Kết hợp HyperFrames, Remotion 4.0, Google Veo 3.1 và kho B-Roll chuyển động thật",
                "tag": "TỰ ĐỘNG HÓA KHÉP KÍN",
                "color": (255, 208, 64),
            },
            {
                "num": "03",
                "title": "GIỌNG ĐỌC VBEE 48KHZ & STUDIO SFX",
                "desc": "Lồng tiếng bản ngữ tự nhiên khớp phụ đề từng nhịp cùng hệ thống âm thanh đa lớp",
                "tag": "GIẢM 75% CHI PHÍ DỰNG",
                "color": (16, 216, 150),
            },
            {
                "num": "04",
                "title": "PHÂN PHỐI ĐỒNG BỘ 4 KÊNH",
                "desc": "Xuất bản tự động lên 4 Website, Fanpage Reels, YouTube Shorts và Threads kèm Bot AI",
                "tag": "KÉO TRAFFIC & THU LEAD",
                "color": (168, 130, 255),
            },
        ],
        "footer_summary": "HỆ THỐNG ĐẠO DIỄN VIDEO AI OPENMONTAGE x NOVA AI • TỐI ƯU HIỆU SUẤT DOANH NGHIỆP",
    },
}


def build_editorial_canvas(width: int, height: int, item_id: str) -> Image.Image:
    """Tạo nền Editorial Clean Executive sang trọng với ánh sáng chiều sâu mềm mại (không lưới AI)."""
    spec = TOPIC_BLUEPRINTS.get(item_id) or TOPIC_BLUEPRINTS["fb_01_12_metrics"]
    r0, g0, b0 = spec.get("theme_bg", (8, 22, 42))
    ac1 = spec.get("accent_primary", (12, 56, 91))
    ac2 = spec.get("accent_secondary", (78, 187, 98))

    # Nền Deep Ocean Navy chuẩn nhận diện Nova
    base = Image.new("RGBA", (width, height), (8, 22, 42, 255))
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gdraw = ImageDraw.Draw(glow)
    # Quầng sáng chiều sâu mềm mại tự nhiên
    gdraw.ellipse([-200, -200, width // 2 + 150, height // 2], fill=(12, 56, 91, 55))
    gdraw.ellipse([width // 2 - 100, height // 2, width + 200, height + 200], fill=(78, 187, 98, 25))
    return Image.alpha_composite(base, glow)


def render_topic_blueprint_panel(
    canvas: Image.Image,
    item: Dict[str, Any],
    box: Tuple[int, int, int, int],
    active_idx: Optional[int] = None,
) -> None:
    """
    Vẽ bảng Infographic / Visual Blueprint chuyên sâu theo đúng chủ đề `item['id']`
    vào khung `box = (fx, fy, fw, fh)` trên `canvas`.
    Phong cách Clean Executive: Không lưới chấm bi AI, độ tương phản cao, thông thoáng.
    """
    fx, fy, fw, fh = box
    item_id = str(item.get("id") or "fb_01_12_metrics")
    spec = TOPIC_BLUEPRINTS.get(item_id) or TOPIC_BLUEPRINTS["fb_01_12_metrics"]

    draw = ImageDraw.Draw(canvas)
    ac1 = spec["accent_primary"]
    ac2 = spec["accent_secondary"]

    # Khung viền ngoài của Panel trung tâm (tối giản, sang trọng)
    draw.rounded_rectangle(
        [fx, fy, fx + fw, fy + fh],
        radius=20,
        fill=(13, 33, 59, 252),
        outline=(30, 66, 111, 220),
        width=2,
    )

    # Thanh Header của Panel Infographic (cao 72px)
    hdr_h = 72
    draw.rounded_rectangle(
        [fx + 16, fy + 14, fx + fw - 16, fy + 14 + hdr_h],
        radius=16,
        fill=(17, 36, 72, 255),
        outline=(255, 255, 255, 45),
        width=1,
    )

    badge_str = spec.get("header_badge", "BLUEPRINT 2026")
    f_b = fit_single_line_font(draw, badge_str, max_width=240, start_size=20, min_size=14, bold=True)
    bb = draw.textbbox((0, 0), badge_str, font=f_b)
    bw = (bb[2] - bb[0]) + 32
    bh = 42
    bx = fx + fw - 32 - bw
    by = fy + 14 + (hdr_h - bh) // 2
    draw.rounded_rectangle([bx, by, bx + bw, by + bh], radius=21, fill=(ac2[0], ac2[1], ac2[2], 255))
    draw.text((bx + bw // 2, by + bh // 2), badge_str, font=f_b, fill=(10, 18, 36, 255), anchor="mm")

    hdr_title = spec.get("header_title", "HỆ THỐNG CHIẾN LƯỢC THỰC CHIẾN")
    title_max_w = (bx - (fx + 36)) - 20
    f_ht = fit_single_line_font(draw, hdr_title, max_width=title_max_w, start_size=24, min_size=15, bold=True)
    draw.text((fx + 36, fy + 14 + hdr_h // 2), hdr_title, font=f_ht, fill=(255, 255, 255, 255), anchor="lm")

    layout = spec.get("layout", "grid_2x2")
    body_top = fy + 100
    body_bottom = fy + fh - 18
    body_h = body_bottom - body_top

    if layout == "tiers_3":
        tiers = spec["tiers"]
        footer_h = 84
        tiers_area_h = body_h - footer_h - 14
        gap = 14
        card_h = (tiers_area_h - gap * 2) // 3
        cur_y = body_top

        for idx, t in enumerate(tiers):
            is_hi = (active_idx is None) or (active_idx == idx)
            c_rgb = t["color"]
            bg_col = (19, 41, 82, 250) if is_hi else (14, 29, 58, 230)
            border_col = (c_rgb[0], c_rgb[1], c_rgb[2], 245 if is_hi else 110)
            border_w = 3 if (active_idx == idx) else 2

            cx1, cy1, cx2, cy2 = fx + 20, cur_y, fx + fw - 20, cur_y + card_h
            draw.rounded_rectangle([cx1, cy1, cx2, cy2], radius=18, fill=bg_col, outline=border_col, width=border_w)

            # Cột nhãn Tầng bên trái (nền tối контраst cao + viền sáng + chữ sáng)
            pill_w = 138
            draw.rounded_rectangle(
                [cx1 + 14, cy1 + 14, cx1 + 14 + pill_w, cy2 - 14],
                radius=14,
                fill=(12, 26, 52, 255),
                outline=(c_rgb[0], c_rgb[1], c_rgb[2], 255),
                width=2,
            )
            f_step = fit_single_line_font(draw, t["step"], max_width=pill_w - 20, start_size=22, min_size=14, bold=True)
            draw.text(
                (cx1 + 14 + pill_w // 2, (cy1 + cy2) // 2),
                t["step"],
                font=f_step,
                fill=(c_rgb[0], c_rgb[1], c_rgb[2], 255),
                anchor="mm",
            )

            # Badge KPI bên phải
            kpi_txt = t["kpi"]
            f_kpi = fit_single_line_font(draw, kpi_txt, max_width=230, start_size=19, min_size=13, bold=True)
            kb = draw.textbbox((0, 0), kpi_txt, font=f_kpi)
            kw = (kb[2] - kb[0]) + 28
            kh = 44
            kx = cx2 - 16 - kw
            ky = (cy1 + cy2 - kh) // 2
            draw.rounded_rectangle([kx, ky, kx + kw, ky + kh], radius=22, fill=(c_rgb[0], c_rgb[1], c_rgb[2], 255))
            draw.text((kx + kw // 2, ky + kh // 2), kpi_txt, font=f_kpi, fill=(10, 18, 36, 255), anchor="mm")

            # Nội dung chính ở giữa
            tx_left = cx1 + 14 + pill_w + 18
            tx_max_w = kx - tx_left - 18
            f_tt = fit_single_line_font(draw, t["title"], max_width=tx_max_w, start_size=23, min_size=15, bold=True)
            draw.text((tx_left, cy1 + 36), t["title"], font=f_tt, fill=(255, 255, 255, 255), anchor="lm")

            f_ds = fit_single_line_font(draw, t["desc"], max_width=tx_max_w, start_size=19, min_size=13, bold=False)
            draw.text((tx_left, cy1 + card_h - 34), t["desc"], font=f_ds, fill=(195, 218, 250, 255), anchor="lm")

            cur_y += card_h + gap

        # Thanh 3 chỉ số tổng kết dưới đáy panel
        f_y1 = body_bottom - footer_h
        f_metrics = spec.get("footer_metrics", [])
        col_gap = 14
        col_w = (fw - 40 - col_gap * 2) // 3
        for m_i, (m_val, m_lbl) in enumerate(f_metrics[:3]):
            mx1 = fx + 20 + m_i * (col_w + col_gap)
            mx2 = mx1 + col_w
            draw.rounded_rectangle(
                [mx1, f_y1, mx2, body_bottom],
                radius=14,
                fill=(15, 32, 64, 255),
                outline=(ac2[0], ac2[1], ac2[2], 150),
                width=1,
            )
            f_mv = fit_single_line_font(draw, m_val, max_width=col_w - 24, start_size=23, min_size=15, bold=True)
            f_ml = fit_single_line_font(draw, m_lbl, max_width=col_w - 24, start_size=17, min_size=12, bold=False)
            draw.text(((mx1 + mx2) // 2, f_y1 + 28), m_val, font=f_mv, fill=(255, 214, 76, 255), anchor="mm")
            draw.text(((mx1 + mx2) // 2, f_y1 + 58), m_lbl, font=f_ml, fill=(210, 228, 255, 255), anchor="mm")

    elif layout == "formula_plus_3":
        fbox = spec["formula_box"]
        form_h = 178
        fy1, fy2 = body_top, body_top + form_h
        draw.rounded_rectangle(
            [fx + 20, fy1, fx + fw - 20, fy2],
            radius=20,
            fill=(20, 34, 68, 255),
            outline=(ac2[0], ac2[1], ac2[2], 235),
            width=3,
        )
        f_lbl = fit_single_line_font(draw, fbox["label"], max_width=fw - 80, start_size=20, min_size=14, bold=True)
        f_eq = fit_single_line_font(draw, fbox["equation"], max_width=fw - 80, start_size=36, min_size=20, bold=True)
        f_ex = fit_single_line_font(draw, fbox["example"], max_width=fw - 80, start_size=19, min_size=13, bold=False)
        draw.text((fx + fw // 2, fy1 + 34), fbox["label"], font=f_lbl, fill=(0, 242, 254, 255), anchor="mm")
        draw.text((fx + fw // 2, fy1 + 88), fbox["equation"], font=f_eq, fill=(255, 216, 76, 255), anchor="mm")
        draw.text((fx + fw // 2, fy1 + 144), fbox["example"], font=f_ex, fill=(225, 238, 255, 255), anchor="mm")

        # 3 cột bên dưới
        cols = spec["columns"]
        c_top = fy2 + 18
        c_bottom = body_bottom
        col_gap = 16
        col_w = (fw - 40 - col_gap * 2) // 3
        for idx, col in enumerate(cols[:3]):
            cx1 = fx + 20 + idx * (col_w + col_gap)
            cx2 = cx1 + col_w
            c_rgb = col["color"]
            is_hi = (active_idx is None) or (active_idx == idx)
            draw.rounded_rectangle(
                [cx1, c_top, cx2, c_bottom],
                radius=18,
                fill=(17, 36, 70, 250) if is_hi else (13, 27, 54, 230),
                outline=(c_rgb[0], c_rgb[1], c_rgb[2], 245 if is_hi else 110),
                width=3 if (active_idx == idx) else 2,
            )
            # Badge bước
            draw.rounded_rectangle(
                [cx1 + 20, c_top + 18, cx2 - 20, c_top + 60],
                radius=12,
                fill=(12, 26, 52, 255),
                outline=(c_rgb[0], c_rgb[1], c_rgb[2], 255),
                width=2,
            )
            f_st = fit_single_line_font(draw, col["step"], max_width=col_w - 56, start_size=20, min_size=14, bold=True)
            draw.text(((cx1 + cx2) // 2, c_top + 39), col["step"], font=f_st, fill=(c_rgb[0], c_rgb[1], c_rgb[2], 255), anchor="mm")

            f_ct = fit_single_line_font(draw, col["title"], max_width=col_w - 32, start_size=23, min_size=15, bold=True)
            draw.text(((cx1 + cx2) // 2, c_top + 102), col["title"], font=f_ct, fill=(255, 255, 255, 255), anchor="mm")

            f_cd = load_vn_font(19, bold=False)
            lines = wrap_text_lines(draw, col["desc"], f_cd, max_width=col_w - 36, max_lines=3)
            ly = c_top + 150
            for ln in lines:
                draw.text(((cx1 + cx2) // 2, ly), ln, font=f_cd, fill=(198, 220, 250, 255), anchor="mm")
                ly += 30

            # Nút KPI ở đáy cột
            draw.rounded_rectangle(
                [cx1 + 20, c_bottom - 64, cx2 - 20, c_bottom - 18],
                radius=23,
                fill=(c_rgb[0], c_rgb[1], c_rgb[2], 255),
            )
            f_ck = fit_single_line_font(draw, col["kpi"], max_width=col_w - 56, start_size=19, min_size=13, bold=True)
            draw.text(((cx1 + cx2) // 2, c_bottom - 41), col["kpi"], font=f_ck, fill=(10, 18, 36, 255), anchor="mm")

    else:
        # Layout mặc định: Ma trận 2x2 (grid_2x2) + Thanh kết quả thực chiến ở đáy
        cards = spec["cards"]
        footer_h = 68
        grid_h = body_h - footer_h - 14
        gap_x, gap_y = 16, 14
        card_w = (fw - 40 - gap_x) // 2
        card_h = (grid_h - gap_y) // 2

        for idx, c in enumerate(cards[:4]):
            row = idx // 2
            col = idx % 2
            cx1 = fx + 20 + col * (card_w + gap_x)
            cy1 = body_top + row * (card_h + gap_y)
            cx2 = cx1 + card_w
            cy2 = cy1 + card_h

            c_rgb = c["color"]
            is_hi = (active_idx is None) or (active_idx == idx) or (active_idx == 2 and idx >= 2)
            draw.rounded_rectangle(
                [cx1, cy1, cx2, cy2],
                radius=18,
                fill=(18, 38, 76, 250) if is_hi else (13, 27, 54, 230),
                outline=(c_rgb[0], c_rgb[1], c_rgb[2], 245 if is_hi else 110),
                width=3 if (active_idx is not None and is_hi) else 2,
            )

            # Vòng tròn số thứ tự 01..04
            badge_w = 56
            draw.rounded_rectangle(
                [cx1 + 16, cy1 + 16, cx1 + 16 + badge_w, cy1 + 16 + badge_w],
                radius=14,
                fill=(c_rgb[0], c_rgb[1], c_rgb[2], 255),
            )
            f_num = load_vn_font(24, bold=True)
            draw.text(
                (cx1 + 16 + badge_w // 2, cy1 + 16 + badge_w // 2),
                c["num"],
                font=f_num,
                fill=(10, 18, 36, 255),
                anchor="mm",
            )

            # Tiêu đề thẻ
            tt_x = cx1 + 16 + badge_w + 14
            tt_max_w = cx2 - tt_x - 16
            f_ct = fit_single_line_font(draw, c["title"], max_width=tt_max_w, start_size=22, min_size=14, bold=True)
            draw.text((tt_x, cy1 + 44), c["title"], font=f_ct, fill=(255, 255, 255, 255), anchor="lm")

            # Mô tả 2 dòng
            f_cd = load_vn_font(18, bold=False)
            lines = wrap_text_lines(draw, c["desc"], f_cd, max_width=card_w - 34, max_lines=2)
            ly = cy1 + 92
            for ln in lines:
                draw.text((cx1 + 18, ly), ln, font=f_cd, fill=(198, 220, 250, 255), anchor="lm")
                ly += 27

            # Tag kết quả ở đáy mỗi thẻ (nền màu nổi bật + chữ tối sắc nét)
            tag_str = c["tag"]
            f_tg = fit_single_line_font(draw, tag_str, max_width=card_w - 48, start_size=18, min_size=13, bold=True)
            draw.rounded_rectangle(
                [cx1 + 16, cy2 - 48, cx2 - 16, cy2 - 12],
                radius=18,
                fill=(c_rgb[0], c_rgb[1], c_rgb[2], 255),
            )
            draw.text(
                ((cx1 + cx2) // 2, cy2 - 30),
                tag_str,
                font=f_tg,
                fill=(10, 18, 36, 255),
                anchor="mm",
            )

        # Thanh tổng kết dưới đáy
        fy_bar = body_bottom - footer_h
        draw.rounded_rectangle(
            [fx + 20, fy_bar, fx + fw - 20, body_bottom],
            radius=16,
            fill=(20, 42, 82, 255),
            outline=(ac2[0], ac2[1], ac2[2], 200),
            width=2,
        )
        sum_txt = spec.get("footer_summary", "GIẢI PHÁP THỰC CHIẾN TỐI ƯU CHUYỂN ĐỔI & TỰ ĐỘNG HÓA")
        f_sum = fit_single_line_font(draw, sum_txt, max_width=fw - 72, start_size=22, min_size=14, bold=True)
        draw.text((fx + fw // 2, fy_bar + footer_h // 2), sum_txt, font=f_sum, fill=(255, 214, 76, 255), anchor="mm")
