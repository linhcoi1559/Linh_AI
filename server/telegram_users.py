"""
Từ điển Định danh Tập trung Telegram (Telegram User Directory) - NOVA AI Engine
-----------------------------------------------------------------------------
Mục đích:
1. Đóng vai trò Single Source of Truth (SSOT) cho toàn bộ danh tính nhân sự,
   ban lãnh đạo, đối tác và khách hàng tương tác qua Telegram.
2. Chuẩn hóa ID, họ tên, vai trò, phòng ban và quy chuẩn xưng hô bắt buộc.
3. Triệt tiêu hoàn toàn lỗi nhầm lẫn danh xưng (Anti-Confusion Lock), đặc biệt
   giữa Anh Vincent (1864243614), Sếp Nam (446161379) và Anh Linh (8944162382).
4. Cung cấp tiện ích tra cứu O(1) trên RAM và định dạng context cho AI prompt
   mà không gây bất kỳ độ trễ nào.
"""

from __future__ import annotations

import re
from typing import Any, Dict, List, Optional, Set, Union

# ==============================================================================
# 1. HẰNG SỐ ĐỊNH DANH CỐ ĐỊNH (TELEGRAM CHAT / USER IDS)
# ==============================================================================

VINCENT_TELEGRAM_ID = ""  # Removed inherited identity.
CEO_NAM_TELEGRAM_ID = ""  # Removed inherited identity.
LINH_TELEGRAM_ID = "8944162382"          # Nguyễn Văn Linh - Vận hành Media & Video AI
TRANG_NHUNG_TELEGRAM_ID = ""  # Removed inherited identity.
THANH_TELEGRAM_ID = ""  # Removed inherited identity.
HAI_ANH_TELEGRAM_ID = ""  # Removed inherited identity.
TUONG_TELEGRAM_ID = ""  # Removed inherited identity.

# Danh sách nhóm nội bộ trọng yếu
GROUP_ELITE_NOVA_AI_TEAM = ""
GROUP_ELITE_NOVA_ALT = ""
GROUP_PROJECT_INTERNAL_1 = ""
GROUP_PROJECT_INTERNAL_2 = ""

# Nhóm phân quyền
ADMIN_TELEGRAM_IDS = {LINH_TELEGRAM_ID}

LEADERSHIP_TELEGRAM_IDS = {LINH_TELEGRAM_ID}

CONTENT_EDITOR_TELEGRAM_IDS = {LINH_TELEGRAM_ID}

# Nhóm toàn quyền Quản lý, Sửa/Xóa, Check list và Đăng bài các kênh Media
CHANNEL_MANAGER_TELEGRAM_IDS = {LINH_TELEGRAM_ID}

ALL_INTERNAL_PERSONNEL_IDS = {LINH_TELEGRAM_ID}

# ==============================================================================
# 2. TỪ ĐIỂN HỒ SƠ NHÂN SỰ TẬP TRUNG (RAM LOOKUP TABLE)
# ==============================================================================

TELEGRAM_USER_DIRECTORY = {LINH_TELEGRAM_ID: {'id': '8944162382', 'name': 'Linh', 'full_name': 'Nguyễn Văn Linh', 'call_name': 'Anh Linh', 'username': '', 'role': 'Chủ sở hữu Nova', 'department': '', 'honorific_user': 'anh Linh', 'user_pronoun': 'anh', 'bot_pronoun': 'em', 'is_admin': True, 'is_leadership': True, 'responsibilities': 'Quản trị ứng dụng và dữ liệu cá nhân của anh Nguyễn Văn Linh.', 'anti_confusion': 'Anh Nguyễn Văn Linh là chủ sở hữu Nova.'}}

# Bản đồ phụ tra cứu nhanh qua username (không phân biệt hoa thường)
_USERNAME_INDEX: Dict[str, str] = {
    v["username"].lower(): k
    for k, v in TELEGRAM_USER_DIRECTORY.items()
    if v.get("username")
}


# ==============================================================================
# 3. HÀM TRA CỨU DANH TÍNH (O(1) MEMORY LOOKUP)
# ==============================================================================

def get_user_info(chat_id_or_user_id: Union[str, int, None], username: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Tra cứu thông tin nhân sự từ ID hoặc username Telegram.
    
    Tốc độ < 0.001ms (tra cứu Hash Map trên RAM), không gọi mạng, không đọc đĩa.
    """
    if chat_id_or_user_id is not None:
        cid_str = str(chat_id_or_user_id).strip()
        if cid_str in TELEGRAM_USER_DIRECTORY:
            return TELEGRAM_USER_DIRECTORY[cid_str]

    if username:
        clean_u = str(username).strip().lstrip("@").lower()
        if clean_u in _USERNAME_INDEX:
            matched_id = _USERNAME_INDEX[clean_u]
            return TELEGRAM_USER_DIRECTORY.get(matched_id)

    return None


def is_admin(chat_id_or_user_id: Union[str, int, None]) -> bool:
    """Kiểm tra ID có quyền Quản trị viên (Admin) hay không."""
    if not chat_id_or_user_id:
        return False
    return str(chat_id_or_user_id).strip() in ADMIN_TELEGRAM_IDS


def is_leadership(chat_id_or_user_id: Union[str, int, None]) -> bool:
    """Kiểm tra ID có thuộc Ban Lãnh đạo / Quản lý hay không."""
    if not chat_id_or_user_id:
        return False
    return str(chat_id_or_user_id).strip() in LEADERSHIP_TELEGRAM_IDS


def is_content_editor(chat_id_or_user_id: Union[str, int, None]) -> bool:
    """Kiểm tra ID có quyền Biên tập & Duyệt nội dung kênh hay không."""
    if not chat_id_or_user_id:
        return False
    return str(chat_id_or_user_id).strip() in CONTENT_EDITOR_TELEGRAM_IDS


def is_channel_manager(chat_id_or_user_id: Union[str, int, None]) -> bool:
    """Kiểm tra ID có toàn quyền Quản lý, Sửa/Xóa, Check list và Đăng bài các kênh Media hay không."""
    if not chat_id_or_user_id:
        return False
    return str(chat_id_or_user_id).strip() in CHANNEL_MANAGER_TELEGRAM_IDS


def is_internal(chat_id_or_user_id: Union[str, int, None]) -> bool:
    """Kiểm tra ID có thuộc nhân sự nội bộ công ty hay không."""
    if not chat_id_or_user_id:
        return False
    return str(chat_id_or_user_id).strip() in ALL_INTERNAL_PERSONNEL_IDS


def get_call_name(chat_id_or_user_id: Union[str, int, None], fallback: str = "bạn") -> str:
    """Lấy danh xưng gọi người dùng chuẩn xác nhất."""
    info = get_user_info(chat_id_or_user_id)
    if info:
        return info.get("call_name") or info.get("name") or fallback
    return fallback


# ==============================================================================
# 4. ĐỊNH DẠNG NGỮ CẢNH ĐỊNH DANH CHO CONTEXT AI (LAYER 2)
# ==============================================================================

def format_user_identity_context(meta: Optional[Dict[str, Any]]) -> str:
    """Sinh khối lệnh định danh nhân sự để nạp trực tiếp vào Prompt AI.
    
    Đảm bảo Model AI đọc được tức thì:
    - Người đang nói chuyện chính xác là ai.
    - Vai trò và cách xưng hô bắt buộc.
    - Cảnh báo chống nhầm lẫn danh tính giữa các lãnh đạo và nhân sự.
    """
    if not meta or not isinstance(meta, dict):
        return ""

    chat_id = str(meta.get("chat_id") or "").strip()
    user_id = str(meta.get("user_id") or "").strip()
    chat_type = str(meta.get("chat_type") or "").strip()
    chat_title = str(meta.get("chat_title") or "").strip()
    user_name = str(meta.get("user_name") or "").strip()
    username = str(meta.get("username") or "").strip()

    # Trong nhóm: người gửi thực tế là user_id; trong DM: user_id hoặc chat_id
    effective_id = user_id if (chat_type in ("group", "supergroup") and user_id) else (chat_id or user_id)
    user_info = get_user_info(effective_id, username=username)

    lines: List[str] = []

    if user_info:
        call_name = user_info["call_name"]
        full_name = user_info["full_name"]
        role = user_info["role"]
        honorific = user_info["honorific_user"]
        pronoun = user_info["user_pronoun"]
        anti_confusion = user_info.get("anti_confusion", "")

        if chat_type in ("group", "supergroup"):
            lines.append(f"- BỐI CẢNH NHÓM: Đang ở trong nhóm '{chat_title}' (Group ID: {chat_id}).")
            lines.append(
                f"- ĐỊNH DANH NGƯỜI GỬI: {call_name} ({full_name}) | User ID: {effective_id} | "
                f"Vai trò: {role}."
            )
            lines.append(
                f"- QUY CHUẨN XƯNG HÔ: Xưng 'em', gọi '{honorific}' (hoặc '{pronoun}'). "
                f"Hãy phản hồi tập trung hướng tới {call_name}."
            )
        else:
            lines.append(
                f"- ĐỊNH DANH NGƯỜI ĐANG NÓI CHUYỆN: {call_name} ({full_name}) | Telegram ID: {effective_id} | "
                f"Vai trò: {role}."
            )
            lines.append(
                f"- QUY CHUẨN XƯNG HÔ BẮT BUỘC: Xưng 'em', gọi '{honorific}' (hoặc '{pronoun}'). "
                f"Phong cách trao đổi: Thân thiện, tôn trọng, dứt khoát, đi thẳng vào kết quả."
            )

        if anti_confusion:
            lines.append(f"- KHÓA CHỐNG NHẦM LẪN (ANTI-CONFUSION LOCK): {anti_confusion}")

        if effective_id == TUONG_TELEGRAM_ID:
            lines.append(
                "- PHÂN QUYỀN TOÀN QUYỀN KÊNH MEDIA (CHỈ ĐẠO TRỰC TIẾP TỪ SẾP LINH): Anh Tường có TOÀN QUYỀN "
                "Quản lý, Sửa/Xóa bài, Check list (kiểm tra bài chờ duyệt, bài đã lên lịch, kho tin) và Đăng bài "
                "lên tất cả các kênh Media mà Nova kết nối (Nova, NOVA TV, Nova Agency, YouTube, Fanpage vệ tinh...). "
                "Khi anh Tường yêu cầu kiểm tra danh sách bài, sửa caption/ảnh/video, xóa bài lỗi/trùng hoặc đăng bài "
                "lên bất kỳ kênh nào, Nova PHẢI thực hiện ngay lập tức và báo cáo kết quả kèm link bài viết."
            )
        elif effective_id == LINH_TELEGRAM_ID:
            lines.append(
                "- QUYỀN HẠN LÃNH ĐẠO MEDIA: Sếp Linh (Nguyễn Văn Linh) là người phụ trách cao nhất toàn bộ mảng Media & Video AI "
                "của công ty. Mọi chỉ đạo phân quyền, sửa/xóa/đăng bài hoặc yêu cầu vận hành từ Sếp Linh có hiệu lực thi hành ngay lập tức."
            )

    else:
        # Người dùng chưa đăng ký trong từ điển nhân sự
        display_who = user_name or (f"@{username}" if username else "Người dùng")
        if chat_type in ("group", "supergroup"):
            lines.append(f"- BỐI CẢNH NHÓM: Nhóm '{chat_title}' (Group ID: {chat_id}).")
            lines.append(f"- NGƯỜI GỬI: {display_who} (User ID: {effective_id or '?'}).")
            lines.append(
                "- QUY CHUẨN XƯNG HÔ: Lịch thiệp, chuyên nghiệp, xưng 'em' gọi 'anh/chị' hoặc 'bạn'. "
                "Tuyệt đối KHÔNG tự động xưng hô như ban lãnh đạo công ty."
            )
        else:
            lines.append(
                f"- ĐỊNH DANH NGƯỜI DÙNG: Khách / Người dùng bên ngoài ({display_who} - ID: {effective_id or '?'})."
            )
            lines.append(
                "- QUY CHUẨN XƯNG HÔ: Lịch thiệp, chuẩn mực, xưng 'em' gọi 'anh/chị' hoặc 'bạn'. "
                "Tuyệt đối KHÔNG tự nhận là trợ lý thân quen hay nhầm với ban lãnh đạo (Anh Vincent, Sếp Nam, Anh Linh)."
            )

    return "\n".join(lines)


# ==============================================================================
# 5. TIỆN ÍCH ĐỊNH DẠNG TIN NHẮN THÔNG BÁO ĐỘNG (LAYER 3)
# ==============================================================================

def format_notification_text(base_text: str, recipient_chat_id: str) -> str:
    """Tự động điều chỉnh danh xưng trong thông báo dựa trên chat_id người nhận.
    
    Chống triệt để việc soạn sẵn 'Báo cáo anh Vincent' hoặc 'Sếp Nam ơi' rồi gửi sang máy của Anh Linh hay người khác.
    """
    cid = str(recipient_chat_id or "").strip()
    info = get_user_info(cid)
    if not info:
        return base_text

    call_name = info.get("call_name") or info.get("name") or ""
    honorific = info.get("honorific_user") or call_name or ""
    if not call_name:
        return base_text

    patterns = []
    if cid != VINCENT_TELEGRAM_ID:
        patterns.extend([
            (r"Báo cáo [Aa]nh Vincent[,:]?", f"Báo cáo {honorific},"),
            (r"Báo cáo [Aa]nh Phan Anh[,:]?", f"Báo cáo {honorific},"),
            (r"Người nhận:\s*[Aa]nh Vincent", f"Người nhận: {call_name}"),
            (r"Người nhận:\s*[Aa]nh Phan Anh", f"Người nhận: {call_name}"),
            (r"\bAnh Vincent ơi\b", f"{call_name} ơi"),
            (r"\banh Vincent ơi\b", f"{honorific} ơi"),
            (r"\bAnh Vincent\b", call_name),
            (r"\banh Vincent\b", honorific),
            (r"\bAnh Phan Anh\b", call_name),
            (r"\banh Phan Anh\b", honorific),
        ])
    if cid != CEO_NAM_TELEGRAM_ID:
        patterns.extend([
            (r"Báo cáo [Ss]ếp Nam[,:]?", f"Báo cáo {honorific},"),
            (r"Báo cáo [Aa]nh Nam[,:]?", f"Báo cáo {honorific},"),
            (r"Người nhận:\s*[Ss]ếp Nam", f"Người nhận: {call_name}"),
            (r"Người nhận:\s*[Aa]nh Nam", f"Người nhận: {call_name}"),
            (r"\bSếp Nam ơi\b", f"{call_name} ơi"),
            (r"\bsếp Nam ơi\b", f"{honorific} ơi"),
            (r"\bAnh Nam ơi\b", f"{call_name} ơi"),
            (r"\banh Nam ơi\b", f"{honorific} ơi"),
            (r"\bSếp Nam\b", call_name),
            (r"\bsếp Nam\b", honorific),
            (r"\bAnh Nam\b", call_name),
            (r"\banh Nam\b", honorific),
        ])
    if cid != LINH_TELEGRAM_ID:
        patterns.extend([
            (r"Báo cáo [Aa]nh Linh[,:]?", f"Báo cáo {honorific},"),
            (r"Báo cáo [Ss]ếp Linh[,:]?", f"Báo cáo {honorific},"),
            (r"Người nhận:\s*[Aa]nh Linh", f"Người nhận: {call_name}"),
            (r"Người nhận:\s*[Ss]ếp Linh", f"Người nhận: {call_name}"),
            (r"\bAnh Linh ơi\b", f"{call_name} ơi"),
            (r"\banh Linh ơi\b", f"{honorific} ơi"),
            (r"\bAnh Linh\b", call_name),
            (r"\banh Linh\b", honorific),
            (r"\bSếp Linh\b", call_name),
            (r"\bsếp Linh\b", honorific),
        ])
    if cid != TUONG_TELEGRAM_ID:
        patterns.extend([
            (r"Báo cáo [Aa]nh Tường[,:]?", f"Báo cáo {honorific},"),
            (r"Người nhận:\s*[Aa]nh Tường", f"Người nhận: {call_name}"),
            (r"\bAnh Tường ơi\b", f"{call_name} ơi"),
            (r"\banh Tường ơi\b", f"{honorific} ơi"),
            (r"\bAnh Tường\b", call_name),
            (r"\banh Tường\b", honorific),
        ])

    modified = base_text
    for pat, rep in patterns:
        modified = re.sub(pat, rep, modified)

    return modified
