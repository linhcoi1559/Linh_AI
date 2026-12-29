# -*- coding: utf-8 -*-
"""
Script update Google Sheet cho Kế hoạch Nội dung & Marketing Tháng 11 - Chả Cá Phố Hàng
CHÍNH XÁC 100% THEO BRIEF CỦA CHỊ ĐẶNG UYỂN SAN:
1. Ưu đãi Tháng 11:
   - Giảm 10% cho hóa đơn từ 499.000 đ
   - Giảm 15% cho hóa đơn từ 999.000 đ
   - Áp dụng TẤT CẢ CÁC NGÀY TRONG TUẦN cho khách đặt bàn trước
2. Tần suất xuất bản:
   - 2 BÀI / NGÀY (Trưa 11:30 & Chiều tối 17:30)
3. Trọng tâm:
   - Kế hoạch & chiến lược marketing của tuần này (14 bài cho 7 ngày từ Thứ 2 đến Chủ Nhật)
"""

import sys
sys.path.insert(0, r"C:/Users/Admin/Desktop/Nova\server")
import google_sheets_manager as gsm

SPREADSHEET_ID = "1ixBun1QiQZbauQL7s0uANbkgZ53zwJ069FWsWdTXDag"

# TAB 1: Tổng quan chiến lược & Quy chuẩn thương hiệu
tab1_rows = [
    ["HẠNG MỤC CHIẾN LƯỢC", "NỘI DUNG ĐỊNH HƯỚNG CHI TIẾT (CHUẨN 100% BRIEF CHỊ UYỂN SAN)", "QUY CHUẨN VẬN HÀNH & KPI"],
    [
        "1. Định vị thương hiệu & Tuyên ngôn",
        "Chả Cá Phố Hàng - Tinh hoa chả cá lăng nướng than hoa Phố Cổ đổ bộ Long Biên.\n"
        "Mang trọn vẹn phong vị ẩm thực Hà Thành xưa qua bên kia sông Hồng: chảo gang xèo xèo bốc khói, thớ cá lăng tươi vàng ruộm mọng nước, thì là hành hoa ngập tràn, mắm tôm đánh bông gia truyền trong không gian ấm cúng chớm đông.",
        "Thông điệp định vị: 'Muốn ăn chả cá phố cổ ngon đúng điệu, chẳng cần vượt cầu sang phố - ghé ngay 63 Hồng Tiến'.\n"
        "Tone & Mood: Ấm áp, mộc mạc, gần gũi, tôn vinh nghệ thuật ẩm thực truyền thống, chuẩn vị nhưng giá cực kỳ hợp lý."
    ],
    [
        "2. Đòn bẩy chuyển đổi (Ưu đãi Tháng 11 chuẩn chị Uyển San)",
        "CHƯƠNG TRÌNH TRI ÂN THÁNG 11 ĐẶC BIỆT:\n"
        "- GIẢM NGAY 10% cho hóa đơn từ 499.000 đ.\n"
        "- GIẢM NGAY 15% cho hóa đơn từ 999.000 đ.\n"
        "- ĐIỀU KIỆN ÁP DỤNG: Áp dụng TẤT CẢ CÁC NGÀY TRONG TUẦN (Thứ 2 đến Chủ Nhật) cho các bàn có ĐẶT BÀN TRƯỚC qua Hotline 0365956336 hoặc Inbox Fanpage.",
        "Mục tiêu kinh doanh: Kéo khách đều đặn mọi ngày trong tuần, kích thích tăng giá trị đơn hàng (AOV) bằng đòn bẩy bậc thang 499k (nhóm 3-4 người) và 999k (nhóm 6-8 người).\n"
        "Yêu cầu tiếp nhận: Luôn nhắc khách đặt bàn trước tối thiểu 30 phút để Bếp chuẩn bị cá tươi và áp dụng đúng mã giảm giá."
    ],
    [
        "3. Tứ trụ thực đơn (Core Menu USP)",
        "1) Chả cá lăng nướng than hoa: 100% cá lăng sông tươi sống lọc sạch xương, tẩm ướp nghệ mẻ gia truyền, nướng sơ than hoa xém cạnh, khách vào mới đảo chảo gang bốc khói.\n"
        "2) Dạ dày cá lăng giòn sần sật: Món nhắm 'cực phẩm' hiếm có, đảo hành thì là giòn tan đưa bia, đưa rượu.\n"
        "3) Lẩu đầu cá lăng măng cay: Nước dùng thanh ngọt hầm từ xương cá lăng, chua dịu măng tươi, thơm cay ớt hiểm xua tan cái lạnh.\n"
        "4) Mắm tôm đánh bông sủi bọt tím: Tinh túy đất phố cổ, rưới mỡ sôi nóng hổi, vắt quất tươi, ớt chỉ thiên cay nồng.",
        "Cam kết nguyên liệu: Không sử dụng cá đông lạnh bở nát. Khách kiểm tra độ dai ngọt của thớ cá ngay tại bàn.\n"
        "Quy cách phục vụ: Nhân viên hỗ trợ đảo chảo tại bàn, châm thêm hành thì là miễn phí thoải mái."
    ],
    [
        "4. Đối tượng khách hàng mục tiêu",
        "- Nhóm 1: Dân văn phòng, công sở khu vực Long Biên, Bồ Đề, Nguyễn Văn Cừ, Hoàng Như Tiếp (độ tuổi 25 - 45) ăn trưa đồng nghiệp, liên hoan phòng ban (dễ đạt mốc 499k-999k để nhận giảm 10%-15%).\n"
        "- Nhóm 2: Gia đình trẻ, cư dân các khu đô thị Berriver, Mipec Riverside, Khai Sơn, Vinhomes Riverside tìm quán ăn ấm cúng tối các ngày trong tuần và cuối tuần.\n"
        "- Nhóm 3: Khách tiếp đối tác, bạn bè cần không gian lịch sự, yên tĩnh, có bãi đỗ xe ô tô rộng rãi, không phải chen chúc phố cổ.",
        "Bán kính truyền thông trọng điểm: 5 - 8km quanh 63 Hồng Tiến.\n"
        "Hành vi khách hàng: Thích chụp ảnh bàn ăn bốc khói, nhạy cảm với chỗ đỗ ô tô (rất sợ vào phố cổ không có chỗ gửi xe)."
    ],
    [
        "5. Tần suất xuất bản & Khung giờ vàng (Chuẩn 2 bài/ngày theo chị Uyển San)",
        "Tần suất xuất bản: Đúng 2 BÀI / NGÀY (Tổng 14 bài trong tuần chiến lược).\n"
        "- Khung giờ 1 (Buổi trưa): 11:15 - 11:45 (Tác động đúng cơn đói trưa văn phòng, kéo khách ăn trưa hoặc đặt bàn trước cho bữa tối).\n"
        "- Khung giờ 2 (Buổi chiều tối): 17:15 - 18:00 (Tác động giờ tan tầm, kéo các cuộc tụ họp gia đình, bạn bè buổi tối).\n"
        "- Tỷ lệ nội dung: 50% Video Reels trải nghiệm chảo gang bốc khói, 35% Bài ảnh phân tích chuyên sâu nguyên liệu và không gian, 15% Đòn bẩy ưu đãi 499k/999k.",
        "Mục tiêu tuần: Tạo nhịp xuất bản dày dặn, liên tục phủ sóng Newfeed khách hàng quanh khu vực Long Biên."
    ],
    [
        "6. Cơ sở vật chất & Tiện ích vượt trội",
        "- Địa chỉ: Số 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội.\n"
        "- Hotline đặt bàn: 0365956336.\n"
        "- Bãi đỗ xe: Mặt tiền rộng rãi, ô tô và xe máy đỗ ngay trước cửa quán hoàn toàn MIỄN PHÍ, có nhân viên bảo vệ đón tiếp, xi-nhan hướng dẫn nhiệt tình.\n"
        "- Không gian: Phong cách gỗ ấm cúng, bàn tròn gia đình và dãy bàn dài liên hoan công ty, hệ thống hút mùi và điều hòa mát mẻ.",
        "Lợi thế cạnh tranh số 1 so với quán chả cá Phố Cổ: Đỗ ô tô cửa quán thoải mái không mất 50k-100k gửi xe, không lo tắc cầu Chương Dương / Long Biên."
    ],
]

# TAB 2: Kế hoạch 14 bài chi tiết của tuần này (2 bài/ngày, bám sát 100% brief chị Uyển San)
tab2_rows = [
    [
        "STT",
        "Thứ & Thời gian đăng",
        "Tuyến nội dung & Mục tiêu",
        "Định dạng Media & Thời lượng",
        "Tiêu đề / Hook 3s đầu",
        "Kịch bản Caption hoàn chỉnh (Sẵn sàng đăng ngay)",
        "Kịch bản chi tiết Reels / Phân cảnh Media & Lời thoại",
        "Chi tiết Visual / Text chèn ảnh / Bối cảnh",
        "Đòn bẩy CTA & Điều hướng",
    ],
    [
        "1",
        "Thứ 2\n11:30 (Trưa)",
        "Tuyến 1: Công bố ưu đãi Tháng 11\nMục tiêu: Bùng nổ thông tin ưu đãi bậc thang 10%-15% cho tuần mới.",
        "Poster thiết kế nhận diện\n(1 ảnh chỉn chu)",
        "Tháng 11 chớm đông: Giảm tới 15% hóa đơn chả cá lăng chuẩn vị phố cổ",
        "Tháng 11 chớm đông: Giảm tới 15% hóa đơn chả cá lăng chuẩn vị phố cổ.\n\n"
        "Những ngày đầu đông se lạnh, không gì tuyệt vời hơn là ngồi quây quần bên chảo chả cá lăng nướng than hoa xèo xèo bốc khói, nhâm nhi cùng đồng nghiệp và người thân.\n\n"
        "Chào đón tháng 11, Chả Cá Phố Hàng dành tặng chương trình ưu đãi đặc quyền:\n"
        "GIẢM NGAY 10% cho hóa đơn từ 499.000 đ.\n"
        "GIẢM NGAY 15% cho hóa đơn từ 999.000 đ.\n"
        "Đặc biệt: Ưu đãi áp dụng TẤT CẢ CÁC NGÀY TRONG TUẦN dành riêng cho khách hàng ĐẶT BÀN TRƯỚC.\n\n"
        "Từng miếng cá lăng tươi sống ngọt mọng thịt, nướng than hoa thơm nức mũi, chao cùng thì là hành hoa xanh mướt và chấm bát mắm tôm đánh bông sủi bọt tím gia truyền.\n\n"
        "Lên kèo đặt bàn trước 30 phút để nhận trọn vẹn ưu đãi trưa nay nhé cả nhà.\n"
        "Hotline: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội (Bãi đỗ ô tô miễn phí trước cửa)\n\n"
        "#chacaphohang #uudaithang11 #chacalanging #longbienfood #giamgia15pt",
        "Thiết kế Poster nhận diện:\n"
        "- Trung tâm: Chảo cá lăng vàng ruộm bốc khói nghi ngút trên bàn gỗ ấm áp.\n"
        "- Dải text nổi bật: 'ƯU ĐÃI THÁNG 11: GIẢM 10% TỪ 499K - GIẢM 15% TỪ 999K - ÁP DỤNG CẢ TUẦN KHI ĐẶT TRƯỚC'.\n"
        "- Chân poster: Hotline 0365956336 và địa chỉ 63 Hồng Tiến rõ ràng.",
        "Poster chuyên nghiệp tông đỏ ấm và vàng nghệ, chuẩn nhận diện Chả Cá Phố Hàng.",
        "Khách chỉ cần gọi hotline hoặc nhắn tin fanpage đặt bàn trước 30 phút để giữ ưu đãi.",
    ],
    [
        "2",
        "Thứ 2\n17:30 (Tối)",
        "Tuyến 2: Trải nghiệm ẩm thực & ASMR\nMục tiêu: Kéo khách ăn tối tan làm bằng âm thanh chảo gang xèo xèo.",
        "Video Reels ASMR\n(20 giây, 9:16)",
        "Âm thanh xèo xèo này chính là thứ xua tan mọi mệt mỏi ngày đầu tuần",
        "Âm thanh xèo xèo này chính là thứ xua tan mọi mệt mỏi ngày đầu tuần.\n\n"
        "Tan làm trời trở gió, bước vào quán nghe tiếng chảo gang reo vui, ngửi mùi hành hoa quyện cùng thì là và mùi cá lăng nướng than hoa nức mũi là thấy lòng nhẹ nhõm hẳn.\n\n"
        "Một suất chả cá đầy đặn, thêm đĩa dạ dày cá lăng giòn sần sật đưa bia, rưới thìa mắm tôm đánh bông béo ngậy quất cay nồng... ngon quên lối về.\n\n"
        "Đừng quên ưu đãi Tháng 11 của Phố Hàng:\n"
        "- Giảm 10% hóa đơn từ 499k\n"
        "- Giảm 15% hóa đơn từ 999k\n"
        "- Áp dụng tất cả các ngày trong tuần cho bàn đặt trước.\n\n"
        "Bãi đỗ ô tô ngay trước cửa, nhân viên đón chu đáo, an tâm thưởng thức bữa tối nhé cả nhà.\n\n"
        "Hotline đặt bàn tối: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #asmrfood #chacalanging #longbienfood #amthuchanoi",
        "Kịch bản Reels 20s ASMR:\n"
        "- 0-3s: Âm thanh xèo xèo chân thực khi đổ đĩa thì là hành hoa vào chảo gang sôi tăm tắp. Text: 'TIẾNG REO ẤM BỤNG ĐẦU ĐÔNG'.\n"
        "- 4-10s: Cận cảnh đôi đũa lật mặt miếng cá lăng vàng ruộm, thớ cá mọng nước bốc khói.\n"
        "- 11-16s: Chấm ngập miếng cá vào bát mắm tôm sủi bọt tím, đưa vào miệng thưởng thức.\n"
        "- 17-20s: Hiện bảng ưu đãi Giảm 10% từ 499k - Giảm 15% từ 999k và hotline 0365956336.",
        "Âm thanh thực tế 100%, không lồng nhạc nền ồn ào.",
        "Hướng dẫn gọi hotline đặt chỗ trước khi qua quán.",
    ],
    [
        "3",
        "Thứ 3\n11:30 (Trưa)",
        "Tuyến 3: Kể chuyện nguyên liệu thật\nMục tiêu: Xây dựng niềm tin vững chắc, làm rõ vì sao cá ngọt mọng không bở nát.",
        "Bài ảnh Carousel\n(4 ảnh chất lượng)",
        "Cá vàng không khó. Khó là vàng mà thịt bên trong vẫn ngọt mọng",
        "Cá vàng không khó. Khó là vàng mà thịt bên trong vẫn ngọt mọng.\n\n"
        "Nhiều người ngại ăn chả cá vì sợ hai điều: một là cá đông lạnh bở rụi, hai là tẩm bột quá dày làm mất đi vị ngọt nguyên bản.\n\n"
        "Ở Chả Cá Phố Hàng, từng con cá lăng sông khỏe khoắn được lọc sạch xương ngay trong ngày. Thớ thịt chắc nịch, tẩm ướp nghệ tươi và mẻ ngấu vừa vặn theo công thức gia truyền.\n\n"
        "Nướng than hoa vừa xém cạnh để khóa chặt lớp mỡ cá tự nhiên. Khách vào bàn mới đảo chảo nóng, lớp ngoài se giòn thơm nức, trong lại ngọt lịm và mọng nước.\n\n"
        "Trưa nay rủ bạn bè ghé 63 Hồng Tiến thưởng thức nhé. Bàn từ 3-4 người hóa đơn từ 499k là được giảm ngay 10% khi đặt trước rồi ạ.\n\n"
        "Hotline: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #chuyencuabep #calangtuoisong #longbienfood #amthuchanoi",
        "Phân cảnh 4 ảnh Carousel:\n"
        "- Ảnh 1: Miếng cá lăng vàng ươm còn bốc khói nghi ngút trên đũa.\n"
        "- Ảnh 2: Thớ cá lăng tươi sống thái quân cờ dày dặn, hồng hào chưa ướp.\n"
        "- Ảnh 3: Bếp than hoa đỏ lửa nướng sơ cá xém cạnh thơm lừng.\n"
        "- Ảnh 4: Chảo gang ngập tràn hành hoa và thì là xanh ngắt đang sôi tăm tắp.",
        "Khung ảnh thương hiệu thanh lịch, màu sắc ấm cúng tự nhiên.",
        "Gợi ý đi nhóm trưa để dễ dàng nhận ưu đãi giảm 10% từ 499k.",
    ],
    [
        "4",
        "Thứ 3\n17:30 (Tối)",
        "Tuyến 2: Đòn bẩy hóa đơn 499k\nMục tiêu: Hướng dẫn gọi món thông minh cho nhóm 3-4 người để được giảm 10%.",
        "Video Reels ngắn\n(20 giây, 9:16)",
        "Bí kíp ăn chả cá no nê bàn 4 người mà vẫn được giảm 10% hóa đơn",
        "Bí kíp ăn chả cá no nê bàn 4 người mà vẫn được giảm 10% hóa đơn.\n\n"
        "Đi ăn 3-4 người thì gọi thế nào để vừa đẫy đà no nê, vừa chạm mốc nhận ưu đãi của Phố Hàng?\n\n"
        "Bếp gợi ý ngay combo 'chuẩn bài':\n"
        "- 3 - 4 suất chả cá lăng nướng than hoa thơm lừng.\n"
        "- 1 đĩa Dạ Dày Cá Lăng giòn sần sật nhắm bia cực bén.\n"
        "- Bún rối trắng muốt, lạc rang bùi ngậy và thì là hành hoa thêm thoải mái.\n\n"
        "Tổng hóa đơn vừa vặn vượt mốc 499.000 đ là được GIẢM NGAY 10% trên tổng bill khi đặt bàn trước.\n\n"
        "Ngon miệng, ấm bụng mà lại cực kỳ kinh tế cho buổi tối sum vầy.\n\n"
        "Hotline giữ bàn: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #combotietskiem #giamgia10pt #chacalanging #longbienangikhong",
        "Kịch bản Reels 20s Combo 499k:\n"
        "- 0-3s: Bàn ăn 4 người đầy ắp món ăn nóng hổi bốc khói. Text: 'COMBO 4 NGƯỜI CHẠM MỐC GIẢM 10%'.\n"
        "- 4-10s: Cận cảnh từng món trong combo: chảo chả cá sôi sùng sục, đĩa dạ dày cá xào thì là giòn rụm.\n"
        "- 11-15s: Nhân viên đưa hóa đơn đã chiết khấu 10%, khách cười vui vẻ chạm cốc.\n"
        "- 16-20s: Thông tin ưu đãi Tháng 11: Giảm 10% từ 499k - Giảm 15% từ 999k - Hotline 0365956336.",
        "Góc máy tươi vui, thể hiện sự thoải mái và giá trị vượt trội.",
        "Đặt bàn trước để Bếp chuẩn bị bàn đẹp và áp dụng ngay ưu đãi 10%.",
    ],
    [
        "5",
        "Thứ 4\n11:30 (Trưa)",
        "Tuyến 3: Món ăn kèm đặc sắc (Dạ dày cá)\nMục tiêu: Giới thiệu món nhắm độc đáo, kích thích gọi thêm món nâng bill.",
        "Video Reels ngắn\n(20 giây, 9:16)",
        "Ăn chả cá mà quên gọi Dạ Dày Cá Lăng thì thiếu mất nửa phần thi vị",
        "Ăn chả cá mà quên gọi Dạ Dày Cá Lăng thì thiếu mất nửa phần thi vị.\n\n"
        "Nếu chả cá lăng nướng than hoa cuốn hút bởi vị ngọt mọng béo ngậy, thì Dạ Dày Cá Lăng lại là món ăn khiến dân sành ăn mê mẩn bởi độ giòn sần sật khó cưỡng.\n\n"
        "Dạ dày cá được làm sạch tỉ mỉ, trắng tinh. Thả vào chảo xào nhanh cùng hành hoa và thì là, dạ dày cá săn lại, giòn tan trong miệng mà không hề bị dai hay ngấy.\n\n"
        "Chấm miếng dạ dày cá vào bát mắm tôm cay nồng, nhấp thêm ngụm bia tươi thì đúng là cực phẩm trưa trở gió.\n\n"
        "Gọi thêm một đĩa dạ dày cá vừa giúp bàn ăn thêm tròn vị, vừa dễ dàng chạm mốc hóa đơn 499k để nhận ngay GIẢM 10% nha cả nhà.\n\n"
        "Hotline: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #daydaycalang #monnhamngon #longbienfood #amthuchanoi",
        "Kịch bản Reels 20s Dạ dày cá:\n"
        "- 0-3s: Cận cảnh đĩa dạ dày cá lăng tươi trắng giòn được đổ nhanh vào chảo gang bốc khói.\n"
        "- 4-10s: Tiếng xào sần sật, đũa đảo nhanh tay với thì là xanh ngắt. Text: 'DẠ DÀY CÁ LĂNG GIÒN SẦN SẬT'.\n"
        "- 11-16s: Miếng dạ dày cá chấm ngập mắm tôm, đưa lên sát ống kính khoe độ giòn bóng bẩy.\n"
        "- 17-20s: Khách thưởng thức nhai phát ra tiếng rôm rốp giòn tan cực đã tai. Hiện hotline 0365956336.",
        "Âm thanh nhai giòn và tiếng xào chân thực.",
        "Khuyên khách nhắn trước khi đặt bàn để Bếp giữ phần dạ dày cá tươi trong ngày.",
    ],
    [
        "6",
        "Thứ 4\n17:30 (Tối)",
        "Tuyến 4: Tiện ích bãi đỗ xe ô tô\nMục tiêu: Giải quyết triệt để nỗi lo gửi xe, thu hút khách gia đình và xe hơi khu Long Biên.",
        "Album ảnh thực tế\n(3 ảnh mặt tiền & xe)",
        "Thèm chả cá phố cổ mà sợ tìm chỗ đỗ ô tô? Ghé ngay 63 Hồng Tiến",
        "Thèm chả cá phố cổ mà sợ tìm chỗ đỗ ô tô? Ghé ngay 63 Hồng Tiến.\n\n"
        "Mỗi lần thèm ăn chả cá Hà Nội, ngại nhất cảnh lái ô tô vượt cầu sang phố: đường tắc, phố chật, tìm chỗ gửi xe mất cả trăm nghìn mà phải đi bộ xa ngái.\n\n"
        "Ở Chả Cá Phố Hàng - 63 Hồng Tiến, việc đi ăn chả cá thảnh thơi hơn rất nhiều:\n"
        "- Mặt tiền thoáng rộng, bãi đỗ ô tô và xe máy ngay trước cửa quán hoàn toàn MIỄN PHÍ.\n"
        "- Nhân viên bảo vệ đón tận cửa, xi-nhan hướng dẫn nhiệt tình, an tâm tuyệt đối.\n"
        "- Không gian ấm cúng, máy lạnh thông thoáng, giữ trọn vẹn hương vị chả cá than hoa truyền thống.\n\n"
        "Đặc biệt trong Tháng 11: Đi cả nhà hóa đơn từ 499k giảm 10%, từ 999k giảm 15% khi đặt bàn trước.\n\n"
        "Tối nay thảnh thơi lái xe đưa gia đình sang đổi gió nhé cả nhà.\n\n"
        "Hotline: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #bandochoto #chacalongbien #nhahanglongbien #amthuchanoi",
        "Phân cảnh 3 ảnh thực tế bãi xe:\n"
        "- Ảnh 1: Mặt tiền quán 63 Hồng Tiến với 3 chiếc ô tô đậu ngay ngắn trước cửa, bảo vệ tươi cười mở cửa xe cho khách.\n"
        "- Ảnh 2: Không gian bên trong quán sáng sủa, ấm cúng với dãy bàn gia đình lịch sự.\n"
        "- Ảnh 3: Mâm chả cá lăng nóng hổi bốc khói đang sẵn sàng phục vụ.",
        "Ảnh góc rộng, chân thực, làm nổi bật tiện ích đỗ xe dễ dàng vượt trội so với phố cổ.",
        "Đặt bàn trước để bảo vệ giữ chỗ đỗ xe thuận tiện nhất ngay trước cửa quán.",
    ],
    [
        "7",
        "Thứ 5\n11:30 (Trưa)",
        "Tuyến 1: Nghệ thuật ẩm thực mắm tôm\nMục tiêu: Khẳng định cái tâm và sự tinh tế của người làm bếp phố cổ.",
        "Bài ảnh Carousel\n(4 ảnh nghệ thuật)",
        "Mắm tôm chuẩn vị: Linh hồn làm nên đẳng cấp của Chả Cá Phố Hàng",
        "Mắm tôm chuẩn vị: Linh hồn làm nên đẳng cấp của Chả Cá Phố Hàng.\n\n"
        "Miếng cá lăng có tươi đến mấy mà bát mắm tôm pha vụng thì bữa chả cá coi như mất đi một nửa linh hồn.\n\n"
        "Ở Phố Hàng, bát mắm tôm mang ra cho khách luôn phải đạt chuẩn ba điều tinh tế:\n"
        "1. Mắm tôm loại 1 truyền thống có màu tím sim tự nhiên, thơm dịu không tanh gắt.\n"
        "2. Được đánh bông tay cùng chút rượu trắng và đường cát, tạo nên lớp bọt mịn màng như mây.\n"
        "3. Rót thêm một thìa mỡ sôi nóng hổi từ chảo cá, vắt quất tươi và thêm lát ớt chỉ thiên cay nồng.\n\n"
        "Chấm miếng cá lăng vào bát mắm ấy, vị mặn mòi ngọt sâu lan tỏa khắp khoang miệng, đượm đà khó quên.\n\n"
        "(Quán có sẵn nước mắm tỏi ớt chua ngọt thanh tao cho khách không dùng mắm tôm nhé ạ).\n\n"
        "Trưa nay ghé 63 Hồng Tiến cảm nhận phong vị Hà Thành đích thực nha.\n\n"
        "Hotline: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #mamtomdanhbong #tinhhoaphoco #chacalanging #longbienfood",
        "Phân cảnh 4 ảnh Carousel mắm tôm:\n"
        "- Ảnh 1: Bát mắm tôm tím sủi bọt mịn màng, điểm xuyết vài lát ớt đỏ tươi và cọng thì là non.\n"
        "- Ảnh 2: Đầu bếp rót một thìa mỡ sôi nóng bỏng từ chảo cá vào bát mắm tôm, khói thơm bốc lên.\n"
        "- Ảnh 3: Miếng chả cá vàng ruộm được chấm chạm vào lớp bọt mắm tôm sánh quyện.\n"
        "- Ảnh 4: Bát nước mắm tỏi ớt chua ngọt trong vắt dành riêng cho khách không ăn mắm tôm.",
        "Chụp cận cảnh nghệ thuật, làm nổi bật kết cấu bọt mắm tôm bồng bềnh.",
        "Khách không ăn mắm tôm cứ yên tâm đặt bàn, quán luôn chuẩn bị sẵn nước mắm chấm chua ngọt chuẩn vị.",
    ],
    [
        "8",
        "Thứ 5\n17:30 (Tối)",
        "Tuyến 2: Đòn bẩy hóa đơn 999k\nMục tiêu: Thúc đẩy các bàn tiệc đông người (6-8 khách) chạm mốc giảm 15%.",
        "Ảnh thiết kế bàn tiệc\n(1 ảnh tiệc đông vui)",
        "Tụ họp đông vui: Hóa đơn từ 999k được GIẢM NGAY 15% trọn vẹn",
        "Tụ họp đông vui: Hóa đơn từ 999k được GIẢM NGAY 15% trọn vẹn.\n\n"
        "Cuối tuần sắp đến, lên kèo liên hoan phòng ban, họp mặt bạn bè hay đại gia đình tại Chả Cá Phố Hàng là lựa chọn vừa ấm cúng vừa cực kỳ hời:\n\n"
        "Với bàn tiệc từ 6 - 8 người:\n"
        "- Thưởng thức chảo cá lăng nướng than hoa không giới hạn.\n"
        "- Đĩa dạ dày cá lăng giòn sần sật nhắm bia cực đã.\n"
        "- Nồi lẩu đầu cá lăng măng cay thanh ngọt xì xụp cuối bữa.\n\n"
        "Chỉ cần hóa đơn chạm mốc từ 999.000 đ là nhận ngay mức CHIẾT KHẤU CAO NHẤT 15% trên toàn bộ hóa đơn.\n\n"
        "Áp dụng tất cả các ngày trong tuần khi đặt bàn trước. Không gian bàn dài rộng rãi, điều hòa hút mùi mát mẻ, đỗ ô tô thoải mái trước cửa.\n\n"
        "Gọi hotline giữ bàn tiệc đẹp nhất tối nay nhé anh chị.\n\n"
        "Hotline: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #giamgia15pt #lienhoanphongban #chacalanging #longbienangikhong",
        "Thiết kế ảnh bàn tiệc đông người:\n"
        "- Bàn tiệc dài 6-8 người đang rôm rả nâng ly, giữa bàn là 2 chảo cá bốc khói và nồi lẩu măng cay.\n"
        "- Badge nổi bật góc ảnh: 'BILL TỪ 999K - GIẢM NGAY 15% TẤT CẢ CÁC NGÀY TRONG TUẦN'.\n"
        "- Thông tin Hotline 0365956336 đặt bàn trước rõ ràng.",
        "Thiết kế phong cách tiệc tùng ấm áp, lịch sự và sang trọng.",
        "Đoàn đông từ 6 người trở lên nên gọi hotline trước 1-2 tiếng để quán chuẩn bị khu vực riêng tư nhất.",
    ],
    [
        "9",
        "Thứ 6\n11:30 (Trưa)",
        "Tuyến 3: Trải nghiệm ăn trưa thứ 6\nMục tiêu: Kéo khách văn phòng xả hơi trưa thứ 6, chuẩn bị bước vào cuối tuần.",
        "Video Reels ngắn\n(20 giây, 9:16)",
        "Trưa Thứ 6 thảnh thơi: Tự thưởng cho mình và đồng nghiệp bữa chả cá ấm nóng",
        "Trưa Thứ 6 thảnh thơi: Tự thưởng cho mình và đồng nghiệp bữa chả cá ấm nóng.\n\n"
        "Gác lại deadline căng thẳng của cả tuần, trưa Thứ 6 rủ anh em cùng phòng sang 63 Hồng Tiến đổi gió với chảo chả cá lăng nướng than hoa thơm nức mũi.\n\n"
        "Miếng cá lăng tươi săn chắc, vàng ươm mọng nước, ăn kèm đĩa bún rối, rắc thêm hạt lạc giòn bùi và chấm thìa mắm tôm đánh bông quất cay nồng... bao nhiêu mệt mỏi đều tan biến hết.\n\n"
        "Đừng quên ưu đãi Tháng 11 của Phố Hàng:\n"
        "- Giảm 10% cho hóa đơn từ 499k\n"
        "- Giảm 15% cho hóa đơn từ 999k\n"
        "- Áp dụng cả tuần cho bàn đặt trước.\n\n"
        "Nhắn tin hoặc gọi hotline đặt bàn trước 30 phút để Bếp giữ chỗ đẹp trưa nay nhé cả nhà.\n\n"
        "Hotline: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #antruathứ6 #chacalanging #vanphonglongbien #amthuchanoi",
        "Kịch bản Reels 20s Trưa thứ 6:\n"
        "- 0-3s: Nhóm đồng nghiệp văn phòng vui vẻ bước vào quán, ngồi vào bàn tiệc bốc khói.\n"
        "- 4-10s: Cận cảnh nhân viên đảo chảo cá xèo xèo, khói thơm bốc nghi ngút làm mờ ống kính.\n"
        "- 11-15s: Mọi người vừa ăn vừa cười nói rôm rả, biểu cảm thích thú khi cắn miếng cá ngọt lịm.\n"
        "- 16-20s: Hiện bảng ưu đãi giảm 10%-15% và hotline đặt bàn 0365956336.",
        "Nhịp điệu nhanh, vui tươi, mang năng lượng xả stress ngày cuối tuần.",
        "Kêu gọi đặt bàn sớm vì trưa Thứ 6 lượng khách công sở thường kín chỗ nhanh.",
    ],
    [
        "10",
        "Thứ 6\n18:00 (Tối)",
        "Tuyến 2: Đòn bẩy tối thứ 6 bùng nổ\nMục tiêu: Lấp đầy toàn bộ công suất quán tối thứ 6, kéo các buổi liên hoan bia rượu bên chảo cá nóng.",
        "Album ảnh bàn tiệc tối\n(4 ảnh lung linh)",
        "Tối Thứ 6: Bia hơi mát lạnh hay Rượu êm bên chảo cá sôi sùng sục?",
        "Tối Thứ 6: Bia hơi mát lạnh hay Rượu êm bên chảo cá sôi sùng sục?\n\n"
        "Những cuộc trò chuyện không hồi kết, những tiếng cười rôm rả bên chảo chả cá bốc khói nghi ngút chính là khoảnh khắc đáng giá nhất của tối Thứ 6.\n\n"
        "Bàn tiệc tại 63 Hồng Tiến đã sẵn sàng đón tiếp cả nhà:\n"
        "- Chảo cá lăng nướng than hoa nóng hổi đảo liên tay.\n"
        "- Dạ dày cá lăng giòn sần sật nhắm bia cực bén.\n"
        "- Lẩu đầu cá lăng măng cay chua ngọt xì xụp ấm lòng ngày lạnh.\n\n"
        "Chỉ cần đặt bàn trước:\n"
        "Hóa đơn từ 499k giảm ngay 10%.\n"
        "Hóa đơn từ 999k giảm ngay 15%.\n"
        "Đỗ ô tô thoải mái trước cửa, an tâm nâng ly không lo chuyện xe cộ.\n\n"
        "Gọi hotline đặt bàn ngay kẻo hết bàn đẹp tối nay nhé anh chị ơi.\n\n"
        "Hotline: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #toithu6 #tieccuoituan #chacalanging #longbienfood",
        "Phân cảnh 4 ảnh tối thứ 6:\n"
        "- Ảnh 1: Không gian quán rực rỡ ánh đèn vàng ấm áp, đông vui nhộn nhịp.\n"
        "- Ảnh 2: Cận cảnh cốc bia tươi sủi bọt bên cạnh chảo chả cá lăng đang sôi sục.\n"
        "- Ảnh 3: Đĩa dạ dày cá lăng giòn sần sật và đĩa lạc rang vàng rộm hấp dẫn.\n"
        "- Ảnh 4: Bàn khách đang nâng ly chúc mừng cuối tuần vui vẻ.",
        "Tone màu ấm áp ban tối, khơi gợi cảm giác sum vầy và thèm ăn nhậu ấm cúng.",
        "Khuyên khách gọi hotline đặt trước ít nhất 1 tiếng để giữ bàn đẹp tối thứ 6.",
    ],
    [
        "11",
        "Thứ 7\n11:30 (Trưa)",
        "Tuyến 1: Văn hóa thưởng thức chả cá\nMục tiêu: Hướng dẫn ăn chả cá đúng điệu Hà Thành, tôn vinh nét sành ăn của thực khách.",
        "Bài viết hướng dẫn & Ảnh\n(4 ảnh chi tiết)",
        "Ăn chả cá thế nào mới đúng điệu người sành ăn đất Hà Thành?",
        "Ăn chả cá thế nào mới đúng điệu người sành ăn đất Hà Thành?\n\n"
        "Chả cá là món ăn đòi hỏi sự tinh tế từ khâu chế biến đến cách thưởng thức. Để cảm nhận trọn vẹn phong vị tại Chả Cá Phố Hàng, cả nhà thử ăn theo đúng 4 bước của người Hà Nội xưa nhé:\n\n"
        "Bước 1: Giữ lửa nhỏ liu riu cho chảo gang luôn sôi tăm tắp. Đợi mỡ cá nóng già mới thả đũa hành hoa và thì là vào đảo nhẹ tay cho vừa chín tới, giữ nguyên màu xanh non.\n"
        "Bước 2: Lấy một nhúm bún rối trắng ngần vào bát nhỏ, rắc vài hạt lạc rang giòn bùi và nhánh rau húng láng thơm nức.\n"
        "Bước 3: Gắp miếng cá lăng vàng ruộm đặt lên trên lớp bún, thêm cọng hành thì là còn đang bóng mỡ nóng hổi.\n"
        "Bước 4: Rưới thìa mắm tôm đã đánh bông sủi bọt quất cay nồng lên trên cùng. Trộn nhẹ và thưởng thức trọn vẹn trong một lần gắp.\n\n"
        "Vị ngọt của cá, vị béo của mỡ mẻ, vị cay nồng của mắm tôm và bùi bùi của lạc rang sẽ hòa quyện làm một, tạo nên ký ức ẩm thực khó quên.\n\n"
        "Ưu đãi Tháng 11 vẫn đang áp dụng cả Thứ 7 và Chủ Nhật: Giảm 10% từ 499k, Giảm 15% từ 999k khi đặt trước.\n\n"
        "Mời cả nhà ghé 63 Hồng Tiến trải nghiệm trưa nay nhé ạ.\n\n"
        "Hotline: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #vanhoaamthuc #cachanchaca #tinhhoahanoi #chacalanging",
        "Phân cảnh 4 ảnh theo 4 bước:\n"
        "- Ảnh 1: Chảo cá lăng sôi tăm tắp với hành thì là xanh mướt.\n"
        "- Ảnh 2: Bát bún trắng muốt điểm xuyết hạt lạc rang vàng nâu và lá húng non.\n"
        "- Ảnh 3: Đôi đũa gắp miếng cá lăng vàng đặt ngay ngắn lên bát bún.\n"
        "- Ảnh 4: Thìa mắm tôm tím sủi bọt đang được rưới nhẹ lên bát chả cá.",
        "Ảnh chụp bố cục tinh tế, phong vị ẩm thực Hà Nội thanh lịch.",
        "Kêu gọi lưu bài viết để làm cẩm nang khi đi ăn cùng bạn bè, đối tác.",
    ],
    [
        "12",
        "Thứ 7\n18:00 (Tối)",
        "Tuyến 3: Lẩu đầu cá lăng măng cay\nMục tiêu: Giới thiệu món lẩu ấm bụng kết thúc bữa ăn, tăng doanh thu trên bàn ăn tối thứ 7.",
        "Video Reels hấp dẫn\n(20 giây, 9:16)",
        "Ăn xong chả cá, nhớ chốt hạ bằng nồi Lẩu Cá Lăng măng cay ấm bụng này",
        "Ăn xong chả cá, nhớ chốt hạ bằng nồi Lẩu Cá Lăng măng cay ấm bụng này.\n\n"
        "Sau khi thưởng thức xong chảo cá lăng nướng than hoa đậm đà, chiếc dạ dày vẫn thòm thèm chút nước dùng nóng hổi thì một nồi Lẩu Đầu Cá Lăng Măng Cay chính là cái kết hoàn hảo nhất.\n\n"
        "Nước dùng hầm kỹ từ xương cá lăng tự nhiên nhiều giờ liền, ngọt thanh đậm đà mà không hề dùng phẩm bột ngọt. Thêm vị chua thanh dịu của măng củ tươi muối chua, chút thơm nồng của hành hoa và ớt cay tê tê nơi đầu lưỡi.\n\n"
        "Nước sôi ùng ục, thả nắm rau cần xanh giòn và chút bún rối vào xì xụp. Vừa húp thìa nước lẩu nóng vừa xuýt xoa giữa cái lạnh thì bao nhiêu cảm giác mệt nhọc đều tan biến.\n\n"
        "Bàn 4-6 người gọi combo Chả cá + Lẩu cá lăng là dễ dàng chạm mốc 499k-999k để nhận ngay GIẢM 10%-15% khi đặt bàn trước nhé cả nhà.\n\n"
        "Hotline: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #laucalang #laumangcay #amthuchanoi #longbienangikhong",
        "Kịch bản Reels 20s Lẩu cá lăng:\n"
        "- 0-3s: Cận cảnh nồi lẩu cá lăng sôi ùng ục, khói nghi ngút bốc lên, nước lẩu vàng óng sóng sánh.\n"
        "- 4-10s: Muôi múc lên khúc đầu cá lăng béo ngậy cùng lát măng củ vàng ruộm thơm ngon.\n"
        "- 11-15s: Thả nắm rau cần xanh mướt vào nồi lẩu, gắp ra bát bún nghi ngút khói.\n"
        "- 16-20s: Khách húp thìa nước lẩu nóng hổi, gật gù khen ngon. Hiện hotline 0365956336.",
        "Âm thanh sôi ùng ục và khói bốc nghi ngút kích thích thị giác tối đa.",
        "Đặt bàn trước tối Thứ 7 để Bếp chuẩn bị nước dùng lẩu thanh ngọt nhất.",
    ],
    [
        "13",
        "Chủ Nhật\n11:15 (Trưa)",
        "Tuyến 4: Bữa cơm gia đình sum vầy\nMục tiêu: Thu hút các gia đình đa thế hệ quây quần ăn trưa Chủ Nhật.",
        "Album ảnh gia đình\n(4 ảnh ấm cúng)",
        "Chủ Nhật sum vầy: Đưa bố mẹ và con trẻ thưởng thức bữa chả cá ấm áp",
        "Chủ Nhật sum vầy: Đưa bố mẹ và con trẻ thưởng thức bữa chả cá ấm áp.\n\n"
        "Chủ Nhật là ngày của gia đình, ngày tạm gác lại mọi lo toan công việc để cùng những người thân yêu nhất ngồi quây quần bên mâm cơm ấm cúng.\n\n"
        "Chả Cá Phố Hàng hân hạnh là điểm hẹn yêu thích của nhiều gia đình bên Long Biên:\n"
        "- Cá lăng tươi ngọt mềm, đã được lọc sạch 100% xương, người lớn tuổi hay trẻ nhỏ đều ăn rất an tâm và ngon miệng.\n"
        "- Không gian quán tông gỗ ấm áp, bàn tròn rộng rãi, điều hòa và hệ thống hút mùi hiện đại không lo ám mùi lên quần áo.\n"
        "- Bãi đỗ xe ô tô thênh thang ngay trước cửa, bố mẹ già hay con nhỏ xuống xe là vào thẳng quán, không phải đi bộ vất vả.\n\n"
        "Chương trình ưu đãi Tháng 11 áp dụng cả Chủ Nhật khi đặt trước:\n"
        "Hóa đơn từ 499k giảm 10%.\n"
        "Hóa đơn từ 999k giảm 15%.\n"
        "Mời cả gia đình ghé 63 Hồng Tiến sum vầy trưa nay nhé ạ.\n\n"
        "Hotline đặt bàn gia đình: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #chacagiadinh #sumvaycuoituan #nhahanglongbien #amthuchanoi",
        "Phân cảnh 4 ảnh gia đình:\n"
        "- Ảnh 1: Đại gia đình 3 thế hệ (ông bà, bố mẹ, con trẻ) vui vẻ bên bàn tiệc chả cá.\n"
        "- Ảnh 2: Em bé háo hức ăn miếng cá lăng mềm ngọt không xương.\n"
        "- Ảnh 3: Bác lớn tuổi cười hiền từ gật gù khen hương vị chuẩn phố cổ xưa.\n"
        "- Ảnh 4: Bãi đỗ ô tô trước cửa quán thuận tiện đón tiếp gia đình.",
        "Hình ảnh chân thực, cảm xúc ấm áp lan tỏa tình thân gia đình.",
        "Khuyên gia đình có người lớn tuổi hoặc trẻ nhỏ đặt trước phòng hoặc bàn tầng 1 cho tiện di chuyển.",
    ],
    [
        "14",
        "Chủ Nhật\n17:30 (Tối)",
        "Tuyến 1: Hậu trường bếp & Chuẩn bị tuần mới\nMục tiêu: Khép lại tuần trọn vẹn, tôn vinh sự tận tâm của đầu bếp, kéo khách đặt bàn tuần tới.",
        "Video Reels ngắn Hậu trường Bếp\n(25 giây, 9:16)",
        "Đằng sau mỗi chảo cá lăng vàng ruộm là cả sự tận tâm từ 6h sáng của người làm bếp",
        "Đằng sau mỗi chảo cá lăng vàng ruộm là cả sự tận tâm từ 6h sáng của người làm bếp.\n\n"
        "Để có được miếng cá lăng vàng ươm, mềm mọng dâng lên bàn ăn phục vụ quý khách, công việc của Bếp Phố Hàng đã bắt đầu từ sáng sớm tinh mơ:\n\n"
        "- Tuyển chọn những con cá lăng sông khỏe mạnh, mình dày, thịt chắc nịch nhập tươi mỗi ngày.\n"
        "- Lọc bỏ tỉ mỉ từng chiếc xương răm nhỏ nhất, chỉ giữ lại phần thịt nạc mọng ngon nhất.\n"
        "- Tẩm ướp cùng nghệ tươi giã tay, mẻ ngấu thơm lừng theo tỷ lệ gia truyền.\n"
        "- Nướng than hoa vừa xém mặt để giữ trọn vẹn vị ngọt tự nhiên của cá.\n\n"
        "Sự tỉ mỉ và cái tâm ấy tạo nên hương vị chả cá làm say lòng biết bao thực khách suốt thời gian qua.\n\n"
        "Ưu đãi Tháng 11 vẫn tiếp tục xuyên suốt tuần mới:\n"
        "- Giảm 10% cho hóa đơn từ 499k\n"
        "- Giảm 15% cho hóa đơn từ 999k\n"
        "- Áp dụng tất cả các ngày trong tuần khi đặt bàn trước.\n\n"
        "Hẹn gặp lại quý khách bên chảo chả cá ấm nồng tại 63 Hồng Tiến nhé ạ.\n\n"
        "Hotline: 0365956336\n"
        "Địa chỉ: 63 Hồng Tiến, Bồ Đề, Long Biên, Hà Nội\n\n"
        "#chacaphohang #chuyencuabep #nghenhanbep #chacalanging #longbienangikhong",
        "Kịch bản Reels 25s Hậu trường bếp:\n"
        "- 0-4s: Bếp trưởng kiểm tra cá lăng tươi sống bơi khỏe lúc sáng sớm. Text: 'TẬN TÂM TỪ 6H SÁNG'.\n"
        "- 5-10s: Dao bếp lướt nhẹ nhàng lọc sạch xương cá thoăn thoắt tạo từng miếng phi lê đẹp mắt.\n"
        "- 11-17s: Trộn đều nghệ vàng tươi và kẹp vào vỉ nướng trên than hoa rực hồng.\n"
        "- 18-22s: Bếp trưởng tươi cười bê chảo cá gang nóng hổi phục vụ bàn tiệc.\n"
        "- 23-25s: Logo Chả Cá Phố Hàng, Hotline 0365956336 và thông tin ưu đãi giảm 10%-15%.",
        "Nhạc nền truyền cảm hứng, tôn vinh nét đẹp lao động ẩm thực thủ công.",
        "Mời khách đặt bàn trước cho tuần mới để Bếp luôn chuẩn bị chu đáo nhất.",
    ],
]

# TAB 3: Quy chuẩn kịch bản tư vấn Messenger chốt khách 24/7 (Cập nhật đúng chính sách giảm 10%-15%)
tab3_rows = [
    [
        "STT",
        "TÌNH HUỐNG / CÂU HỎI CỦA KHÁCH HÀNG",
        "MỤC TIÊU PHẢN HỒI",
        "MẪU CÂU TƯ VẤN CHI TIẾT (COPY DÙNG NGAY)",
        "LƯU Ý NGHIỆP VỤ & NGUYÊN TẮC BẮT BUỘC",
    ],
    [
        "1",
        "Khách hỏi chương trình ưu đãi Tháng 11:\n- 'Quán có ưu đãi gì không em?'\n- 'Chương trình giảm giá áp dụng thế nào vậy?'",
        "Xác nhận ưu đãi bậc thang 10%-15% chuẩn 100% theo brief chị Uyển San, kéo số lượng người và ngày giờ đặt bàn.",
        "Dạ em chào anh/chị ạ! Hiện tại Chả Cá Phố Hàng đang có chương trình tri ân Tháng 11 cực kỳ hấp dẫn:\n\n"
        "- GIẢM NGAY 10% cho hóa đơn từ 499.000 đ.\n"
        "- GIẢM NGAY 15% cho hóa đơn từ 999.000 đ.\n\n"
        "Đặc biệt: Ưu đãi áp dụng TẤT CẢ CÁC NGÀY TRONG TUẦN (cả trưa và tối) dành cho bàn có ĐẶT BÀN TRƯỚC ạ!\n\n"
        "Cá lăng bên em là cá tươi sống nướng than hoa thơm lức, khách vào bàn mới đảo chảo gang nóng hổi bốc khói cùng thì là hành hoa thoải mái ạ.\n\n"
        "Không biết đoàn mình dự định đi mấy người và ghé quán vào ngày nào để em hỗ trợ giữ bàn và áp dụng mã ưu đãi cho mình ạ?",
        "Tuyệt đối tư vấn đúng mức giảm 10% (từ 499k) và 15% (từ 999k), không nhắc chương trình cũ. Luôn kết thúc bằng câu hỏi số lượng người và ngày giờ.",
    ],
    [
        "2",
        "Khách hỏi chỗ đỗ ô tô & vị trí quán:\n- 'Quán có chỗ đỗ ô tô không?'\n- 'Đỗ xe ô tô mất tiền không em?'",
        "Giải tỏa triệt để nỗi sợ đỗ xe ô tô, nhấn mạnh tiện ích miễn phí và an toàn trước cửa.",
        "Dạ quán em ở tại số 63 Hồng Tiến, Bồ Đề, Long Biên ạ. Ngay trước cửa quán có bãi đỗ xe ô tô và xe máy cực kỳ rộng rãi, thoải mái và hoàn toàn MIỄN PHÍ, có nhân viên bảo vệ trông xe chu đáo nên anh/chị an tâm lái xe tới thưởng thức nhé ạ.\n\n"
        "Anh/chị dự kiến ghé lúc mấy giờ để em báo bảo vệ đón mình chu đáo ạ?",
        "Nhấn mạnh 3 từ khóa: RỘNG RÃI - MIỄN PHÍ - BẢO VỆ ĐÓN TẬN NƠI. Đây là lợi thế cạnh tranh cốt lõi so với các quán trên phố cổ.",
    ],
    [
        "3",
        "Khách hỏi thực đơn có món gì ngoài chả cá:\n- 'Ngoài chả cá còn món gì không em?'\n- 'Có lẩu hay dạ dày cá không?'",
        "Tư vấn món ăn kèm đặc sắc (Dạ dày cá lăng, Lẩu cá lăng) để chạm mốc hóa đơn 499k hoặc 999k nhận ưu đãi 10%-15%.",
        "Dạ ngoài chả cá lăng nướng than hoa thơm ngọt trứ danh, quán em còn có món Dạ dày cá lăng giòn sần sật nhắm bia cực bén và Lẩu đầu cá lăng nấu măng cay chua thanh ấm bụng ngày lạnh ạ.\n\n"
        "Thường bàn 3 - 4 người bên em hay dùng combo: 3 - 4 suất chả cá nướng + 1 đĩa dạ dày cá lăng giòn (hóa đơn vừa vặn trên 499k là được GIẢM NGAY 10% luôn ạ).\n\n"
        "Còn bàn đông 6 - 8 người gọi thêm 1 nồi lẩu cá lăng là hóa đơn trên 999k được GIẢM TỚI 15% trọn vẹn luôn ạ. Anh/chị đi mấy người để em tư vấn mâm tiệc vừa vặn nhất nha?",
        "Chủ động lồng ghép mốc 499k (giảm 10%) và 999k (giảm 15%) vào gợi ý gọi món để khách thấy hời và gọi thêm món.",
    ],
    [
        "4",
        "Khách chốt đặt bàn:\n- 'Cho anh đặt bàn 4 người trưa mai nhé'\n- 'Tối nay giữ cho chị bàn 6 người lúc 19h'",
        "Thu thập đủ 4 trường thông tin chuẩn: Tên khách + SĐT + Số người + Giờ đến. Xác nhận lại chu đáo.",
        "Dạ vâng em đã ghi nhận thông tin bàn tiệc của anh/chị rồi ạ! Anh/chị cho em xin Tên + Số điện thoại người nhận bàn để Bếp lưu trên hệ thống, chuẩn bị cá tươi và áp dụng mã giảm giá cho đoàn mình nhé ạ.\n\n"
        "Ngay khi nhận được SĐT, Bếp sẽ giữ bàn đẹp nhất đón anh/chị ạ.",
        "Ngay khi khách nhắn SĐT -> Lập tức đồng bộ dữ liệu về nhóm Zalo/Telegram nội bộ của Quản lý nhà hàng để ca trực gọi xác nhận giữ bàn.",
    ],
    [
        "5",
        "Khách không ăn được mắm tôm:\n- 'Quán có nước mắm không em, anh không ăn mắm tôm'",
        "Tạo sự an tâm tuyệt đối, giới thiệu nước mắm tỏi ớt chua ngọt chuẩn vị thay thế.",
        "Dạ anh/chị an tâm nhé ạ, ngoài mắm tôm đánh bông gia truyền, quán em luôn có sẵn nước mắm chấm cá pha tỏi ớt chua ngọt thanh tao rất vừa miệng cho khách không dùng mắm tôm ạ.\n\n"
        "Khi đến quán anh/chị chỉ cần nhắn bạn nhân viên là quán mang nước mắm ngon ra ngay ạ.",
        "Không bao giờ để khách ngần ngại vì dị ứng hay không quen ăn mắm tôm.",
    ],
]

def main():
    tabs = [
        {"name": "Tab 1", "rows": tab1_rows, "clear": True},
        {"name": "Tab 2", "rows": tab2_rows, "clear": True},
        {"name": "Tab 3", "rows": tab3_rows, "clear": True},
    ]
    print("Dang cap nhat Google Sheet theo dung brief chi Uyen San:", SPREADSHEET_ID)
    res = gsm.update_spreadsheet_tabs(SPREADSHEET_ID, tabs)
    print("Ket qua cap nhat:", res)

if __name__ == "__main__":
    main()
