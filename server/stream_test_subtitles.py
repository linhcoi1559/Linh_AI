import sys
import time
sys.path.insert(0, 'C:/Users/Admin/Desktop/Nova')
import server.zoom_manager as zm

token_data = zm.get_meeting_token('86222814111')
caption_url = token_data.get('token')

test_phrases = [
    ('[ZH] 各位领导好，我们现在开始测试实时双语翻译系统。', '[VI] Kính chào các quý lãnh đạo, chúng ta bắt đầu thử nghiệm hệ thống dịch song ngữ thời gian thực.'),
    ('[ZH] 该系统支持中文、英文、日文等多语种高精度互译。', '[VI] Hệ thống hỗ trợ dịch qua lại độ chính xác cao giữa tiếng Trung, tiếng Anh, tiếng Nhật.'),
    ('[EN] The live subtitles are streamed directly into your Zoom display.', '[VI] Phụ đề trực tiếp đang được đẩy thẳng vào màn hình Zoom của anh.'),
    ('[ZH] 接下来我们将演示中文实时同声传译功能。', '[VI] Tiếp theo chúng tôi sẽ trình diễn tính năng phiên dịch song song tiếng Trung theo thời gian thực.'),
    ('[VI] Hệ thống phiên dịch Nova AI sẵn sàng hỗ trợ mọi cuộc họp kinh doanh.', '[EN] Nova AI translation system is ready to support all business meetings.')
]

seq = 3
for zh, vi in test_phrases:
    full_text = f'{zh}\n{vi}'
    zm.send_closed_caption(caption_url, full_text, seq=seq, lang='vi-VN')
    print(f'Sent seq={seq}: {full_text[:30]}...')
    seq += 1
    time.sleep(3)