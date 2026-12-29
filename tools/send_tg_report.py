
from nova_owner import OWNER_TELEGRAM_ID
import sys
import asyncio
from pathlib import Path

server_dir = Path("C:/Users/Admin/Desktop/Nova/server")
sys.path.insert(0, str(server_dir))
import fb_page_messenger

gdoc_url = "https://docs.google.com/document/d/1ZzoyhSkbeh9e-RxIh9v-AMhxG6Jjw8EpAf22vi1CzlA/edit?usp=sharing"

msg = f"""📊 [BÁO CÁO DOCS ONLINE] TỶ LỆ TƯƠNG TÁC FANPAGE MINH THƯ (ĐỒ TÂM LINH SHIP MỸ)

Kính gửi anh Vincent, em đã hoàn thành báo cáo Docs Online phân tích tỷ lệ tương tác của Fanpage Minh Thư (Page ID: 1339921195874511) theo đúng tiêu chí: 'Khách nhắn tin lại sau tin nhắn thứ 2 là được tính có tương tác'.

📈 KẾT QUẢ ĐO LƯỜNG CỐT LÕI (60 KHÁCH HÀNG GẦN NHẤT THÁNG 11/2026):
- Tỷ lệ tương tác sau tin nhắn thứ 2: 91.7% (55/60 khách phát sinh tin nhắn từ lượt thứ 3+)
- Tỷ lệ phản hồi vòng 2 (Re-engagement >= 2 tin nhắn của khách): 66.7% (40/60 khách trò chuyện sâu)
- Tỷ lệ rơi rụng sau 1 tin (Drop-off sau khi hỏi giá): 26.7% (16/60 khách - giảm mạnh từ mức 73.1% của tháng 10)
- Tỷ lệ chốt đơn thành công / gửi SĐT & Địa chỉ: 38.3% (23/60 khách - trong nhóm có tương tác lại, tỷ lệ chốt đạt 57.5%)

📄 LINK GOOGLE DOCS ONLINE CHÍNH THỨC (Xem, in ấn và chia sẻ trực tuyến):
{gdoc_url}

🌐 DASHBOARD TRỰC QUAN & TRA CỨU 60 HỘI THOẠI CHI TIẾT:
http://127.0.0.1:7777/static/bao_cao_tuong_tac_minh_thu.html

Chi tiết đầy đủ các bảng số liệu, biểu đồ và đề xuất tối ưu em đã trình bày chi tiết trong tài liệu Google Docs online và khung chat ạ!"""

async def main():
    try:
        await fb_page_messenger.send_telegram_alert(msg, target_chats=[OWNER_TELEGRAM_ID])
        print("Telegram alert sent successfully!")
    except Exception as e:
        print("Error sending telegram alert:", e)

asyncio.run(main())
