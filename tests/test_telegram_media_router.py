"""
Unit test for QuickChatRouter and BackgroundMediaWorker (Telegram Flow Optimization)
"""

import asyncio
import sys
import unittest
from pathlib import Path

# Add server directory to path
SERVER_DIR = Path(__file__).resolve().parent.parent / "server"
sys.path.insert(0, str(SERVER_DIR))

import telegram_media_router
from telegram_media_router import (
    QuickChatRouter,
    BackgroundMediaWorker,
    format_bytes,
    probe_video_info,
)


class TestTelegramMediaRouter(unittest.TestCase):
    def setUp(self):
        self.router = QuickChatRouter()
        self.worker = BackgroundMediaWorker()

    def test_format_bytes(self):
        self.assertEqual(format_bytes(500), "500 B")
        self.assertEqual(format_bytes(1024 * 50), "50.0 KB")
        self.assertEqual(format_bytes(1024 * 1024 * 3), "3.0 MB")

    def test_detect_media_photo(self):
        msg = {
            "message_id": 101,
            "photo": [
                {"file_id": "thumb_1", "file_size": 1000},
                {"file_id": "orig_1", "file_size": 50000},
            ]
        }
        res = self.router.detect_media(msg)
        self.assertIsNotNone(res)
        self.assertEqual(res["kind"], "ảnh")
        self.assertEqual(res["file_id"], "orig_1")
        self.assertFalse(res["is_video"])

    def test_detect_media_video(self):
        msg = {
            "message_id": 102,
            "video": {
                "file_id": "vid_123",
                "file_name": "sample_reel.mp4",
                "file_size": 15000000,
            }
        }
        res = self.router.detect_media(msg)
        self.assertIsNotNone(res)
        self.assertEqual(res["kind"], "video")
        self.assertTrue(res["is_video"])
        self.assertEqual(res["ext"], ".mp4")

    def test_detect_media_doc_video_vs_regular(self):
        # Doc that is actually a video file
        msg_vid_doc = {
            "message_id": 103,
            "document": {
                "file_id": "doc_vid_1",
                "file_name": "raw_footage.mov",
                "file_size": 25000000,
            }
        }
        res1 = self.router.detect_media(msg_vid_doc)
        self.assertTrue(res1["is_video"])
        self.assertEqual(res1["kind"], "video")

        # Regular doc
        msg_pdf = {
            "message_id": 104,
            "document": {
                "file_id": "pdf_1",
                "file_name": "bao_cao_quy_4.pdf",
                "file_size": 2000000,
            }
        }
        res2 = self.router.detect_media(msg_pdf)
        self.assertFalse(res2["is_video"])
        self.assertEqual(res2["kind"], "tài liệu")

    def test_is_heavy_media_task(self):
        # 1. Video file is always heavy
        media_vid = {"is_video": True, "file_name": "clip.mp4", "file_size": 5000000}
        self.assertTrue(self.router.is_heavy_media_task(media_vid, ""))

        # 2. Normal photo is NOT heavy by default
        media_photo = {"is_video": False, "file_name": "shot.jpg", "file_size": 2000000}
        self.assertFalse(self.router.is_heavy_media_task(media_photo, "Ảnh chụp màn hình lỗi nè em"))

        # 3. Photo with render/video keyword in caption
        self.assertTrue(self.router.is_heavy_media_task(media_photo, "Dựng video reels từ ảnh này giúp anh"))

        # 4. Text only with render keyword
        self.assertTrue(self.router.is_heavy_media_task(None, "Em render lại video giới thiệu sản phẩm nhé"))
        self.assertFalse(self.router.is_heavy_media_task(None, "Hôm nay doanh thu thế nào em?"))

    def test_status_query_detection(self):
        self.assertTrue(self.router.is_status_query("tiến độ thế nào em?"))
        self.assertTrue(self.router.is_status_query("xong chưa em ơi"))
        self.assertTrue(self.router.is_status_query("/media_status"))
        self.assertTrue(self.router.is_status_query("/status"))
        self.assertTrue(self.router.is_status_query("kiểm tra tiến độ video"))
        self.assertFalse(self.router.is_status_query("chào buổi sáng em"))
        self.assertFalse(self.router.is_status_query("tạo bài viết marketing"))

    def test_worker_status_report(self):
        chat_id = "test_chat_8944162382"
        # When empty
        rep = self.worker.get_status_report(chat_id)
        self.assertIn("Hiện không có tác vụ media/video nào đang chạy ngầm", rep)

        # Inject fake active task
        self.worker._active_tasks[chat_id] = {
            "task_1": {
                "task_id": "task_1",
                "file_name": "reels_intro.mp4",
                "start_time": 1000.0,
                "stage": "Đang render luồng video",
            }
        }
        rep2 = self.worker.get_status_report(chat_id)
        self.assertIn("reels_intro.mp4", rep2)
        self.assertIn("Đang render luồng video", rep2)

        # Cancel tasks
        cnt = self.worker.cancel_tasks(chat_id)
        self.assertEqual(cnt, 0)  # No actual asyncio task handle was attached
        self.assertFalse(self.worker.has_active_tasks(chat_id))


if __name__ == "__main__":
    unittest.main()
