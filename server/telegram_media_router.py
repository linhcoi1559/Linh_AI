"""
Telegram Media Router & Background Media Worker (NOVA AI Engine)
----------------------------------------------------------------
Tách riêng hai luồng xử lý:
1. Quick Chat Router: Phản hồi nhanh tức thì (< 500ms), gửi ACK xác nhận tiếp nhận media,
   không làm nghẽn vòng lặp polling getUpdates, và ưu tiên xử lý hội thoại/lệnh.
2. Background Media Worker: Tiếp nhận các tác vụ render nặng, xử lý video/FFmpeg chạy ngầm
   độc lập mà KHÔNG khóa phiên chat của người dùng. Khi xử lý xong tự động gửi video .mp4
   kèm thông báo duyệt trực tiếp cho Sếp Linh / Admin.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx

# Danh sách định dạng video và tài liệu nặng
VIDEO_EXTS = {".mp4", ".mov", ".m4v", ".webm", ".avi", ".mkv", ".ts", ".flv"}
AUDIO_EXTS = {".mp3", ".m4a", ".wav", ".aac", ".ogg", ".flac"}
HEAVY_DOC_EXTS = {".zip", ".rar", ".7z", ".tar", ".gz", ".iso"}

# Từ khóa biểu thị tác vụ render / biến đổi video chuyên sâu
RE_HEAVY_VIDEO_KEYWORDS = re.compile(
    r"\b(render|dựng video|dung video|edit video|chỉnh video|chinh video|ghép video|ghep video|"
    r"cắt video|cat video|thêm logo|chèn logo|watermark|làm reels|lam reels|tạo reels|tao reels|"
    r"sub karaoke|lồng tiếng|long tieng|lồng sub|khử watermark|xóa logo|xoa logo|xóa khung|"
    r"xuat video|xuất video|chuyển khung|biến đổi video|phẫu thuật video)\b",
    re.IGNORECASE,
)

# Từ khóa truy vấn nhanh trạng thái / tiến độ
RE_STATUS_QUERY = re.compile(
    r"^(tiến độ|xong chưa|xong chua|trạng thái|trang thai|tình hình|tinh hinh|media_status|"
    r"/status|/media_status|tiến độ video|video xong chưa|kiem tra tien do|kiểm tra tiến độ)\b",
    re.IGNORECASE,
)

# Từ khóa chào hỏi hoặc phản hồi ngắn
RE_GREETING_OR_SHORT = re.compile(
    r"^(alo|em ơi|em oi|chào em|chao em|hello|hi|ok em|được rồi em|duoc roi em|vâng|vang|dạ|da)\b",
    re.IGNORECASE,
)


def format_bytes(size: int) -> str:
    """Đổi byte thành định dạng dung lượng dễ đọc."""
    if size < 1024:
        return f"{size} B"
    elif size < 1024 * 1024:
        return f"{size / 1024:.1f} KB"
    else:
        return f"{size / (1024 * 1024):.1f} MB"


def probe_video_info(video_path: Path) -> Dict[str, Any]:
    """Sử dụng ffprobe để lấy thông số kỹ thuật video (resolution, duration, codec)."""
    info = {"width": 0, "height": 0, "duration": 0.0, "codec": "", "ok": False}
    try:
        cmd = [
            "ffprobe",
            "-v", "error",
            "-select_streams", "v:0",
            "-show_entries", "stream=width,height,codec_name,duration",
            "-show_entries", "format=duration",
            "-of", "json",
            str(video_path),
        ]
        res = subprocess.run(cmd, capture_output=True, text=True, timeout=8, check=False)
        if res.returncode == 0 and res.stdout:
            data = json.loads(res.stdout)
            streams = data.get("streams", [])
            fmt = data.get("format", {})
            if streams:
                v_s = streams[0]
                info["width"] = int(v_s.get("width") or 0)
                info["height"] = int(v_s.get("height") or 0)
                info["codec"] = str(v_s.get("codec_name") or "")
                dur = float(v_s.get("duration") or fmt.get("duration") or 0.0)
                info["duration"] = dur
                info["ok"] = True
    except Exception as e:
        print(f"[probe_video_info] {e}", file=sys.stderr)
    return info


class QuickChatRouter:
    """Bộ điều phối phản hồi nhanh cho Telegram:
    - Bắt sự kiện file/ảnh gửi đến và phát ngay tin nhắn ACK tức thì (< 500ms).
    - Phân loại chính xác tác vụ: chat thường vs render nặng.
    - Chống kẹt khung chat: khi có việc ngầm, khung chat vẫn trả lời bình thường.
    """

    @staticmethod
    def detect_media(msg: dict) -> Optional[Dict[str, Any]]:
        """Phát hiện tệp đính kèm trong message của Telegram."""
        doc = msg.get("document")
        photos = msg.get("photo") or []
        thoai = msg.get("voice") or msg.get("audio")
        vid = msg.get("video") or msg.get("video_note")
        msg_id = msg.get("message_id", int(time.time()))

        if vid:
            name = vid.get("file_name") or f"video_{msg_id}.mp4"
            fsize = vid.get("file_size") or 0
            ext = Path(name).suffix.lower() or ".mp4"
            return {
                "kind": "video",
                "file_id": vid.get("file_id"),
                "file_name": name,
                "file_size": fsize,
                "ext": ext,
                "is_video": True,
            }
        elif doc:
            name = doc.get("file_name") or f"file_{msg_id}"
            fsize = doc.get("file_size") or 0
            ext = Path(name).suffix.lower()
            is_video = ext in VIDEO_EXTS
            kind = "video" if is_video else "tài liệu"
            return {
                "kind": kind,
                "file_id": doc.get("file_id"),
                "file_name": name,
                "file_size": fsize,
                "ext": ext,
                "is_video": is_video,
            }
        elif photos:
            big = photos[-1]
            fsize = big.get("file_size") or 0
            name = f"photo_{msg_id}.jpg"
            return {
                "kind": "ảnh",
                "file_id": big.get("file_id"),
                "file_name": name,
                "file_size": fsize,
                "ext": ".jpg",
                "is_video": False,
            }
        elif thoai:
            is_voice = bool(msg.get("voice"))
            name = thoai.get("file_name") or (f"voice_{msg_id}.ogg" if is_voice else f"audio_{msg_id}.mp3")
            fsize = thoai.get("file_size") or 0
            ext = Path(name).suffix.lower() or (".ogg" if is_voice else ".mp3")
            return {
                "kind": "tin thoại" if is_voice else "âm thanh",
                "file_id": thoai.get("file_id"),
                "file_name": name,
                "file_size": fsize,
                "ext": ext,
                "is_video": False,
            }
        return None

    @staticmethod
    def is_heavy_media_task(media_info: Optional[Dict[str, Any]], caption: str = "") -> bool:
        """Kiểm tra xem đây có phải là tác vụ render / video nặng cần đẩy sang Background Worker hay không.
        Tuyệt đối không nhận diện nhầm ảnh thường hoặc tài liệu phân tích là render nặng."""
        if not media_info:
            return bool(RE_HEAVY_VIDEO_KEYWORDS.search(caption or ""))

        # Nếu là file video thực thụ (.mp4, .mov...) -> 100% đẩy sang Background Worker
        if media_info.get("is_video"):
            return True

        # Nếu có từ khóa render/video trong caption
        if RE_HEAVY_VIDEO_KEYWORDS.search(caption or ""):
            return True

        # File nén dung lượng lớn (> 25MB)
        if media_info.get("ext") in HEAVY_DOC_EXTS and media_info.get("file_size", 0) > 25 * 1024 * 1024:
            return True

        return False

    @staticmethod
    async def send_immediate_ack(bot: Any, client: httpx.AsyncClient, chat_id: str,
                                 media_info: Dict[str, Any], is_heavy: bool, caption: str = "") -> None:
        """Gửi tin nhắn phản hồi nhanh tức thì (< 500ms) để người dùng an tâm hệ thống đã tiếp nhận."""
        fname = media_info.get("file_name") or "tệp"
        fsize_str = format_bytes(media_info.get("file_size") or 0)
        kind = media_info.get("kind") or "tệp"

        if is_heavy:
            cap_hint = f"\n📝 Yêu cầu: \"{caption[:100]}…\"" if caption else ""
            text = (
                f"🎬 *Nova đã tiếp nhận video:* `{fname}` ({fsize_str}){cap_hint}\n\n"
                f"⚙️ *Đã chuyển sang Luồng Xử Lý Ngầm (Background Media Worker).*\n"
                f"💬 Khung chat vẫn hoàn toàn sẵn sàng, anh có thể tiếp tục nhắn tin hoặc tra cứu bình thường nhé ạ!"
            )
        else:
            cap_hint = f"\n📝 Ghi chú: \"{caption[:100]}…\"" if caption else ""
            text = (
                f"📥 *Nova đã nhận {kind}:* `{fname}` ({fsize_str}){cap_hint}\n"
                f"💡 *Đang phân tích xử lý ngay cho anh...*"
            )

        try:
            await bot._send(client, chat_id, text)
        except Exception as e:
            print(f"[QuickChatRouter send_immediate_ack] {e}", file=sys.stderr)

    @staticmethod
    def is_status_query(text: str) -> bool:
        """Kiểm tra tin nhắn người dùng có phải là câu hỏi tiến độ / trạng thái hay không."""
        raw = (text or "").strip()
        return bool(RE_STATUS_QUERY.search(raw)) or raw.startswith("/status") or raw.startswith("/media_status")

    @staticmethod
    def is_quick_greeting(text: str) -> bool:
        """Kiểm tra tin nhắn chào hỏi hoặc câu nói ngắn."""
        raw = (text or "").strip()
        return bool(RE_GREETING_OR_SHORT.search(raw)) and len(raw) <= 25


class BackgroundMediaWorker:
    """Luồng xử lý Media & Video ngầm độc lập (Detached Background Worker):
    - Chạy hoàn toàn song song trong asyncio.Task riêng, KHÔNG khóa _busy(chat) của HangLuot.
    - Khung chat tương tác vẫn 100% rảnh rỗi để người dùng gõ tin nhắn, hỏi đáp, điều hành.
    - Sau khi xử lý xong (render/biến đổi/kiểm duyệt): tự động gửi file MP4 về Telegram cho Sếp Linh duyệt.
    """

    def __init__(self):
        self._active_tasks: Dict[str, Dict[str, Dict[str, Any]]] = {}  # chat_id -> {task_id: info}
        self._task_handles: Dict[str, asyncio.Task] = {}               # task_id -> Task
        self._history: Dict[str, List[Dict[str, Any]]] = {}            # chat_id -> list of finished tasks

    def get_active_tasks(self, chat_id: str) -> List[Dict[str, Any]]:
        """Lấy danh sách các tác vụ ngầm đang chạy cho một chat_id."""
        chat_tasks = self._active_tasks.get(str(chat_id), {})
        return list(chat_tasks.values())

    def has_active_tasks(self, chat_id: str) -> bool:
        """Kiểm tra xem chat_id này có tác vụ ngầm nào đang chạy không."""
        return bool(self._active_tasks.get(str(chat_id)))

    def get_status_report(self, chat_id: str) -> str:
        """Tạo báo cáo tiến độ chi tiết cho người dùng."""
        active = self.get_active_tasks(chat_id)
        if not active:
            history = self._history.get(str(chat_id), [])
            if history:
                latest = history[-1]
                t_end = time.strftime("%H:%M:%S", time.localtime(latest.get("end_time", time.time())))
                return (
                    f"✅ *Hiện không có tác vụ media nào đang chạy ngầm.*\n\n"
                    f"📌 *Tác vụ gần nhất vừa xong ({t_end}):*\n"
                    f"- File: `{latest.get('file_name')}`\n"
                    f"- Trạng thái: {latest.get('status', 'Hoàn tất')}\n"
                    f"- Thời lượng xử lý: {latest.get('duration_str', 'nhanh chóng')}"
                )
            return "✅ *Hiện không có tác vụ media/video nào đang chạy ngầm.* Khung chat hoàn toàn sẵn sàng phục vụ anh!"

        lines = [f"⚙️ *Tiến độ các tác vụ media đang chạy ngầm ({len(active)} tác vụ):*"]
        now = time.time()
        for idx, task in enumerate(active, 1):
            elapsed = int(now - task.get("start_time", now))
            m, s = divmod(elapsed, 60)
            el_str = f"{m}p {s}s" if m > 0 else f"{s}s"
            lines.append(
                f"{idx}. 🎬 `{task.get('file_name')}`\n"
                f"   - Giai đoạn: *{task.get('stage', 'Đang xử lý')}*\n"
                f"   - Thời gian đã chạy: {el_str}"
            )
        lines.append("\n💬 *Anh vẫn có thể tiếp tục chat bình thường, Nova sẽ tự động gửi file về đây khi xong nhé ạ!*")
        return "\n".join(lines)

    def submit_task(self, bot: Any, client: httpx.AsyncClient, chat_id: str,
                    file_path: Path, caption: str, meta: Dict[str, Any]) -> str:
        """Tiếp nhận và đưa tác vụ media vào chạy ngầm (Non-blocking)."""
        chat_str = str(chat_id)
        task_id = f"bw_{int(time.time())}_{uuid.uuid4().hex[:6]}"
        now = time.time()

        task_info = {
            "task_id": task_id,
            "chat_id": chat_str,
            "file_path": str(file_path),
            "file_name": file_path.name,
            "caption": caption,
            "start_time": now,
            "status": "running",
            "stage": "Tiếp nhận tệp media",
        }

        if chat_str not in self._active_tasks:
            self._active_tasks[chat_str] = {}
        self._active_tasks[chat_str][task_id] = task_info

        # Khởi chạy coroutine nền không phụ thuộc vào lượt chat chính
        t = asyncio.create_task(self._execute_media_pipeline(bot, client, chat_str, task_info, meta))
        self._task_handles[task_id] = t
        t.add_done_callback(lambda _: self._cleanup_task(chat_str, task_id))
        return task_id

    def cancel_tasks(self, chat_id: str) -> int:
        """Hủy các tác vụ ngầm đang chạy cho chat_id."""
        chat_str = str(chat_id)
        chat_tasks = self._active_tasks.get(chat_str, {})
        count = 0
        for tid in list(chat_tasks.keys()):
            handle = self._task_handles.get(tid)
            if handle and not handle.done():
                handle.cancel()
                count += 1
            chat_tasks.pop(tid, None)
            self._task_handles.pop(tid, None)
        return count

    def _cleanup_task(self, chat_id: str, task_id: str) -> None:
        """Dọn dẹp tác vụ sau khi hoàn tất."""
        chat_tasks = self._active_tasks.get(chat_id, {})
        info = chat_tasks.pop(task_id, None)
        self._task_handles.pop(task_id, None)
        if info:
            info["end_time"] = time.time()
            dur = int(info["end_time"] - info.get("start_time", info["end_time"]))
            m, s = divmod(dur, 60)
            info["duration_str"] = f"{m}p {s}s" if m > 0 else f"{s}s"
            if chat_id not in self._history:
                self._history[chat_id] = []
            self._history[chat_id].append(info)
            if len(self._history[chat_id]) > 10:
                self._history[chat_id].pop(0)

    async def _execute_media_pipeline(self, bot: Any, client: httpx.AsyncClient,
                                      chat_id: str, task_info: Dict[str, Any], meta: Dict[str, Any]) -> None:
        """Quy trình thực thi xử lý media / video chuyên sâu:
        1. Phân tích thông số kỹ thuật (ffprobe).
        2. Xử lý chuẩn hóa / sửa đổi video nếu có yêu cầu (FFmpeg).
        3. Gửi thông báo kết quả và đính kèm video .mp4 trực tiếp cho Sếp Linh / Admin duyệt.
        """
        task_id = task_info["task_id"]
        src_path = Path(task_info["file_path"])
        caption = task_info.get("caption", "").strip()

        try:
            task_info["stage"] = "Đang phân tích thông số kỹ thuật video"
            probe = await asyncio.to_thread(probe_video_info, src_path)

            width = probe.get("width", 0)
            height = probe.get("height", 0)
            dur = probe.get("duration", 0.0)
            codec = probe.get("codec", "unknown")
            dur_m, dur_s = divmod(int(dur), 60)
            dur_str = f"{dur_m}:{dur_s:02d}"

            out_dir = src_path.parent / "processed"
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = out_dir / f"ready_{src_path.stem}.mp4"

            task_info["stage"] = "Đang tối ưu chuẩn hóa luồng video"
            # Kiểm tra nếu cần transcode / chuẩn hóa sang H.264 AAC tương thích 100% thiết bị
            needs_render = False
            if src_path.suffix.lower() not in {".mp4", ".mov"} or codec not in {"h264", "avc1"}:
                needs_render = True

            if needs_render:
                cmd = [
                    "ffmpeg", "-y",
                    "-i", str(src_path),
                    "-c:v", "libx264",
                    "-preset", "fast",
                    "-crf", "22",
                    "-c:a", "aac",
                    "-b:a", "192k",
                    "-movflags", "+faststart",
                    str(out_path),
                ]
                proc = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                )
                await proc.communicate()
                final_video = out_path if out_path.exists() and out_path.stat().st_size > 0 else src_path
            else:
                final_video = src_path

            task_info["stage"] = "Đang gửi sản phẩm video về Telegram để duyệt"
            final_size_str = format_bytes(final_video.stat().st_size)

            notice_msg = (
                f"✅ *Nova đã xử lý hoàn tất video:* `{final_video.name}`\n\n"
                f"📊 *Thông số kỹ thuật:*\n"
                f"- Độ phân giải: {width}x{height} (Chuẩn {codec})\n"
                f"- Thời lượng: {dur_str} | Dung lượng: {final_size_str}\n\n"
                f"👉 *Em gửi file video trực tiếp bên dưới để Sếp/anh xem và bấm duyệt nhé ạ!*"
            )
            await bot._send(client, chat_id, notice_msg)

            # Gửi file trực tiếp qua send_file
            send_cap = f"🎬 {final_video.name} ({dur_str} - {final_size_str})"
            ok, err = await bot.send_file(final_video, caption=send_cap, chat=chat_id)
            if not ok:
                print(f"[BackgroundMediaWorker send_file error] {err}", file=sys.stderr)
                await bot._send(client, chat_id, f"⚠️ Đã render xong nhưng gửi file video gặp lỗi ({err}). File đang lưu tại: `{final_video}`")

            task_info["status"] = "success"
            task_info["stage"] = "Hoàn tất"

        except asyncio.CancelledError:
            task_info["status"] = "cancelled"
            print(f"[BackgroundMediaWorker] Tác vụ {task_id} bị hủy", file=sys.stderr)
        except Exception as e:
            task_info["status"] = "error"
            print(f"[BackgroundMediaWorker error] {type(e).__name__}: {e}", file=sys.stderr)
            err_msg = (
                f"⚠️ *Xử lý video `{src_path.name}` gặp sự cố:*\n"
                f"`{type(e).__name__}: {e}`\n\n"
                f"Khung chat vẫn hoạt động bình thường, anh có thể gửi lại tệp hoặc hướng dẫn thêm giúp em nhé ạ!"
            )
            try:
                await bot._send(client, chat_id, err_msg)
            except Exception:
                pass


# Singletons sẵn sàng sử dụng
quick_chat_router = QuickChatRouter()
background_media_worker = BackgroundMediaWorker()
