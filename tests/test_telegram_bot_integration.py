"""
Integration test for TelegramBot with QuickChatRouter and BackgroundMediaWorker
"""

import asyncio
import sys
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

SERVER_DIR = Path(__file__).resolve().parent.parent / "server"
sys.path.insert(0, str(SERVER_DIR))

from telegram_bot import TelegramBot


class TestTelegramBotIntegration(unittest.TestCase):
    def setUp(self):
        self.bot = TelegramBot(
            token="123456:fake_token_for_testing",
            chat_id="8944162382",
            answer_fn=AsyncMock(return_value="Câu trả lời mẫu"),
            command_fn=AsyncMock(return_value=None),
        )

    def test_media_router_initialization(self):
        self.assertIsNotNone(self.bot.media_router)
        self.assertIsNotNone(self.bot.media_worker)
        self.assertTrue(hasattr(self.bot, "_update_tasks"))

    def test_media_status_command(self):
        async def run_test():
            client = AsyncMock()
            self.bot._send = AsyncMock()
            await self.bot._dispatch(client, "8944162382", "/media_status")
            self.bot._send.assert_called_once()
            args = self.bot._send.call_args[0]
            self.assertEqual(args[1], "8944162382")
            self.assertIn("Hiện không có tác vụ media/video nào đang chạy ngầm", args[2])

        asyncio.run(run_test())

    def test_stop_cancels_background_worker(self):
        async def run_test():
            client = AsyncMock()
            self.bot._send = AsyncMock()
            # Register a fake active task
            self.bot.media_worker._active_tasks["8944162382"] = {
                "t1": {"file_name": "video.mp4"}
            }
            self.assertTrue(self.bot.media_worker.has_active_tasks("8944162382"))
            await self.bot._dispatch(client, "8944162382", "/stop")
            self.assertFalse(self.bot.media_worker.has_active_tasks("8944162382"))

        asyncio.run(run_test())

    def test_process_update_video_routes_to_worker(self):
        async def run_test():
            client = AsyncMock()
            self.bot._send = AsyncMock()
            self.bot._ingest_attachment = AsyncMock(
                return_value="[Người dùng gửi video qua Telegram, gateway đã tải về: D:\\test\\sample.mp4]"
            )
            # Mock file existence
            with patch("pathlib.Path.exists", return_value=True):
                self.bot.media_worker.submit_task = MagicMock(return_value="bw_123")
                upd = {
                    "update_id": 999,
                    "message": {
                        "message_id": 202,
                        "chat": {"id": 8944162382, "type": "private"},
                        "from": {"id": 8944162382, "first_name": "Linh"},
                        "video": {
                            "file_id": "vid_abc",
                            "file_name": "sample.mp4",
                            "file_size": 12000000,
                        },
                        "caption": "render lại video này giúp anh",
                    }
                }
                await self.bot._process_update(client, upd)
                # Verify immediate ACK was sent
                self.bot._send.assert_called()
                ack_call = self.bot._send.call_args_list[0]
                self.assertIn("Mybis đã tiếp nhận video", ack_call[0][2])
                self.assertIn("Background Media Worker", ack_call[0][2])
                # Verify submitted to media_worker
                self.bot.media_worker.submit_task.assert_called_once()

        asyncio.run(run_test())


if __name__ == "__main__":
    unittest.main()
