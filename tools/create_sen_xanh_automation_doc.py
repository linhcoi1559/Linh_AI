# -*- coding: utf-8 -*-
"""
Script: create_sen_xanh_automation_doc.py
Tạo tài liệu đề án triển khai Tự động hóa AI (Marketing, Xử lý Lead, Remarketing) cho Sen Xanh Group
và xuất bản trực tiếp lên Google Docs online.
"""

import sys
import os
import json
import urllib.request
import urllib.parse
from pathlib import Path
from datetime import datetime

ROOT_DIR = Path(r"C:/Users/Admin/Desktop/Nova")
sys.path.insert(0, str(ROOT_DIR / "server"))
import google_sheets_manager

def build_html_content() -> str:
    html = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8">
<style>
    body {
        font-family: 'Segoe UI', Arial, sans-serif;
        line-height: 1.6;
        color: #1e293b;
        max-width: 900px;
        margin: 0 auto;
        padding: 20px;
    }
    h1 {
        color: #0f172a;
        font-size: 26pt;
        border-bottom: 3px solid #1e40af;
        padding-bottom: 12px;
        margin-top: 10px;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    h2 {
        color: #1e40af;
        font-size: 18pt;
        margin-top: 28px;
        border-bottom: 1.5px solid #cbd5e1;
        padding-bottom: 6px;
    }
    h3 {
        color: #0369a1;
        font-size: 14pt;
        margin-top: 20px;
    }
    .header-box {
        background-color: #f8fafc;
        border-left: 5px solid #1e40af;
        padding: 16px 20px;
        margin-bottom: 25px;
        border-radius: 4px;
    }
    .header-box p {
        margin: 4px 0;
        font-size: 11pt;
    }
    .highlight-card {
        background-color: #f0fdf4;
        border: 1px solid #bbf7d0;
        border-left: 4px solid #16a34a;
        padding: 14px 18px;
        margin: 16px 0;
        border-radius: 4px;
    }
    .alert-card {
        background-color: #eff6ff;
        border: 1px solid #bfdbfe;
        border-left: 4px solid #2563eb;
        padding: 14px 18px;
        margin: 16px 0;
        border-radius: 4px;
    }
    table {
        width: 100%;
        border-collapse: collapse;
        margin: 20px 0;
        font-size: 10.5pt;
    }
    th {
        background-color: #1e3a8a;
        color: #ffffff;
        font-weight: bold;
        text-align: left;
        padding: 10px 12px;
        border: 1px solid #1e3a8a;
    }
    td {
        padding: 10px 12px;
        border: 1px solid #cbd5e1;
        vertical-align: top;
    }
    tr:nth-child(even) {
        background-color: #f8fafc;
    }
    ul, ol {
        margin: 8px 0;
        padding-left: 24px;
    }
    li {
        margin-bottom: 6px;
    }
    .badge {
        display: inline-block;
        padding: 3px 8px;
        font-size: 9pt;
        font-weight: bold;
        border-radius: 4px;
        background-color: #e0f2fe;
        color: #0369a1;
    }
    .footer-note {
        font-size: 9.5pt;
        color: #64748b;
        margin-top: 40px;
        border-top: 1px solid #e2e8f0;
        padding-top: 15px;
        text-align: center;
    }
</style>
</head>
<body>

<div class="header-box">
    <p><strong>DỰ ÁN:</strong> TỰ ĐỘNG HÓA AI TOÀN DIỆN CHO SEN XANH GROUP (MARKETING - XỬ LÝ LEAD - REMARKETING)</p>
    <p><strong>ĐƠN VỊ TƯ VẤN & TRIỂN KHAI:</strong> NOVA MEDIA (PHÒNG CÔNG NGHỆ & TỰ ĐỘNG HÓA AI)</p>
    <p><strong>ĐẠI DIỆN ĐỐI TÁC:</strong> MR. NGUYỄN VĂN GIANG - SEN XANH EVENT & TRAVEL</p>
    <p><strong>CHỦ TRÌ DỰ ÁN (NOVA MEDIA):</strong> LÊ PHAN ANH (VINCENT) - TRƯỞNG PHÒNG CÔNG NGHỆ AI</p>
    <p><strong>THỜI GIAN LẬP KẾ HOẠCH:</strong> 16/11/2026</p>
</div>

<h1>ĐỀ ÁN TRIỂN KHAI GIẢI PHÁP TỰ ĐỘNG HÓA AI TOÀN DIỆN</h1>
<p><em>Ứng dụng AI tối đa vào 3 trụ cột: Marketing Đa Kênh - Xử Lý Lead 24/7 - Remarketing Chăm Sóc Khách Hàng Tự Động dành riêng cho Sen Xanh Group (Ngành Teambuilding, MICE & Sự Kiện Doanh Nghiệp).</em></p>

<h2>I. BỐI CẢNH & MỤC TIÊU CHIẾN LƯỢC</h2>

<h3>1. Thực trạng & Nút thắt vận hành của Sen Xanh hiện tại</h3>
<ul>
    <li><strong>Kho tư liệu sự kiện bị lãng phí:</strong> Sau mỗi tour Teambuilding hay sự kiện doanh nghiệp, hàng nghìn bức ảnh và video chất lượng cao được lưu trữ trên Google Drive nhưng không được khai thác thành nội dung truyền thông tiếp cận khách hàng mới.</li>
    <li><strong>Tỷ lệ rơi rụng Lead ngoài giờ hành chính:</strong> Khách hàng doanh nghiệp thường tìm kiếm và để lại tin nhắn vào buổi tối hoặc cuối tuần. Việc nhân sự không phản hồi kịp thời dẫn đến việc khách chuyển sang đối thủ khác.</li>
    <li><strong>Rủi ro lộ thông tin khách hàng trên Fanpage:</strong> Số điện thoại khách để lại trong các bình luận bài viết hoặc quảng cáo dễ bị đối thủ quét cướp khách ngay lập tức nếu không được ẩn tự động.</li>
    <li><strong>Chưa có chu trình Remarketing tự động:</strong> Khâu chăm sóc sau sự kiện chỉ dừng lại ở việc bàn giao ảnh; thiếu hệ thống tự động bám đuổi theo mùa vụ (Tour Hè tháng 3-4, Year End Party tháng 10-11) để kích thích hợp đồng tái ký.</li>
</ul>

<h3>2. Mục tiêu triển khai 3 Không - 3 Đạt</h3>
<div class="highlight-card">
    <ul>
        <li><strong>3 Không:</strong> Không bỏ phí tư liệu Drive - Không để trôi Lead quá 30 giây - Không bị đối thủ cướp khách qua bình luận.</li>
        <li><strong>3 Đạt:</strong> Đạt tốc độ phủ video đa kênh tự động hàng ngày - Đạt tỷ lệ kết nối sale với Lead nóng trong 5 phút vàng - Đạt tỷ lệ khách hàng cũ quay lại thông qua phễu Remarketing chu kỳ tự động.</li>
    </ul>
</div>

<h2>II. CHI TIẾT 3 TRỤ CỘT TỰ ĐỘNG HÓA AI (CORE ARCHITECTURE)</h2>

<h3>TRỤ CỘT 1: MARKETING AUTOMATION - HỆ THỐNG SẢN XUẤT & XUẤT BẢN VIDEO ĐA KÊNH</h3>
<p>Hệ thống biến toàn bộ kho dữ liệu ảnh và video thô trên Google Drive của Sen Xanh thành các video ngắn viral theo đúng chuẩn định dạng dọc 9:16 (Facebook Reels, TikTok, YouTube Shorts).</p>

<table>
    <tr>
        <th style="width: 25%;">Hạng mục</th>
        <th style="width: 75%;">Quy trình xử lý AI tự động</th>
    </tr>
    <tr>
        <td><strong>1. Quét tư liệu thô (Clip Factory)</strong></td>
        <td>Hệ thống kết nối tự động với thư mục Google Drive sự kiện được chỉ định. AI Vision tự động quét, nhận diện các phân cảnh đắt giá: khoảnh khắc gắn kết teambuilding, hoạt động gala, bối cảnh thiên nhiên, nụ cười khách hàng.</td>
    </tr>
    <tr>
        <td><strong>2. Hậu kỳ & Dựng hình thông minh</strong></td>
        <td>
            <ul>
                <li>Tự động cắt ghép nhịp điệu (beat-sync) chuẩn thời lượng 30 - 60 giây.</li>
                <li>Đóng khung nhận diện thương hiệu Sen Xanh Event/Travel (chuẩn vùng an toàn 9:16).</li>
                <li>Lồng nhạc nền bắt trend có bản quyền thương mại phù hợp với không khí sự kiện sôi động.</li>
            </ul>
        </td>
    </tr>
    <tr>
        <td><strong>3. Thuyết minh AI & Phụ đề động</strong></td>
        <td>
            <ul>
                <li>Chuyển hóa kịch bản tour/sự kiện thành giọng đọc AI bản ngữ tiếng Việt 48kHz (nam/nữ truyền cảm, ấm áp, xóa hoàn toàn văn mẫu máy móc).</li>
                <li>Tự động render phụ đề động (Active Highlighter / Karaoke Animation) chạy từng chữ bắt mắt dưới chân video.</li>
            </ul>
        </td>
    </tr>
    <tr>
        <td><strong>4. Tự động xuất bản đa kênh</strong></td>
        <td>Hệ thống tự động lập lịch và phân phối video đồng loạt lên Fanpage Facebook Reels, TikTok Channel và YouTube Shorts vào đúng các khung giờ vàng tương tác cao (11h30 trưa, 18h30 chiều, 20h30 tối) hoàn toàn tự động 100%.</td>
    </tr>
</table>

<h3>TRỤ CỘT 2: XỬ LÝ LEAD 24/7 & SALES COPILOT</h3>
<p>Xây dựng hệ thống tiếp nhận, phân loại và bảo vệ Lead tự động đa kênh với mục tiêu chuyển đổi cao nhất cho đội ngũ kinh doanh.</p>

<table>
    <tr>
        <th style="width: 25%;">Hạng mục</th>
        <th style="width: 75%;">Cơ chế hoạt động</th>
    </tr>
    <tr>
        <td><strong>1. Phản hồi tức thì &lt; 30 giây</strong></td>
        <td>Bot AI trực chiến 24/7 trên Fanpage Facebook và Zalo OA. Khách nhắn tin bất kể ngày đêm đều nhận được câu chào đón và phản hồi tư vấn tự nhiên, thông minh như chuyên viên du lịch thực thụ.</td>
    </tr>
    <tr>
        <td><strong>2. Bóc tách nhu cầu theo Form ngành</strong></td>
        <td>Bot AI khéo léo dẫn dắt để bóc tách 4 thông tin cốt lõi: Quy mô đoàn (số lượng người), Thời gian dự kiến, Địa điểm mong muốn (Hạ Long, Sapa, Đà Nẵng, Phú Quốc, resort ngoại thành...), Ngân sách dự kiến và Số điện thoại liên hệ.</td>
    </tr>
    <tr>
        <td><strong>3. Chốt chặn chống cướp khách sau 2s</strong></td>
        <td>Hệ thống tự động phát hiện mọi bình luận chứa Số điện thoại trên các bài đăng hoặc quảng cáo của Fanpage, tự động ẩn bình luận đó trong vòng 2 giây để đối thủ không thể quét cướp khách, đồng thời gửi tin nhắn thông báo xác nhận vào hộp thư riêng của khách.</td>
    </tr>
    <tr>
        <td><strong>4. Đồng bộ CRM & Báo chuông Zalo Sales</strong></td>
        <td>
            <ul>
                <li>Ngay khi có Lead mới đầy đủ số điện thoại, hệ thống tự động ghi nhận một dòng dữ liệu vào Google Sheets CRM quản trị chung.</li>
                <li>Hệ thống lập tức bắn thông báo Webhook/Zalo vào nhóm nội bộ Sales Sen Xanh (kèm thông tin: Tên khách, SĐT, Số lượng người, Địa điểm, Nhu cầu cụ thể) để nhân viên phụ trách gọi lại tư vấn chốt đơn trong 5 - 10 phút vàng.</li>
            </ul>
        </td>
    </tr>
</table>

<h3>TRỤ CỘT 3: REMARKETING & NUÔI DƯỠNG KHÁCH HÀNG TỰ ĐỘNG THEO HÀNH TRÌNH</h3>
<p>Biến khách hàng một lần thành khách hàng trung thành nhiều năm thông qua hệ thống kịch bản chạm cảm xúc và nhắc nhớ chu kỳ tự động.</p>

<table>
    <tr>
        <th style="width: 25%;">Hạng mục</th>
        <th style="width: 75%;">Hành trình chăm sóc tự động</th>
    </tr>
    <tr>
        <td><strong>1. Điểm chạm WOW sau sự kiện (Post-Event)</strong></td>
        <td>Sau khi tour hoặc sự kiện kết thúc 24h - 48h, hệ thống tự động gửi tin nhắn Zalo cảm ơn đại diện doanh nghiệp kèm link Album ảnh kỷ niệm trực quan, tạo ấn tượng chuyên nghiệp vượt trội so với các đơn vị truyền thống.</td>
    </tr>
    <tr>
        <td><strong>2. Đánh giá chất lượng dịch vụ (CSAT/NPS)</strong></td>
        <td>Tự động gửi khảo sát 1 chạm để đo lường mức độ hài lòng, ghi nhận phản hồi để hoàn thiện chất lượng và phân loại khách hàng VIP.</td>
    </tr>
    <tr>
        <td><strong>3. Kích hoạt chiến dịch bám đuổi theo mùa vụ</strong></td>
        <td>
            <ul>
                <li><strong>Tháng 3 - Tháng 4 (Chiến dịch Mùa Hè):</strong> Tự động quét tệp khách doanh nghiệp cũ, gửi tin nhắn gợi ý concept Teambuilding Hè kèm ưu đãi đặt sớm (Early Bird).</li>
                <li><strong>Tháng 10 - Tháng 11 (Chiến dịch Tiệc Tất Niên - YEP):</strong> Tự động gửi bộ sưu tập địa điểm và concept Year End Party, cảnh báo khan hiếm hội trường và phòng nghỉ dịp cao điểm.</li>
            </ul>
        </td>
    </tr>
    <tr>
        <td><strong>4. Phân loại phản hồi & Tái chuyển đổi</strong></td>
        <td>Khi khách cũ bấm quan tâm hoặc nhắn phản hồi lại tin nhắn mùa vụ, hệ thống lập tức gắn thẻ "Khách quan tâm tái ký" và chuyển thông tin cho nhân sự kinh doanh phụ trách tài khoản đó gọi chăm sóc chốt hợp đồng.</td>
    </tr>
</table>

<h2>III. LỘ TRÌNH TRIỂN KHAI 4 TUẦN (IMPLEMENTATION ROADMAP)</h2>

<table>
    <tr>
        <th style="width: 15%;">Giai đoạn</th>
        <th style="width: 25%;">Thời gian</th>
        <th style="width: 60%;">Đầu việc thực thi chi tiết</th>
    </tr>
    <tr>
        <td><strong>Tuần 1</strong></td>
        <td>Ngày 1 - Ngày 7</td>
        <td>
            <strong>Setup Hạ Tầng & Tích Hợp Hệ Thống:</strong>
            <ul>
                <li>Kết nối kho dữ liệu Google Drive của Sen Xanh với hệ thống Clip Factory.</li>
                <li>Kết nối API Fanpage Facebook, Zalo OA và thiết lập nhóm Zalo tiếp nhận Lead.</li>
                <li>Cấu hình nhận diện thương hiệu (Logo Sen Xanh, Frame video 9:16, tông màu, hotline).</li>
                <li>Khởi tạo Google Sheets CRM quản trị tập trung 4 Tab chuyên biệt.</li>
            </ul>
        </td>
    </tr>
    <tr>
        <td><strong>Tuần 2</strong></td>
        <td>Ngày 8 - Ngày 14</td>
        <td>
            <strong>Chạy Thử Nghiệm Pilot & Tinh Chỉnh:</strong>
            <ul>
                <li>Sản xuất thử nghiệm 5 - 10 video ngắn mẫu từ tư liệu thực tế của Sen Xanh để duyệt phong cách.</li>
                <li>Chạy thử nghiệm luồng Bot AI tư vấn, kiểm tra tính năng ẩn SĐT bình luận trong 2 giây.</li>
                <li>Cùng Sen Xanh duyệt bộ câu hỏi FAQ, bảng giá tour cơ bản và kịch bản bóc tách nhu cầu.</li>
                <li>Kiểm thử tính năng bắn thông báo Lead về nhóm Zalo Sales.</li>
            </ul>
        </td>
    </tr>
    <tr>
        <td><strong>Tuần 3</strong></td>
        <td>Ngày 15 - Ngày 21</td>
        <td>
            <strong>Go-Live Toàn Diện & Đào Tạo Vận Hành:</strong>
            <ul>
                <li>Kích hoạt luồng sản xuất và xuất bản video tự động theo khung giờ vàng.</li>
                <li>Bật Bot AI trực chiến 24/7 trên Fanpage và Zalo chính thức.</li>
                <li>Hướng dẫn đội ngũ Sales cách xử lý thông tin Lead trong 5-10 phút vàng để đạt tỷ lệ chốt tối đa.</li>
            </ul>
        </td>
    </tr>
    <tr>
        <td><strong>Tuần 4</strong></td>
        <td>Ngày 22 - Ngày 28</td>
        <td>
            <strong>Đo Lường, Tối Ưu Hóa & Kích Hoạt Remarketing:</strong>
            <ul>
                <li>Đánh giá chỉ số hiệu quả tuần đầu tiên (tốc độ phản hồi, số Lead thu thập, lượt xem video).</li>
                <li>Thiết lập và nạp dữ liệu khách hàng cũ vào hệ thống phễu Remarketing chu kỳ.</li>
                <li>Bàn giao tài liệu vận hành và chuyển sang chế độ duy trì ổn định hàng tháng.</li>
            </ul>
        </td>
    </tr>
</table>

<h2>IV. MA TRẬN TRÁCH NHIỆM HAI BÊN (RACI MATRIX)</h2>

<table>
    <tr>
        <th style="width: 35%;">Hạng mục công việc</th>
        <th style="width: 30%;">Phía Nova phụ trách</th>
        <th style="width: 35%;">Phía Sen Xanh phụ trách</th>
    </tr>
    <tr>
        <td><strong>Hạ tầng & Phần mềm AI</strong></td>
        <td>Cung cấp hệ thống, server vận hành 24/7, bảo trì, cập nhật thuật toán.</td>
        <td>Cung cấp quyền truy cập Fanpage, Zalo OA và thư mục Google Drive.</td>
    </tr>
    <tr>
        <td><strong>Sản xuất Video Marketing</strong></td>
        <td>Tự động cắt ghép, lồng nhạc, giọng đọc AI, sub và đăng đa kênh.</td>
        <td>Cung cấp file ảnh/video thô lên Google Drive sau các sự kiện.</td>
    </tr>
    <tr>
        <td><strong>Xử lý Lead & Bắt số</strong></td>
        <td>Đảm bảo Bot phản hồi &lt; 30s, ẩn SĐT &lt; 2s, bắn data về Sheet và Zalo.</td>
        <td>Cung cấp kịch bản FAQ, chính sách giá và thông tin dịch vụ đặc thù.</td>
    </tr>
    <tr>
        <td><strong>Chốt đơn & Bán hàng</strong></td>
        <td>Hỗ trợ kỹ thuật và cảnh báo đôn đốc nếu Lead chưa được xử lý.</td>
        <td>Đội ngũ Sales chủ động gọi điện tư vấn và chốt hợp đồng với khách hàng.</td>
    </tr>
</table>

<h2>V. PHƯƠNG ÁN HỢP TÁC & CHI PHÍ ĐỀ XUẤT (RETAINER)</h2>

<div class="alert-card">
    <p><strong>GÓI TRIỂN KHAI TOÀN DIỆN (ALL-IN-ONE AI AUTOMATION RETAINER):</strong></p>
    <p>Bao gồm trọn gói cả 3 trụ cột: <strong>Marketing Automation Đa Kênh + Xử Lý Lead 24/7 & Chống Cướp Khách + Remarketing Tự Động Theo Mùa Vụ</strong>.</p>
    <p><strong>Mức ngân sách duy trì định kỳ:</strong> <strong>6.900.000 đ – 7.900.000 đ / tháng</strong></p>
    <p><em>(Đã bao gồm chi phí bản quyền giọng đọc AI 48kHz, hệ thống hạ tầng máy chủ vận hành 24/7, chi phí API và chuyên viên kỹ thuật đồng hành tối ưu kịch bản liên tục hàng tuần).</em></p>
</div>

<h3>Cam kết chất lượng dịch vụ (SLA):</h3>
<ul>
    <li>Hệ thống vận hành ổn định 24/7 với thời gian Uptime đạt trên <strong>99.5%</strong>.</li>
    <li>Tốc độ phản hồi tin nhắn tự động trung bình <strong>&lt; 30 giây</strong>.</li>
    <li>Thời gian quét và ẩn bình luận chứa số điện thoại chống cướp khách <strong>&lt; 2 giây</strong>.</li>
    <li>Định mức sản xuất và đăng tải video ngắn đạt từ <strong>15 - 25 video chất lượng cao / tháng</strong>.</li>
    <li>Báo cáo tiến độ và số liệu chuyển đổi định kỳ vào thứ Hai hàng tuần.</li>
</ul>

<div class="footer-note">
    <p>Tài liệu này được biên soạn bởi Phòng Công nghệ & Tự động hóa AI - Nova.<br>
    Mọi thắc mắc kỹ thuật và chi tiết triển khai vui lòng liên hệ: Lê Phan Anh (Vincent) - 098.xxx.xxxx.</p>
</div>

</body>
</html>
"""
    return html

def create_and_upload_doc() -> str:
    print("[1/4] Chuẩn bị nội dung tài liệu triển khai Sen Xanh...")
    html_content = build_html_content()
    
    # Lưu file backup cục bộ
    local_export_dir = ROOT_DIR / "brains" / "Brain Default" / "exports"
    local_export_dir.mkdir(parents=True, exist_ok=True)
    local_html_path = local_export_dir / "De_An_Trien_Khai_AI_Automation_Sen_Xanh.html"
    local_html_path.write_text(html_content, encoding="utf-8")
    print(f"  -> Đã lưu bản HTML cục bộ tại: {local_html_path}")

    # Lấy OAuth Token Google
    print("[2/4] Xác thực token Google Drive API...")
    token = google_sheets_manager.get_valid_access_token()
    
    # Tạo multipart request chuyển đổi HTML sang Google Docs
    print("[3/4] Xuất bản trực tiếp lên Google Docs online...")
    doc_title = "Đề Án Triển Khai Giải Pháp Tự Động Hóa AI - Sen Xanh Group (Nova)"
    metadata = {
        "name": doc_title,
        "mimeType": "application/vnd.google-apps.document"
    }
    
    boundary = "-------314159265358979323846"
    delimiter = f"\r\n--{boundary}\r\n"
    close_delim = f"\r\n--{boundary}--\r\n"

    multipart_body = (
        delimiter +
        "Content-Type: application/json; charset=UTF-8\r\n\r\n" +
        json.dumps(metadata, ensure_ascii=False) +
        delimiter +
        "Content-Type: text/html; charset=UTF-8\r\n\r\n" +
        html_content +
        close_delim
    ).encode("utf-8")

    req = urllib.request.Request(
        "https://www.googleapis.com/upload/drive/v3/files?uploadType=multipart",
        data=multipart_body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/related; boundary={boundary}"
        },
        method="POST"
    )

    with urllib.request.urlopen(req, timeout=30) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        file_id = res["id"]

    print(f"  -> Đã tạo tài liệu Google Docs với File ID: {file_id}")

    # Mở quyền xem và sửa cho bất kỳ ai có link (Anyone with link can write/edit)
    print("[4/4] Cấp quyền chia sẻ link Google Docs...")
    perm_payload = json.dumps({"role": "writer", "type": "anyone"}).encode("utf-8")
    perm_req = urllib.request.Request(
        f"https://www.googleapis.com/drive/v3/files/{file_id}/permissions",
        data=perm_payload,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        },
        method="POST"
    )
    with urllib.request.urlopen(perm_req, timeout=20) as resp:
        pass

    online_url = f"https://docs.google.com/document/d/{file_id}/edit?usp=sharing"
    print(f"  -> Link Google Docs online chính thức: {online_url}")
    return online_url

if __name__ == "__main__":
    url = create_and_upload_doc()
    print("HOAN_THANH:", url)
