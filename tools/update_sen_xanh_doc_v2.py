# -*- coding: utf-8 -*-
"""
Script: update_sen_xanh_doc_v2.py
Biên soạn lại toàn bộ tài liệu triển khai cho Sen Xanh Group:
- Bỏ 100% thuật ngữ tiếng Anh, buzzword kỹ thuật (Core Architecture, Copilot, RACI, SLA, Go-Live, Beat-sync...)
- Bỏ chữ "trụ cột", thay bằng các khâu công việc thực tế, dễ hiểu cho chủ doanh nghiệp.
- Căn chỉnh cân bằng, căn giữa chuẩn 100% trang in và Google Docs online, loại bỏ hoàn toàn hiện tượng lệch lề.
- Đồng bộ trực tiếp lên Google Docs ID 1Yb_yquPOsHbhlJFg1QaVCXNQ08tf3vg50LJfDkcvIDs và file Word docx.
"""

import sys
import json
import urllib.request
from pathlib import Path
import docx
from docx import Document
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import nsdecls, qn

ROOT_DIR = Path(r"C:/Users/Admin/Desktop/Nova")
sys.path.insert(0, str(ROOT_DIR / "server"))
import google_sheets_manager

FILE_ID = "1Yb_yquPOsHbhlJFg1QaVCXNQ08tf3vg50LJfDkcvIDs"

def set_cell_background(cell, fill_hex):
    shading_elm = parse_xml(f'<w:shd {nsdecls("w")} w:fill="{fill_hex}"/>')
    cell._tc.get_or_add_tcPr().append(shading_elm)

def set_cell_margins(cell, top=100, bottom=100, left=140, right=140):
    tcPr = cell._tc.get_or_add_tcPr()
    tcMar = OxmlElement('w:tcMar')
    for m, val in [('top', top), ('bottom', bottom), ('left', left), ('right', right)]:
        node = OxmlElement(f'w:{m}')
        node.set(qn('w:w'), str(val))
        node.set(qn('w:type'), 'dxa')
        tcMar.append(node)
    tcPr.append(tcMar)

def create_clean_docx():
    doc = Document()
    
    # Thiết lập căn lề chuẩn cân đối A4/Letter
    for section in doc.sections:
        section.page_width = Inches(8.5)
        section.page_height = Inches(11.0)
        section.top_margin = Inches(0.8)
        section.bottom_margin = Inches(0.8)
        section.left_margin = Inches(0.8)
        section.right_margin = Inches(0.8)

    # Style chuẩn Segoe UI
    style_normal = doc.styles['Normal']
    style_normal.font.name = 'Segoe UI'
    style_normal.font.size = Pt(10.5)
    style_normal.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)

    # Khung Thông Tin Dự Án (Header Box)
    tbl_hdr = doc.add_table(rows=1, cols=1)
    tbl_hdr.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_hdr.autofit = False
    c_hdr = tbl_hdr.cell(0, 0)
    c_hdr.width = Inches(6.9)
    set_cell_background(c_hdr, "F8FAFC")
    set_cell_margins(c_hdr, top=140, bottom=140, left=180, right=180)
    
    cp = c_hdr.paragraphs[0]
    cp.paragraph_format.space_after = Pt(2)
    r1 = cp.add_run("DỰ ÁN: KẾ HOẠCH TRIỂN KHAI HỆ THỐNG TỰ ĐỘNG HÓA KINH DOANH VÀ TRUYỀN THÔNG\nDÀNH CHO: SEN XANH EVENT & TRAVEL\n")
    r1.bold = True
    r1.font.size = Pt(11)
    r1.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
    
    r2 = cp.add_run("Đơn vị thực hiện: Nova  |  Đại diện đối tác: Anh Nguyễn Văn Giang\nPhụ trách dự án: Lê Phan Anh (Vincent)  |  Thời gian thực hiện: Tháng 11/2026")
    r2.font.size = Pt(9.5)
    r2.font.color.rgb = RGBColor(0x47, 0x55, 0x69)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # Tiêu đề chính
    p_title = doc.add_paragraph()
    p_title.paragraph_format.space_before = Pt(8)
    p_title.paragraph_format.space_after = Pt(4)
    run_title = p_title.add_run("KẾ HOẠCH TRIỂN KHAI HỆ THỐNG TỰ ĐỘNG HÓA")
    run_title.bold = True
    run_title.font.size = Pt(17)
    run_title.font.color.rgb = RGBColor(0x0F, 0x17, 0x2A)

    p_sub = doc.add_paragraph()
    p_sub.paragraph_format.space_after = Pt(14)
    r_sub = p_sub.add_run("Ứng dụng công nghệ tự động hóa toàn diện vào 3 khâu trọng yếu: Sản xuất video truyền thông - Tiếp nhận và tư vấn khách hàng 24/7 - Chăm sóc khách hàng cũ định kỳ cho Sen Xanh Group.")
    r_sub.italic = True
    r_sub.font.size = Pt(10)
    r_sub.font.color.rgb = RGBColor(0x03, 0x69, 0xA1)

    # ==========================================
    # PHẦN 1: MỤC TIÊU VÀ CÁC BÀI TOÁN CẦN GIẢI QUYẾT
    # ==========================================
    h1 = doc.add_heading(level=1)
    r_h1 = h1.add_run("PHẦN 1: MỤC TIÊU VÀ CÁC BÀI TOÁN CẦN GIẢI QUYẾT")
    r_h1.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
    r_h1.font.size = Pt(13)

    p1 = doc.add_paragraph("Sen Xanh Group là đơn vị uy tín lâu năm trong mảng tổ chức sự kiện, du lịch đoàn thể và hoạt động gắn kết doanh nghiệp. Qua quá trình khảo sát thực tế, hệ thống mới sẽ giải quyết dứt điểm 3 vấn đề trọng tâm:")
    p1.paragraph_format.space_after = Pt(4)

    bullets = [
        ("Khai thác kho tư liệu thực tế: ", "Sau mỗi chương trình, Sen Xanh có hàng nghìn bức ảnh và video đẹp trên Google Drive nhưng để lưu kho, chưa có người dựng thành video ngắn đăng hàng ngày để tiếp cận thêm khách hàng mới."),
        ("Không để rớt khách ngoài giờ: ", "Khách hàng doanh nghiệp thường nhắn tin hỏi tour, sự kiện vào buổi tối hoặc ngày nghỉ. Nếu không có người trực trả lời ngay, khách sẽ tìm đơn vị khác. Đồng thời, số điện thoại khách bình luận dưới bài viết rất dễ bị đối thủ nhìn thấy để gọi điện chèo kéo trước."),
        ("Giữ mối quan hệ với khách hàng cũ: ", "Cần có quy trình gửi ảnh kỷ niệm sau sự kiện thật chu đáo và định kỳ nhắc lịch theo mùa vụ du lịch hè và tiệc cuối năm để khách nhớ và tiếp tục ký hợp đồng vào năm sau.")
    ]
    for b_title, b_desc in bullets:
        p = doc.add_paragraph(style='List Bullet')
        p.paragraph_format.space_after = Pt(3)
        r = p.add_run(b_title)
        r.bold = True
        p.add_run(b_desc)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    # ==========================================
    # PHẦN 2: PHƯƠNG ÁN TRIỂN KHAI CHI TIẾT 3 KHÂU TỰ ĐỘNG HÓA
    # ==========================================
    h2 = doc.add_heading(level=1)
    r_h2 = h2.add_run("PHẦN 2: PHƯƠNG ÁN TRIỂN KHAI CHI TIẾT 3 KHÂU TỰ ĐỘNG HÓA")
    r_h2.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
    r_h2.font.size = Pt(13)

    # Khâu 1
    doc.add_heading("1. Khâu 1: Tự động hóa sản xuất video truyền thông từ tư liệu có sẵn", level=2)
    p_k1 = doc.add_paragraph("Hệ thống tự động chuyển hóa ảnh và clip thô trên Google Drive thành các video ngắn chuẩn khung hình dọc điện thoại để phát trên Facebook, TikTok và YouTube:")
    p_k1.paragraph_format.space_after = Pt(6)

    tbl_k1 = doc.add_table(rows=5, cols=2)
    tbl_k1.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_k1.autofit = False
    
    # Header Khâu 1
    hdrs_k1 = [("Hạng mục công việc", 2.0), ("Nội dung thực hiện cụ thể", 4.9)]
    for i, (txt, w) in enumerate(hdrs_k1):
        cell = tbl_k1.cell(0, i)
        cell.width = Inches(w)
        cell.paragraphs[0].add_run(txt).bold = True
        set_cell_background(cell, "1E3A8A")
        cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_margins(cell, top=90, bottom=90, left=110, right=110)

    rows_k1 = [
        ("1. Quét tư liệu tự động", "Hệ thống kết nối trực tiếp vào thư mục Google Drive của Sen Xanh. Công nghệ nhận diện hình ảnh tự động chọn lọc các khoảnh khắc đắt giá: nụ cười khách hàng, hoạt động gắn kết, sân khấu sự kiện, cảnh đẹp thiên nhiên."),
        ("2. Dựng và hoàn thiện video", "Tự động cắt ghép nhịp nhàng theo thời lượng chuẩn 30 đến 60 giây; đóng khung nhận diện thương hiệu Sen Xanh Event & Travel; ghép nhạc nền sôi động, tươi vui phù hợp từng hoạt động thực tế."),
        ("3. Thuyết minh và chữ chạy", "Lồng giọng đọc tự nhiên, truyền cảm bằng tiếng Việt chuẩn bản ngữ theo từng kịch bản tour hoặc sự kiện; tự động tạo phụ đề chữ chạy chuyển động rõ ràng dưới chân video để người xem không cần bật âm thanh vẫn nắm bắt trọn vẹn."),
        ("4. Lên lịch đăng đa kênh", "Tự động phát video đồng loạt lên Fanpage Facebook, kênh TikTok và YouTube Shorts vào đúng các khung giờ vàng có lượng người xem cao nhất (11h30 trưa, 18h30 chiều, 20h30 tối) mà nhân viên không cần ngồi thao tác thủ công.")
    ]
    for r_idx, (c0_val, c1_val) in enumerate(rows_k1, start=1):
        cell0 = tbl_k1.cell(r_idx, 0)
        cell0.width = Inches(2.0)
        cell0.paragraphs[0].add_run(c0_val).bold = True
        set_cell_margins(cell0, top=75, bottom=75, left=95, right=95)

        cell1 = tbl_k1.cell(r_idx, 1)
        cell1.width = Inches(4.9)
        cell1.paragraphs[0].add_run(c1_val)
        set_cell_margins(cell1, top=75, bottom=75, left=95, right=95)

        if r_idx % 2 == 0:
            set_cell_background(cell0, "F8FAFC")
            set_cell_background(cell1, "F8FAFC")

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    # Khâu 2
    doc.add_heading("2. Khâu 2: Tiếp nhận, tư vấn khách hàng 24/7 và bảo vệ dữ liệu", level=2)
    p_k2 = doc.add_paragraph("Xây dựng quy trình hỗ trợ khách hàng tự động, nhanh chóng và bảo mật thông tin tuyệt đối:")
    p_k2.paragraph_format.space_after = Pt(6)

    tbl_k2 = doc.add_table(rows=5, cols=2)
    tbl_k2.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_k2.autofit = False

    for i, (txt, w) in enumerate(hdrs_k1):
        cell = tbl_k2.cell(0, i)
        cell.width = Inches(w)
        cell.paragraphs[0].add_run(txt).bold = True
        set_cell_background(cell, "1E3A8A")
        cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_margins(cell, top=90, bottom=90, left=110, right=110)

    rows_k2 = [
        ("1. Trả lời ngay dưới 30 giây", "Hệ thống trực tự động 24/7 trên Fanpage và Zalo. Bất kỳ lúc nào khách nhắn tin đều nhận được câu chào lịch sự và hỗ trợ tư vấn tức thì theo đúng tác phong chuyên nghiệp của Sen Xanh."),
        ("2. Thu thập nhu cầu của khách", "Hỏi thăm khéo léo để nắm rõ 4 thông tin cốt lõi: Số lượng người đi, Thời gian dự kiến, Địa điểm mong muốn, Mức kinh phí dự trù và Số điện thoại liên hệ để gửi báo giá chi tiết."),
        ("3. Tự động ẩn số điện thoại sau 2 giây", "Khi khách hàng để lại số điện thoại trong phần bình luận bài đăng hoặc bài quảng cáo, hệ thống tự động nhận diện và ẩn bình luận đó trong vòng 2 giây, giúp bảo vệ tuyệt đối danh sách khách hàng không bị đối thủ nhìn thấy."),
        ("4. Bắn dữ liệu về cho kinh doanh", "Tự động cập nhật toàn bộ thông tin khách hàng vào bảng Google Sheet chung của công ty; đồng thời bắn thông báo ngay vào nhóm Zalo phòng kinh doanh để nhân viên gọi điện tư vấn chốt đơn cho khách trong vòng 5 đến 10 phút.")
    ]
    for r_idx, (c0_val, c1_val) in enumerate(rows_k2, start=1):
        cell0 = tbl_k2.cell(r_idx, 0)
        cell0.width = Inches(2.0)
        cell0.paragraphs[0].add_run(c0_val).bold = True
        set_cell_margins(cell0, top=75, bottom=75, left=95, right=95)

        cell1 = tbl_k2.cell(r_idx, 1)
        cell1.width = Inches(4.9)
        cell1.paragraphs[0].add_run(c1_val)
        set_cell_margins(cell1, top=75, bottom=75, left=95, right=95)

        if r_idx % 2 == 0:
            set_cell_background(cell0, "F8FAFC")
            set_cell_background(cell1, "F8FAFC")

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    # Khâu 3
    doc.add_heading("3. Khâu 3: Chăm sóc khách hàng và tự động nhắc lịch định kỳ", level=2)
    p_k3 = doc.add_paragraph("Duy trì sự gắn kết lâu dài để khách hàng tiếp tục lựa chọn Sen Xanh trong những chuyến đi tiếp theo:")
    p_k3.paragraph_format.space_after = Pt(6)

    tbl_k3 = doc.add_table(rows=5, cols=2)
    tbl_k3.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_k3.autofit = False

    for i, (txt, w) in enumerate(hdrs_k1):
        cell = tbl_k3.cell(0, i)
        cell.width = Inches(w)
        cell.paragraphs[0].add_run(txt).bold = True
        set_cell_background(cell, "1E3A8A")
        cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_margins(cell, top=90, bottom=90, left=110, right=110)

    rows_k3 = [
        ("1. Gửi ảnh kỷ niệm sau chuyến đi", "Sau khi sự kiện hoặc tour kết thúc 1 đến 2 ngày, hệ thống tự động gửi tin nhắn Zalo cảm ơn đại diện doanh nghiệp kèm đường link album ảnh kỷ niệm được sắp xếp gọn gàng, tạo trải nghiệm chu đáo và ấn tượng đẹp."),
        ("2. Khảo sát ý kiến khách hàng", "Tự động gửi câu hỏi thăm ngắn gọn để ghi nhận đánh giá của khách hàng, giúp ban lãnh đạo nắm bắt kịp thời chất lượng phục vụ của đội ngũ."),
        ("3. Nhắc lịch theo mùa vụ du lịch", "Đợt hè (tháng 3 đến tháng 4): Hệ thống tự động gửi tin nhắn gợi ý các tuyến điểm teambuilding hè và chính sách ưu đãi đặt sớm cho các đoàn doanh nghiệp.\nĐợt cuối năm (tháng 10 đến tháng 11): Tự động gửi kịch bản tổ chức tiệc tất niên, tổng kết năm để nhắc các đơn vị đặt trước phòng và hội trường, tránh tình trạng hết chỗ ngày cao điểm."),
        ("4. Chuyển tiếp nhu cầu tái ký", "Khi khách hàng cũ nhắn tin phản hồi quan tâm, hệ thống phân loại ngay và báo lại nhân viên kinh doanh phụ trách để liên hệ tư vấn hợp đồng mới.")
    ]
    for r_idx, (c0_val, c1_val) in enumerate(rows_k3, start=1):
        cell0 = tbl_k3.cell(r_idx, 0)
        cell0.width = Inches(2.0)
        cell0.paragraphs[0].add_run(c0_val).bold = True
        set_cell_margins(cell0, top=75, bottom=75, left=95, right=95)

        cell1 = tbl_k3.cell(r_idx, 1)
        cell1.width = Inches(4.9)
        cell1.paragraphs[0].add_run(c1_val)
        set_cell_margins(cell1, top=75, bottom=75, left=95, right=95)

        if r_idx % 2 == 0:
            set_cell_background(cell0, "F8FAFC")
            set_cell_background(cell1, "F8FAFC")

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    # ==========================================
    # PHẦN 3: KẾ HOẠCH TRIỂN KHAI THEO TỪNG TUẦN
    # ==========================================
    h3 = doc.add_heading(level=1)
    r_h3 = h3.add_run("PHẦN 3: KẾ HOẠCH TRIỂN KHAI THEO TỪNG TUẦN")
    r_h3.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
    r_h3.font.size = Pt(13)

    tbl_wk = doc.add_table(rows=5, cols=3)
    tbl_wk.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_wk.autofit = False
    
    hdrs_wk = [("Thời gian", 1.1), ("Giai đoạn", 1.8), ("Công việc cụ thể", 4.0)]
    for i, (title, w) in enumerate(hdrs_wk):
        cell = tbl_wk.cell(0, i)
        cell.width = Inches(w)
        cell.paragraphs[0].add_run(title).bold = True
        set_cell_background(cell, "1E3A8A")
        cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_margins(cell, top=90, bottom=90, left=110, right=110)

    rows_wk = [
        ("Tuần 1", "Cài đặt & Kết nối", "Kết nối Google Drive ảnh sự kiện, kết nối Fanpage/Zalo, cài đặt nhận diện Logo/Frame, lập bảng theo dõi khách hàng."),
        ("Tuần 2", "Thử nghiệm & Điều chỉnh", "Dựng thử 5-10 video mẫu từ ảnh thật, kiểm tra trả lời tự động và tính năng tự ẩn số điện thoại ở bình luận, duyệt kịch bản câu hỏi thường gặp."),
        ("Tuần 3", "Vận hành chính thức", "Bắt đầu đăng video đều đặn theo khung giờ vàng, bật chế độ tiếp nhận khách 24/7, hướng dẫn phòng kinh doanh quy trình gọi lại trong 5-10 phút."),
        ("Tuần 4", "Đo lường & Ổn định", "Tổng hợp số liệu tuần đầu, nạp danh sách khách hàng cũ vào hệ thống chăm sóc tự động theo mùa vụ, bàn giao vận hành ổn định.")
    ]
    for r_idx, data in enumerate(rows_wk, start=1):
        for c_idx, text in enumerate(data):
            cell = tbl_wk.cell(r_idx, c_idx)
            cell.width = Inches(hdrs_wk[c_idx][1])
            cell.paragraphs[0].add_run(text)
            set_cell_margins(cell, top=75, bottom=75, left=95, right=95)
            if r_idx % 2 == 0:
                set_cell_background(cell, "F8FAFC")

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    # ==========================================
    # PHẦN 4: PHÂN CÔNG TRÁCH NHIỆM GIỮA HAI BÊN
    # ==========================================
    h4 = doc.add_heading(level=1)
    r_h4 = h4.add_run("PHẦN 4: PHÂN CÔNG TRÁCH NHIỆM GIỮA HAI BÊN")
    r_h4.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
    r_h4.font.size = Pt(13)

    tbl_resp = doc.add_table(rows=5, cols=3)
    tbl_resp.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_resp.autofit = False

    hdrs_resp = [("Nội dung công việc", 1.5), ("Trách nhiệm của Nova", 2.7), ("Trách nhiệm của Sen Xanh Group", 2.7)]
    for i, (title, w) in enumerate(hdrs_resp):
        cell = tbl_resp.cell(0, i)
        cell.width = Inches(w)
        cell.paragraphs[0].add_run(title).bold = True
        set_cell_background(cell, "1E3A8A")
        cell.paragraphs[0].runs[0].font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_margins(cell, top=90, bottom=90, left=110, right=110)

    rows_resp = [
        ("Hạ tầng phần mềm", "Chịu trách nhiệm toàn bộ hệ thống máy chủ, cài đặt công nghệ, bảo trì và đảm bảo phần mềm chạy ổn định 24/7.", "Cung cấp quyền truy cập Fanpage, Zalo và thư mục Google Drive chứa ảnh sự kiện."),
        ("Sản xuất và đăng video", "Tự động cắt dựng, lồng nhạc, giọng đọc thuyết minh, chữ chạy và đăng lên các kênh theo lịch.", "Đưa ảnh và video chất lượng tốt lên Google Drive sau các chương trình."),
        ("Tiếp nhận và bảo vệ khách", "Đảm bảo phản hồi nhanh dưới 30 giây, tự động ẩn số điện thoại dưới 2 giây và bắn dữ liệu về Zalo.", "Cung cấp thông tin giá cơ bản, điểm nổi bật của dịch vụ và phản hồi kịch bản tư vấn."),
        ("Tư vấn và chốt hợp đồng", "Đôn đốc kỹ thuật và thông báo nhắc nhở nếu có thông tin khách chưa được xử lý.", "Nhân viên kinh doanh chủ động gọi điện tư vấn chi tiết và ký hợp đồng với khách hàng.")
    ]
    for r_idx, data in enumerate(rows_resp, start=1):
        for c_idx, text in enumerate(data):
            cell = tbl_resp.cell(r_idx, c_idx)
            cell.width = Inches(hdrs_resp[c_idx][1])
            cell.paragraphs[0].add_run(text)
            set_cell_margins(cell, top=75, bottom=75, left=95, right=95)
            if r_idx % 2 == 0:
                set_cell_background(cell, "F8FAFC")

    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    # ==========================================
    # PHẦN 5: CHI PHÍ TRIỂN KHAI VÀ CAM KẾT CHẤT LƯỢNG
    # ==========================================
    h5 = doc.add_heading(level=1)
    r_h5 = h5.add_run("PHẦN 5: CHI PHÍ TRIỂN KHAI VÀ CAM KẾT CHẤT LƯỢNG")
    r_h5.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
    r_h5.font.size = Pt(13)

    tbl_cost = doc.add_table(rows=1, cols=1)
    tbl_cost.alignment = WD_TABLE_ALIGNMENT.CENTER
    tbl_cost.autofit = False
    c_cost = tbl_cost.cell(0, 0)
    c_cost.width = Inches(6.9)
    set_cell_background(c_cost, "EFF6FF")
    set_cell_margins(c_cost, top=140, bottom=140, left=180, right=180)
    
    cp_c = c_cost.paragraphs[0]
    cp_c.paragraph_format.space_after = Pt(2)
    r_c1 = cp_c.add_run("GÓI HỢP TÁC TRỌN GÓI HÀNG THÁNG:\n")
    r_c1.bold = True
    r_c1.font.size = Pt(11)
    r_c1.font.color.rgb = RGBColor(0x1E, 0x3A, 0x8A)
    
    r_c2 = cp_c.add_run("Chi phí đề xuất: 6.900.000 đ – 7.900.000 đ / tháng\n")
    r_c2.bold = True
    r_c2.font.size = Pt(12.5)
    r_c2.font.color.rgb = RGBColor(0x16, 0xA3, 0x4A)
    
    r_c3 = cp_c.add_run("Bao gồm toàn bộ: Phí bản quyền giọng đọc truyền cảm, máy chủ vận hành liên tục 24/7, định mức 15-25 video ngắn hoàn thiện mỗi tháng, hệ thống tiếp nhận khách tức thì, tính năng tự động ẩn số điện thoại bảo vệ khách hàng và chuyên viên kỹ thuật hỗ trợ hàng tuần.")
    r_c3.font.size = Pt(9.5)
    r_c3.font.color.rgb = RGBColor(0x33, 0x41, 0x55)

    doc.add_paragraph().paragraph_format.space_after = Pt(4)

    doc.add_paragraph("Cam kết chất lượng dịch vụ cụ thể:")
    sla = [
        "Hệ thống vận hành liên tục 24/7 với độ ổn định đạt trên 99.5%.",
        "Tốc độ trả lời tin nhắn tự động trung bình dưới 30 giây.",
        "Thời gian tự động ẩn bình luận chứa số điện thoại trên Fanpage dưới 2 giây.",
        "Đảm bảo sản xuất và đăng tải từ 15 đến 25 video ngắn hoàn thiện mỗi tháng.",
        "Gửi báo cáo số liệu tổng kết tình hình hoạt động định kỳ vào thứ Hai hàng tuần."
    ]
    for s in sla:
        p = doc.add_paragraph(style='List Bullet')
        p.paragraph_format.space_after = Pt(2)
        p.add_run(s)

    # Footer note
    p_ft = doc.add_paragraph()
    p_ft.paragraph_format.space_before = Pt(20)
    r_ft = p_ft.add_run("Tài liệu được xây dựng bởi Nova dành riêng cho đối tác Sen Xanh Group.\nĐầu mối liên hệ trực tiếp: Lê Phan Anh (Vincent) - 098.xxx.xxxx")
    r_ft.italic = True
    r_ft.font.size = Pt(9)
    r_ft.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    # Lưu file docx
    out_paths = [
        Path(r"C:/Users/Admin/Desktop/Nova\brains\Brain Default\exports\De_An_Trien_Khai_AI_Automation_Sen_Xanh.docx"),
        Path(r"C:/Users/Admin/Desktop/Nova\docs\De_An_Trien_Khai_AI_Automation_Sen_Xanh.docx")
    ]
    for p in out_paths:
        p.parent.mkdir(parents=True, exist_ok=True)
        doc.save(str(p))
        print("  -> Đã lưu file Word mới tại:", p)

    return out_paths[1]

def update_google_doc_and_files():
    print("[1/2] Xuất bản file Word docx chuẩn căn giữa 100%...")
    docx_file = create_clean_docx()

    # Đọc bytes docx
    with open(docx_file, "rb") as f:
        docx_bytes = f.read()

    # 2. Update trực tiếp Google Doc online qua PATCH docx binary
    print(f"[2/2] Cập nhật nội dung trực tiếp vào Google Doc ID: {FILE_ID}...")
    token = google_sheets_manager.get_valid_access_token()
    req = urllib.request.Request(
        f"https://www.googleapis.com/upload/drive/v3/files/{FILE_ID}?uploadType=media",
        data=docx_bytes,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        },
        method="PATCH"
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        res = json.loads(resp.read().decode("utf-8"))
        print("  -> Cập nhật Google Doc thành công! File ID:", res.get("id"))

if __name__ == "__main__":
    update_google_doc_and_files()
