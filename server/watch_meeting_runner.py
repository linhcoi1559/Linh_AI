import sys
import time
sys.path.insert(0, 'C:/Users/Admin/Desktop/Nova')
from server import zoom_live_translator as zlt
from server import zoom_manager as zm

meeting_id = '86222814111'
print(f'Watching meeting {meeting_id}...')
translator = zlt.watch_and_bind_meeting(meeting_id, source_lang='zh', target_lang='vi', poll_interval=4, max_attempts=60)
if translator and translator.caption_url:
    print('Caption URL obtained! Pushing 5 test subtitles...')
    tests = [
        ('你好，欢迎来到全新创建的测试会议室。', 'zh', 'vi'),
        ('现在系统正在进行实时双语字幕流的对接测试。', 'zh', 'vi'),
        ('Next, our AI model is translating English sentences into Vietnamese.', 'en', 'vi'),
        ('Toàn bộ phụ đề song ngữ đang hiển thị trực tiếp trên màn hình Zoom của anh.', 'vi', 'zh'),
        ('Chúc anh có một buổi trải nghiệm tính năng dịch thuật mượt mà.', 'vi', 'en')
    ]
    for text, s, t in tests:
        res = translator.push_subtitle(text, source_lang=s, target_lang=t, speaker='Mỹ Linh AI')
        print('Pushed:', res.get('formatted'))
        time.sleep(4)