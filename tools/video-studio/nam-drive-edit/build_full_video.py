# -*- coding: utf-8 -*-
import os
import subprocess
import sys
import time
from pathlib import Path

BASE_DIR = Path(r"C:/Users/Admin/Desktop/Nova\tools\video-studio\nam-drive-edit")
ASSETS_DIR = BASE_DIR / "assets"
OUT_MP4 = Path(r"C:/Users/Admin/Desktop/Nova\tools\video-studio\out\Sep_Nam_NOVA_Media_Reels_Full_1080x1920_Sharp.mp4")
OUT_REEL_90S = Path(r"C:/Users/Admin/Desktop/Nova\tools\video-studio\out\Sep_Nam_NOVA_Media_Reels_90s_UltraHD_1080x1920.mp4")

SPEED = 1.05


def sec_to_ass(t: float) -> str:
    if t < 0:
        t = 0.0
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = t % 60
    return f"{h}:{m:02d}:{s:05.2f}"


def make_karaoke_line(text: str, total_cs: int, wait_cs: int = 0) -> str:
    words = [w for w in text.strip().split() if w]
    if not words:
        return text
    total_chars = sum(max(1, len(w)) for w in words)
    parts = []
    if wait_cs > 0:
        parts.append(rf"{{\k{wait_cs}}}")
    rem_cs = max(len(words), total_cs)
    allocated = 0
    for i, w in enumerate(words):
        if i == len(words) - 1:
            w_cs = max(1, rem_cs - allocated)
        else:
            w_cs = max(1, round(rem_cs * (max(1, len(w)) / total_chars)))
            allocated += w_cs
        parts.append(rf"{{\kf{w_cs}}}{w}")
    return " ".join(parts)


# Exact 1.05x stitched speech segments (measured via ffmpeg silencedetect + SpeechRecognition on stitched_sharp.mp4)
# Format: (start_105x, end_105x, line1, line2, theme)
SYNCED_CAPTIONS = [
    # --- CHAPTER 1: TUYÊN BỐ CHUYỂN ĐỔI 01/11 (0.00s -> 21.30s) ---
    (0.00, 2.30, "Ngày hôm nay thì Nam", "QUAY VIDEO NÀY", "gold"),
    (2.84, 5.73, "Để nói và thông báo với mọi người", "MỘT SỰ KIỆN ĐẶC BIỆT", "gold"),
    (6.21, 8.39, "Một sự kiện rất lớn của NOVA:", "KỂ TỪ NGÀY HÔM NAY", "rose"),
    (8.93, 12.53, "Ngày mùng 01 tháng 11,", "THÌ NOVA MEDIA SẼ KHÔNG CÒN", "rose"),
    (13.34, 14.95, "Là một đơn vị", "MEDIA AGENCY TRUYỀN THỐNG NỮA", "rose"),
    (15.67, 16.55, "Vậy thì bước tiếp theo", "CHÚNG TÔI SẼ LÀM GÌ?", "cyan"),
    (17.25, 21.28, "Sau đó chúng tôi sẽ làm gì", "TRONG QUÁ TRÌNH HOẠT ĐỘNG TỚI?", "cyan"),

    # --- CHAPTER 2: BÀI TOÁN DOANH NGHIỆP (21.70s -> 60.90s) ---
    (21.71, 24.55, "Làm Agency Marketing suốt hơn 10 năm qua,", "THÌ NAM NHẬN RA RẰNG LÀ:", "gold"),
    (25.47, 28.53, "Các chủ doanh nghiệp ngày càng", "MONG MUỐN MỘT ĐƠN VỊ", "emerald"),
    (29.04, 31.76, "Đơn vị cung cấp dịch vụ", "CÓ THỂ HỖ TRỢ ĐỒNG HÀNH", "emerald"),
    (32.35, 33.18, "Đồng hành hỗ trợ", "MỘT CÁCH TRỌN GÓI!", "gold"),
    (33.67, 38.12, "Nếu chỉ làm đơn thuần như là:", "QUAY CHO BẠN MỘT CÁI VIDEO,", "cyan"),
    (38.48, 40.43, "Xây cho bạn một kênh TikTok", "HOẶC LÀ CHẠY QUẢNG CÁO LẺ", "cyan"),
    (40.88, 43.72, "Thì rất khó để chúng tôi", "CÓ THỂ ĐỒNG HÀNH SÂU SÁT", "rose"),
    (44.67, 46.80, "Follow được một cái", "QUÁ TRÌNH DÀI HẠN", "cyan"),
    (47.12, 49.88, "Cũng như là mang lại một cái", "GIÁ TRỊ XUYÊN SUỐT", "emerald"),
    (50.21, 53.23, "Giúp cho các chủ doanh nghiệp", "CÓ THỂ TỐI ƯU VẬN HÀNH", "emerald"),
    (53.61, 55.63, "Tối ưu được chi phí", "RỒI CŨNG NHƯ LÀ", "gold"),
    (56.10, 58.22, "Mang lại được những cái", "KẾT QUẢ KINH DOANH CỤ THỂ:", "gold"),
    (59.00, 60.90, "Từ truyền thông thương hiệu", "HAY LÀ DOANH THU THỰC TẾ!", "emerald"),

    # --- CHAPTER 3: SỰ RA ĐỜI CỦA BỘ NÃO NOVA AI (61.85s -> 98.38s) ---
    (61.87, 63.96, "Và để làm được", "ĐIỀU ĐÓ TRỌN VẸN,", "cyan"),
    (64.24, 66.87, "Để giải cái bài toán đó", "NAM VÀ ĐỘI NGŨ CỦA MÌNH ĐÃ", "cyan"),
    (67.37, 71.40, "Dành một khoảng thời gian", "TIẾP CẬN CÔNG NGHỆ AI", "gold"),
    (72.07, 73.78, "Gần 2 năm tìm hiểu", "CŨNG NHƯ NGHIÊN CỨU SÂU", "gold"),
    (74.21, 78.16, "Và dành tầm hơn 3 tháng để setup", "MỘT PHÒNG BAN NGAY TẠI NOVA", "emerald"),
    (78.68, 82.23, "Một cái phòng ban mới gọi là", "PHÒNG CÔNG NGHỆ AI", "gold"),
    (82.68, 84.37, "Cùng với những kỹ sư AI", "RẤT TRẺ TUỔI & TÀI NĂNG", "cyan"),
    (85.40, 88.35, "Của Việt Nam nghiên cứu ra", "MỘT GIẢI PHÁP ĐỘT PHÁ", "emerald"),
    (89.01, 90.78, "Giải pháp mang tên là", "HỆ THỐNG NOVA AI!", "gold"),
    (91.07, 93.91, "Một bộ não AI nằm ngay trong", "CHÍNH DOANH NGHIỆP CỦA BẠN", "cyan"),
    (94.31, 96.20, "Và ở đấy chúng tôi huấn luyện", "NHỮNG KỸ NĂNG CHUYÊN SÂU", "emerald"),
    (96.57, 98.38, "Và những cái nhiệm vụ", "RẤT LÀ RÕ RÀNG!", "gold"),

    # --- CHAPTER 4: TÍNH NĂNG #1 TỰ ĐỘNG QUẢN TRỊ & XÂY KÊNH (98.42s -> 179.30s) ---
    (98.42, 101.54, "Tính năng hàng đầu của hệ thống này", "ĐÓ CHÍNH LÀ TỰ ĐỘNG QUẢN TRỊ KÊNH", "emerald"),
    (101.93, 104.78, "Quản trị kênh tự động,", "CỤ THỂ Ở ĐÂY CÓ NGHĨA LÀ:", "cyan"),
    (105.17, 110.08, "Với các kênh Fanpage, YouTube,", "TIKTOK THÌ NÓ CÓ THỂ", "gold"),
    (110.54, 113.58, "Bám sát theo một cái", "CONTENT PLAN NỘI DUNG CỤ THỂ", "emerald"),
    (114.06, 117.82, "Nó tự động sản xuất nội dung", "NGAY THEO ĐÚNG PLAN ĐÓ", "cyan"),
    (118.19, 122.81, "Ví dụ như là tự đăng bài, thiết kế ảnh,", "RỒI TẠO LUÔN CẢ VIDEO", "gold"),
    (123.38, 125.47, "Dựa trên cái source tư liệu", "MÀ CHÚNG TA CÓ SẴN", "cyan"),
    (125.90, 130.77, "Khách hàng của Nam hoặc team nội bộ", "CHỈ CẦN CÓ ẢNH HOẶC VIDEO", "emerald"),
    (131.04, 135.06, "Đẩy lên Google Drive", "VÀ GỬI LINK CHO BOT", "gold"),
    (135.43, 137.24, "Và cái hệ thống NOVA AI", "NÓ SẼ TỰ ĐỘNG XỬ LÝ", "cyan"),
    (137.72, 140.84, "Tự động lấy về dữ liệu", "MÀ MÌNH ĐÃ GỬI LÊN,", "emerald"),
    (141.88, 143.98, "Sau đó tự động tinh chỉnh,", "GẮN FRAME KHUNG ẢNH", "gold"),
    (144.27, 146.82, "Gắn Logo rồi đồng bộ", "TÔNG MÀU THƯƠNG HIỆU", "cyan"),
    (147.19, 151.62, "Để đăng bức ảnh và video đó lên", "CÙNG BÀI CONTENT CHUẨN CHỦ ĐỀ", "emerald"),
    (151.94, 155.95, "Dựa trên Content Plan", "ĐÃ ĐƯỢC THỐNG NHẤT TRƯỚC ĐÓ", "gold"),
    (156.66, 161.22, "Bước này giúp cho quá trình", "XÂY DỰNG FANPAGE TĂNG TRƯỞNG TỰ NHIÊN", "emerald"),
    (161.52, 164.37, "Diễn ra xuyên suốt và", "HOÀN TOÀN TỰ ĐỘNG HÓA 100%", "gold"),
    (164.66, 168.88, "Bám sát mục tiêu bao nhiêu View", "HOẶC TIẾP CẬN TRONG MỘT THÁNG", "cyan"),
    (169.28, 171.67, "Tiếp cận được bao nhiêu người", "TRONG MỘT THÁNG RỒI", "cyan"),
    (172.06, 173.70, "Tăng trưởng lượng Follow", "NHƯ THẾ NÀO MỖI NGÀY", "emerald"),
    (174.06, 177.82, "Nó sẽ liên tục bám sát theo", "KPI MỤC TIÊU ĐÃ ĐƯA RA!", "gold"),

    # --- CHAPTER 5: TÍNH NĂNG #2 CHUYÊN VIÊN SALE ONLINE 24/7 (178.26s -> 262.65s) ---
    (178.26, 180.77, "Đấy là nhiệm vụ đầu tiên.", "NHIỆM VỤ THỨ HAI LÀ GÌ?", "gold"),
    (181.75, 186.27, "Nó sẽ có khả năng hoạt động", "GIỐNG NHƯ MỘT NHÂN SỰ THẬT:", "emerald"),
    (186.69, 191.75, "Một người Sale Online học sâu về sản phẩm,", "CHƯƠNG TRÌNH BÁN HÀNG & TỆP KHÁCH", "gold"),
    (192.00, 194.29, "Thông qua việc đọc hiểu", "CÁC ĐOẠN HỘI THOẠI TRƯỚC ĐÓ", "cyan"),
    (194.55, 197.45, "Ở trong Fanpage khi chạy quảng cáo", "ĐÃ CÓ RẤT NHIỀU KHÁCH NHẮN TIN", "cyan"),
    (197.74, 202.87, "Đã có đội ngũ Sale Online người thật,", "VÀ CON BOT SẼ HỌC VỀ SẢN PHẨM", "emerald"),
    (203.44, 207.44, "Học về các chương trình ưu đãi", "VÀ TRỰC TIẾP TRUY CẬP", "gold"),
    (207.79, 210.04, "Trực tiếp vào trong Fanpage", "ĐỌC TẤT CẢ CÁC TIN NHẮN ĐÓ", "cyan"),
    (210.39, 212.94, "Đọc tất cả các bình luận đó", "ĐỂ HIỂU HƠN VỀ KHÁCH HÀNG", "emerald"),
    (213.39, 216.08, "Cũng như quy trình tư vấn", "MỘT KHÁCH HÀNG RA SAO", "gold"),
    (217.31, 219.69, "Để từ đó hệ thống AI", "NGÀY CÀNG THẤU HIỂU HƠN", "cyan"),
    (220.06, 222.46, "Và nó có khả năng", "TỰ ĐỘNG TƯ VẤN CHO KHÁCH!", "emerald"),
    (222.84, 225.64, "Khi chúng ta kích hoạt", "BẬT CHẾ ĐỘ TRỰC PAGE", "gold"),
    (226.04, 228.25, "Tự động trực Page 24/7 lên", "THÌ NÓ SẼ TỰ ĐỘNG VÀO", "cyan"),
    (228.66, 233.58, "Chăm sóc tất cả những tin nhắn & bình luận", "ĐẾN TỪ QUẢNG CÁO HOẶC TỰ NHIÊN", "emerald"),
    (234.13, 237.35, "Và như hiện tại ở Nova:", "NÓ ĐÃ TỰ ĐỘNG CHỐT ĐƠN!", "rose"),
    (238.36, 240.89, "Thì đấy là cái điều mà", "NAM CẢM THẤY RẤT TUYỆT VỜI!", "gold"),
    (242.00, 245.90, "Bởi vì đơn vị Agency trước giờ", "KHÔNG CÓ ĐỘI NGŨ BẠN SALE,", "cyan"),
    (246.25, 248.43, "Nhưng rất nhiều khách hàng chạy Ads", "ĐỀU MONG MUỐN RẰNG LÀ:", "gold"),
    (248.81, 250.59, "Mình sẽ hỗ trợ luôn", "KHÂU SALE CHO KHÁCH HÀNG", "emerald"),
    (250.93, 254.24, "Trước đây gần như rất khó đáp ứng", "KHI KHÔNG THỂ QUẢN LÝ ĐỘI SALE", "rose"),
    (254.66, 258.11, "Không thể tuyển dụng, đào tạo", "VÀ QUẢN LÝ SALE CHO TỪNG SHOP", "cyan"),
    (258.46, 262.62, "Thì bây giờ khi ứng dụng AI vào,", "VIỆC NÀY ĐÃ HOÀN TOÀN KHẢ THI!", "emerald"),

    # --- CHAPTER 6: TÍNH NĂNG #3 ADS METRICS HUB & CẢNH BÁO RỦI RO (263.67s -> 335.00s) ---
    (263.67, 267.45, "Và cái bước, cái mục tiêu thứ ba", "ĐÓ CHÍNH LÀ HỆ THỐNG ADS:", "gold"),
    (268.26, 271.24, "Tích hợp sâu cái giải pháp là", "HỆ THỐNG ADS METRICS HUB", "gold"),
    (271.61, 275.74, "Hệ thống này có thể lấy tất cả", "DỮ LIỆU QUẢNG CÁO THỰC TẾ", "cyan"),
    (276.01, 280.77, "Để con Bot AI của mình truy xuất", "THÔNG TIN DỮ LIỆU TỪ META ADS", "emerald"),
    (281.07, 282.76, "Lấy dữ liệu từ quảng cáo", "VÀ LẬP NHỮNG BÁO CÁO", "gold"),
    (283.34, 287.90, "Báo cáo phân tích quảng cáo", "FOCUS THEO NHỮNG CHỈ SỐ KPI", "cyan"),
    (288.18, 292.54, "Từ quảng cáo Tin nhắn hay Chuyển đổi", "THÌ NÓ SẼ PHÂN TÍCH SÂU", "emerald"),
    (292.88, 297.57, "Đề xuất về hiệu quả của quảng cáo,", "VÍ DỤ CHI PHÍ TRÊN MỖI KẾT QUẢ", "gold"),
    (297.91, 300.21, "Đưa ra khuyến nghị tối ưu", "ĐỂ TỐI ƯU CHI PHÍ CHO MÌNH", "emerald"),
    (300.63, 302.98, "Cũng như là với một số", "ANH CHỊ CHỦ DOANH NGHIỆP", "cyan"),
    (303.46, 307.38, "Khi mà có đội ngũ nhân sự", "CHẠY QUẢNG CÁO ĐÔNG ĐẢO", "gold"),
    (308.26, 309.81, "Thì hoàn toàn có thể ứng dụng", "CON BOT NÀY CỦA NAM", "emerald"),
    (310.23, 313.21, "Để giải quyết triệt để bài toán", "QUẢN TRỊ ĐỘI NGŨ CHẠY ADS:", "gold"),
    (313.77, 314.84, "Kiểm soát xem các bạn", "NHÂN SỰ CHẠY QUẢNG CÁO", "cyan"),
    (315.22, 319.42, "Khi chạy quảng cáo có đúng Page, đúng bài", "HAY CHẠY NGOÀI TẦM KIỂM SOÁT?", "rose"),
    (319.95, 323.17, "Thì nó sẽ có những chế độ cảnh báo", "VÀ RÀ SOÁT CÁC FANPAGE ĐANG CHẠY", "gold"),
    (323.40, 329.27, "Trên tất cả các hệ thống tài khoản", "VÀ BẬT CẢNH BÁO NGAY LẬP TỨC", "rose"),
    (329.50, 332.68, "Khi có những Page mới hoặc bài Ads mới", "ĐƯỢC CÀI ĐẶT TRÊN HỆ THỐNG!", "cyan"),
    (333.12, 334.98, "Đó, thì đấy chính là", "TÍNH NĂNG CỐT LÕI THỨ BA!", "emerald"),

    # --- CHAPTER 7: TÍNH NĂNG #4 & #5 WEB/SHOPIFY & AI VIDEO FACTORY (335.35s -> 388.70s) ---
    (335.35, 340.05, "Cái tính năng thứ tư là nó có thể", "TỰ ĐỘNG THIẾT KẾ LANDING PAGE", "emerald"),
    (340.47, 342.10, "Hoặc thiết kế Website cơ bản", "SAU ĐÓ TỰ ĐỘNG GẮN PIXEL", "cyan"),
    (342.57, 346.68, "Để chạy quảng cáo chuyển đổi, hoặc", "TỰ TẠO MỘT CÁI GIAN HÀNG", "gold"),
    (346.94, 348.23, "Gian hàng Store", "Ở TRÊN NỀN TẢNG SHOPIFY!", "gold"),
    (349.47, 353.59, "Tất cả các phần mà mình hướng dẫn", "VÀ ĐẤU NỐI TRƯỚC ĐÓ,", "cyan"),
    (353.85, 355.59, "Ở trên Shopify thì nó", "CÓ THỂ TỰ ĐỘNG TRUY CẬP", "emerald"),
    (355.99, 358.47, "Tự tạo gian hàng dựa trên", "CÁC SẢN PHẨM & THÔNG TIN", "gold"),
    (358.87, 360.98, "Về cái gian hàng mình mong muốn,", "NÓ TẠO LUÔN CHO MÌNH!", "emerald"),
    (362.25, 365.89, "Đấy là những tính năng rất nổi bật,", "VÀ THỨ NĂM LÀ VIDEO:", "cyan"),
    (366.39, 369.48, "Tích hợp cỗ máy sản xuất", "AI VIDEO FACTORY!", "gold"),
    (369.97, 374.09, "Có nghĩa là có thể sản xuất được", "RẤT NHIỀU KIỂU VIDEO KHÁC NHAU:", "cyan"),
    (374.56, 379.10, "Ví dụ: Video 3D giới thiệu,", "VIDEO ĐỊNH DẠNG BẢN TIN,", "emerald"),
    (379.45, 383.67, "Video AI Avatars hoặc là", "VIDEO REVIEW SẢN PHẨM KOC AI", "gold"),
    (384.50, 388.68, "Nó đều có thể làm được điều đó!", "ĐẤY LÀ 5 TÍNH NĂNG NỔI BẬT!", "rose"),

    # --- CHAPTER 8: BỨC TRANH TỔNG THỂ & ĐĂNG KÝ TRẢI NGHIỆM (389.23s -> 500.45s) ---
    (389.23, 391.93, "Và khi mà bạn làm việc", "ĐỒNG HÀNH CÙNG NOVA MEDIA,", "gold"),
    (392.69, 395.25, "Chúng tôi cung cấp cho bạn", "MỘT BỨC TRANH TỔNG THỂ:", "cyan"),
    (395.67, 399.04, "Với sản phẩm, dịch vụ của bạn,", "TỆP KHÁCH HÀNG & NGÂN SÁCH ĐÓ,", "emerald"),
    (399.47, 403.20, "Chúng ta triển khai trên nền tảng nào,", "CHIẾN DỊCH NÀO SẼ HIỆU QUẢ NHẤT", "gold"),
    (403.64, 406.25, "Và sau đó là những", "BƯỚC TRIỂN KHAI TIẾP THEO", "cyan"),
    (406.68, 409.67, "Bước tiếp theo để cho", "HỆ THỐNG MARKETING ĐÓ", "emerald"),
    (409.98, 413.38, "Bởi Marketing bây giờ không chỉ", "ĐƠN THUẦN LÀ CHẠY QUẢNG CÁO", "rose"),
    (413.78, 418.52, "Mà phải là xây dựng nội dung, Fanpage", "TĂNG NHẬN DIỆN & SỰ TIN TƯỞNG", "emerald"),
    (418.80, 421.11, "Kết hợp test thử nghiệm", "NHIỀU DẠNG CONTENT KHÁC NHAU", "cyan"),
    (421.53, 427.14, "Và cuối cùng là khả năng tư vấn,", "FOLLOW-UP KHÁCH & TĂNG TỶ LỆ CHỐT ĐƠN", "gold"),
    (427.44, 429.66, "Cũng như là nâng cao", "TỶ LỆ NHẬN HÀNG THÀNH CÔNG!", "emerald"),
    (430.18, 434.12, "Hệ thống NOVA AI của Nam hiện tại", "ĐANG ĐÁP ỨNG TƯƠNG ĐỐI TỐT", "cyan"),
    (434.55, 436.41, "Tất cả các bước đó", "TRONG QUY TRÌNH BÁN HÀNG", "gold"),
    (436.99, 440.25, "Giúp cho các chủ doanh nghiệp", "CHỦ ĐỘNG HÓA VẬN HÀNH", "emerald"),
    (440.66, 443.61, "Giúp chúng ta giảm sự phụ thuộc", "YẾU TỐ CON NGƯỜI TRONG QUY TRÌNH", "cyan"),
    (443.89, 446.21, "Chi phí vận hành được tối ưu", "CŨNG NHƯ HOẠT ĐỘNG LIÊN TỤC", "gold"),
    (446.72, 451.42, "Vận hành tự động 24/7!", "ĐÂY CHÍNH LÀ KỶ NGUYÊN VỀ AI!", "rose"),
    (451.91, 455.03, "Nam vô cùng hào hứng", "KHI MÀ NOVA MEDIA ĐÃ CÓ THỂ", "gold"),
    (455.63, 457.03, "Tích hợp sâu cũng như là", "CHUYỂN ĐỔI THÀNH CÔNG", "emerald"),
    (458.60, 463.52, "Chuyển đổi từ một đơn vị", "MEDIA AGENCY TRUYỀN THỐNG", "rose"),
    (463.95, 466.07, "Trở thành một đơn vị", "TIÊN PHONG CÔNG NGHỆ:", "gold"),
    (466.45, 468.01, "Đơn vị cung cấp giải pháp", "ĐỒNG HÀNH TOÀN DIỆN", "emerald"),
    (468.42, 470.04, "Kết hợp giữa Marketing", "VÀ CÔNG NGHỆ AI HIỆN ĐẠI!", "cyan"),
    (470.56, 474.44, "Bởi vì Nam thấu hiểu rằng", "TRONG THỜI ĐIỂM HIỆN TẠI,", "gold"),
    (474.72, 476.55, "Một cái đơn vị Marketing", "THUẦN TÚY TRUYỀN THỐNG", "rose"),
    (477.07, 479.02, "Sẽ không còn có thể", "VẬN HÀNH TỐI ƯU NHẤT", "cyan"),
    (479.50, 481.81, "Và khó có được cơ hội", "PHÁT TRIỂN ĐỘT PHÁ LỚN NỮA", "cyan"),
    (482.21, 485.39, "Rất mong sẽ có cơ hội", "ĐƯỢC ĐỒNG HÀNH CÙNG ANH CHỊ", "emerald"),
    (485.77, 488.67, "Hợp tác với nhau trong thời gian tới,", "VÀ NAM TIN RẰNG SẼ MANG LẠI", "gold"),
    (488.98, 491.21, "Hiệu quả thực tế cùng đội ngũ", "VÀ SỨC MẠNH CỦA HỆ THỐNG AI", "cyan"),
    (491.63, 495.11, "Mang giải pháp tốt nhất cho anh chị,", "VÀ VỚI NHỮNG AI ĐĂNG KÝ NGAY", "emerald"),
    (495.49, 500.45, "Trải nghiệm giải pháp trong thời điểm này:", "NAM DÀNH TẶNG ƯU ĐÃI RẤT HẤP DẪN! CẢM ƠN!", "gold"),
]

# Exact 1.05x stitched chapter starts (locked to speech segment boundaries)
CHAPTER_STARTS_105X = [
    0.20,    # c1: Tuyên bố chuyển đổi 01/11
    21.70,   # c2: Bài toán doanh nghiệp
    61.85,   # c3: Sự ra đời của NOVA AI
    98.40,   # c4: Tính năng #1 Quản trị & Xây kênh
    179.40,  # c5: Tính năng #2 AI Sale Online 24/7
    263.67,  # c6: Tính năng #3 Ads Metrics Hub
    335.35,  # c7: Tính năng #4 & #5 Web/Shopify & Video Factory
    389.23,  # c8: Kỷ nguyên Marketing x AI trọn gói
]


def generate_ass_file(ass_path: Path, total_dur: float) -> None:
    color_map = {
        "cyan": "&H00F8BD38&",
        "gold": "&H0024BFFB&",
        "emerald": "&H0081B910&",
        "rose": "&H005E3FF4&",
    }

    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: TopHUD,Be Vietnam Pro,21,&H00F8FAFC,&H000000FF,&H1E0F172A,&HC80F172A,-1,0,0,0,100,100,1.2,0,3,14,0,8,75,75,125,1
Style: BotBadge,Be Vietnam Pro,20,&H00E2E8F0,&H000000FF,&H1E090E1C,&HC8090E1C,-1,0,0,0,100,100,1.4,0,3,12,0,2,75,135,315,1
Style: CapSetup,Be Vietnam Pro,33,&H00FFFFFF,&H00B8C4D4,&H00090E1C,&HD2090E1C,-1,0,0,0,100,100,0.2,0,3,16,0,2,75,135,450,1
Style: CapPunch,Be Vietnam Pro,38,&H0024BFFB,&H00CBD5E1,&H00090E1C,&HE0090E1C,-1,0,0,0,100,100,0.4,0,3,18,0,2,75,135,375,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    end_str = sec_to_ass(total_dur)
    lines.append(
        f"Dialogue: 2,0:00:00.00,{end_str},TopHUD,,0,0,0,,{{\\c&H004444EF&}}● LIVE{{\\c&H00F8FAFC&}}  NOVA MEDIA // CHUYỂN ĐỔI AI AGENCY 01.11"
    )
    lines.append(
        f"Dialogue: 2,0:00:00.00,{end_str},BotBadge,,0,0,0,,CEO NGUYỄN HẢI NAM  •  NOVA MEDIA × NOVA AI"
    )

    for s, e, line1, line2, theme in SYNCED_CAPTIONS:
        if s >= total_dur:
            continue
        e = min(e, total_dur - 0.05)
        dur = max(0.30, e - s)
        len1 = max(1, len(line1.strip()))
        len2 = max(1, len(line2.strip()))
        ratio1 = min(0.72, max(0.28, len1 / (len1 + len2)))
        mid_t = round(s + dur * ratio1, 2)

        cs1 = max(10, int(round((mid_t - s) * 100)))
        cs2 = max(10, int(round((e - mid_t) * 100)))

        s_str = sec_to_ass(s)
        mid_str = sec_to_ass(mid_t)
        e_str = sec_to_ass(e)
        hl_col = color_map.get(theme, "&H0024BFFB&")

        k_line1 = make_karaoke_line(line1, cs1, wait_cs=0)
        k_line2 = make_karaoke_line(line2, cs2, wait_cs=0)

        anim1 = r"{\fad(70,70)}"
        anim2 = rf"{{\fad(70,70)\1c{hl_col}\fscx95\fscy95\t(0,140,\fscx102\fscy102)}}"
        lines.append(f"Dialogue: 5,{s_str},{e_str},CapSetup,,0,0,0,,{anim1}{k_line1}")
        lines.append(f"Dialogue: 6,{mid_str},{e_str},CapPunch,,0,0,0,,{anim2}{k_line2}")

    ass_path.write_text("\n".join(lines), encoding="utf-8-sig")
    print(f"Generated 100% voice-locked ASS file ({len(SYNCED_CAPTIONS)} phrases): {ass_path}", flush=True)


def main():
    cards_reel = ASSETS_DIR / "chapter_cards_reel.mp4"
    clut_png = ASSETS_DIR / "hlg_clut.png"
    assert cards_reel.exists(), "chapter_cards_reel.mp4 not found!"

    # 0. Generate Bright Creamy Anti-Red/Anti-Yellow Daylight 3D HaldCLUT (HLG BT.2020 -> Bright Clean BT.709)
    subprocess.run(
        [
            "ffmpeg", "-y",
            "-f", "lavfi", "-i", "haldclutsrc=8",
            "-vf", (
                "format=yuv444p10le,"
                "setparams=color_primaries=bt2020:color_trc=arib-std-b67:colorspace=bt2020nc,"
                "zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
                "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=rgb24,"
                "curves=r='0/0 0.38/0.47 0.70/0.80 1/0.97':"
                "g='0/0 0.38/0.51 0.70/0.83 1/0.98':"
                "b='0/0 0.36/0.51 0.68/0.84 1/0.99',"
                "hue=h=5:s=0.86"
            ),
            "-frames:v", "1", "-update", "1",
            str(clut_png),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    print("Generated Bright Creamy Anti-Red 3D HaldCLUT!", flush=True)

    # 1. Slice 8 chapter cards (4.0s each) scaled to 900x224 for Facebook Reels Safe Zone
    card_files = []
    for i in range(8):
        c_path = ASSETS_DIR / f"card_reels_{i+1}.mp4"
        if not c_path.exists() or c_path.stat().st_size < 10000:
            subprocess.run(
                [
                    "ffmpeg", "-y",
                    "-ss", f"{i * 4.0:.2f}",
                    "-t", "4.0",
                    "-i", str(cards_reel),
                    "-vf", "crop=984:244:48:24,scale=900:224:flags=lanczos",
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "16",
                    "-an", str(c_path),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        card_files.append(c_path)
    print("Ready: 8 HyperFrames GSAP chapter cards (900x224 Facebook Reels Safe Zone)!", flush=True)

    # 2. Generate ASS Kinetic Karaoke Subtitles in Facebook Reels Safe Zone
    total_raw_dur = 103.30 + (423.20 - 0.80)
    total_dur = total_raw_dur / SPEED
    ass_path = ASSETS_DIR / "captions_reels.ass"
    generate_ass_file(ass_path, total_dur)

    # 3 & 4. Prepare or reuse stitched_sharp.mp4
    stitched_mp4 = ASSETS_DIR / "stitched_sharp.mp4"
    if not stitched_mp4.exists() or stitched_mp4.stat().st_size < 500_000_000:
        src1 = ASSETS_DIR / "IMG_4178.MOV"
        src2 = ASSETS_DIR / "IMG_4179.MOV"
        all_segments = [
            (src1, "r_p1_seg1.mp4", 0.00, 22.05, False),
            (src1, "r_p1_seg2.mp4", 22.05, 60.90, True),
            (src1, "r_p1_seg3.mp4", 60.90, 103.30, False),
            (src2, "r_p2_seg1.mp4", 0.80, 44.90, True),
            (src2, "r_p2_seg2.mp4", 44.90, 87.95, False),
            (src2, "r_p2_seg3.mp4", 87.95, 177.20, True),
            (src2, "r_p2_seg4.mp4", 177.20, 254.90, False),
            (src2, "r_p2_seg5.mp4", 254.90, 321.05, True),
            (src2, "r_p2_seg6.mp4", 321.05, 423.20, False),
        ]

        seg_files = []
        for batch_idx in range(0, len(all_segments), 3):
            batch = all_segments[batch_idx:batch_idx + 3]
            procs = []
            for src_mov, fname, ss, to, is_zoom in batch:
                out_seg = ASSETS_DIR / fname
                seg_files.append(out_seg)
                dur = to - ss
                zoom_flt = ",crop=iw*0.93:ih*0.93:(iw-ow)/2:(ih-oh)*0.36,scale=1080:1920:flags=lanczos" if is_zoom else ""
                fc_seg = (
                    f"[0:v]setpts=(PTS-STARTPTS)/1.05,fps=30{zoom_flt},format=rgb24[v0];"
                    f"[v0][1:v]haldclut,format=yuv420p,"
                    f"setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,"
                    f"sidedata=mode=delete,"
                    f"hqdn3d=3.5:3.0:6:5,unsharp=5:5:0.85:3:3:0.0[outv];"
                    f"[0:a]asetpts=PTS-STARTPTS,atempo=1.05,aresample=44100,"
                    f"highpass=f=85,equalizer=f=3200:t=q:w=1.2:g=2.4,"
                    f"acompressor=threshold=-18dB:ratio=2.5:makeup=2dB[outa]"
                )
                cmd = [
                    "ffmpeg", "-y", "-hwaccel", "cuda",
                    "-ss", f"{ss:.2f}",
                    "-t", f"{dur:.2f}",
                    "-i", str(src_mov),
                    "-i", str(clut_png),
                    "-filter_complex", fc_seg,
                    "-map", "[outv]", "-map", "[outa]",
                    "-c:v", "h264_nvenc", "-preset", "p2", "-cq", "16",
                    "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
                    "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                    "-map_metadata", "-1",
                    "-c:a", "aac", "-b:a", "160k", "-ac", "2",
                    str(out_seg),
                ]
                print(f"Launching Sharp BT.709 segment {fname} ({ss}s -> {to}s, zoom={is_zoom})...", flush=True)
                procs.append(subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL))
            for p in procs:
                rc = p.wait()
                if rc != 0:
                    raise RuntimeError(f"Segment encode failed with code {rc}")
            print(f"Completed Sharp GPU batch {batch_idx // 3 + 1}/3!", flush=True)

        concat_list = ASSETS_DIR / "concat_reels.txt"
        concat_list.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in seg_files) + "\n",
            encoding="utf-8",
        )
        subprocess.run(
            [
                "ffmpeg", "-y",
                "-f", "concat", "-safe", "0",
                "-i", str(concat_list),
                "-c", "copy",
                str(stitched_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        print("Concatenated stitched_sharp.mp4!", flush=True)
    else:
        print(f"Reusing existing clean base stitched_sharp.mp4 ({stitched_mp4.stat().st_size / (1024*1024):.1f} MB)!", flush=True)

    # 5. Composite 8 HyperFrames GSAP Chapter Cards + ASS Kinetic Captions + Chapter Whoosh SFX
    ass_escaped = ass_path.as_posix().replace(":", r"\:")
    inputs = ["-hwaccel", "cuda", "-i", str(stitched_mp4)]
    for c_path in card_files:
        inputs.extend(["-i", str(c_path)])

    whoosh_delays = [int(t * 1000) for t in CHAPTER_STARTS_105X]
    sfx_filters = []
    for idx, d_ms in enumerate(whoosh_delays):
        sfx_filters.append(
            f"anoisesrc=d=0.32:c=pink:r=44100:a=0.14,afade=t=in:ss=0:d=0.07,afade=t=out:st=0.10:d=0.22,lowpass=f=1700,highpass=f=240,adelay={d_ms}|{d_ms}[sfx{idx}]"
        )

    v_chain = ["[0:v]sidedata=mode=delete,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv[v0]"]
    for idx, t_start in enumerate(CHAPTER_STARTS_105X):
        t_end = t_start + 3.95
        in_idx = idx + 1
        prev_lbl = f"v{idx}"
        next_lbl = f"v{idx+1}"
        v_chain.append(
            f"[{in_idx}:v]colorkey=0x000000:0.02:0.02,setpts=PTS+{t_start:.2f}/TB[c{idx}];"
            f"[{prev_lbl}][c{idx}]overlay=x=90:y=185:enable='between(t,{t_start:.2f},{t_end:.2f})'[{next_lbl}]"
        )

    v_chain.append(f"[v8]ass='{ass_escaped}',sidedata=mode=delete,setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv,setsar=1:1[outv]")

    sfx_mix_inputs = "".join(f"[sfx{i}]" for i in range(len(whoosh_delays)))
    a_chain = (
        ";".join(sfx_filters)
        + f";[0:a]{sfx_mix_inputs}amix=inputs={1 + len(whoosh_delays)}:duration=first:dropout_transition=0:normalize=0,"
        "volume=1.18[outa]"
    )

    full_filter = ";".join(v_chain) + ";" + a_chain

    # 5A. Render 90s Flagship Facebook Reel at Ultra-High Bitrate (3,600 kbps, ~42 MB)
    print("Rendering 90s Ultra-HD Flagship Facebook Reel...", flush=True)
    cmd_90s = [
        "ffmpeg", "-y",
        "-t", "98.40",
        *inputs,
        "-filter_complex", full_filter,
        "-map", "[outv]", "-map", "[outa]",
        "-t", "98.40",
        "-c:v", "libx264", "-preset", "veryfast", "-tune", "film",
        "-crf", "19", "-maxrate", "3500k", "-bufsize", "7000k",
        "-pix_fmt", "yuv420p",
        "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-aspect", "9:16", "-map_metadata", "-1",
        "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",
        str(OUT_REEL_90S),
    ]
    subprocess.run(cmd_90s, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"DONE 90s Reel: {OUT_REEL_90S} ({OUT_REEL_90S.stat().st_size / (1024*1024):.2f} MB)", flush=True)

    # 5B. Render Full 08:21 Sharp Reel with libx264 Psychovisual Rate Control (< 48 MB)
    print("Compositing Full 08:21 Sharp Facebook Reel with libx264...", flush=True)
    cmd_final = [
        "ffmpeg", "-y",
        *inputs,
        "-filter_complex", full_filter,
        "-map", "[outv]", "-map", "[outa]",
        "-c:v", "libx264", "-preset", "veryfast", "-tune", "film",
        "-crf", "23", "-maxrate", "675k", "-bufsize", "2100k",
        "-pix_fmt", "yuv420p",
        "-bsf:v", "h264_metadata=colour_primaries=1:transfer_characteristics=1:matrix_coefficients=1",
        "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-aspect", "9:16", "-map_metadata", "-1",
        "-c:a", "aac", "-b:a", "88k",
        "-movflags", "+faststart",
        str(OUT_MP4),
    ]
    subprocess.run(cmd_final, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"DONE Full Video: {OUT_MP4} ({OUT_MP4.stat().st_size / (1024*1024):.2f} MB)", flush=True)


if __name__ == "__main__":
    main()
