# -*- coding: utf-8 -*-
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn
from pathlib import Path

def set_cell_background(cell, fill_hex):
    shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading_elm)

def set_cell_margins(cell, top=100, bottom=100, left=150, right=150):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def create_docx():
    doc = Document()
    
    # Page Margins
    for section in doc.sections:
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)
        
    # Styles
    style_normal = doc.styles['Normal']
    style_normal.font.name = 'Segoe UI'
    style_normal.font.size = Pt(10.5)
    style_normal.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)

    # Header Box Table
    header_tbl = doc.add_table(rows=1, cols=1)
    header_tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    c = header_tbl.cell(0, 0)
    set_cell_background(c, "F8FAFC")
    set_cell_margins(c, top=140, bottom=140, left=200, right=200)
    
    cp = c.paragraphs[0]
    cp.paragraph_format.space_after = Pt(4)
    r = cp.add_run("DỰ ÁN: TỰ ĐỘNG HÓA AI TOÀN DIỆN CHO SEN XANH GROUP\n(MARKETING - XỬ LÝ LEAD - REMARKETING)\n")
    r.bold = True
    r.font.size = Pt(11)
    r.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
    
    r2 = cp.add_run("Đơn vị tư vấn: Nova (Phòng Công nghệ & AI) | Đại diện đối tác: Mr. Nguyễn Văn Giang\nChủ trì dự án: Lê Phan Anh (Vincent) | Ngày lập: 16/11/2026")
    r2.font.size = Pt(9.5)
    r2.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    # Title
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(8)
    p_title.paragraph_format.space_after = Pt(4)
    run_title = p_title.add_run("ĐỀ ÁN TRIỂN KHAI GIẢI PHÁP TỰ ĐỘNG HÓA AI")
    run_title.bold = True
    run_title.font.size = Pt(18)
    run_title.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    p_sub = doc.add_paragraph()
    p_sub.paragraph_format.space_after = Pt(14)
    r_sub = p_sub.add_run("Ứng dụng AI tối đa vào 3 trụ cột Marketing Đa Kênh - Xử Lý Lead 24/7 - Remarketing Tự Động")
    r_sub.italic = True
    r_sub.font.size = Pt(10.5)
    r_sub.font.color.rgb = RGBColor(0x03, 0x69, 0xA1)

    # I. Bối Cảnh
    h1 = doc.add_heading(level=1)
    r_h1 = h1.add_run("I. BỐI CẢNH & MỤC TIÊU CHIẾN LƯỢC")
    r_h1.font.color.rgb = RGBColor(0x1E, 0x40, 0xAF)
    r_h1.font.size = Pt(14)

    doc.add_paragraph("Sen Xanh Group là đơn vị uy tín trong ngành Tổ chức Sự kiện, Du lịch MICE và Teambuilding doanh nghiệp. Tuy nhiên, quy trình vận hành thủ công hiện tại đang gặp 4 nút thắt lớn:")
    
    bullets = [
        ("Kho tư liệu sự kiện bị lãng phí: ", "Hàng nghìn ảnh/video chất lượng cao lưu trên Drive sau mỗi sự kiện không được biên tập thành nội dung video ngắn tiếp cận khách hàng mới."),
        ("Rơi rụng Lead ngoài giờ hành chính: ", "Khách hàng doanh nghiệp nhắn tin vào buổi tối, cuối tuần không được hỗ trợ kịp thời, dẫn đến việc chuyển sang đối thủ."),
        ("Rủi ro lộ thông tin khách trên Fanpage: ", "Số điện thoại khách bình luận dưới bài viết/quảng cáo bị đối thủ quét cướp khách ngay lập tức do chưa có cơ chế tự động ẩn."),
        ("Chưa có phễu Remarketing chu kỳ: ", "Chưa có kịch bản tự động bám đuổi chăm sóc khách cũ theo mùa vụ (Tour Hè T3-T4, Year End Party T10-T11) để tái ký hợp đồng.")
    ]
    for b_title, b_desc in bullets:
        p = doc.add_paragraph(style='List Bullet')
        p.paragraph_format.space_after = Pt(3)
        r1 = p.add_run(b_title)
        r1.bold = True
        p.add_run(b_desc)

    # II. 3 Trụ Cột Tự Động Hóa
    h2 = doc.add_heading(level=1)
    r_h2 = h2.add_run("II. CHI TIẾT 3 TRỤ CỘT TỰ ĐỘNG HÓA AI (CORE ARCHITECTURE)")
    r_h2.font.color.rgb = RGBColor(0x1E, 0x40, 0xAF)
    r_h2.font.size = Pt(14)

    # Trụ cột 1
    doc.add_heading("1. TRỤ CỘT 1: MARKETING AUTOMATION (CLIP FACTORY & ĐĂNG ĐA KÊNH)", level=2)
    doc.add_paragraph("Biến toàn bộ kho ảnh và video thô trên Google Drive của Sen Xanh thành các video ngắn viral định dạng dọc 9:16 (TikTok, Facebook Reels, YouTube Shorts):")
    
    p1_items = [
        ("Quét tư liệu thô tự động: ", "AI Vision tự động kết nối Google Drive, lọc cảnh đắt giá (teambuilding, gala, nụ cười khách hàng, khoảnh khắc gắn kết)."),
        ("Hậu kỳ & Dựng hình thông minh: ", "Cắt ghép nhịp điệu beat-sync 30-60s, đóng khung nhận diện Sen Xanh chuẩn vùng an toàn 9:16, ghép nhạc nền bản quyền sôi động."),
        ("Giọng đọc AI & Sub chuyển động: ", "Thuyết minh bằng giọng đọc AI bản ngữ tiếng Việt 48kHz truyền cảm, render phụ đề động Karaoke Style bắt mắt."),
        ("Lập lịch phân phối tự động: ", "Tự động đăng tải đồng loạt lên Fanpage Reels, TikTok và Shorts theo đúng khung giờ vàng (11h30, 18h30, 20h30).")
    ]
    for title, desc in p1_items:
        p = doc.add_paragraph(style='List Bullet')
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(title)
        r.bold = True
        p.add_run(desc)

    # Trụ cột 2
    doc.add_heading("2. TRỤ CỘT 2: XỬ LÝ LEAD 24/7 & SALES COPILOT", level=2)
    doc.add_paragraph("Xây dựng chốt chặn tiếp nhận và bảo vệ khách hàng tiềm năng tức thì:")
    
    p2_items = [
        ("Phản hồi tức thì < 30 giây: ", "Bot AI trực 24/7 trên Fanpage & Zalo, chào đón và tư vấn thông minh, tự nhiên theo chuyên môn du lịch/sự kiện."),
        ("Bóc tách nhu cầu chuẩn form: ", "Thu thập đầy đủ: Quy mô đoàn (số khách), Thời gian dự kiến, Địa điểm mong muốn, Ngân sách và Số điện thoại liên hệ."),
        ("Chốt chặn chống cướp khách sau 2 giây: ", "Tự động quét và ẩn ngay lập tức mọi bình luận chứa Số điện thoại trên Fanpage để bảo vệ dữ liệu khách hàng."),
        ("Đồng bộ CRM & Báo chuông Zalo Sales: ", "Bắn dữ liệu thời gian thực về Google Sheets và gửi thông báo khẩn vào nhóm Zalo Sales để nhân sự gọi chốt trong 5-10 phút vàng.")
    ]
    for title, desc in p2_items:
        p = doc.add_paragraph(style='List Bullet')
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(title)
        r.bold = True
        p.add_run(desc)

    # Trụ cột 3
    doc.add_heading("3. TRỤ CỘT 3: REMARKETING & NUÔI DƯỠNG KHÁCH HÀNG TỰ ĐỘNG", level=2)
    doc.add_paragraph("Chăm sóc khách hàng theo hành trình cảm xúc và kích hoạt chu kỳ mùa vụ:")
    
    p3_items = [
        ("Điểm chạm WOW sau sự kiện: ", "Sau khi tour/sự kiện kết thúc 24-48h, bot tự động gửi tin nhắn cảm ơn đại diện doanh nghiệp kèm link album ảnh kỷ niệm chất lượng cao."),
        ("Khảo sát độ hài lòng (CSAT): ", "Tự động gửi form đánh giá nhanh 1 chạm để đo lường dịch vụ và phân loại khách hàng VIP."),
        ("Kích hoạt chiến dịch bám đuổi mùa vụ: ", "Tháng 3-4 gửi gợi ý Teambuilding Hè; Tháng 10-11 gửi concept Tiệc Tất Niên (Year End Party) nhắc đặt chỗ sớm."),
        ("Phân loại tái chuyển đổi: ", "Khách cũ phản hồi quan tâm lập tức được phân loại và báo về cho nhân sự kinh doanh phụ trách chốt tái ký.")
    ]
    for title, desc in p3_items:
        p = doc.add_paragraph(style='List Bullet')
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(title)
        r.bold = True
        p.add_run(desc)

    # III. Lộ Trình Triển Khai
    h3 = doc.add_heading(level=1)
    r_h3 = h3.add_run("III. LỘ TRÌNH TRIỂN KHAI 4 TUẦN (ROADMAP)")
    r_h3.font.color.rgb = RGBColor(0x1E, 0x40, 0xAF)
    r_h3.font.size = Pt(14)

    tbl = doc.add_table(rows=5, cols=3)
    tbl.alignment = WD_TABLE_ALIGNMENT.CENTER
    headers = ["Giai đoạn", "Thời gian", "Nội dung thực thi chi tiết"]
    for i, title in enumerate(headers):
        cell = tbl.cell(0, i)
        cell.paragraphs[0].add_run(title).bold = True
        set_cell_background(cell, "1E3A8A")
        cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_margins(cell, top=100, bottom=100, left=120, right=120)

    rows_data = [
        ("Tuần 1", "Ngày 1 - 7", "Setup hạ tầng, kết nối Google Drive, kết nối Fanpage/Zalo, cấu hình nhận diện Logo/Frame, tạo Sheet CRM."),
        ("Tuần 2", "Ngày 8 - 14", "Chạy thử nghiệm Pilot 5-10 video mẫu từ ảnh thật, test bot trực ẩn SĐT và bắn Lead Zalo, duyệt FAQ."),
        ("Tuần 3", "Ngày 15 - 21", "Go-Live toàn diện: Bật đăng video tự động, bật Bot AI trực 24/7, hướng dẫn Sales quy trình chốt Lead 5-10 phút vàng."),
        ("Tuần 4", "Ngày 22 - 28", "Đo lường, tối ưu tỷ lệ chuyển đổi, nạp dữ liệu khách cũ vào phễu Remarketing chu kỳ, bàn giao vận hành ổn định.")
    ]
    for row_idx, data in enumerate(rows_data, start=1):
        for col_idx, text in enumerate(data):
            c = tbl.cell(row_idx, col_idx)
            c.paragraphs[0].add_run(text)
            set_cell_margins(c, top=80, bottom=80, left=100, right=100)
            if row_idx % 2 == 0:
                set_cell_background(c, "F8FAFC")

    doc.add_paragraph().paragraph_format.space_after = Pt(8)

    # IV. Ngân Sách
    h4 = doc.add_heading(level=1)
    r_h4 = h4.add_run("IV. PHƯƠNG ÁN HỢP TÁC & CHI PHÍ ĐỀ XUẤT (RETAINER)")
    r_h4.font.color.rgb = RGBColor(0x1E, 0x40, 0xAF)
    r_h4.font.size = Pt(14)

    box_cost = doc.add_table(rows=1, cols=1)
    box_cost.alignment = WD_TABLE_ALIGNMENT.CENTER
    c_cost = box_cost.cell(0, 0)
    set_cell_background(c_cost, "EFF6FF")
    set_cell_margins(c_cost, top=140, bottom=140, left=180, right=180)
    
    cp_c = c_cost.paragraphs[0]
    r_c1 = cp_c.add_run("GÓI ALL-IN-ONE AI AUTOMATION RETAINER (TRỌN GÓI 3 TRỤ CỘT)\n")
    r_c1.bold = True
    r_c1.font.size = Pt(11.5)
    r_c1.font.color.rgb = RGBColor(0x1E, 0x40, 0xAF)
    
    r_c2 = cp_c.add_run("Ngân sách đề xuất: 6.900.000 đ – 7.900.000 đ / tháng\n")
    r_c2.bold = True
    r_c2.font.size = Pt(13)
    r_c2.font.color.rgb = RGBColor(0x16, 0xA3, 0x4A)
    
    r_c3 = cp_c.add_run("Bao gồm toàn bộ: Bản quyền giọng đọc AI 48kHz, máy chủ hạ tầng vận hành 24/7, định mức 15-25 video dọc chất lượng cao/tháng, bot trực phản hồi < 30s, bảo vệ ẩn SĐT < 2s và kỹ sư tối ưu kịch bản hàng tuần.")
    r_c3.font.size = Pt(9.5)
    r_c3.font.color.rgb = RGBColor(0x33, 0x41, 0x55)

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    # Footer note
    p_ft = doc.add_paragraph()
    p_ft.paragraph_format.space_before = Pt(20)
    r_ft = p_ft.add_run("Tài liệu được lập bởi Lê Phan Anh (Vincent) - Nova (098.xxx.xxxx)")
    r_ft.italic = True
    r_ft.font.size = Pt(9)
    r_ft.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    # Save
    out_paths = [
        Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\exports\De_An_Trien_Khai_AI_Automation_Sen_Xanh.docx"),
        Path(r"C:/Users/Admin/Desktop/Nova\docs\De_An_Trien_Khai_AI_Automation_Sen_Xanh.docx")
    ]
    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(p))
        print("Đã tạo file Word:", p)

if __name__ == "__main__":
    create_docx()
