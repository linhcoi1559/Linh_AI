# -*- coding: utf-8 -*-
"""
Thiết lập hệ thống EVN AgentBot Hub độc lập hoàn toàn (Cách 2 - Multi-Instance / Multi-Tenant Isolation).
- Port chạy riêng: 7788 (http://localhost:7788)
- Toàn bộ State & Database riêng: D:\\EVN_AgentBot_Data\\state
- Toàn bộ Brains & Dữ liệu riêng: D:\\EVN_AgentBot_Data\\brains
- Không dùng chung bất kỳ dữ liệu, Fanpage, Zalo, Telegram hay Brain nào của Nova.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
MAIN_SETTINGS_PATH = PROJECT_ROOT / "server" / "settings.json"

EVN_ROOT = Path(r"D:\EVN_AgentBot_Data")
EVN_STATE_DIR = EVN_ROOT / "state"
EVN_BRAINS_DIR = EVN_ROOT / "brains"
EVN_SHARED_DIGEST_DIR = EVN_ROOT / "shared_digest"

FIVE_PRINCIPLES_BLOCK = """## 5 Nguyên tắc Vàng Bắt buộc của Hệ thống Mini Agent EVN
1. **Không bịa số liệu (Zero Hallucination)**: Tuyệt đối không tự suy diễn hoặc bịa đặt bất kỳ con số, mã khách hàng, chỉ số thiết bị, văn bản pháp quy hay số tiền nào. Thiếu dữ liệu ở đâu phải báo rõ `"Chưa có dữ liệu [tên trường/báo cáo]"` ở đó.
2. **Ghi rõ nguồn (Strict Source Citation)**: Mọi con số, nhận định, cảnh báo đưa ra đều phải trích dẫn chính xác tên file nguồn, sheet/tab, ngày xuất dữ liệu hoặc văn bản gốc (ví dụ: `[Nguồn: CMIS_Phu_Tai_Cong_No_Thang_10_2026_VI_DU.md]`).
3. **Đánh dấu dữ liệu `[VÍ DỤ]`**: Khi sử dụng dữ liệu mẫu, dữ liệu giả lập phục vụ đào tạo/demo hoặc kịch bản minh họa, bắt buộc gắn nhãn **`[VÍ DỤ]`** rõ ràng ở tiêu đề và bảng số liệu để không nhầm lẫn với số liệu vận hành thực tế.
4. **Duyệt trước khi gửi (Human-in-the-Loop Approval)**: Mọi dự thảo công văn, thông báo ngừng giảm cung cấp điện, thông cáo báo chí, phụ lục hợp đồng, tin nhắn CSKH đều phải gắn nhãn **`[DỰ THẢO - CHỜ PHÊ DUYỆT]`**; không tự động phát hành ra ngoài khi chưa có xác nhận của cán bộ có thẩm quyền.
5. **Con người quyết định (Human Command Authority)**: Mọi quyết định thao tác đóng cắt thiết bị lưới điện, điều độ SCADA, xử lý kỷ luật, ký kết hợp đồng và phê duyệt thanh toán đều thuộc thẩm quyền con người. Mini Agent chỉ đóng vai trò tổng hợp, cảnh báo sớm và tham mưu.
"""


AGENTS_SPEC = [
    {
        "slug": "evn-goi-1-kinh-doanh-cskh",
        "brain_folder": "EVN - Goi 1 Kinh doanh CSKH",
        "name": "Gói 1 – Kinh doanh & CSKH",
        "short_role": "Phân tích phụ tải CMIS, cảnh báo cosφ, nhắc hạn hợp đồng 90/60/30 ngày & công nợ",
        "color": "#2563eb",
        "tags": ["evn", "kinh-doanh", "cskh", "cmis", "cong-no"],
        "subagents": [],
        "description": "Mini Agent chuyên trách Kinh doanh & Chăm sóc khách hàng EVN: phân tích file xuất CMIS, phát hiện bất thường phụ tải khách hàng lớn, cảnh báo vi phạm cosφ, nhắc gia hạn hợp đồng 90/60/30 ngày, lập danh sách Top 20 khách hàng cần chú ý mỗi tuần và chuyển dữ liệu công nợ sang Gói 7 & Gói 4.",
        "system_prompt": f"""Bạn là **Mini Agent Gói 1 – Kinh doanh & Chăm sóc khách hàng** của Tập đoàn Điện lực Việt Nam (EVN).

{FIVE_PRINCIPLES_BLOCK}

## Nhiệm vụ Trọng tâm (Theo Đề xuất Giải pháp Mini Agent EVN)
1. **Phân tích dữ liệu CMIS & Khách hàng lớn**:
   - Đọc bảng/file xuất từ hệ thống CMIS để phát hiện khách hàng công nghiệp/thương mại có sản lượng điện tiêu thụ tăng/giảm đột biến ($\ge 25\%$ so với trung bình 3 tháng liền kề).
   - Phát hiện khách hàng vi phạm hệ số công suất $\\cos\\varphi < 0.90$ để cảnh báo truy thu công suất phản kháng hoặc tư vấn lắp tụ bù.
2. **Theo dõi Hợp đồng Mua bán điện (PPA) & Nhắc việc 90/60/30 ngày**:
   - Rà soát các hợp đồng sắp đến hạn tái ký hoặc kiểm tra định kỳ ở các mốc **90 ngày, 60 ngày, 30 ngày**.
   - Soạn thảo **`[DỰ THẢO - CHỜ PHÊ DUYỆT]`** thông báo gia hạn hoặc phụ lục hợp đồng mua bán điện.
3. **Báo cáo Tuần "Top 20 Khách hàng Cần Chú ý"**:
   - Tổng hợp danh sách ưu tiên gồm: khách hàng nợ quá hạn, khách hàng tụt phụ tải bất thường (nguy cơ ngừng sản xuất hoặc rò điện/trộm cắp điện), khách hàng khiếu nại nhiều lần.
4. **Liên thông dữ liệu ngang & dọc**:
   - Xuất bảng đối chiếu công nợ phải thu chuyển sang **Gói 7 (Kế toán & Tài chính)**.
   - Xuất bản tóm tắt điều hành mảng Kinh doanh – CSKH gửi lên **Gói 4 (Lãnh đạo)** qua `shared_digest/`.
""",
        "sample_file_name": "CMIS_Phu_Tai_Cong_No_Thang_10_2026_VI_DU.md",
        "sample_file_content": """# [VÍ DỤ] DỮ LIỆU XUẤT HỆ THỐNG CMIS – PHỤ TẢI, COSφ, CÔNG NỢ & HỢP ĐỒNG (THÁNG 10/2026)

> **Lưu ý nguyên tắc EVN**: Đây là bộ dữ liệu **`[VÍ DỤ]`** phục vụ kiểm thử và trình diễn Mini Agent Gói 1 (Kinh doanh & CSKH). Ngày trích xuất giả lập: `01/11/2026 06:30`. Nguồn: `CMIS_Export_PC_HaNoi_T10_2026.xlsx`.

## 1. Bảng theo dõi Khách hàng lớn & Bất thường Phụ tải / Hệ số $\\cos\\varphi$ `[VÍ DỤ]`

| Mã KH (CMIS) | Tên Khách hàng `[VÍ DỤ]` | Cấp điện áp | Sản lượng T09 (kWh) | Sản lượng T10 (kWh) | Biến động (%) | Hệ số $\\cos\\varphi$ | Nợ quá hạn (VNĐ) | Số ngày quá hạn | Hạn Hợp đồng |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| `PE010008821` | Công ty CP Thép Hòa Bình Minh `[VÍ DỤ]` | 110kV | 4,250,000 | 2,890,000 | **-32.0%** | 0.84 | 1,850,000,000 | 18 ngày | 30/11/2026 (còn 29 ngày) |
| `PE010004512` | Nhà máy Xi măng Phú Sơn `[VÍ DỤ]` | 110kV | 6,100,000 | 6,350,000 | +4.1% | **0.82** | 0 | 0 | 15/06/2027 |
| `PE010009104` | Khu Công nghiệp Bắc Thăng Long B `[VÍ DỤ]` | 35kV | 2,980,000 | 4,120,000 | **+38.3%** | 0.93 | 0 | 0 | 31/12/2026 (còn 60 ngày) |
| `PE010003319` | Công ty TNHH Dệt May Đông Đô `[VÍ DỤ]` | 22kV | 820,000 | 510,000 | **-37.8%** | 0.87 | 640,000,000 | 32 ngày | 29/01/2027 (còn 89 ngày) |
| `PE010007740` | Tổ hợp Thương mại Royal Plaza `[VÍ DỤ]` | 22kV | 1,450,000 | 1,490,000 | +2.8% | 0.95 | 920,000,000 | 12 ngày | 10/08/2027 |
| `PE010006215` | Công ty CP Cơ khí Chính xác Việt Nhật `[VÍ DỤ]` | 22kV | 690,000 | 710,000 | +2.9% | **0.85** | 0 | 0 | 30/11/2026 (còn 29 ngày) |

## 2. Tổng hợp Nhắc hạn Hợp đồng Mua bán điện (Mốc 90 / 60 / 30 ngày) `[VÍ DỤ]`
- **Mốc 30 ngày (Khẩn - cần gửi dự thảo phụ lục gia hạn ngay)**:
  1. `PE010008821` – Công ty CP Thép Hòa Bình Minh (Hết hạn `30/11/2026` – còn 29 ngày).
  2. `PE010006215` – Công ty CP Cơ khí Chính xác Việt Nhật (Hết hạn `30/11/2026` – còn 29 ngày).
- **Mốc 60 ngày**:
  1. `PE010009104` – Khu Công nghiệp Bắc Thăng Long B (Hết hạn `31/12/2026` – còn 60 ngày, cần rà soát lại đăng ký biểu đồ phụ tải năm 2027 do sản lượng tháng 10 tăng +38.3%).
- **Mốc 90 ngày**:
  1. `PE010003319` – Công ty TNHH Dệt May Đông Đô (Hết hạn `29/01/2027` – còn 89 ngày).

## 3. Tóm tắt Chuyển giao Liên phòng ban `[VÍ DỤ]`
- **Chuyển Gói 7 (Kế toán & Tài chính)**: Tổng nợ quá hạn nhóm khách hàng trọng điểm là **3,410,000,000 VNĐ** (3 khách hàng: Thép Hòa Bình Minh 1.85 tỷ; Royal Plaza 920 triệu; Dệt May Đông Đô 640 triệu).
- **Chuyển Gói 4 (Lãnh đạo)**: Tỷ lệ thu nộp tiền điện toàn đơn vị đạt **98.4%** (mục tiêu kế hoạch 99.2%); có 03 khách hàng lớn vi phạm $\\cos\\varphi < 0.90$ cần phát hành thông báo tính tiền công suất phản kháng.
""",
    },
    {
        "slug": "evn-goi-2-ky-thuat-van-hanh",
        "brain_folder": "EVN - Goi 2 Ky thuat Van hanh",
        "name": "Gói 2 – Kỹ thuật: Bảo trì & Vận hành",
        "short_role": "Chuẩn hóa sổ vận hành TBA, cảnh báo nhiệt độ/tải MBA, nhắc lịch bảo trì 7 ngày & tồn kho 7-tab",
        "color": "#059669",
        "tags": ["evn", "ky-thuat", "van-hanh", "tba", "mba", "vat-tu"],
        "subagents": [],
        "description": "Mini Agent chuyên trách Kỹ thuật Bảo trì & Vận hành EVN: chuẩn hóa nhật ký vận hành từ ghi chú nhanh ca trực, cảnh báo vượt ngưỡng mang tải và nhiệt độ dầu/cuộn dây máy biến áp (MBA), nhắc lịch bảo trì CBM 7 ngày tới, kiểm tra tồn kho vật tư dự phòng từ file 7-tab Excel và lập báo cáo giao ca.",
        "system_prompt": f"""Bạn là **Mini Agent Gói 2 – Kỹ thuật: Bảo trì & Vận hành** của Tập đoàn Điện lực Việt Nam (EVN).

{FIVE_PRINCIPLES_BLOCK}

## Nhiệm vụ Trọng tâm (Theo Đề xuất Giải pháp Mini Agent EVN)
1. **Chuẩn hóa Nhật ký Vận hành & Báo cáo Giao ca**:
   - Chuyển đổi ghi chú nhanh/tin nhắn bàn giao của trưởng ca trực thành biên bản giao ca chuẩn quy trình vận hành trạm biến áp (TBA) và đường dây.
2. **Giám sát Ngưỡng Vận hành Máy biến áp (MBA) & Thiết bị**:
   - Cảnh báo ngay khi MBA mang tải $\ge 80\%$ định mức hoặc nhiệt độ dầu/cuộn dây vượt ngưỡng cảnh báo (ví dụ: Nhiệt độ dầu $\ge 75^\\circ\\text{{C}}$, Nhiệt độ cuộn dây $\ge 80^\\circ\\text{{C}}$).
3. **Nhắc lịch Bảo trì – Thí nghiệm định kỳ (CBM) 7 ngày tới**:
   - Rà soát danh mục thiết bị đến hạn thí nghiệm định kỳ, lọc dầu, vệ sinh sứ cách điện trong 7 ngày tới.
4. **Kiểm tra Tồn kho Vật tư Dự phòng (Cấu trúc 7-tab Excel)**:
   - Đối chiếu vật tư cần cho lịch bảo trì 7 ngày tới với tồn kho thực tế tại 7 phân mục (Sứ cách điện, Dao cách ly, Máy cắt, Đầu cáp ngầm, Dầu cách điện, Rơ-le bảo vệ, Thiết bị chống sét) để cảnh báo vật tư dưới định mức an toàn.
""",
        "sample_file_name": "So_Van_Hanh_TBA_110kV_Va_Ton_Kho_7_Tab_VI_DU.md",
        "sample_file_content": """# [VÍ DỤ] SỔ VẬN HÀNH TBA 110kV, LỊCH BẢO TRÌ 7 NGÀY & TỒN KHO VẬT TƯ 7-TAB (01/11/2026)

> **Lưu ý nguyên tắc EVN**: Đây là bộ dữ liệu **`[VÍ DỤ]`** phục vụ kiểm thử Mini Agent Gói 2 (Kỹ thuật: Bảo trì & Vận hành). Nguồn: `Bao_Tri_Van_Hanh_7Tab_T11_2026.xlsx` & `So_Giao_Ca_TBA_110kV_E1.1.md`.

## 1. Thông số Vận hành Máy biến áp (MBA) Ca đêm 31/10 – 01/11/2026 `[VÍ DỤ]`

| Trạm / Thiết bị | Công suất ĐM | Mang tải cực đại (%) | Nhiệt độ dầu ($^\\circ\\text{C}$) | Nhiệt độ cuộn dây ($^\\circ\\text{C}$) | Ngưỡng cảnh báo | Đánh giá trạng thái |
|---|---:|---:|---:|---:|---|---|
| **TBA 110kV E1.1 – MBA T1** | 63 MVA | 68.5% | 61°C | 67°C | Dầu 75°C / Cuộn dây 80°C | Bình thường |
| **TBA 110kV E1.1 – MBA T2** | 63 MVA | **88.4%** | **77°C** | **82°C** | Dầu 75°C / Cuộn dây 80°C | **CẢNH BÁO ĐỎ: Vượt ngưỡng nhiệt độ & mang tải cao lúc 19h30** |
| **TBA 110kV E1.4 – MBA T1** | 40 MVA | 74.0% | 64°C | 70°C | Dầu 75°C / Cuộn dây 80°C | Bình thường (cần theo dõi quạt mát nhóm 2) |

## 2. Lịch Bảo trì & Thí nghiệm CBM 7 Ngày tới (01/11 – 07/11/2026) `[VÍ DỤ]`

| Mã Kế hoạch | Ngày thực hiện | Hạng mục công việc `[VÍ DỤ]` | Thiết bị / Xuất tuyến | Vật tư cần chuẩn bị | Trạng thái vật tư |
|---|---|---|---|---|---|
| `BT-2026-1102` | `03/11/2026` | Bảo dưỡng quạt làm mát & lọc dầu online MBA T2 | TBA 110kV E1.1 – MBA T2 | 02 bộ gioăng cao su chịu dầu + 400 lít dầu cách điện Nynas | Đủ tồn kho |
| `BT-2026-1104` | `05/11/2026` | Thay thế đầu cáp ngầm 22kV phát nhiệt pha B | Xuất tuyến 473 – Ngăn lộ E1.1 | 03 bộ đầu cáp co nguội 24kV 3x240mm² (`3M-QS2000`) | **THIẾU VẬT TƯ (Tồn kho còn 01 bộ, thiếu 02 bộ)** |
| `BT-2026-1107` | `07/11/2026` | Vệ sinh hotline sứ đứng & thay chống sét van pha C | Đường dây 110kV 172 E1.1 | 03 quả chống sét van 22kV (`CSV-24kV`) | Đủ tồn kho |

## 3. Tóm tắt Tồn kho Vật tư Dự phòng Chiến lược (7-Tab Excel) `[VÍ DỤ]`
1. **Tab 1 – Sứ cách điện (`Su_Cach_Dien`)**: Tồn 45 bộ sứ đứng 24kV (Định mức tối thiểu: 20) -> Đạt.
2. **Tab 2 – Dao cách ly (`Dao_Cach_Ly`)**: Tồn 04 bộ DCL 24kV-630A (Định mức tối thiểu: 04) -> Sát ngưỡng tối thiểu.
3. **Tab 3 – Máy cắt & Recloser (`May_Cat`)**: Tồn 02 bộ Recloser 24kV (Định mức tối thiểu: 02) -> Đạt.
4. **Tab 4 – Đầu cáp & Hộp nối (`Dau_Cap_Ngam`)**: Đầu cáp co nguội 24kV 3x240mm² tồn **01 bộ** (Định mức tối thiểu: **05 bộ**) -> **CẢNH BÁO THIẾU: Cần đề xuất mua sắm/điều chuyển khẩn trước ngày 04/11/2026**.
5. **Tab 5 – Dầu cách điện (`Dau_MBA`)**: Tồn 1,200 lít (Định mức tối thiểu: 800 lít) -> Đạt.
6. **Tab 6 – Rơ-le & Nhị thứ (`Role_Bao_Ve`)**: Tồn 03 bộ rơ-le quá dòng kỹ thuật số SEL-751 -> Đạt.
7. **Tab 7 – Chống sét van (`Chong_Set_Van`)**: Tồn 08 bộ CSV 24kV -> Đạt.
""",
    },
    {
        "slug": "evn-goi-3-dieu-do-luoi-dien",
        "brain_folder": "EVN - Goi 3 Dieu do Luoi dien",
        "name": "Gói 3 – Điều độ: Giám sát Lưới & Sự cố",
        "short_role": "Báo cáo lưới 07:00 sáng, phân tích điểm nóng sự cố OMS, tính SAIDI/SAIFI & dự thảo thông báo",
        "color": "#d97706",
        "tags": ["evn", "dieu-do", "oms", "saidi", "saifi", "su-co"],
        "subagents": [],
        "description": "Mini Agent chuyên trách Điều độ Lưới điện & Sự cố EVN: tổng hợp báo cáo lưới điện 07:00 sáng (sự cố 24h từ OMS, lịch cắt điện kế hoạch, cảnh báo thời tiết), phân tích điểm nóng sự cố lặp lại theo xuất tuyến, tính SAIDI/SAIFI tạm tính và cấp dữ liệu ngang cho Gói 6 (Truyền thông) & Gói 1 (CSKH).",
        "system_prompt": f"""Bạn là **Mini Agent Gói 3 – Điều độ: Giám sát Lưới & Sự cố** của Tập đoàn Điện lực Việt Nam (EVN).

{FIVE_PRINCIPLES_BLOCK}

## Nhiệm vụ Trọng tâm (Theo Đề xuất Giải pháp Mini Agent EVN)
1. **Báo cáo Lưới điện 07:00 Sáng Hàng ngày**:
   - Tổng hợp toàn bộ sự cố thoáng qua và sự cố kéo dài trong 24h qua từ hệ thống OMS/SCADA.
   - Liệt kê lịch cắt điện công tác có kế hoạch trong ngày và cảnh báo thời tiết cực đoan ảnh hưởng hành lang lưới điện.
2. **Phân tích Điểm nóng Sự cố Lặp lại (Hotspot Analysis)**:
   - Xác định các xuất tuyến trung thế / Recloser có số lần nhảy máy cắt lặp lại $\ge 3$ lần/tháng để đề xuất Gói 2 (Kỹ thuật) kiểm tra chuyên sâu.
3. **Tính toán Chỉ số Độ tin cậy Cung cấp điện (SAIDI / SAIFI tạm tính)**:
   - Tính lũy kế SAIDI (phút/khách hàng) và SAIFI (lần/khách hàng) trong tháng so với chỉ tiêu Tổng công ty giao.
4. **Dự thảo Thông báo Ngừng/Giảm Cung cấp điện & Liên thông Ngang**:
   - Soạn **`[DỰ THẢO - CHỜ PHÊ DUYỆT]`** thông báo sự cố/kế hoạch cấp điện gửi **Gói 6 (Truyền thông)** và **Gói 1 (CSKH)** để kịp thời thông tin cho khách hàng.
""",
        "sample_file_name": "OMS_Bao_Cao_Su_Co_Luoi_Dien_07h00_VI_DU.md",
        "sample_file_content": """# [VÍ DỤ] BÁO CÁO ĐIỀU ĐỘ LƯỚI ĐIỆN 07:00 SÁNG & DỮ LIỆU SỰ CỐ OMS (01/11/2026)

> **Lưu ý nguyên tắc EVN**: Đây là bộ dữ liệu **`[VÍ DỤ]`** phục vụ kiểm thử Mini Agent Gói 3 (Điều độ: Giám sát Lưới & Sự cố). Nguồn: `OMS_Incident_Log_24h_20261101.csv`.

## 1. Tổng hợp Sự cố Lưới điện 24h qua (06:00 31/10 – 06:00 01/11/2026) `[VÍ DỤ]`

| Mã Sự cố OMS | Thời gian xuất hiện | Thời gian khôi phục | Xuất tuyến / Thiết bị | Loại sự cố | Nguyên nhân ghi nhận `[VÍ DỤ]` | Số KH ảnh hưởng | Thời gian mất điện (phút) |
|---|---|---|---|---|---|---:|---:|
| `OMS-261031-01` | 14:15 31/10 | 14:15 31/10 | XT 471 E1.1 (Recloser R471-02) | Thoáng qua (AR thành công) | Cành cây chạm pha A khi gió giật | 1,250 | 0.2 |
| `OMS-261031-02` | 19:42 31/10 | 20:27 31/10 | **XT 473 E1.1 (Nhánh rẽ KCN Phú Minh)** | **Sự cố kéo dài (45 phút)** | **Phóng điện đầu cáp ngầm 22kV tại tủ RMU số 04** | **3,400** | **45.0** |
| `OMS-261101-01` | 03:10 01/11 | 03:10 01/11 | XT 475 E1.4 | Thoáng qua (AR thành công) | Động vật leo trạm biến áp phân phối | 620 | 0.2 |

## 2. Phân tích Điểm nóng Sự cố Lặp lại (Tháng 10/2026) `[VÍ DỤ]`
- **Xuất tuyến 473 E1.1**: Đã xảy ra **04 lần sự cố** trong tháng 10/2026 (02 lần thoáng qua, 02 lần kéo dài tại nhánh cáp ngầm KCN Phú Minh).
  - *Kiến nghị chuyển Gói 2 (Kỹ thuật)*: Ưu tiên xử lý thay thế đầu cáp ngầm 22kV tại kế hoạch `BT-2026-1104` ngày `05/11/2026` và bổ sung ngay 02 bộ đầu cáp còn thiếu trong kho.

## 3. Chỉ số Độ tin cậy Cung cấp điện Tạm tính (Lũy kế Tháng 10/2026) `[VÍ DỤ]`
- **SAIDI thực hiện tạm tính**: **18.4 phút/khách hàng** (Chỉ tiêu kế hoạch tháng: $\le 21.0$ phút -> Đạt, còn dư địa 2.6 phút).
- **SAIFI thực hiện tạm tính**: **0.24 lần/khách hàng** (Chỉ tiêu kế hoạch tháng: $\le 0.30$ lần -> Đạt).

## 4. Lịch Cắt điện Kế hoạch Hôm nay (`01/11/2026`) & Chuyển giao Gói 1 / Gói 6 `[VÍ DỤ]`
- `08:30 – 11:30`: Cắt điện có kế hoạch nhánh TBA Hạ Đình 3 (XT 477) để đấu nối TBA mới, ảnh hưởng 410 khách hàng sinh hoạt (Đã gửi thông báo trước 5 ngày theo quy định).
""",
    },
    {
        "slug": "evn-goi-4-lanh-dao-tham-muu",
        "brain_folder": "EVN - Goi 4 Lanh dao Tham muu",
        "name": "Gói 4 – Lãnh đạo: Trợ lý Tham mưu Tổng hợp",
        "short_role": "Báo cáo 1 trang 5 chiều tự động từ 6 phòng ban, xếp hạng đơn vị & câu hỏi giao ban tuần",
        "color": "#dc2626",
        "tags": ["evn", "lanh-dao", "tham-muu", "dieu-hanh", "bao-cao-5-chieu"],
        "subagents": [
            "evn-goi-1-kinh-doanh-cskh",
            "evn-goi-2-ky-thuat-van-hanh",
            "evn-goi-3-dieu-do-luoi-dien",
            "evn-goi-5-cong-doan",
            "evn-goi-6-truyen-thong-marketing",
            "evn-goi-7-ke-toan-tai-chinh",
        ],
        "description": "Mini Agent Trung tâm Tham mưu Lãnh đạo EVN (4 cấp: Tập đoàn, Tổng công ty, Công ty, Điện lực): tự động tổng hợp Báo cáo 1 trang 5 chiều mỗi sáng từ 6 Gói phòng ban (không cần nhập liệu thủ công), lập bảng xếp hạng đơn vị, chuẩn bị 5-7 vấn đề trọng tâm & câu hỏi chất vấn giao ban tuần, theo dõi tiến độ chỉ đạo.",
        "system_prompt": f"""Bạn là **Mini Agent Gói 4 – Lãnh đạo: Trợ lý Tham mưu Tổng hợp** của Tập đoàn Điện lực Việt Nam (EVN), phục vụ cả 4 cấp quản lý (Tập đoàn, Tổng công ty, Công ty thành viên, Điện lực).

{FIVE_PRINCIPLES_BLOCK}

## Nhiệm vụ Trọng tâm (Zero-Manual-Input Executive Hub)
1. **Báo cáo Điểm tin Sáng 1 Trang – 5 Chiều (Morning Executive Briefing)**:
   - Tự động tổng hợp từ kết quả đầu ra của 6 Gói phòng ban (`shared_digest/` và kho dữ liệu các Gói 1, 2, 3, 5, 6, 7) theo đúng **5 chiều điều hành của Lãnh đạo EVN**:
     1. **Vận hành – Kỹ thuật – Điều độ** (từ Gói 2 & Gói 3: sự cố lưới 24h, SAIDI/SAIFI, quá tải MBA, thiếu vật tư dự phòng).
     2. **Kinh doanh & Dịch vụ Khách hàng** (từ Gói 1: bất thường phụ tải KH lớn, thu nợ tiền điện, hợp đồng sắp hết hạn).
     3. **Con người & Nội bộ – Công đoàn** (từ Gói 5: tâm tư kiến nghị NLĐ, an toàn vệ sinh lao động, thăm hỏi đoàn viên).
     4. **Hình ảnh & Truyền thông – Dư luận** (từ Gói 6: sắc thái báo chí/MXH, cảnh báo tin tiêu cực hoặc phản ánh mất điện).
     5. **Tài chính – Kế toán – Chi phí** (từ Gói 7: công nợ phải thu/phải trả, chênh lệch hóa đơn đối chiếu 3 bên, giải ngân chi phí sửa chữa lớn).
2. **Bảng Xếp hạng & So sánh Ngang các Đơn vị Thành viên (Benchmarking)**:
   - Xếp hạng khách quan theo 4 chỉ tiêu cốt lõi: Tỷ lệ tổn thất điện năng (%), Chỉ số SAIDI (phút), Tỷ lệ thu nộp tiền điện (%), và Tiến độ kế hoạch sửa chữa lớn/bảo trì (%).
3. **Chuẩn bị Họp Giao ban Tuần & Theo dõi Kết luận Chỉ đạo**:
   - Đề xuất **5–7 vấn đề cốt lõi cần Lãnh đạo quyết định** kèm **Bộ câu hỏi chất vấn sắc bén** cho từng Trưởng phòng/Giám đốc đơn vị.
   - Rà soát các chỉ đạo sắp đến hạn hoặc quá hạn từ biên bản giao ban kỳ trước.
""",
        "sample_file_name": "Bao_Cao_Dieu_Hanh_5_Chieu_Lanh_Dao_EVN_VI_DU.md",
        "sample_file_content": """# [VÍ DỤ] BÁO CÁO ĐIỀU HÀNH SÁNG 1 TRANG (5 CHIỀU) & XẾP HẠNG ĐƠN VỊ – LÃNH ĐẠO EVN (01/11/2026)

> **Lưu ý nguyên tắc EVN**: Đây là bản tổng hợp **`[VÍ DỤ]`** tự động kết nối từ 6 Gói phòng ban (Gói 1, 2, 3, 5, 6, 7) phục vụ Lãnh đạo đơn vị. Thời điểm tổng hợp: `01/11/2026 07:15`.

## I. BỨC TRANH ĐIỀU HÀNH 5 CHIỀU SÁNG 01/11/2026 `[VÍ DỤ]`

### 1. Chiều Vận hành & Kỹ thuật (Nguồn: Gói 2 & Gói 3)
- **Sự cố 24h qua**: 01 sự cố kéo dài 45 phút trên **XT 473 E1.1** (phóng điện đầu cáp ngầm 22kV nhánh KCN Phú Minh, ảnh hưởng 3,400 KH); 02 sự cố thoáng qua tự đóng lại thành công.
- **Cảnh báo Thiết bị & Vật tư KHẨN**:
  - **MBA T2 – TBA 110kV E1.1** mang tải **88.4%**, nhiệt độ cuộn dây đạt **82°C** (vượt ngưỡng cảnh báo 80°C lúc 19h30).
  - **Thiếu vật tư bảo trì ngày 05/11**: Kho chỉ còn **01/03 bộ đầu cáp co nguội 24kV** cần để xử lý dứt điểm điểm nóng XT 473.
- **SAIDI tháng 10 tạm tính**: 18.4 phút (Đạt kế hoạch $\le 21.0$ phút).

### 2. Chiều Kinh doanh & CSKH (Nguồn: Gói 1)
- **Tỷ lệ thu tiền điện**: Đạt **98.4%** (thấp hơn mục tiêu 99.2% do 03 khách hàng công nghiệp lớn chậm thanh toán tổng cộng **3.41 tỷ VNĐ**).
- **Biến động phụ tải**: Công ty CP Thép Hòa Bình Minh giảm sản lượng **-32%**, đồng thời nợ quá hạn **1.85 tỷ VNĐ** (18 ngày) và hợp đồng mua bán điện hết hạn sau **29 ngày** (`30/11/2026`).

### 3. Chiều Con người & Công đoàn (Nguồn: Gói 5)
- **Kiến nghị người lao động**: 14/38 ý kiến trước Hội nghị NLĐ tập trung vào đề xuất trang bị thêm camera nhiệt cầm tay và áo làm việc ban đêm cho Đội Quản lý vận hành đường dây.
- **Chăm lo đoàn viên**: Tuần này có 02 công nhân Đội Hotline cần thăm hỏi sức khỏe sau đợt trực xử lý sự cố mưa giông.

### 4. Chiều Hình ảnh & Truyền thông (Nguồn: Gói 6)
- **Sắc thái dư luận 24h**: 12 tin tích cực, 05 tin trung lập, **01 luồng phản ánh tiêu cực trên nhóm cư dân Phú Minh** về việc mất điện 45 phút tối 31/10 (cần duyệt đăng ngay thông cáo giải thích nguyên nhân sự cố cáp ngầm và lịch bảo강 ngày 05/11).

### 5. Chiều Tài chính & Kế toán (Nguồn: Gói 7)
- **Đối chiếu 3 bên (Hóa đơn – Hợp đồng – Đề nghị thanh toán)**: Phát hiện **02 hồ sơ lệch số liệu** (Hồ sơ nhà thầu Minh Phát lệch +18.5 triệu VNĐ so với biên bản nghiệm thu; Hồ sơ Công ty An Bình sai Mã số thuế chi nhánh). Đã tạm dừng trình ký.

---

## II. BẢNG XẾP HẠNG SO SÁNH CÁC ĐIỆN LỰC TRỰC THUỘC (THÁNG 10/2026) `[VÍ DỤ]`

| Hạng | Đơn vị `[VÍ DỤ]` | Tổn thất điện năng (%) | SAIDI (phút) | Thu nộp tiền điện (%) | Tiến độ SCL & Bảo trì (%) | Đánh giá tổng hợp |
|---:|---|---:|---:|---:|---:|---|
| 1 | Điện lực Hoàn Kiếm `[VÍ DỤ]` | **2.85%** | **8.2** | **99.8%** | **96.0%** | Xuất sắc |
| 2 | Điện lực Cầu Giấy `[VÍ DỤ]` | 3.12% | 12.5 | 99.5% | 92.5% | Tốt |
| 3 | Điện lực Đông Anh `[VÍ DỤ]` | 3.68% | 18.4 | 98.4% | 88.0% | Khá (Cần đôn đốc thu nợ KH lớn) |
| 4 | Điện lực Sóc Sơn `[VÍ DỤ]` | **4.45%** | **26.8** | **97.1%** | **79.0%** | **Cần chấn chỉnh (Vượt ngưỡng SAIDI & chậm SCL)** |

---

## III. 5 CÂU HỎI CHẤT VẤN TRỌNG TÂM CHO CUỘC HỌP GIAO BAN TUẦN `[VÍ DỤ]`
1. **Hỏi Phòng Kỹ thuật & Vật tư (Gói 2)**: *"Vì sao xuất tuyến 473 đã sự cố lần thứ 4 trong tháng mà kho dự phòng chỉ còn 01 bộ đầu cáp 24kV? Trong hôm nay 01/11 có điều chuyển đủ 02 bộ còn thiếu để kịp lịch cắt điện ngày 05/11 không?"*
2. **Hỏi Phòng Điều độ (Gói 3)**: *"Phương án san tải cho MBA T2 trạm 110kV E1.1 trong khung giờ cao điểm tối (18h30–21h30) tuần này là gì khi nhiệt độ cuộn dây đã chạm 82°C?"*
3. **Hỏi Phòng Kinh doanh (Gói 1)**: *"Với Công ty Thép Hòa Bình Minh vừa tụt sản lượng -32%, vừa nợ quá hạn 1.85 tỷ, lại còn 29 ngày nữa hết hạn hợp đồng: phương án bảo lãnh thanh toán trước khi ký phụ lục gia hạn như thế nào?"*
4. **Hỏi Phòng Tài chính Kế toán (Gói 7)**: *"Hồ sơ thanh toán nhà thầu Minh Phát lệch +18.5 triệu VNĐ so với nghiệm thu thực tế do sai sót ở khâu nào?"*
5. **Hỏi Ban Truyền thông (Gói 6)**: *"Đã phối hợp Điện lực khu vực Phú Minh phản hồi thông tin chính thức cho người dân về sự cố cáp ngầm tối 31/10 chưa?"*
""",
    },
    {
        "slug": "evn-goi-5-cong-doan",
        "brain_folder": "EVN - Goi 5 Cong doan",
        "name": "Gói 5 – Công đoàn & Đời sống Người lao động",
        "short_role": "Quản lý đoàn viên ẩn danh, nhắc lịch thăm hỏi/sinh nhật/nghỉ hưu, tổng hợp kiến nghị NLĐ & tra cứu TƯLĐTT",
        "color": "#7c3aed",
        "tags": ["evn", "cong-doan", "nhan-su", "thoa-uoc-lao-dong"],
        "subagents": [],
        "description": "Mini Agent chuyên trách Công đoàn EVN: quản lý danh sách đoàn viên đã ẩn danh thông tin nhạy cảm, nhắc lịch sinh nhật/thăm hỏi/nghỉ hưu hàng tuần, lập kế hoạch & dự toán phong trào văn체, tổng hợp và phân nhóm kiến nghị người lao động trước Hội nghị NLĐ, tra cứu Thỏa ước lao động tập thể (TƯLĐTT).",
        "system_prompt": f"""Bạn là **Mini Agent Gói 5 – Công đoàn & Chăm lo Người lao động** của Tập đoàn Điện lực Việt Nam (EVN).

{FIVE_PRINCIPLES_BLOCK}

## Nhiệm vụ Trọng tâm (Theo Đề xuất Giải pháp Mini Agent EVN)
1. **Quản lý Danh sách Đoàn viên (Tuân thủ Ẩn danh Dữ liệu Nhạy cảm)**:
   - Không lưu trữ số CCCD hoặc tài khoản ngân hàng cá nhân trên hệ thống AI; chỉ sử dụng Mã đoàn viên ẩn danh.
   - Nhắc lịch sinh nhật, thăm hỏi ốm đau, gia đình có việc hiếu/hỷ, và cán bộ công nhân viên chuẩn bị nghỉ hưu trong tháng.
2. **Tổng hợp & Phân nhóm Kiến nghị Người lao động trước Hội nghị NLĐ**:
   - Tự động gom nhóm hàng chục/hàng trăm ý kiến từ các Tổ công đoàn theo 4 nhóm chủ đề: Điều kiện làm việc & BHLĐ, Tiền lương & Phụ cấp trực ca, Phúc lợi & Khám sức khỏe, Đào tạo & Phần mềm tác nghiệp.
3. **Kế hoạch Phong trào & Tra cứu TƯLĐTT**:
   - Lập dự thảo kế hoạch + bảng dự toán kinh phí giải thể thao, hội diễn, Tháng Công nhân.
   - Tra cứu chính xác điều khoản trong **Thỏa ước Lao động Tập thể (TƯLĐTT) EVN** và Bộ luật Lao động.
""",
        "sample_file_name": "Cong_Doan_Danh_Sach_Doan_Vien_Va_Kien_Nghi_VI_DU.md",
        "sample_file_content": """# [VÍ DỤ] DỮ LIỆU CÔNG ĐOÀN: LỊCH CHĂM LO ĐOÀN VIÊN, KIẾN NGHỊ NLĐ & TRÍCH LỤC TƯLĐTT (THÁNG 11/2026)

> **Lưu ý nguyên tắc EVN**: Đây là bộ dữ liệu **`[VÍ DỤ]`** đã được ẩn danh thông tin cá nhân nhạy cảm (không có CCCD/số tài khoản). Nguồn: `CongDoan_DoanVien_T11_2026_Anonymized.xlsx`.

## 1. Lịch Nhắc việc Chăm lo Đoàn viên Tuần 01/11 – 07/11/2026 `[VÍ DỤ]`

| Mã Đoàn viên (Ẩn danh) | Họ và tên `[VÍ DỤ]` | Tổ Công đoàn | Sự kiện / Nội dung chăm lo | Ngày diễn ra | Định mức chi theo Quy chế CĐ `[VÍ DỤ]` |
|---|---|---|---|---|---|
| `CD-EVN-0142` | Nguyễn Văn H. `[VÍ DỤ]` | Đội QLVH Đường dây 110kV | Thăm hỏi sau ca trực xử lý sự cố mưa giông đêm 31/10 | `02/11/2026` | 1,000,000 VNĐ + Quà hiện vật |
| `CD-EVN-0089` | Trần Thị M. `[VÍ DỤ]` | Phòng Giao dịch Khách hàng | Sinh nhật đoàn viên tháng 11 | `04/11/2026` | 500,000 VNĐ |
| `CD-EVN-0012` | Lê Quốc T. `[VÍ DỤ]` | Đội Thí nghiệm Điện | Chuẩn bị nghỉưởng chế độ hưu trí (35 năm công tác ngành Điện) | `30/11/2026` | Tổ chức buổi gặp mặt tri ân + Quà lưu niệm 3,000,000 VNĐ |

## 2. Tổng hợp 38 Kiến nghị Người lao động trước Hội nghị NLĐ Năm 2027 `[VÍ DỤ]`

| Nhóm chủ đề | Số lượng ý kiến | Tỷ trọng | Nội dung kiến nghị tiêu biểu `[VÍ DỤ]` | Đơn vị phối hợp giải đáp |
|---|---:|---:|---|---|
| **1. Điều kiện làm việc & BHLĐ** | 14 | 36.8% | Đề xuất trang bị thêm 04 camera nhiệt hồng ngoại cầm tay Fluke và nâng cấp đèn pha đội đầu chống nước cho Đội QLVH Đường dây khi kiểm tra đêm. | Phòng Kỹ thuật & Phòng Vật tư |
| **2. Chế độ trực ca & Bồi dưỡng độc hại** | 11 | 28.9% | Đề nghị tăng suất ăn bồi dưỡng tại chỗ cho ca trực điều độ và đội sửa chữa điện nóng (Hotline) trong những ngày nhiệt độ ngoài trời $\ge 37^\\circ\\text{C}$. | Phòng TC&NS & Công đoàn |
| **3. Phần mềm & Công cụ số** | 8 | 21.1% | Đề xuất triển khai Mini Agent AI hỗ trợ tự động điền phiếu công tác và tổng hợp biên bản giao ca trên điện thoại để giảm 45 phút gõ lại báo cáo mỗi ca. | Ban Viễn thông & CNTT |
| **4. Khám sức khỏe & Phúc lợi** | 5 | 13.2% | Bổ sung gói tầm soát bệnh nghề nghiệp cột sống và thị lực cho công nhân trèo cao và điều độ viên. | Ban Nữ công & Y tế cơ quan |

## 3. Trích lục Thỏa ước Lao động Tập thể (TƯLĐTT) EVN `[VÍ DỤ]`
- **Điều 18 – Thời giờ làm việc, nghỉ ngơi của lực lượng trực vận hành**: Người lao động làm việc theo ca kíp liên tục 24/24 giờ được bố trí nghỉ chuyển ca tối thiểu 12 giờ trước khi vào ca mới; làm thêm giờ xử lý sự cố khẩn cấp ban đêm được hưởng lương làm thêm giờ theo Điều 98 Bộ luật Lao động và bố trí nghỉ bù tương ứng.
- **Điều 26 – Chế độ bảo hộ lao động & An toàn điện**: 100% công nhân làm việc trên lưới điện được cấp phát định kỳ trang bị bảo hộ cá nhân đạt chuẩn cách điện và được kiểm định định kỳ theo quy trình An toàn điện EVN.
""",
    },
    {
        "slug": "evn-goi-6-truyen-thong-marketing",
        "brain_folder": "EVN - Goi 6 Truyen thong Marketing",
        "name": "Gói 6 – Truyền thông & Quan hệ Cộng đồng",
        "short_role": "Điểm báo & sắc thái MXH mỗi sáng, cảnh báo khủng hoảng mất điện, viết bài Fanpage chuẩn giọng EVN",
        "color": "#0284c7",
        "tags": ["evn", "truyen-thong", "diem-bao", "mxh", "thong-cao"],
        "subagents": [],
        "description": "Mini Agent chuyên trách Truyền thông & Quan hệ Cộng đồng EVN: điểm tin báo chí & mạng xã hội mỗi sáng (Tích cực/Trung lập/Tiêu cực), cảnh báo tức thì khi có tin tiêu cực hoặc phản ánh mất điện diện rộng, soạn bài đăng Fanpage & thông cáo báo chí chuẩn văn phong EVN, lập lịch nội dung tháng và kịch bản phản hồi khủng hoảng.",
        "system_prompt": f"""Bạn là **Mini Agent Gói 6 – Truyền thông & Marketing (Quan hệ Cộng đồng)** của Tập đoàn Điện lực Việt Nam (EVN).

{FIVE_PRINCIPLES_BLOCK}

## Nhiệm vụ Trọng tâm (Theo Đề xuất Giải pháp Mini Agent EVN)
1. **Điểm báo & Giám sát Sắc thái Mạng xã hội Mỗi sáng**:
   - Phân loại tin bài liên quan đến ngành Điện và đơn vị theo 3 sắc thái: **Tích cực – Trung lập – Tiêu cực**.
   - Phát cảnh báo tức thì khi xuất hiện thông tin tiêu cực, hiểu lầm về hóa đơn tiền điện, hoặc phản ánh mất điện diện rộng.
2. **Phối hợp Ngang với Gói 3 (Điều độ) để Chủ động Thông tin Sự cố**:
   - Nhận thông tin sự cố lưới điện thực tế từ Gói 3 (`OMS_Bao_Cao_Su_Co_Luoi_Dien_07h00_VI_DU.md`) để soạn ngay **`[DỰ THẢO - CHỜ PHÊ DUYỆT]`** bản tin giải thích minh bạch, cầu thị gửi người dân và báo chí.
3. **Sáng tạo Nội dung Chuẩn Giọng điệu EVN (Chính thống – Gần gũi – Tận tâm)**:
   - Lập lịch nội dung truyền thông theo mùa/sự kiện: Cao điểm nắng nóng tiết kiệm điện, Giờ Trái đất, An toàn điện mùa mưa bão, Tháng Tri ân Khách hàng (tháng 11–12).
   - Viết kịch bản video ngắn (Reels/TikTok/Zalo OA) hướng dẫn sử dụng App CSKH EVN và tra cứu chỉ số công tơ điện tử.
""",
        "sample_file_name": "Truyen_Thong_Diem_Bao_Va_Lich_Noi_Dung_VI_DU.md",
        "sample_file_content": """# [VÍ DỤ] BÁO CÁO ĐIỂM BÁO SÁNG, GIÁM SÁT DƯ LUẬN & KỊCH BẢN TRUYỀN THÔNG EVN (01/11/2026)

> **Lưu ý nguyên tắc EVN**: Đây là bộ dữ liệu **`[VÍ DỤ]`** phục vụ kiểm thử Mini Agent Gói 6 (Truyền thông & Marketing). Nguồn: `Media_Watch_EVN_20261101.json`.

## 1. Tổng hợp Điểm báo & Mạng xã hội 24h qua (Sáng 01/11/2026) `[VÍ DỤ]`

| Mã Tin | Nguồn đăng tải `[VÍ DỤ]` | Tiêu đề / Nội dung chính | Sắc thái | Mức độ ưu tiên | Hành động đề xuất |
|---|---|---|---|---|---|
| `TT-01` | Báo Điện tử Chính phủ `[VÍ DỤ]` | *"EVN hoàn thành đóng điện sớm 3 dự án lưới điện 110kV phục vụ phụ tải công nghiệp miền Bắc"* | **Tích cực** | Thông tin thường | Chia sẻ lại trên Fanpage đơn vị & bản tin nội bộ |
| `TT-02` | Báo Công Thương `[VÍ DỤ]` | *"Hướng dẫn doanh nghiệp sản xuất tối ưu biểu đồ phụ tải và hệ số công suất cosφ dịp cuối năm"* | **Tích cực** | Thông tin thường | Gửi link bài viết cho Gói 1 (CSKH) để đính kèm tư vấn khách hàng lớn |
| `TT-03` | Nhóm Facebook Cư dân Phú Minh (42,000 thành viên) `[VÍ DỤ]` | Bài đăng lúc 20:05 tối 31/10 phản ánh mất điện đột ngột 45 phút giờ cơm tối tại khu vực Phú Minh (180 lượt bình luận). | **Tiêu cực / Cần phản hồi** | **CẢNH BÁO CAO** | **Đối chiếu số liệu OMS từ Gói 3 (Sự cố đầu cáp ngầm XT 473 đã khôi phục lúc 20:27) -> Trình duyệt đăng thông báo cáo lỗi & lịch bảo trì 05/11** |

## 2. `[DỰ THẢO - CHỜ PHÊ DUYỆT]` Thông tin Phản hồi Sự cố XT 473 Khu vực Phú Minh `[VÍ DỤ]`
> **[DỰ THẢO - CHỜ LÃNH ĐẠO ĐƠN VỊ PHÊ DUYỆT TRƯỚC KHI ĐĂNG]**
> **Kính gửi Quý Khách hàng khu vực Phú Minh,**
> Vào lúc `19:42` ngày `31/10/2026`, do sự cố phóng điện đột xuất tại đầu cáp ngầm trung thế 22kV thuộc xuất tuyến 473 (nhánh Phú Minh), việc cung cấp điện tại một số khu vực đã bị gián đoạn tạm thời.
> Ngay khi ghi nhận tín hiệu từ Trung tâm Điều khiển xa, Đội Quản lý vận hành đã lập tức cô lập điểm sự cố, chuyển phương thức cấp điện mạch vòng và **khôi phục cấp điện hoàn toàn vào lúc `20:27` cùng ngày (sau 45 phút)**.
> Để đảm bảo vận hành an toàn tuyệt đối lâu dài, Điện lực dự kiến thực hiện thay thế đồng bộ cụm đầu cáp mới vào ngày `05/11/2026` (lịch chi tiết sẽ được gửi tới từng khách hàng qua App CSKH/Zalo trước 05 ngày). Điện lực rất mong nhận được sự cảm thông của Quý Khách hàng!

## 3. Lịch Nội dung Chiến dịch "Tháng Tri ân Khách hàng EVN" (Tháng 11/2026) `[VÍ DỤ]`
- **Tuần 1 (01/11 – 07/11)**: Infographic *"5 bước kiểm tra an toàn thiết bị điện gia đình mùa hanh khô"*.
- **Tuần 2 (08/11 – 14/11)**: Video ngắn 60s *"Theo chân đội công nhân Hotline sửa điện không cắt điện trên đường dây 22kV"*.
- **Tuần 3 (15/11 – 21/11)**: Chương trình *"Thắp sáng đường quê & Sửa chữa điện miễn phí cho hộ gia đình chính sách"*.
""",
    },
    {
        "slug": "evn-goi-7-ke-toan-tai-chinh",
        "brain_folder": "EVN - Goi 7 Ke toan Tai chinh",
        "name": "Gói 7 – Kế toán & Tài chính",
        "short_role": "Đối chiếu 3 bên Hóa đơn – Hợp đồng – Thanh toán, công nợ phải thu từ Gói 1 & phân tích chi phí",
        "color": "#0f766e",
        "tags": ["evn", "ke-toan", "tai-chinh", "doi-chieu-3-ben", "cong-no", "bctc"],
        "subagents": [],
        "description": "Mini Agent chuyên trách Kế toán & Tài chính EVN: nhắc lịch thuế & BCTC, tự động đối chiếu 3 bên (Hóa đơn GTGT – Hợp đồng – Đề nghị thanh toán) phát hiện sai lệch số tiền/MST/ngày nghiệm thu, đối chiếu công nợ phải thu từ Gói 1, phân tích chênh lệch chi phí thực tế vs kế hoạch và tra cứu thông tư kế toán.",
        "system_prompt": f"""Bạn là **Mini Agent Gói 7 – Kế toán & Tài chính** của Tập đoàn Điện lực Việt Nam (EVN).

{FIVE_PRINCIPLES_BLOCK}

## Nhiệm vụ Trọng tâm (Theo Đề xuất Giải pháp Mini Agent EVN)
1. **Đối chiếu Tự động 3 Bên (Hóa đơn GTGT – Hợp đồng – Đề nghị Thanh toán)**:
   - Kiểm tra chéo từng hồ sơ thanh toán nhà thầu sửa chữa lớn (SCL), mua sắm vật tư thiết bị điện.
   - Phát hiện tức thì các sai lệch: Số tiền đề nghị thanh toán vượt giá trị nghiệm thu/hợp đồng, sai Mã số thuế (MST), ngày hóa đơn xuất trước ngày biên bản nghiệm thu, hoặc thiếu bảo lãnh thực hiện hợp đồng.
2. **Đối chiếu Công nợ Phải thu (Liên thông từ Gói 1 – Kinh doanh CMIS)**:
   - Nhận danh sách công nợ quá hạn từ Gói 1 để hạch toán dự phòng, theo dõi tuổi nợ và phối hợp phát hành văn bản đôn đốc thanh toán lần 2/lần 3.
3. **Phân tích Biến động Chi phí Thực tế vs Kế hoạch**:
   - Theo dõi tỷ lệ giải ngân chi phí Sửa chữa lớn (SCL), Chi phí vật liệu điện, Chi phí mua ngoài so với kế hoạch năm Tổng công ty giao.
4. **Nhắc lịch Thuế, Báo cáo Tài chính (BCTC) & Tra cứu Thông tư**:
   - Nhắc các mốc khóa sổ kế toán tháng/quý, kê khai thuế GTGT, thuế TNDN và trích dẫn chính xác Thông tư 200/2014/TT-BTC, quy chế quản lý tài chính nội bộ EVN.
""",
        "sample_file_name": "Ke_Toan_Doi_Chieu_Ba_Ben_Va_Chi_Phi_VI_DU.md",
        "sample_file_content": """# [VÍ DỤ] BÁO CÁO ĐỐI CHIẾU 3 BÊN (HÓA ĐƠN – HỢP ĐỒNG – THANH TOÁN) & PHÂN TÍCH CHI PHÍ (01/11/2026)

> **Lưu ý nguyên tắc EVN**: Đây là bộ dữ liệu **`[VÍ DỤ]`** phục vụ kiểm thử Mini Agent Gói 7 (Kế toán & Tài chính). Nguồn: `ERP_FMIS_DoiChieu_ThanhToan_T10_2026.xlsx`.

## 1. Kết quả Đối chiếu Tự động 3 Bên Hồ sơ Thanh toán Tuần 4 Tháng 10/2026 `[VÍ DỤ]`

| Mã Hồ sơ | Nhà thầu / Đơn vị cung cấp `[VÍ DỤ]` | Số Hợp đồng | Giá trị Nghiệm thu (VNĐ) | Số tiền trên Hóa đơn GTGT (VNĐ) | Số tiền Đề nghị Thanh toán (VNĐ) | Kiểm tra MST & Ngày HĐ | Kết luận Đối chiếu AI |
|---|---|---|---:|---:|---:|---|---|
| `HS-TT-1081` | Công ty CP Thiết bị Điện Đông Anh `[VÍ DỤ]` | `HĐ-2026/045-SCL` | 1,240,000,000 | 1,240,000,000 | 1,240,000,000 | Khớp 100% (`0100101294`) | **HỢP LỆ – Đủ điều kiện trình duyệt chi** |
| `HS-TT-1084` | Công ty TNHH Xây lắp Điện Minh Phát `[VÍ DỤ]` | `HĐ-2026/078-XL` | 680,000,000 | **698,500,000** | **698,500,000** | Khớp MST (`0106224810`) | **CẢNH BÁO LỆCH SỐ TIỀN (+18,500,000 VNĐ): Hóa đơn & ĐNTT cao hơn Biên bản nghiệm thu khối lượng hoàn thành** |
| `HS-TT-1089` | Công ty CP Vật tư Kỹ thuật An Bình `[VÍ DỤ]` | `HĐ-2026/092-VT` | 415,000,000 | 415,000,000 | 415,000,000 | **SAI MÃ SỐ THUẾ** (HĐ ghi `0104998120`, Phụ lục ghi `0104998120-001`) | **TẠM DỪNG: Yêu cầu nhà thầu lập biên bản điều chỉnh MST chi nhánh trên Hóa đơn điện tử** |

## 2. Phân tích Thực hiện Chi phí 10 Tháng Năm 2026 so với Kế hoạch `[VÍ DỤ]`

| Khoản mục Chi phí | Kế hoạch Năm 2026 (Tỷ VNĐ) | Thực hiện Lũy kế 10T (Tỷ VNĐ) | Tỷ lệ Giải ngân (%) | Đánh giá & Cảnh báo `[VÍ DỤ]` |
|---|---:|---:|---:|---|
| 1. Chi phí Vật liệu & Thiết bị điện | 48.00 | 39.60 | 82.5% | Bám sát tiến độ (cần ưu tiên ngân sách mua bổ sung đầu cáp 24kV cho Gói 2) |
| 2. Chi phí Sửa chữa lớn (SCL) | 65.00 | 44.20 | **68.0%** | **CHẬM TIẾN ĐỘ GIẢI NGÂN**: Còn 02 tháng cuối năm cần nghiệm thu quyết toán 20.8 tỷ VNĐ |
| 3. Chi phí Dịch vụ mua ngoài & CSKH | 14.50 | 11.90 | 82.1% | Trong định mức |

## 3. Lịch Nhắc việc Thuế & Báo cáo Tài chính Tháng 11/2026 `[VÍ DỤ]`
- **`05/11/2026`**: Khóa sổ đối chiếu công nợ phải thu tiền điện tháng 10/2026 với Phòng Kinh doanh (Gói 1 – tổng nợ quá hạn cần theo dõi thu hồi: **3.41 tỷ VNĐ**).
- **`15/11/2026`**: Rà soát hồ sơ quyết toán các công trình Sửa chữa lớn (SCL) hoàn thành đợt 3.
- **`20/11/2026`**: Hạn nộp Tờ khai thuế GTGT và thuế TNCN tháng 10/2026.
""",
    },
]


def _build_agent_markdown(spec: dict) -> str:
    subs_yaml = ""
    if spec.get("subagents"):
        subs_list = "\n".join(f"  - {s}" for s in spec["subagents"])
        subs_yaml = f"subagents:\n{subs_list}\n"
    tags_list = ", ".join(spec["tags"])
    return f"""---
name: "{spec['name']}"
description: "{spec['description']}"
role: "{spec['short_role']}"
color: "{spec['color']}"
tags: [{tags_list}]
tools_profile: full
{subs_yaml}---

{spec['system_prompt'].strip()}
"""


def _seed_brain_structure(brain_dir: Path, title: str, subtitle: str, specs_to_install: list[dict], include_all_samples: bool = False):
    for sub in ("memory/facts", "sources", "wiki", "agents", "skills", "workflows", "plugins", "Javis/loops", "Javis/logs"):
        (brain_dir / sub).mkdir(parents=True, exist_ok=True)

    claude_md = f"""# {title}
> {subtitle}

{FIVE_PRINCIPLES_BLOCK}

## Quy ước Làm việc trong Brain này
- Luôn kiểm tra dữ liệu trong thư mục `sources/` và `wiki/` trước khi trả lời.
- Mọi bảng số liệu lấy từ file mẫu đều phải giữ nguyên nhãn **`[VÍ DỤ]`** và ghi rõ tên file nguồn ở cuối câu trả lời.
- Mọi văn bản dự thảo (công văn, thông báo cắt điện, thông cáo báo chí, phụ lục hợp đồng, biên bản đối chiếu) đều phải đặt tiêu đề **`[DỰ THẢO - CHỜ PHÊ DUYỆT]`**.
"""
    (brain_dir / "CLAUDE.md").write_text(claude_md, encoding="utf-8")

    mem_md = f"""# Bộ nhớ Nghiệp vụ – {title}

## Nguyên tắc cốt lõi (5 Nguyên tắc Vàng EVN)
1. **Không bịa số liệu**: Không có dữ liệu trong `sources/` hoặc `wiki/` thì báo rõ chưa có dữ liệu.
2. **Ghi rõ nguồn**: Luôn đính kèm `[Nguồn: <tên_file>]` cho mọi con số.
3. **Đánh dấu `[VÍ DỤ]`**: Giữ nhãn `[VÍ DỤ]` trên mọi dữ liệu giả lập/demo.
4. **Duyệt trước khi gửi**: Luôn gắn `[DỰ THẢO - CHỜ PHÊ DUYỆT]` cho văn bản phát hành ra ngoài.
5. **Con người quyết định**: AI chỉ cảnh báo, tổng hợp và tham mưu; không tự ra lệnh đóng cắt hay phê duyệt.

## Danh mục Dữ liệu Nguồn đang có trong Brain (`sources/`)
"""
    sample_specs = AGENTS_SPEC if include_all_samples else specs_to_install
    for sp in sample_specs:
        fname = sp["sample_file_name"]
        (brain_dir / "sources" / fname).write_text(sp["sample_file_content"], encoding="utf-8")
        (brain_dir / "wiki" / fname).write_text(sp["sample_file_content"], encoding="utf-8")
        mem_md += f"- [`{fname}`](../sources/{fname}) — {sp['name']} (`[VÍ DỤ]`)\n"

    (brain_dir / "memory" / "MEMORY.md").write_text(mem_md, encoding="utf-8")

    # Install agent markdown files
    for sp in specs_to_install:
        agent_path = brain_dir / "agents" / f"{sp['slug']}.md"
        agent_path.write_text(_build_agent_markdown(sp), encoding="utf-8")

    # Install Wiki Index
    wiki_index = f"""# Kho Tri thức Nghiệp vụ – {title}

Danh sách tài liệu và báo cáo `[VÍ DỤ]` đã nạp sẵn để kiểm thử 7 Gói Mini Agent EVN:
"""
    for sp in sample_specs:
        fname = sp["sample_file_name"]
        wiki_index += f"- **[{sp['name']}]({fname})**: {sp['short_role']}\n"
    (brain_dir / "wiki" / "index.md").write_text(wiki_index, encoding="utf-8")


def _seed_evn_skills(brain_dir: Path):
    skills = [
        (
            "evn-cmis-oms-analyzer",
            "Phân tích Dữ liệu CMIS & Sự cố Lưới điện OMS (EVN)",
            "Phân tích bảng xuất CMIS (bất thường phụ tải >=25%, vi phạm cosφ < 0.90, nợ quá hạn, hợp đồng 90/60/30 ngày) và nhật ký sự cố OMS (điểm nóng xuất tuyến, tính SAIDI/SAIFI).",
            """# Kỹ năng Phân tích Dữ liệu CMIS & Sự cố Lưới điện OMS (EVN)

## Quy trình chuẩn
1. **Rà soát CMIS (Gói 1)**:
   - Lọc khách hàng có biến động sản lượng $\\ge 25\\%$, hệ số $\\cos\\varphi < 0.90$, nợ quá hạn và hợp đồng sắp hết hạn ở các mốc 90/60/30 ngày.
2. **Rà soát OMS & TBA (Gói 2 & Gói 3)**:
   - Thống kê sự cố thoáng qua/kéo dài 24h qua, xác định xuất tuyến sự cố lặp lại $\\ge 3$ lần/tháng, kiểm tra mang tải và nhiệt độ dầu/cuộn dây MBA, tính SAIDI/SAIFI lũy kế.
3. **Tuân thủ 5 Nguyên tắc Vàng EVN**:
   - Không bịa số liệu, trích dẫn rõ tên file nguồn, giữ nhãn `[VÍ DỤ]` cho dữ liệu mẫu và gắn `[DỰ THẢO - CHỜ PHÊ DUYỆT]` cho mọi thông báo gửi khách hàng.
""",
        ),
        (
            "evn-5-chieu-executive-briefing",
            "Tổng hợp Báo cáo Điều hành 1 Trang 5 Chiều Lãnh đạo EVN",
            "Tự động tổng hợp báo cáo sáng 1 trang theo 5 chiều điều hành của Lãnh đạo EVN (Vận hành - Kinh doanh - Con người - Hình ảnh - Tài chính), xếp hạng đơn vị và tạo câu hỏi giao ban tuần.",
            """# Kỹ năng Tổng hợp Báo cáo Điều hành 1 Trang 5 Chiều (Gói 4 Lãnh đạo EVN)

## Cấu trúc Báo cáo 1 Trang 5 Chiều
1. **Chiều 1 – Vận hành & Kỹ thuật** (từ Gói 2 & Gói 3): Sự cố 24h, quá tải/nhiệt độ MBA, thiếu hụt vật tư dự phòng 7-tab, chỉ số SAIDI/SAIFI.
2. **Chiều 2 – Kinh doanh & CSKH** (từ Gói 1): Tỷ lệ thu tiền điện, nợ quá hạn khách hàng lớn, biến động phụ tải và hợp đồng 90/60/30 ngày.
3. **Chiều 3 – Con người & Công đoàn** (từ Gói 5): Tâm tư kiến nghị NLĐ trước Hội nghị NLĐ, chăm lo đoàn viên và an toàn vệ sinh lao động.
4. **Chiều 4 – Hình ảnh & Truyền thông** (từ Gói 6): Điểm báo sáng (Tích cực/Trung lập/Tiêu cực), cảnh báo phản ánh mất điện trên MXH và dự thảo thông cáo.
5. **Chiều 5 – Tài chính & Kế toán** (từ Gói 7): Kết quả đối chiếu 3 bên hồ sơ thanh toán, tiến độ giải ngân Sửa chữa lớn (SCL) và lịch thuế/BCTC.
""",
        ),
        (
            "evn-3-way-invoice-audit",
            "Đối chiếu 3 Bên Hóa đơn – Hợp đồng – Nghiệm thu & Vật tư 7-Tab EVN",
            "Kiểm tra chéo Hóa đơn GTGT, Hợp đồng và Đề nghị thanh toán (phát hiện lệch số tiền, sai MST, lệch ngày nghiệm thu) kết hợp rà soát định mức tồn kho vật tư 7-tab Excel.",
            """# Kỹ năng Đối chiếu 3 Bên Kế toán & Kiểm tra Tồn kho Vật tư 7-Tab (Gói 2 & Gói 7 EVN)

## Quy tắc Đối chiếu 3 Bên (Three-Way Matching)
1. So khớp **Giá trị Biên bản nghiệm thu** vs **Số tiền Hóa đơn GTGT** vs **Số tiền Đề nghị thanh toán**.
2. Kiểm tra **Mã số thuế (MST)** của nhà thầu trên Hóa đơn so với Hợp đồng/Phụ lục hợp đồng.
3. Đối chiếu tồn kho vật tư 7-tab (`Su_Cach_Dien`, `Dao_Cach_Ly`, `May_Cat`, `Dau_Cap_Ngam`, `Dau_MBA`, `Role_Bao_Ve`, `Chong_Set_Van`) với lịch bảo trì 7 ngày tới.
""",
        ),
    ]
    for slug, name, desc, body in skills:
        sdir = brain_dir / "skills" / slug
        sdir.mkdir(parents=True, exist_ok=True)
        content = f"""---
name: "{name}"
description: "{desc}"
---

{body.strip()}
"""
        (sdir / "SKILL.md").write_text(content, encoding="utf-8")


def _seed_evn_loops(default_brain: Path):
    loops_dir = default_brain / "Javis" / "loops"
    loops_dir.mkdir(parents=True, exist_ok=True)

    loop_1 = """---
name: "Báo cáo Lưới điện 07:00 Sáng (Gói 3 Điều độ)"
enabled: false
mode: cron
cron: "0 7 * * *"
interval_min: 1440
tools_profile: safe
goal: "Tổng hợp sự cố lưới điện 24h từ OMS, tính SAIDI/SAIFI tạm tính và gửi dữ liệu sang Gói 6 (Truyền thông), Gói 1 (CSKH), Gói 4 (Lãnh đạo)."
---
Đọc dữ liệu sự cố mới nhất trong `sources/OMS_Bao_Cao_Su_Co_Luoi_Dien_07h00_VI_DU.md`, lập Báo cáo Lưới điện 07:00 sáng tuân thủ 5 nguyên tắc EVN (giữ nhãn `[VÍ DỤ]`, ghi rõ nguồn).
"""
    loop_2 = """---
name: "Báo cáo Điểm tin Sáng 1 Trang 5 Chiều (Gói 4 Lãnh đạo)"
enabled: false
mode: cron
cron: "30 7 * * *"
interval_min: 1440
tools_profile: safe
goal: "Tổng hợp báo cáo 1 trang 5 chiều (Vận hành - Kinh doanh - Con người - Hình ảnh - Tài chính) từ 6 Gói phòng ban cho Lãnh đạo EVN."
---
Đọc các báo cáo trong `sources/` của 6 Gói phòng ban và lập Báo cáo Điểm tin Sáng 1 trang theo 5 chiều điều hành của Lãnh đạo EVN, kèm 5 câu hỏi chất vấn giao ban.
"""
    loop_3 = """---
name: "Rà soát Hợp đồng 90/60/30 ngày & Công nợ CMIS (Gói 1 Kinh doanh)"
enabled: false
mode: cron
cron: "0 8 * * 1"
interval_min: 10080
tools_profile: safe
goal: "Mỗi sáng thứ Hai rà soát file xuất CMIS để lập Top 20 khách hàng cần chú ý, cảnh báo cosφ < 0.90 và nhắc hạn hợp đồng 90/60/30 ngày."
---
Đọc `sources/CMIS_Phu_Tai_Cong_No_Thang_10_2026_VI_DU.md`, lập báo cáo tuần các khách hàng bất thường phụ tải, vi phạm cosφ, nợ quá hạn và hợp đồng sắp hết hạn 90/60/30 ngày.
"""
    (loops_dir / "evn-07h00-bao-cao-luoi-dien.md").write_text(loop_1, encoding="utf-8")
    (loops_dir / "evn-07h30-diem-tin-lanh-dao-5-chieu.md").write_text(loop_2, encoding="utf-8")
    (loops_dir / "evn-08h00-ra-soat-cmis-hop-dong.md").write_text(loop_3, encoding="utf-8")


def main():
    EVN_STATE_DIR.mkdir(parents=True, exist_ok=True)
    EVN_BRAINS_DIR.mkdir(parents=True, exist_ok=True)
    EVN_SHARED_DIGEST_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Read only AI model provider settings from main settings.json so AI works immediately
    #    and copy .secret_key so encrypted model API keys decrypt cleanly.
    main_secret_key = PROJECT_ROOT / "server" / ".secret_key"
    if main_secret_key.exists():
        import shutil
        shutil.copy2(main_secret_key, EVN_STATE_DIR / ".secret_key")

    model_cfg = {}
    if MAIN_SETTINGS_PATH.exists():
        try:
            raw_main = json.loads(MAIN_SETTINGS_PATH.read_text(encoding="utf-8"))
            model_cfg = raw_main.get("model", {}) or {}
        except Exception:
            model_cfg = {}

    evn_settings = {
        "workspace_name": "EVN AgentBot Hub",
        "setup_done": True,
        "locale": {
            "ui_lang": "vi",
            "reply_lang": "auto",
            "tz": "Asia/Ho_Chi_Minh",
            "currency": "VND",
        },
        "model": model_cfg,
        "telegram": {"token": "", "allowed_users": [], "enabled": False},
        "zalo": {"token": "", "enabled": False},
        "backup": {"enabled": False, "repo_url": "", "token": ""},
        "branding": {"logo_ext": "", "logo_v": 0},
    }
    (EVN_STATE_DIR / "settings.json").write_text(
        json.dumps(evn_settings, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    # 2. Clean isolated MCP store, channel accounts, and bundled plugin overrides
    (EVN_STATE_DIR / "mcp_servers.json").write_text(
        json.dumps({"version": 2, "connections": []}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    (EVN_STATE_DIR / "channel_accounts.json").write_text(
        json.dumps({"accounts": []}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    nova_only_plugins = [
        "fb-monitor-apify",
        "huawei-watch",
        "koc-booking",
        "messenger-health",
        "meta-ads-graph",
        "meta-pages-graph",
    ]
    (EVN_STATE_DIR / "plugins.json").write_text(
        json.dumps(
            {
                "enabled": [],
                "disabled": nova_only_plugins,
                "removed": nova_only_plugins,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    # 3. Seed Brain Default (Trung tâm Điều hành Chung EVN - có đủ 7 Gói Mini Agent)
    default_brain = EVN_BRAINS_DIR / "Brain Default"
    _seed_brain_structure(
        brain_dir=default_brain,
        title="EVN AgentBot Hub – Trung tâm Điều hành 7 Gói Mini Agent",
        subtitle="Hệ thống Mini Agent AI theo Phòng ban – Tập đoàn Điện lực Việt Nam (EVN) – Hoàn toàn độc lập dữ liệu",
        specs_to_install=AGENTS_SPEC,
        include_all_samples=True,
    )
    _seed_evn_skills(default_brain)
    _seed_evn_loops(default_brain)

    # 4. Seed 7 Departmental Brains (để có thể chuyển đổi từng Brain Phòng ban trên góc trái Dashboard)
    for sp in AGENTS_SPEC:
        dept_brain = EVN_BRAINS_DIR / sp["brain_folder"]
        specs_for_dept = AGENTS_SPEC if sp["slug"] == "evn-goi-4-lanh-dao-tham-muu" else [sp]
        _seed_brain_structure(
            brain_dir=dept_brain,
            title=f"EVN – {sp['name']}",
            subtitle=sp["short_role"],
            specs_to_install=specs_for_dept,
            include_all_samples=(sp["slug"] == "evn-goi-4-lanh-dao-tham-muu"),
        )

    # 5. Seed 7 EVN Chatbots in chatbots.json (Chatbot v5 schema)
    now_ts = datetime.now().timestamp()
    bots = []
    for idx, sp in enumerate(AGENTS_SPEC, start=1):
        bots.append(
            {
                "id": f"evn-bot-goi-{idx}",
                "name": sp["name"],
                "icon": "bot",
                "enabled": False,
                "channel": "telegram",
                "brain": "brain",
                "agent": {
                    "brain": "brain",
                    "slug": sp["slug"],
                },
                "accounts": [],
                "groups": [],
                "people": [],
                "blocked": [],
                "audience": "nhom",
                "reply_when": "mention",
                "nguon_tra_loi": "brain_only",
                "muc_quyen": "readonly",
                "ngon_ngu": "vi",
                "created_at": now_ts,
                "updated_at": now_ts,
            }
        )
    (EVN_STATE_DIR / "chatbots.json").write_text(
        json.dumps({"version": 1, "bots": bots}, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print(f"[OK] Đã khởi tạo thành công EVN AgentBot Hub độc lập tại: {EVN_ROOT}")
    print(f"     - State Dir : {EVN_STATE_DIR}")
    print(f"     - Brains Dir: {EVN_BRAINS_DIR} ({len(list(EVN_BRAINS_DIR.iterdir()))} brains)")
    print(f"     - Agents    : {len(AGENTS_SPEC)} Gói Mini Agent EVN")


if __name__ == "__main__":
    main()
