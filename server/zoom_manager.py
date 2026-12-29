# -*- coding: utf-8 -*-
"""
Zoom Integration Manager for NOVA AI.
Handles Server-to-Server OAuth, Meeting Token, Live Closed Caption Injection,
Cloud Recording Download, and Multilingual Meeting Minutes Generation.
"""

import os
import time
import base64
import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
import requests
from dotenv import load_dotenv

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("zoom_manager")

# Load environment variables
ENV_PATH = Path(r"C:/Users/Admin/Desktop/Nova\.env")
if ENV_PATH.exists():
    load_dotenv(ENV_PATH)

ZOOM_ACCOUNT_ID = os.getenv("ZOOM_ACCOUNT_ID", "")
ZOOM_CLIENT_ID = os.getenv("ZOOM_CLIENT_ID", "")
ZOOM_CLIENT_SECRET = os.getenv("ZOOM_CLIENT_SECRET", "")

_TOKEN_CACHE = {
    "access_token": "",
    "expires_at": 0,
    "scope": ""
}

def get_access_token(force_refresh: bool = False) -> str:
    """
    Get OAuth Access Token using Server-to-Server Account Credentials grant.
    Tokens are cached in memory until 5 minutes before expiration.
    """
    global _TOKEN_CACHE
    now = time.time()
    
    if not force_refresh and _TOKEN_CACHE["access_token"] and now < _TOKEN_CACHE["expires_at"] - 300:
        return _TOKEN_CACHE["access_token"]

    account_id = os.getenv("ZOOM_ACCOUNT_ID", ZOOM_ACCOUNT_ID)
    client_id = os.getenv("ZOOM_CLIENT_ID", ZOOM_CLIENT_ID)
    client_secret = os.getenv("ZOOM_CLIENT_SECRET", ZOOM_CLIENT_SECRET)

    if not all([account_id, client_id, client_secret]):
        raise ValueError("Missing Zoom credentials in environment (ZOOM_ACCOUNT_ID, ZOOM_CLIENT_ID, ZOOM_CLIENT_SECRET)")

    auth_str = f"{client_id}:{client_secret}"
    auth_b64 = base64.b64encode(auth_str.encode("utf-8")).decode("utf-8")

    token_url = f"https://zoom.us/oauth/token?grant_type=account_credentials&account_id={account_id}"
    headers = {
        "Authorization": f"Basic {auth_b64}",
        "Content-Type": "application/x-www-form-urlencoded"
    }

    resp = requests.post(token_url, headers=headers, timeout=15)
    if resp.status_code != 200:
        logger.error(f"Failed to get Zoom OAuth token: {resp.status_code} - {resp.text}")
        raise RuntimeError(f"Zoom OAuth error ({resp.status_code}): {resp.text}")

    data = resp.json()
    access_token = data.get("access_token", "")
    expires_in = data.get("expires_in", 3600)
    scope = data.get("scope", "")

    _TOKEN_CACHE["access_token"] = access_token
    _TOKEN_CACHE["expires_at"] = now + expires_in
    _TOKEN_CACHE["scope"] = scope
    logger.info(f"Zoom access token refreshed successfully. Valid for {expires_in}s.")
    return access_token


def create_meeting(topic: str = "Cuộc họp Zoom", duration_minutes: int = 60, start_time_iso: Optional[str] = None, password: Optional[str] = None) -> Dict[str, Any]:
    """
    Create a new Zoom meeting.
    If start_time_iso is provided, creates a scheduled meeting (type=2), otherwise instant meeting (type=1).
    """
    token = get_access_token()
    url = "https://api.zoom.us/v2/users/me/meetings"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }

    payload: Dict[str, Any] = {
        "topic": topic,
        "type": 2 if start_time_iso else 1,
        "duration": duration_minutes,
        "timezone": "Asia/Ho_Chi_Minh",
        "settings": {
            "host_video": True,
            "participant_video": True,
            "join_before_host": True,
            "mute_upon_entry": False,
            "waiting_room": False,
            "auto_recording": "cloud"
        }
    }

    if start_time_iso:
        payload["start_time"] = start_time_iso
    if password:
        payload["password"] = password

    resp = requests.post(url, headers=headers, json=payload, timeout=20)
    if resp.status_code in [200, 201]:
        data = resp.json()
        logger.info(f"Zoom meeting created: ID={data.get('id')} - {data.get('topic')}")
        return {
            "success": True,
            "meeting_id": data.get("id"),
            "topic": data.get("topic"),
            "join_url": data.get("join_url"),
            "start_url": data.get("start_url"),
            "password": data.get("password"),
            "start_time": data.get("start_time"),
            "duration": data.get("duration")
        }
    else:
        logger.error(f"Failed to create Zoom meeting {resp.status_code}: {resp.text}")
        return {"success": False, "error": resp.text, "status_code": resp.status_code}


def get_meeting(meeting_id: str) -> Dict[str, Any]:
    """Retrieve details for a specific Zoom meeting."""
    token = get_access_token()
    url = f"https://api.zoom.us/v2/meetings/{meeting_id}"
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(url, headers=headers, timeout=15)
    if resp.status_code != 200:
        logger.error(f"Get meeting error {resp.status_code}: {resp.text}")
        return {"error": resp.text, "status_code": resp.status_code}
    return resp.json()


def get_meeting_token(meeting_id: str) -> Dict[str, Any]:
    """
    Get meeting tokens (including Closed Caption URL token or live streaming token).
    """
    token = get_access_token()
    url = f"https://api.zoom.us/v2/meetings/{meeting_id}/token"
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(url, headers=headers, timeout=15)
    if resp.status_code != 200:
        logger.error(f"Get meeting token error {resp.status_code}: {resp.text}")
        return {"error": resp.text, "status_code": resp.status_code}
    return resp.json()


_CC_SESSION: Optional[requests.Session] = None

def _get_cc_session() -> requests.Session:
    """Persistent HTTP Keep-Alive session to eliminate TCP/TLS handshake latency on Zoom CC pushes."""
    global _CC_SESSION
    if _CC_SESSION is None:
        session = requests.Session()
        adapter = requests.adapters.HTTPAdapter(pool_connections=10, pool_maxsize=20, max_retries=0)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        session.headers.update({
            "Content-Type": "text/plain; charset=utf-8",
            "Connection": "keep-alive"
        })
        _CC_SESSION = session
    return _CC_SESSION


def send_closed_caption(caption_url: str, text: str, seq: int = 1, lang: str = "vi-VN") -> bool:
    """
    Inject real-time translated subtitles into Zoom via the Closed Caption REST API.
    caption_url is obtained from the meeting host or API (e.g. wmcc.zoom.us/closedcaption?id=...&ns=...)
    Uses persistent HTTP Keep-Alive session for ultra-low latency (<100ms network push).
    """
    try:
        separator = "&" if "?" in caption_url else "?"
        endpoint = f"{caption_url}{separator}seq={seq}&lang={lang}"
        session = _get_cc_session()
        resp = session.post(endpoint, data=text.encode("utf-8"), timeout=4.0)
        if resp.status_code in [200, 201, 204]:
            logger.info(f"Closed caption seq={seq} sent: {text[:40]}...")
            return True
        else:
            logger.warning(f"Zoom CC post returned {resp.status_code}: {resp.text}")
            return False
    except Exception as e:
        logger.error(f"Error sending closed caption to Zoom: {e}")
        return False


def get_meeting_recordings(meeting_id: str) -> Dict[str, Any]:
    """
    Get all cloud recording files (audio, video, transcript) for a given meeting ID.
    Requires `cloud_recording:read:recording:admin` or `cloud_recording:read:meeting_transcript:admin`.
    """
    token = get_access_token()
    url = f"https://api.zoom.us/v2/meetings/{meeting_id}/recordings"
    headers = {"Authorization": f"Bearer {token}"}
    resp = requests.get(url, headers=headers, timeout=20)
    if resp.status_code != 200:
        logger.error(f"Get recordings error {resp.status_code}: {resp.text}")
        return {"error": resp.text, "status_code": resp.status_code}
    return resp.json()


def download_recording_file(download_url: str, save_path: str) -> bool:
    """
    Download a cloud recording file (audio .m4a or transcript .vtt) using OAuth Bearer token.
    """
    token = get_access_token()
    headers = {"Authorization": f"Bearer {token}"}
    try:
        # Note: Zoom download URLs require append ?access_token=... or Authorization header
        resp = requests.get(download_url, headers=headers, stream=True, timeout=60)
        if resp.status_code == 200:
            Path(save_path).parent.mkdir(parents=True, exist_ok=True)
            with open(save_path, "wb") as f:
                for chunk in resp.iter_content(chunk_size=65536):
                    if chunk:
                        f.write(chunk)
            logger.info(f"Successfully downloaded Zoom recording to {save_path}")
            return True
        else:
            logger.error(f"Download recording failed {resp.status_code}: {resp.text}")
            return False
    except Exception as e:
        logger.error(f"Exception downloading recording: {e}")
        return False


def test_connection() -> Dict[str, Any]:
    """Test connection and return active status & scopes."""
    try:
        token = get_access_token(force_refresh=True)
        return {
            "status": "connected",
            "access_token_prefix": token[:15] + "...",
            "scope": _TOKEN_CACHE["scope"],
            "account_id": ZOOM_ACCOUNT_ID
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}


# Expose live translator interface
def get_live_translator(
    caption_url: str = "",
    source_lang: str = "en",
    target_lang: str = "vi",
    bilingual: bool = True,
    meeting_id: Optional[str] = None,
    topic: str = "Cuộc họp Zoom"
):
    """
    Convenience factory to get a ZoomLiveTranslator instance.
    """
    from server.zoom_live_translator import ZoomLiveTranslator
    return ZoomLiveTranslator(
        caption_url=caption_url,
        source_lang=source_lang,
        target_lang=target_lang,
        bilingual=bilingual,
        meeting_id=meeting_id,
        topic=topic
    )


if __name__ == "__main__":
    result = test_connection()
    print(json.dumps(result, indent=2, ensure_ascii=False))
