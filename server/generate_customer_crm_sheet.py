# -*- coding: utf-8 -*-
"""
Tạo Bảng Quản Trị Khách Hàng & Form Mẫu Theo Dõi Tiến Độ Hàng Ngày Nova (2026):
1. File Excel (.xlsx) chuẩn định dạng Google Sheets (4 Sheet) tại:
   - C:/Users/Admin/Desktop/Nova\\brains\\Brain Default\\exports\\users\\4779378480763527505\\BANG_QUAN_TRI_KHACH_HANG_BOT_AI_NOVA_2026.xlsx
   - C:/Users/Admin/Desktop/Nova\\dashboard\\BANG_QUAN_TRI_KHACH_HANG_BOT_AI_NOVA_2026.xlsx
   - C:/Users/Admin/Desktop/Nova\\server\\connector-home\\zalo-my-linh-a50935\\.zalo-agent-cli\\outbox\\BANG_QUAN_TRI_KHACH_HANG_BOT_AI_NOVA_2026.xlsx
2. Trang Web Sheet Realtime (4 Tab chuyển đổi trực tiếp) tại:
   - C:/Users/Admin/Desktop/Nova\\dashboard\\quan-tri-khach-hang-bot-ai.html (http://127.0.0.1:7788)
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
import xlsxwriter

ROOT_DIR = Path(r"C:/Users/Admin/Desktop/Nova")
DASHBOARD_DIR = ROOT_DIR / "dashboard"
EXPORTS_DIR = ROOT_DIR / "brains" / "Brain Default" / "exports" / "users" / "4779378480763527505"
OUTBOX_DIR = ROOT_DIR / "server" / "connector-home" / "zalo-my-linh-a50935" / ".zalo-agent-cli" / "outbox"

EXPORTS_DIR.mkdir(parents=True, exist_ok=True)
DASHBOARD_DIR.mkdir(parents=True, exist_ok=True)
OUTBOX_DIR.mkdir(parents=True, exist_ok=True)

FILENAME = "BANG_QUAN_TRI_KHACH_HANG_BOT_AI_NOVA_2026.xlsx"
XLSX_EXPORT_PATH = EXPORTS_DIR / FILENAME
XLSX_DASHBOARD_PATH = DASHBOARD_DIR / FILENAME
XLSX_OUTBOX_PATH = OUTBOX_DIR / FILENAME
HTML_DASHBOARD_PATH = DASHBOARD_DIR / "quan-tri-khach-hang-bot-ai.html"

PROJECTS = [
    {
        "stt": 1,
        "ma_du_an": "KH-001",
        "nhom_uu_tien": "ĐỎ - Khởi tạo mới (Chờ cấp quyền)",
        "ten_du_an": "Bot AI Propercorn Việt Nam",
        "khach_hang": "Chị Thủy Jerry, Chị Hoa Nguyen July, Chị Phạm Thư",
        "kenh_nhom": "Zalo: Bot AI Propercorn (3909723841809443543)",
        "fanpage": "Propercorn Việt Nam (Chờ gửi link Page)",
        "goi_dich_vu": "Setup Bot AI Fanpage & Trực Page",
        "buoc_1_qtv": "Chưa cấp quyền QTV",
        "buoc_2_brief": "Chưa gửi Brief sản phẩm",
        "buoc_3_drive": "Chưa gửi kho Drive",
        "bot_phu_trach": "Tracky Nguyen & Mỹ Linh",
        "lich_dang_bai": "Chưa cài (0 khung giờ)",
        "auto_reply": "Đang tắt",
        "bao_cao_21h": "Đã bật tự động 21:00",
        "hang_muc_can_setup": "1. Nhắc khách thêm nick FB kỹ thuật (id=100012572831894) làm QTV Page & gửi link Page\n2. Nhận Brief sản phẩm bỏng ngô, ưu đãi & khung giờ đăng\n3. Nhận link Google Drive ảnh/video/logo để đấu nối Token",
        "dau_moi_nova": "Sếp Nam, Chị Trang Nhung, Văn Linh, Phan Anh",
    },
    {
        "stt": 2,
        "ma_du_an": "KH-002",
        "nhom_uu_tien": "ĐỎ - Khởi tạo mới (Chờ cấp quyền)",
        "ten_du_an": "Dự án BOT AI Netspace",
        "khach_hang": "Đối tác Netspace",
        "kenh_nhom": "Telegram: BOT AI Netspace (-5461130659)",
        "fanpage": "Chờ khách gửi link Fanpage",
        "goi_dich_vu": "Setup Bot AI Fanpage & Trợ lý",
        "buoc_1_qtv": "Chưa gửi link Page",
        "buoc_2_brief": "Chưa gửi Brief dịch vụ",
        "buoc_3_drive": "Chưa gửi kho Drive",
        "bot_phu_trach": "Nova Agent (@novaagentbot)",
        "lich_dang_bai": "Chưa cài (0 khung giờ)",
        "auto_reply": "Đang tắt",
        "bao_cao_21h": "Báo cáo qua nhóm Telegram",
        "hang_muc_can_setup": "1. Tiếp nhận link Fanpage & cấp quyền QTV cho nick kỹ thuật\n2. Nhận Brief dịch vụ/sản phẩm & kho Google Drive tư liệu\n3. Cấu hình kịch bản trực Page và lịch đăng tự động",
        "dau_moi_nova": "Sếp Nam, Phan Anh, Văn Linh",
    },
    {
        "stt": 3,
        "ma_du_an": "KH-003",
        "nhom_uu_tien": "ĐỎ - Khởi tạo mới (Đang bàn giao test)",
        "ten_du_an": "EliteNova 2026 - PR Như tôi thấy",
        "khach_hang": "Anh Nguyễn Đình Thành (Đồng sáng lập Elite PR School)",
        "kenh_nhom": "Telegram: EliteNova 2026 (-5390785137) & @troly_anhthanh_nova_bot",
        "fanpage": "PR Như tôi thấy (ID: 194631147395765)",
        "goi_dich_vu": "Trợ lý AI cá nhân & Quản trị Page",
        "buoc_1_qtv": "Đã cấp quyền & lấy Token",
        "buoc_2_brief": "Đã nạp giọng văn PR chuyên gia",
        "buoc_3_drive": "Đang chờ chốt khung giờ đăng",
        "bot_phu_trach": "Trợ lý Anh Thành (@troly_anhthanh_nova_bot) & Nova Agent",
        "lich_dang_bai": "Chờ anh Thành chốt khung giờ",
        "auto_reply": "Đang tắt",
        "bao_cao_21h": "Báo cáo qua Telegram",
        "hang_muc_can_setup": "1. Văn Linh gửi bot @troly_anhthanh_nova_bot cho anh Thành trải nghiệm thực tế\n2. Đồng bộ Page Token sang client_pages_tokens.json\n3. Cài đặt khung giờ đăng bài định kỳ theo yêu cầu anh Thành",
        "dau_moi_nova": "Sếp Nam, Phan Anh, Văn Linh",
    },
    {
        "stt": 4,
        "ma_du_an": "KH-004",
        "nhom_uu_tien": "VÀNG - Đã kết nối Page (Cần bổ sung cấu hình)",
        "ten_du_an": "Map Studio - Phóng sự cưới Hà Nội",
        "khach_hang": "Anh Phương Map Studio",
        "kenh_nhom": "Zalo: BOT AI - page Map Studio (6331428168220283976)",
        "fanpage": "Phóng sự cưới Hà Nội - MAP (ID: 1411351768734473)",
        "goi_dich_vu": "Xây Page Tự Động & Trực Page",
        "buoc_1_qtv": "Hoàn tất (Token OK)",
        "buoc_2_brief": "Đã nạp style Storytelling",
        "buoc_3_drive": "Cần bổ sung Drive ảnh cưới cuối năm",
        "bot_phu_trach": "Tracky Nguyen & Mỹ Linh",
        "lich_dang_bai": "Đang trống (0 khung giờ - bài cuối 25/10)",
        "auto_reply": "Đang tắt",
        "bao_cao_21h": "Đã bật tự động 21:00",
        "hang_muc_can_setup": "1. Nhắc anh Phương gửi thêm link Google Drive ảnh/video cưới cuối năm\n2. Chốt 1-2 khung giờ vàng (09:30, 20:00) để bật lại lịch đăng tự động hằng ngày\n3. Xác nhận có bật tự động trả lời inbox khách lẻ hay không",
        "dau_moi_nova": "Sếp Nam, Chị Trang Nhung, Phan Anh",
    },
    {
        "stt": 5,
        "ma_du_an": "KH-005",
        "nhom_uu_tien": "VÀNG - Đã kết nối Page (Cần bổ sung cấu hình)",
        "ten_du_an": "Chả Cá Phố Hàng - 63 Hồng Tiến (Nhóm Chị Phượng)",
        "khach_hang": "Chị Trịnh Phượng & Chị Đặng Uyển San",
        "kenh_nhom": "Zalo: BOT AI - C Phượng (3155260107771247708)",
        "fanpage": "Chả Cá Phố Hàng - 63 Hồng Tiến (ID: 1153553847844638)",
        "goi_dich_vu": "Xây Page F&B & Đồng hành tư vấn",
        "buoc_1_qtv": "Hoàn tất (Token OK)",
        "buoc_2_brief": "Đã nạp 7 quy tắc F&B",
        "buoc_3_drive": "Đã nạp 78 poster T9-T10",
        "bot_phu_trach": "Tracky Nguyen & Mỹ Linh",
        "lich_dang_bai": "Đang trống (0 khung giờ)",
        "auto_reply": "Chế độ đồng hành quản lý ngoài",
        "bao_cao_21h": "Đã bật tự động 21:00",
        "hang_muc_can_setup": "1. Nhắc chị Uyển San chốt khung giờ lên bài hằng ngày (10:30, 18:00) để gửi nháp duyệt tự động\n2. Tiếp nhận thêm kịch bản tư vấn đặt bàn do chị Uyển San dạy thêm",
        "dau_moi_nova": "Sếp Nam, Chị Trang Nhung, Phan Anh",
    },
    {
        "stt": 6,
        "ma_du_an": "KH-006",
        "nhom_uu_tien": "XANH - Đang vận hành (Chờ duyệt bài nháp)",
        "ten_du_an": "Master Sao Ly - Phun Xăm Diện Tướng (Nhóm Chị Phượng)",
        "khach_hang": "Chị Trịnh Phượng & Chị Đặng Uyển San",
        "kenh_nhom": "Zalo: BOT AI - C Phượng (3155260107771247708)",
        "fanpage": "Master Sao Ly - Bậc Thầy Phun Xăm Diện Tướng (ID: 109889753908302)",
        "goi_dich_vu": "Xây Page Thẩm Mỹ & Duyệt Nháp 3 Khung",
        "buoc_1_qtv": "Hoàn tất (Token OK)",
        "buoc_2_brief": "Hoàn tất (Đã học FB Sao Ly)",
        "buoc_3_drive": "Hoàn tất (Kho Drive đã nối)",
        "bot_phu_trach": "Tracky Nguyen & Mỹ Linh",
        "lich_dang_bai": "3 khung/ngày (10:00, 15:30, 20:00)",
        "auto_reply": "Đang tắt (Khóa duyệt 2 bước)",
        "bao_cao_21h": "Đã bật tự động 21:00",
        "hang_muc_can_setup": "1. Nhắc chị Phượng duyệt bản nháp trong Messenger Page hoặc cho phép bật tự động đăng cho khung 10:00 và 20:00\n2. Duy trì học tư liệu từ kênh Facebook chính của Sao Ly Beauty",
        "dau_moi_nova": "Sếp Nam, Chị Trang Nhung, Phan Anh",
    },
    {
        "stt": 7,
        "ma_du_an": "KH-007",
        "nhom_uu_tien": "XANH - Đang vận hành (Chế độ thử nghiệm Private)",
        "ten_du_an": "EVNHANOI - Kênh Tin Tức 24H & Hội thảo 23/11",
        "khach_hang": "Anh Việt Anh (EVNHANOI / PC Từ Liêm)",
        "kenh_nhom": "Zalo: Trợ Lý AI - EVN HN (4757583710740437651)",
        "fanpage": "EVN Hà Nội - Kênh Tin Tức 24H (ID: 163692607629149)",
        "goi_dich_vu": "Xây Page Tin Tức Ngành Điện & Ấn Phẩm Sự Kiện",
        "buoc_1_qtv": "Hoàn tất (Đang ẩn IP VN bảo mật)",
        "buoc_2_brief": "Hoàn tất SOP EVNHANOI",
        "buoc_3_drive": "Chờ voice anh Việt Anh & duyệt KV 23/11",
        "bot_phu_trach": "Tracky Nguyen & Mỹ Linh",
        "lich_dang_bai": "Radar quét tin 60 phút/lần vào kho nháp",
        "auto_reply": "Đang tắt",
        "bao_cao_21h": "Đã bật tự động 21:00",
        "hang_muc_can_setup": "1. Nhắc anh Việt Anh xác nhận lời mời Quản trị viên trên Facebook cá nhân\n2. Nhận phần voice từ anh Việt Anh (gửi Văn Linh) và chốt Key Visual Hội thảo 23/11\n3. Chờ lệnh mở khóa hiển thị công khai khi sẵn sàng",
        "dau_moi_nova": "Sếp Nam, Phan Anh, Văn Linh, Nova",
    },
    {
        "stt": 8,
        "ma_du_an": "KH-008",
        "nhom_uu_tien": "XANH - Đang vận hành (3 Reels/ngày)",
        "ten_du_an": "Vạn Dặm Trung Hoa - Tour Trung Quốc",
        "khach_hang": "Anh Nguyễn Tá Thuật & Chị Lê Thanh Du Lịch",
        "kenh_nhom": "Zalo: [Xây Page] Du Lịch - Mr Thuật (6175096079345653680)",
        "fanpage": "Vạn Dặm Trung Hoa - Tour Trung Quốc Uy Tín (ID: 668839076903535)",
        "goi_dich_vu": "Sản Xuất & Đăng Tự Động 3 Video Reels/Ngày",
        "buoc_1_qtv": "Hoàn tất (Token OK)",
        "buoc_2_brief": "Đã nạp 7 luật biên tập Video",
        "buoc_3_drive": "Chờ chị Lê Thanh gửi thêm tài liệu tuyến điểm",
        "bot_phu_trach": "Mỹ Linh & Tracky Nguyen",
        "lich_dang_bai": "3 Video Reels/ngày (Gửi duyệt trước 1h: 08:00, 13:30, 19:00)",
        "auto_reply": "Đang tắt",
        "bao_cao_21h": "Đã bật tự động 21:00",
        "hang_muc_can_setup": "1. Chờ chị Lê Thanh gửi bộ tài liệu chi tiết các tuyến tour và điểm đến để nạp vào bộ nhớ kịch bản Bot\n2. Duy trì quy trình duyệt 2 tầng và lọc bỏ cảnh ăn uống cuối video",
        "dau_moi_nova": "Sếp Nam, Chị Trang Nhung, Phan Anh",
    },
    {
        "stt": 9,
        "ma_du_an": "KH-009",
        "nhom_uu_tien": "XANH - Đang vận hành (Trực Page 24/7)",
        "ten_du_an": "Theraphyto - TheraphytoAble Skin Lab",
        "khach_hang": "Chị Khuất Thị Phương Trang (Biophar Việt Nam)",
        "kenh_nhom": "Zalo: [ADS] Marketing Theraphyto (7057107604728807149)",
        "fanpage": "TheraphytoAble Skin Lab (ID: 326210760583028)",
        "goi_dich_vu": "Bot AI Trực Inbox/Comment 24/7 & Ads",
        "buoc_1_qtv": "Hoàn tất (Token OK)",
        "buoc_2_brief": "Hoàn tất kịch bản Dược mỹ phẩm",
        "buoc_3_drive": "Cần thêm ảnh/video feedback khách thực tế",
        "bot_phu_trach": "Mỹ Linh & Tracky Nguyen",
        "lich_dang_bai": "Đang trống (0 khung giờ)",
        "auto_reply": "Đang bật trực 24/7 (Inbox + Comment)",
        "bao_cao_21h": "Đã bật tự động 21:00",
        "hang_muc_can_setup": "1. Nhận thêm kho ảnh/video feedback thực tế từ chị Phương Trang\n2. Cài lịch đăng tự động 1-2 bài/ngày nuôi Page phục vụ khách từ quảng cáo",
        "dau_moi_nova": "Chị Trang Nhung, Phan Anh, Hồng Duy",
    },
]

DAILY_TRACKER_SAMPLE = [
    {
        "ngay": "04/11/2026",
        "ma_du_an": "KH-008",
        "ten_du_an": "Vạn Dặm Trung Hoa",
        "hang_muc_ngay": "Sản xuất & đăng 3 Video Reels (09:00, 14:30, 20:00)",
        "kpi_cam_ket": "3 Video Reels/ngày",
        "ket_qua_thuc_te": "Đã gửi duyệt & xử lý 3 phiên bản Video Reels Thượng Hải - Bắc Kinh - Hàng Châu",
        "chi_so_truc_page": "Đang tắt Auto-Reply theo yêu cầu",
        "phan_hoi_khach": "Anh Thuật yêu cầu cắt cảnh đồ ăn cuối video và không dùng câu hỏi đầu bài",
        "trang_thai_xu_ly": "Đã cắt lại 64.9s & nạp luật cấm vào bộ nhớ Bot",
        "bao_cao_21h": "Đã gửi lúc 21:00",
        "vuong_mac_blocker": "Chờ chị Lê Thanh gửi tài liệu chi tiết các tuyến điểm tour",
        "ke_hoach_ngay_mai": "Lên 3 Video Reels ngày 05/11 áp dụng bộ quy tắc mới",
        "phu_trach": "Mỹ Linh, Tracky, Phan Anh",
    },
    {
        "ngay": "04/11/2026",
        "ma_du_an": "KH-009",
        "ten_du_an": "TheraphytoAble Skin Lab",
        "hang_muc_ngay": "Trực Inbox & Comment khách hàng từ chiến dịch Ads 24/7",
        "kpi_cam_ket": "Phản hồi < 30 giây, không sót khách",
        "ket_qua_thuc_te": "Trực tự động 24/7 ổn định, phân loại khách hỏi giá & xin SĐT",
        "chi_so_truc_page": "Auto-Reply Inbox: BẬT | Auto-Reply Comment: BẬT",
        "phan_hoi_khach": "Chưa có yêu cầu chỉnh sửa mới trong ngày",
        "trang_thai_xu_ly": "Đang vận hành ổn định",
        "bao_cao_21h": "Đã gửi lúc 21:00",
        "vuong_mac_blocker": "Lịch đăng bài nuôi Page đang trống (0 khung giờ)",
        "ke_hoach_ngay_mai": "Đề xuất chị Phương Trang bật 1-2 bài đăng nuôi Page/ngày",
        "phu_trach": "Mỹ Linh, Hồng Duy, Phan Anh",
    },
    {
        "ngay": "04/11/2026",
        "ma_du_an": "KH-006",
        "ten_du_an": "Master Sao Ly - Phun Xăm Diện Tướng",
        "hang_muc_ngay": "Soạn 3 bản nháp bài đăng khung 10:00, 15:30, 20:00",
        "kpi_cam_ket": "3 bài nháp/ngày",
        "ket_qua_thuc_te": "Đã soạn nháp theo tư liệu Drive, đang chờ chị Phượng duyệt đăng",
        "chi_so_truc_page": "Khóa duyệt 2 bước an toàn",
        "phan_hoi_khach": "Chị Phượng chưa bấm duyệt các bản nháp tồn",
        "trang_thai_xu_ly": "Chờ khách duyệt",
        "bao_cao_21h": "Đã gửi lúc 21:00",
        "vuong_mac_blocker": "Bài nằm ở trạng thái chờ duyệt nên chưa lên sóng Page",
        "ke_hoach_ngay_mai": "Nhắc chị Phượng duyệt bài hoặc xin phép bật tự đăng khung 10:00 & 20:00",
        "phu_trach": "Chị Trang Nhung, Tracky, Phan Anh",
    },
    {
        "ngay": "04/11/2026",
        "ma_du_an": "KH-005",
        "ten_du_an": "Chả Cá Phố Hàng - 63 Hồng Tiến",
        "hang_muc_ngay": "Quản trị kho 78 poster & chờ lịch lên bài tự động",
        "kpi_cam_ket": "1-2 bài/ngày khi chốt giờ",
        "ket_qua_thuc_te": "Đã đồng bộ xong 78 poster T9-T10 và 7 quy tắc F&B",
        "chi_so_truc_page": "Chế độ đồng hành quản lý ngoài",
        "phan_hoi_khach": "Chị Uyển San hẹn dạy thêm kịch bản tư vấn đặt bàn",
        "trang_thai_xu_ly": "Sẵn sàng lên bài ngay khi chốt giờ",
        "bao_cao_21h": "Đã gửi lúc 21:00",
        "vuong_mac_blocker": "Chưa chốt khung giờ đăng cố định (schedule_times đang rỗng)",
        "ke_hoach_ngay_mai": "Nhắc chị Uyển San chốt 2 khung giờ 10:30 và 18:00",
        "phu_trach": "Chị Trang Nhung, Tracky, Phan Anh",
    },
    {
        "ngay": "04/11/2026",
        "ma_du_an": "KH-007",
        "ten_du_an": "EVNHANOI - Kênh Tin Tức 24H",
        "hang_muc_ngay": "Quét tin ngành điện 60p/lần & thiết kế KV Hội thảo 23/11",
        "kpi_cam_ket": "Radar 24/7 + Ấn phẩm sự kiện",
        "ket_qua_thuc_te": "Đã gửi 2 phương án Key Visual & Standee Hội thảo 23/11, đã gửi lời mời QTV Page",
        "chi_so_truc_page": "Đang ẩn IP Việt Nam bảo mật theo yêu cầu",
        "phan_hoi_khach": "Anh Việt Anh báo đã gửi phần voice cho Văn Linh và hỏi lời mời QTV",
        "trang_thai_xu_ly": "Đã hướng dẫn anh Việt Anh bấm Chấp nhận lời mời trên thông báo FB",
        "bao_cao_21h": "Đã gửi lúc 21:00",
        "vuong_mac_blocker": "Chờ anh Việt Anh nhận QTV và duyệt mẫu KV Hội thảo 23/11",
        "ke_hoach_ngay_mai": "Ráp voice của anh Việt Anh vào video và hoàn thiện bộ KV",
        "phu_trach": "Văn Linh, Nova, Phan Anh",
    },
    {
        "ngay": "04/11/2026",
        "ma_du_an": "KH-004",
        "ten_du_an": "Map Studio - Phóng sự cưới Hà Nội",
        "hang_muc_ngay": "Kiểm tra kết nối Page & nhắc bổ sung tư liệu mùa cưới",
        "kpi_cam_ket": "1-2 bài/ngày",
        "ket_qua_thuc_te": "Token Page hoạt động tốt, chưa có bài mới từ 25/10 do trống lịch",
        "chi_so_truc_page": "Đang tắt Auto-Reply",
        "phan_hoi_khach": "Chưa gửi thêm kho ảnh mới",
        "trang_thai_xu_ly": "Chờ khách bổ sung kho Drive",
        "bao_cao_21h": "Đã gửi lúc 21:00",
        "vuong_mac_blocker": "Chưa có khung giờ đăng tự động & thiếu kho ảnh cưới cuối năm",
        "ke_hoach_ngay_mai": "Nhắc anh Phương gửi Drive ảnh cưới và chốt giờ đăng 09:30, 20:00",
        "phu_trach": "Chị Trang Nhung, Phan Anh",
    },
    {
        "ngay": "04/11/2026",
        "ma_du_an": "KH-001",
        "ten_du_an": "Bot AI Propercorn Việt Nam",
        "hang_muc_ngay": "Khởi tạo nhóm & hướng dẫn 3 bước bàn giao thông tin",
        "kpi_cam_ket": "Hoàn tất Onboarding trong 24h",
        "ket_qua_thuc_te": "Đã gửi hướng dẫn 3 bước (QTV Page + Brief + Drive) vào nhóm Zalo",
        "chi_so_truc_page": "Chưa kết nối Page",
        "phan_hoi_khach": "Khách vừa vào nhóm tối 04/11, đang chuẩn bị tư liệu",
        "trang_thai_xu_ly": "Đang chờ khách phản hồi",
        "bao_cao_21h": "Đã bật lịch 21:00",
        "vuong_mac_blocker": "Chưa nhận được quyền QTV Page, Brief và Drive",
        "ke_hoach_ngay_mai": "Nhắc chị Thủy Jerry / chị Hoa Nguyen cấp quyền QTV trong sáng 05/11",
        "phu_trach": "Chị Trang Nhung, Văn Linh, Phan Anh",
    },
    {
        "ngay": "04/11/2026",
        "ma_du_an": "KH-002",
        "ten_du_an": "Dự án BOT AI Netspace",
        "hang_muc_ngay": "Khởi tạo Client Sandbox trên Telegram",
        "kpi_cam_ket": "Hoàn tất Onboarding trong 24h",
        "ket_qua_thuc_te": "Đã kích hoạt @novaagentbot trong nhóm Telegram",
        "chi_so_truc_page": "Chưa kết nối Page",
        "phan_hoi_khach": "Đang chờ khách gửi link Fanpage và Brief",
        "trang_thai_xu_ly": "Đang chờ khách phản hồi",
        "bao_cao_21h": "Báo cáo qua Telegram",
        "vuong_mac_blocker": "Chưa có link Fanpage và kho tư liệu",
        "ke_hoach_ngay_mai": "Nhắc đầu mối Netspace gửi thông tin để đấu nối Token",
        "phu_trach": "Văn Linh, Phan Anh",
    },
    {
        "ngay": "04/11/2026",
        "ma_du_an": "KH-003",
        "ten_du_an": "EliteNova 2026 - PR Như tôi thấy",
        "hang_muc_ngay": "Đấu nối bot riêng @troly_anhthanh_nova_bot & khóa bảo mật",
        "kpi_cam_ket": "Bàn giao bot riêng cho anh Thành test",
        "ket_qua_thuc_te": "Đã tạo bot riêng, khóa Whitelist Lớp 1 và lấy Token Page PR Như tôi thấy",
        "chi_so_truc_page": "Chờ lệnh bật từ anh Thành",
        "phan_hoi_khach": "Sếp Nam chỉ đạo gửi con bot cho anh Thành trải nghiệm",
        "trang_thai_xu_ly": "Hoàn tất kỹ thuật, đang gửi bàn giao",
        "bao_cao_21h": "Báo cáo qua Telegram",
        "vuong_mac_blocker": "Chờ anh Thành test thực tế và chốt lịch đăng bài",
        "ke_hoach_ngay_mai": "Hỗ trợ anh Thành test trực tiếp trên Telegram",
        "phu_trach": "Văn Linh, Phan Anh",
    },
]

TRAINING_LOG_SAMPLE = [
    {
        "thoi_gian": "04/11/2026 20:50",
        "ten_du_an": "Vạn Dặm Trung Hoa",
        "nguoi_yeu_cau": "Anh Nguyễn Tá Thuật",
        "noi_dung_gop_y": "Đoạn cuối video Thượng Hải có cảnh đồ ăn không khớp nội dung và không dùng câu hỏi đầu bài",
        "quy_tac_nap_bot": "1. Cắt bỏ 100% cảnh ăn uống/nhà hàng lệch chủ đề ở cuối source video\n2. Tuyệt đối không mở đầu bài viết hoặc voice bằng câu hỏi nghi vấn",
        "sla_xu_ly": "14 phút (Đã cắt lại video 64.9s & gửi lại nhóm)",
        "trang_thai": "Hoàn tất & Đã khóa vào bộ nhớ dài hạn",
    },
    {
        "thoi_gian": "03/11/2026 15:20",
        "ten_du_an": "Vạn Dặm Trung Hoa",
        "nguoi_yeu_cau": "Chị Lê Thanh Du Lịch",
        "noi_dung_gop_y": "Chữ trên ảnh bìa bị tràn viền và giọng đọc hơi nhanh, thông tin tuyến điểm cần chính xác tuyệt đối",
        "quy_tac_nap_bot": "1. Căn lề an toàn Safe-zone 120px cho chữ trên Thumbnail\n2. Giảm tốc độ đọc xuống nhịp 1.0x trầm ấm\n3. Đối chiếu thông tin tuyến điểm từ tài liệu chuẩn của chị Lê Thanh",
        "sla_xu_ly": "18 phút",
        "trang_thai": "Hoàn tất & Đã khóa vào bộ nhớ dài hạn",
    },
    {
        "thoi_gian": "02/11/2026 11:10",
        "ten_du_an": "Chả Cá Phố Hàng - 63 Hồng Tiến",
        "nguoi_yeu_cau": "Chị Đặng Uyển San",
        "noi_dung_gop_y": "Giữ nguyên ảnh gốc nhà hàng, không chèn khung đè lên món ăn, luôn gắn đầy đủ địa chỉ 63 Hồng Tiến và hotline",
        "quy_tac_nap_bot": "1. Giữ nguyên ảnh chụp món ăn thực tế từ kho 78 poster\n2. Bắt buộc gắn khối Footer chuẩn: 63 Hồng Tiến, Long Biên, Hà Nội",
        "sla_xu_ly": "10 phút",
        "trang_thai": "Hoàn tất & Đã khóa vào bộ nhớ dài hạn",
    },
]

VIDEO_DONE_PROJECTS = [
    {
        "stt": 1,
        "ten_nhom": "Sản xuất Video AI - Hoàng Phúc",
        "khach_hang": "Anh Hoàng Phúc",
        "trang_thai": "Giao Done (Đã bàn giao nghiệm thu xong)",
        "che_do_bot": "Chỉ phản hồi khi khách nhắn yêu cầu mới, không hỏi lặp lại việc cũ",
    },
    {
        "stt": 2,
        "ten_nhom": "Sản xuất Video AI - Thùy Linh",
        "khach_hang": "Chị Thùy Linh",
        "trang_thai": "Giao Done (Đã bàn giao nghiệm thu xong)",
        "che_do_bot": "Chỉ phản hồi khi khách nhắn yêu cầu mới, không hỏi lặp lại việc cũ",
    },
    {
        "stt": 3,
        "ten_nhom": "SX VIDEO AI - Chị Lộc Hoàng",
        "khach_hang": "Chị Lộc Hoàng",
        "trang_thai": "Giao Done (Đã bàn giao nghiệm thu xong)",
        "che_do_bot": "Chỉ phản hồi khi khách nhắn yêu cầu mới, không hỏi lặp lại việc cũ",
    },
]


def build_excel(path: Path) -> None:
    wb = xlsxwriter.Workbook(str(path))
    now_str = datetime.now().strftime("%H:%M ngày %d/%m/%Y")

    title_fmt = wb.add_format({
        "bold": True, "font_size": 14, "font_name": "Segoe UI",
        "font_color": "#FFFFFF", "bg_color": "#0F172A",
        "align": "center", "valign": "vcenter",
    })
    sub_fmt = wb.add_format({
        "italic": True, "font_size": 10, "font_name": "Segoe UI",
        "font_color": "#334155", "bg_color": "#F1F5F9",
        "align": "center", "valign": "vcenter",
    })
    header_fmt = wb.add_format({
        "bold": True, "font_size": 10, "font_name": "Segoe UI",
        "font_color": "#FFFFFF", "bg_color": "#1E3A8A",
        "align": "center", "valign": "vcenter", "border": 1, "text_wrap": True,
    })
    cell_fmt = wb.add_format({
        "font_size": 10, "font_name": "Segoe UI",
        "valign": "top", "border": 1, "text_wrap": True,
    })
    center_fmt = wb.add_format({
        "font_size": 10, "font_name": "Segoe UI",
        "align": "center", "valign": "top", "border": 1, "text_wrap": True,
    })
    bold_fmt = wb.add_format({
        "bold": True, "font_size": 10, "font_name": "Segoe UI",
        "valign": "top", "border": 1, "text_wrap": True,
    })
    urgent_fmt = wb.add_format({
        "bold": True, "font_size": 10, "font_name": "Segoe UI",
        "font_color": "#991B1B", "bg_color": "#FEE2E2",
        "valign": "top", "border": 1, "text_wrap": True,
    })
    warn_fmt = wb.add_format({
        "bold": True, "font_size": 10, "font_name": "Segoe UI",
        "font_color": "#92400E", "bg_color": "#FEF3C7",
        "valign": "top", "border": 1, "text_wrap": True,
    })
    ok_fmt = wb.add_format({
        "bold": True, "font_size": 10, "font_name": "Segoe UI",
        "font_color": "#065F46", "bg_color": "#D1FAE5",
        "valign": "top", "border": 1, "text_wrap": True,
    })

    # ================= TAB 1: MASTER CRM & ONBOARDING 3 BƯỚC =================
    ws1 = wb.add_worksheet("1. Hồ Sơ & Setup Dự Án")
    ws1.hide_gridlines(2)
    ws1.merge_range("A1:P1", "TAB 1: BẢNG TỔNG HỢP HỒ SƠ KHÁCH HÀNG & CHECKLIST ONBOARDING 3 BƯỚC - NOVA MEDIA", title_fmt)
    ws1.set_row(0, 32)
    ws1.merge_range("A2:P2", f"Cập nhật lúc: {now_str} | Quy chuẩn màu: ĐỎ = Chờ cấp quyền/tư liệu | VÀNG = Đang bổ sung cấu hình | XANH = Đang vận hành tự động", sub_fmt)
    ws1.set_row(1, 22)

    headers1 = [
        "STT", "Mã KH", "Trạng Thái Ưu Tiên", "Tên Dự Án / Thương Hiệu", "Đầu Mối Khách Hàng",
        "Nhóm Zalo / Telegram", "Fanpage Đấu Nối (Page ID)", "Gói Dịch Vụ AI",
        "Bước 1: Quyền QTV Page", "Bước 2: Brief & Kịch Bản", "Bước 3: Kho Drive Tư Liệu",
        "Trợ Lý AI Phụ Trách", "Lịch Đăng Tự Động", "Trực Inbox 24/7",
        "Hạng Mục Cần Setup / Việc Tiếp Theo", "Nhân Sự NOVA Phụ Trách"
    ]
    for col, h in enumerate(headers1):
        ws1.write(2, col, h, header_fmt)
    ws1.set_row(2, 28)

    widths1 = [6, 10, 24, 26, 24, 28, 26, 22, 20, 22, 22, 20, 22, 18, 46, 24]
    for col, w in enumerate(widths1):
        ws1.set_column(col, col, w)

    for idx, p in enumerate(PROJECTS, start=3):
        ws1.set_row(idx, 60)
        prio = p["nhom_uu_tien"]
        p_fmt = urgent_fmt if "ĐỎ" in prio else (warn_fmt if "VÀNG" in prio else ok_fmt)
        ws1.write(idx, 0, p["stt"], center_fmt)
        ws1.write(idx, 1, p["ma_du_an"], center_fmt)
        ws1.write(idx, 2, prio, p_fmt)
        ws1.write(idx, 3, p["ten_du_an"], bold_fmt)
        ws1.write(idx, 4, p["khach_hang"], cell_fmt)
        ws1.write(idx, 5, p["kenh_nhom"], cell_fmt)
        ws1.write(idx, 6, p["fanpage"], cell_fmt)
        ws1.write(idx, 7, p["goi_dich_vu"], cell_fmt)
        ws1.write(idx, 8, p["buoc_1_qtv"], cell_fmt)
        ws1.write(idx, 9, p["buoc_2_brief"], cell_fmt)
        ws1.write(idx, 10, p["buoc_3_drive"], cell_fmt)
        ws1.write(idx, 11, p["bot_phu_trach"], center_fmt)
        ws1.write(idx, 12, p["lich_dang_bai"], cell_fmt)
        ws1.write(idx, 13, p["auto_reply"], center_fmt)
        ws1.write(idx, 14, p["hang_muc_can_setup"], cell_fmt)
        ws1.write(idx, 15, p["dau_moi_nova"], cell_fmt)

    # ================= TAB 2: NHẬT KÝ TIẾN ĐỘ HÀNG NGÀY (DAILY TRACKER) =================
    ws2 = wb.add_worksheet("2. Tiến Độ Hàng Ngày (21h)")
    ws2.hide_gridlines(2)
    ws2.merge_range("A1:M1", "TAB 2: FORM THEO DÕI TÌNH TRẠNG & TIẾN ĐỘ VẬN HÀNH HÀNG NGÀY (ĐỒNG BỘ BÁO CÁO 21:00)", title_fmt)
    ws2.set_row(0, 32)
    ws2.merge_range("A2:M2", "Dùng để kiểm soát sản lượng bài đăng/video mỗi ngày, phản hồi của khách hàng, điểm nghẽn (Blocker) và kế hoạch ngày kế tiếp", sub_fmt)
    ws2.set_row(1, 22)

    headers2 = [
        "Ngày", "Mã KH", "Tên Dự Án", "Hạng Mục Công Việc Trong Ngày",
        "KPI Cam Kết Ngày", "Kết Quả Thực Đạt Trong Ngày", "Chỉ Số Trực Page 24/7",
        "Ý Kiến / Phản Hồi Của Khách", "Trạng Thái Xử Lý", "Báo Cáo 21:00",
        "Vướng Mắc Tồn Đọng (Blocker)", "Kế Hoạch Ngày Mai", "Nhân Sự Phụ Trách"
    ]
    for col, h in enumerate(headers2):
        ws2.write(2, col, h, header_fmt)
    ws2.set_row(2, 28)

    widths2 = [12, 10, 24, 28, 18, 32, 24, 30, 22, 16, 30, 30, 20]
    for col, w in enumerate(widths2):
        ws2.set_column(col, col, w)

    for idx, d in enumerate(DAILY_TRACKER_SAMPLE, start=3):
        ws2.set_row(idx, 52)
        st = d["trang_thai_xu_ly"]
        st_fmt = ok_fmt if ("Đã" in st or "ổn định" in st or "Hoàn tất" in st or "Sẵn sàng" in st) else warn_fmt
        ws2.write(idx, 0, d["ngay"], center_fmt)
        ws2.write(idx, 1, d["ma_du_an"], center_fmt)
        ws2.write(idx, 2, d["ten_du_an"], bold_fmt)
        ws2.write(idx, 3, d["hang_muc_ngay"], cell_fmt)
        ws2.write(idx, 4, d["kpi_cam_ket"], center_fmt)
        ws2.write(idx, 5, d["ket_qua_thuc_te"], cell_fmt)
        ws2.write(idx, 6, d["chi_so_truc_page"], cell_fmt)
        ws2.write(idx, 7, d["phan_hoi_khach"], cell_fmt)
        ws2.write(idx, 8, st, st_fmt)
        ws2.write(idx, 9, d["bao_cao_21h"], center_fmt)
        ws2.write(idx, 10, d["vuong_mac_blocker"], urgent_fmt if "Chưa" in d["vuong_mac_blocker"] else cell_fmt)
        ws2.write(idx, 11, d["ke_hoach_ngay_mai"], cell_fmt)
        ws2.write(idx, 12, d["phu_trach"], cell_fmt)

    # ================= TAB 3: NHẬT KÝ GÓP Ý & HUẤN LUYỆN BOT (AI SLA LOG) =================
    ws3 = wb.add_worksheet("3. Nhật Ký Góp Ý & Dạy Bot")
    ws3.hide_gridlines(2)
    ws3.merge_range("A1:G1", "TAB 3: SỔ THEO DÕI GÓP Ý KHÁCH HÀNG & QUY TẮC ĐÃ NẠP VÀO BỘ NHỚ BOT (CHỐNG LẶP LỖI)", title_fmt)
    ws3.set_row(0, 32)
    ws3.merge_range("A2:G2", "Mọi góp ý của khách trong nhóm Zalo/Telegram đều được ghi nhận và khóa vĩnh viễn vào owner_training_notes của từng Page", sub_fmt)
    ws3.set_row(1, 22)

    headers3 = [
        "Thời Gian Tiếp Nhận", "Tên Dự Án", "Khách Hàng Góp Ý",
        "Nội Dung Khách Yêu Cầu Chỉnh Sửa", "Quy Tắc Đã Nạp Vào Bộ Nhớ Dài Hạn Của Bot",
        "Tốc Độ Xử Lý (SLA)", "Trạng Thái Nghiệm Thu"
    ]
    for col, h in enumerate(headers3):
        ws3.write(2, col, h, header_fmt)
    ws3.set_row(2, 28)

    widths3 = [18, 26, 22, 38, 46, 22, 26]
    for col, w in enumerate(widths3):
        ws3.set_column(col, col, w)

    for idx, t in enumerate(TRAINING_LOG_SAMPLE, start=3):
        ws3.set_row(idx, 54)
        ws3.write(idx, 0, t["thoi_gian"], center_fmt)
        ws3.write(idx, 1, t["ten_du_an"], bold_fmt)
        ws3.write(idx, 2, t["nguoi_yeu_cau"], cell_fmt)
        ws3.write(idx, 3, t["noi_dung_gop_y"], cell_fmt)
        ws3.write(idx, 4, t["quy_tac_nap_bot"], cell_fmt)
        ws3.write(idx, 5, t["sla_xu_ly"], center_fmt)
        ws3.write(idx, 6, t["trang_thai"], ok_fmt)

    # ================= TAB 4: NHÓM VIDEO AI ĐÃ GIAO DONE =================
    ws4 = wb.add_worksheet("4. Nhóm Video AI Giao Done")
    ws4.hide_gridlines(2)
    ws4.merge_range("A1:E1", "TAB 4: DANH SÁCH NHÓM SẢN XUẤT VIDEO AI ĐÃ BÀN GIAO NGHIỆM THU (GIAO DONE)", title_fmt)
    ws4.set_row(0, 32)
    h4 = ["STT", "Tên Nhóm Zalo Dự Án", "Khách Hàng", "Trạng Thái Nghiệm Thu", "Chế Độ Tự Động Của Bot"]
    for col, h in enumerate(h4):
        ws4.write(1, col, h, header_fmt)
    ws4.set_row(1, 26)
    ws4.set_column(0, 0, 8)
    ws4.set_column(1, 1, 32)
    ws4.set_column(2, 2, 24)
    ws4.set_column(3, 3, 32)
    ws4.set_column(4, 4, 48)

    for idx, vp in enumerate(VIDEO_DONE_PROJECTS, start=2):
        ws4.set_row(idx, 30)
        ws4.write(idx, 0, vp["stt"], center_fmt)
        ws4.write(idx, 1, vp["ten_nhom"], bold_fmt)
        ws4.write(idx, 2, vp["khach_hang"], cell_fmt)
        ws4.write(idx, 3, vp["trang_thai"], ok_fmt)
        ws4.write(idx, 4, vp["che_do_bot"], cell_fmt)

    wb.close()


def build_html(path: Path) -> None:
    now_str = datetime.now().strftime("%H:%M ngày %d/%m/%Y")

    # Tab 1 rows
    rows_tab1 = []
    for p in PROJECTS:
        prio = p["nhom_uu_tien"]
        if "ĐỎ" in prio:
            badge = f'<span class="badge b-red">{prio}</span>'
        elif "VÀNG" in prio:
            badge = f'<span class="badge b-amber">{prio}</span>'
        else:
            badge = f'<span class="badge b-green">{prio}</span>'
        setup_html = "<br>".join(p["hang_muc_can_setup"].splitlines())
        rows_tab1.append(f"""
        <tr>
          <td style="text-align:center;font-weight:700;">{p['stt']}</td>
          <td style="text-align:center;font-weight:600;">{p['ma_du_an']}</td>
          <td>{badge}</td>
          <td><strong>{p['ten_du_an']}</strong></td>
          <td>{p['khach_hang']}</td>
          <td>{p['kenh_nhom']}</td>
          <td>{p['fanpage']}</td>
          <td>{p['goi_dich_vu']}</td>
          <td>{p['buoc_1_qtv']}</td>
          <td>{p['buoc_2_brief']}</td>
          <td>{p['buoc_3_drive']}</td>
          <td>{p['bot_phu_trach']}</td>
          <td>{p['lich_dang_bai']}</td>
          <td>{p['auto_reply']}</td>
          <td style="line-height:1.5;">{setup_html}</td>
          <td>{p['dau_moi_nova']}</td>
        </tr>
        """)

    # Tab 2 rows
    rows_tab2 = []
    for d in DAILY_TRACKER_SAMPLE:
        rows_tab2.append(f"""
        <tr>
          <td style="text-align:center;font-weight:600;">{d['ngay']}</td>
          <td style="text-align:center;">{d['ma_du_an']}</td>
          <td><strong>{d['ten_du_an']}</strong></td>
          <td>{d['hang_muc_ngay']}</td>
          <td style="text-align:center;font-weight:600;">{d['kpi_cam_ket']}</td>
          <td>{d['ket_qua_thuc_te']}</td>
          <td>{d['chi_so_truc_page']}</td>
          <td>{d['phan_hoi_khach']}</td>
          <td><span class="badge b-green">{d['trang_thai_xu_ly']}</span></td>
          <td style="text-align:center;">{d['bao_cao_21h']}</td>
          <td><span class="badge b-amber">{d['vuong_mac_blocker']}</span></td>
          <td>{d['ke_hoach_ngay_mai']}</td>
          <td>{d['phu_trach']}</td>
        </tr>
        """)

    # Tab 3 rows
    rows_tab3 = []
    for t in TRAINING_LOG_SAMPLE:
        rule_html = "<br>".join(t["quy_tac_nap_bot"].splitlines())
        rows_tab3.append(f"""
        <tr>
          <td style="text-align:center;">{t['thoi_gian']}</td>
          <td><strong>{t['ten_du_an']}</strong></td>
          <td>{t['nguoi_yeu_cau']}</td>
          <td>{t['noi_dung_gop_y']}</td>
          <td style="line-height:1.5;">{rule_html}</td>
          <td style="text-align:center;font-weight:600;">{t['sla_xu_ly']}</td>
          <td><span class="badge b-green">{t['trang_thai']}</span></td>
        </tr>
        """)

    # Tab 4 rows
    rows_tab4 = []
    for vp in VIDEO_DONE_PROJECTS:
        rows_tab4.append(f"""
        <tr>
          <td style="text-align:center;font-weight:700;">{vp['stt']}</td>
          <td><strong>{vp['ten_nhom']}</strong></td>
          <td>{vp['khach_hang']}</td>
          <td><span class="badge b-green">{vp['trang_thai']}</span></td>
          <td>{vp['che_do_bot']}</td>
        </tr>
        """)

    html = f"""<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Hệ Thống Quản Trị Khách Hàng & Theo Dõi Tiến Độ Hàng Ngày - Nova</title>
<style>
  body {{ font-family: 'Segoe UI', system-ui, sans-serif; background: #f1f5f9; color: #0f172a; margin: 0; padding: 16px; }}
  .wrap {{ max-width: 1600px; margin: 0 auto; background: #fff; border-radius: 12px; box-shadow: 0 4px 20px rgba(0,0,0,0.07); overflow: hidden; }}
  .top {{ background: linear-gradient(135deg, #0f172a, #1e3a8a); color: #fff; padding: 20px 24px; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px; }}
  .top h1 {{ margin: 0; font-size: 19px; }}
  .top p {{ margin: 5px 0 0; font-size: 13px; opacity: 0.9; }}
  .btn-dl {{ background: #10b981; color: #fff; text-decoration: none; padding: 10px 16px; border-radius: 8px; font-weight: 600; font-size: 13px; }}
  .tabs {{ display: flex; gap: 8px; background: #e2e8f0; padding: 10px 16px; flex-wrap: wrap; }}
  .tab-btn {{ border: none; background: #fff; color: #334155; padding: 9px 16px; border-radius: 8px; font-weight: 600; font-size: 13px; cursor: pointer; }}
  .tab-btn.active {{ background: #1e3a8a; color: #fff; }}
  .tab-panel {{ display: none; padding: 16px; overflow-x: auto; }}
  .tab-panel.active {{ display: block; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 12.5px; }}
  th {{ background: #1e3a8a; color: #fff; padding: 10px; text-align: left; font-weight: 600; border: 1px solid #cbd5e1; }}
  td {{ padding: 9px 10px; border: 1px solid #cbd5e1; vertical-align: top; }}
  tr:nth-child(even) {{ background: #f8fafc; }}
  .badge {{ display: inline-block; padding: 4px 8px; border-radius: 6px; font-weight: 600; font-size: 11px; }}
  .b-red {{ background: #fee2e2; color: #991b1b; }}
  .b-amber {{ background: #fef3c7; color: #92400e; }}
  .b-green {{ background: #d1fae5; color: #065f46; }}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div>
      <h1>BẢNG QUẢN TRỊ KHÁCH HÀNG & FORM THEO DÕI TIẾN ĐỘ HÀNG NGÀY - NOVA MEDIA (2026)</h1>
      <p>Cập nhật: {now_str} | Chuẩn hóa 4 Phân Hệ: Hồ Sơ & Onboarding 3 Bước - Nhật Ký Tiến Độ Hàng Ngày 21:00 - Sổ Dạy Bot - Nhóm Giao Done</p>
    </div>
    <a class="btn-dl" href="/static/{FILENAME}" download>Tải File Excel 4 Sheet (.xlsx)</a>
  </div>
  <div class="tabs">
    <button class="tab-btn active" onclick="showTab(0)">Tab 1: Hồ Sơ & Setup 3 Bước (9 Dự Án)</button>
    <button class="tab-btn" onclick="showTab(1)">Tab 2: Nhật Ký Tiến Độ Hàng Ngày (21:00)</button>
    <button class="tab-btn" onclick="showTab(2)">Tab 3: Lịch Sử Góp Ý & Huấn Luyện Bot</button>
    <button class="tab-btn" onclick="showTab(3)">Tab 4: Nhóm Video AI Giao Done (3 Nhóm)</button>
  </div>
  <div class="tab-panel active" id="panel-0">
    <table>
      <thead>
        <tr>
          <th>STT</th><th>Mã KH</th><th>Trạng Thái Ưu Tiên</th><th>Tên Dự Án</th><th>Đầu Mối Khách</th>
          <th>Nhóm Zalo/Tele</th><th>Fanpage</th><th>Gói Dịch Vụ</th>
          <th>Bước 1: QTV Page</th><th>Bước 2: Brief</th><th>Bước 3: Kho Drive</th>
          <th>Trợ Lý AI</th><th>Lịch Đăng Bài</th><th>Trực Inbox</th>
          <th>Hạng Mục Cần Setup Tiếp Theo</th><th>Đầu Mối NOVA</th>
        </tr>
      </thead>
      <tbody>{''.join(rows_tab1)}</tbody>
    </table>
  </div>
  <div class="tab-panel" id="panel-1">
    <table>
      <thead>
        <tr>
          <th>Ngày</th><th>Mã KH</th><th>Tên Dự Án</th><th>Hạng Mục Công Việc Ngày</th>
          <th>KPI Cam Kết</th><th>Kết Quả Thực Đạt</th><th>Chỉ Số Trực Page</th>
          <th>Phản Hồi Khách Hàng</th><th>Trạng Thái Xử Lý</th><th>Báo Cáo 21:00</th>
          <th>Vướng Mắc (Blocker)</th><th>Kế Hoạch Ngày Mai</th><th>Nhân Sự Phụ Trách</th>
        </tr>
      </thead>
      <tbody>{''.join(rows_tab2)}</tbody>
    </table>
  </div>
  <div class="tab-panel" id="panel-2">
    <table>
      <thead>
        <tr>
          <th>Thời Gian</th><th>Tên Dự Án</th><th>Người Góp Ý</th>
          <th>Nội Dung Khách Yêu Cầu Chỉnh Sửa</th><th>Quy Tắc Đã Nạp Vào Bộ Nhớ Bot</th>
          <th>Tốc Độ Xử Lý (SLA)</th><th>Trạng Thái</th>
        </tr>
      </thead>
      <tbody>{''.join(rows_tab3)}</tbody>
    </table>
  </div>
  <div class="tab-panel" id="panel-3">
    <table>
      <thead>
        <tr>
          <th>STT</th><th>Tên Nhóm Zalo Dự Án</th><th>Khách Hàng</th><th>Trạng Thái Nghiệm Thu</th><th>Chế Độ Tự Động Của Bot</th>
        </tr>
      </thead>
      <tbody>{''.join(rows_tab4)}</tbody>
    </table>
  </div>
</div>
<script>
function showTab(idx) {{
  document.querySelectorAll('.tab-btn').forEach((b, i) => b.classList.toggle('active', i === idx));
  document.querySelectorAll('.tab-panel').forEach((p, i) => p.classList.toggle('active', i === idx));
}}
</script>
</body>
</html>
"""
    path.write_text(html, encoding="utf-8")


def build_google_sheets_tabs() -> list[dict]:
    headers1 = [
        "STT", "Mã KH", "Trạng Thái Ưu Tiên", "Tên Dự Án / Thương Hiệu", "Đầu Mối Khách Hàng",
        "Nhóm Zalo / Telegram", "Fanpage Đấu Nối (Page ID)", "Gói Dịch Vụ AI",
        "Bước 1: Quyền QTV Page", "Bước 2: Brief & Kịch Bản", "Bước 3: Kho Drive Tư Liệu",
        "Trợ Lý AI Phụ Trách", "Lịch Đăng Tự Động", "Trực Inbox 24/7",
        "Hạng Mục Cần Setup / Việc Tiếp Theo", "Nhân Sự NOVA Phụ Trách",
    ]
    rows1 = [headers1]
    for p in PROJECTS:
        rows1.append([
            p["stt"], p["ma_du_an"], p["nhom_uu_tien"], p["ten_du_an"], p["khach_hang"],
            p["kenh_nhom"], p["fanpage"], p["goi_dich_vu"],
            p["buoc_1_qtv"], p["buoc_2_brief"], p["buoc_3_drive"],
            p["bot_phu_trach"], p["lich_dang_bai"], p["auto_reply"],
            p["hang_muc_can_setup"], p["dau_moi_nova"],
        ])

    headers2 = [
        "Ngày", "Mã KH", "Tên Dự Án", "Hạng Mục Công Việc Trong Ngày",
        "KPI Cam Kết Ngày", "Kết Quả Thực Đạt Trong Ngày", "Chỉ Số Trực Page 24/7",
        "Ý Kiến / Phản Hồi Của Khách", "Trạng Thái Xử Lý", "Báo Cáo 21:00",
        "Vướng Mắc Tồn Đọng (Blocker)", "Kế Hoạch Ngày Mai", "Nhân Sự Phụ Trách",
    ]
    rows2 = [headers2]
    for d in DAILY_TRACKER_SAMPLE:
        rows2.append([
            d["ngay"], d["ma_du_an"], d["ten_du_an"], d["hang_muc_ngay"],
            d["kpi_cam_ket"], d["ket_qua_thuc_te"], d["chi_so_truc_page"],
            d["phan_hoi_khach"], d["trang_thai_xu_ly"], d["bao_cao_21h"],
            d["vuong_mac_blocker"], d["ke_hoach_ngay_mai"], d["phu_trach"],
        ])

    headers3 = [
        "Thời Gian Tiếp Nhận", "Tên Dự Án", "Khách Hàng Góp Ý",
        "Nội Dung Khách Yêu Cầu Chỉnh Sửa", "Quy Tắc Đã Nạp Vào Bộ Nhớ Dài Hạn Của Bot",
        "Tốc Độ Xử Lý (SLA)", "Trạng Thái Nghiệm Thu",
    ]
    rows3 = [headers3]
    for t in TRAINING_LOG_SAMPLE:
        rows3.append([
            t["thoi_gian"], t["ten_du_an"], t["nguoi_yeu_cau"],
            t["noi_dung_gop_y"], t["quy_tac_nap_bot"], t["sla_xu_ly"], t["trang_thai"],
        ])

    headers4 = ["STT", "Tên Nhóm Zalo Dự Án", "Khách Hàng", "Trạng Thái Nghiệm Thu", "Chế Độ Tự Động Của Bot"]
    rows4 = [headers4]
    for vp in VIDEO_DONE_PROJECTS:
        rows4.append([
            vp["stt"], vp["ten_nhom"], vp["khach_hang"], vp["trang_thai"], vp["che_do_bot"],
        ])

    return [
        {"name": "1. Tổng Quan & Mục Tiêu", "rows": rows1, "clear": True},
        {"name": "2. Tiến Độ Hàng Ngày (21h)", "rows": rows2, "clear": True},
        {"name": "3. Lịch Sử Nghiệm Thu", "rows": rows3, "clear": True},
        {"name": "4. Sổ Tay Yêu Cầu Khách Hàng", "rows": rows4, "clear": True},
    ]


def sync_to_online_google_sheets() -> dict:
    import sys
    if str(ROOT_DIR / "server") not in sys.path:
        sys.path.insert(0, str(ROOT_DIR / "server"))
    import google_sheets_manager as gs

    tabs = build_google_sheets_tabs()
    target_ids = [
        "1Y2F4XggyDguITOQ2wZO1bshwzIO76Lt1HWdVri8Esy0",
        "1iWFQjtS0hTHAbJOUyLVKn0s2QIatJoIAgIlzx7ywbOU",
    ]
    synced = []
    for sid in target_ids:
        try:
            res = gs.update_spreadsheet_tabs(sid, tabs)
            synced.append(res.get("spreadsheet_url"))
        except Exception as e:
            synced.append({"id": sid, "error": str(e)[:200]})
    return {"ok": True, "synced_sheets": synced}


if __name__ == "__main__":
    for p in (XLSX_EXPORT_PATH, XLSX_DASHBOARD_PATH, XLSX_OUTBOX_PATH):
        build_excel(p)
    build_html(HTML_DASHBOARD_PATH)
    gs_sync = sync_to_online_google_sheets()
    print(json.dumps({
        "ok": True,
        "xlsx_export": str(XLSX_EXPORT_PATH),
        "xlsx_dashboard": str(XLSX_DASHBOARD_PATH),
        "xlsx_outbox": str(XLSX_OUTBOX_PATH),
        "html_dashboard": str(HTML_DASHBOARD_PATH),
        "google_sheets_sync": gs_sync,
    }, ensure_ascii=False))
