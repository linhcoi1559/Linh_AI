"""
Chu?n h?a hi?u ?ng '?? xem' (mark_seen) + '?ang g?...' (typing_on) cho to?n b? Fanpage Messenger Bot c?a Nova.
Quy t?c b?t bu?c:
1. Khi Bot x? l? tin nh?n (c?a Ch? Page ho?c c?a Kh?ch h?ng khi b?t Auto-Reply):
   - B?n ngay mark_seen + typing_on, gi? nh?p m?i 8s (Keep-Alive), ??m b?o hi?n th? t?i thi?u 2.2s tr??c khi g?i tin nh?n.
2. Khi T?T Auto-Reply kh?ch l? ho?c ?ang trong 15 ph?t nh??ng quy?n cho nh?n s? chat tay:
   - Tuy?t ??i KH?NG b?n mark_seen ?? gi? nguy?n ch?m xanh 'Ch?a ??c' tr?n h?p th? Fanpage cho nh?n s?.
"""
from __future__ import annotations

import threading
import time
from typing import Any, Callable, Optional
import requests

GRAPH_BASE = "https://graph.facebook.com/v21.0"


def send_sender_action(page_id: str, page_token: str, recipient_psid: str, action: str = "typing_on", graph_base: str = GRAPH_BASE) -> None:
    if not page_id or not page_token or not recipient_psid:
        return
    try:
        requests.post(
            f"{graph_base}/{page_id}/messages",
            params={"access_token": page_token},
            json={
                "recipient": {"id": str(recipient_psid)},
                "sender_action": action,
            },
            timeout=10,
        )
    except Exception:
        pass


class TypingKeepAlive:
    """Context manager t? ??ng b?t mark_seen + typing_on v? duy tr? m?i 8s cho m?i Fanpage Bot."""

    def __init__(
        self,
        page_id: str,
        token_getter: Callable[[], str] | str,
        recipient_psid: str,
        interval_sec: float = 8.0,
        min_visible_sec: float = 2.2,
    ) -> None:
        self.page_id = str(page_id or "")
        self._token_getter = token_getter
        self.psid = str(recipient_psid or "")
        self.interval_sec = interval_sec
        self.min_visible_sec = min_visible_sec
        self.enter_ts = 0.0
        self._stop_evt = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)

    def _get_token(self) -> str:
        return self._token_getter() if callable(self._token_getter) else str(self._token_getter or "")

    def _run(self) -> None:
        while not self._stop_evt.wait(self.interval_sec):
            send_sender_action(self.page_id, self._get_token(), self.psid, "typing_on")

    def __enter__(self) -> "TypingKeepAlive":
        if self.psid and self.page_id:
            tok = self._get_token()
            send_sender_action(self.page_id, tok, self.psid, "mark_seen")
            time.sleep(0.25)
            send_sender_action(self.page_id, tok, self.psid, "typing_on")
            self.enter_ts = time.time()
            self._thread.start()
        return self

    def ensure_min_visible(self) -> None:
        if self.psid and self.enter_ts > 0:
            elapsed = time.time() - self.enter_ts
            if elapsed < self.min_visible_sec:
                send_sender_action(self.page_id, self._get_token(), self.psid, "typing_on")
                time.sleep(self.min_visible_sec - elapsed)

    def __exit__(self, exc_type: Any, exc_val: Any, exc_tb: Any) -> None:
        self._stop_evt.set()
        if self.psid and self.page_id:
            send_sender_action(self.page_id, self._get_token(), self.psid, "typing_off")
