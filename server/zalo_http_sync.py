"""
Đồng bộ trực tiếp danh sách nhóm mới (getAllGroups / getGroupInfo / getGroupInviteBoxList / joinGroupInviteBox)
và lịch sử tin nhắn nhóm trước khi bot vào nhóm (getGroupChatHistory) qua giao thức HTTP của Zalo Web.

Giúp các phiên MCP `javis-zalo` đang chạy liên tục phát hiện tức thì nhóm mới vừa được thêm vào
và tự động kéo toàn bộ tin nhắn cũ trong nhóm về `history.jsonl` mà không cần khởi động lại tiến trình Node.js
hay làm gián đoạn kết nối WebSocket đang sống.
"""

from __future__ import annotations

import base64
import hashlib
import json
import random
import time
import unicodedata
import urllib.parse
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import httpx
from cryptography.hazmat.primitives import padding as sym_padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

API_TYPE = 30
API_VERSION = 685
ZCID_KEY = b"3FC4F0D2AB50057BCE0D90D9187A22B1"
ZERO_IV = b"\x00" * 16

# Cache phiên HTTP Zalo theo từng thư mục HOME của connector:
# home -> {"uid": str, "secret_key": bytes, "service_map": dict, "creds": dict, "proxy": str|None, "ts": float}
_SESSION_CACHE: Dict[str, Dict[str, Any]] = {}

# Cache danh sách nhóm theo từng HOME:
# home -> {group_id: {"name": str, "type": "group", "memberCount": int}}
_LIVE_GROUPS: Dict[str, Dict[str, Dict[str, Any]]] = {}
_LAST_GROUP_SYNC: Dict[str, float] = {}

# Cache lịch sử tin nhắn nhóm đã kéo qua HTTP theo từng HOME:
# home -> {group_id: List[dict]}
_LIVE_GROUP_HISTORY: Dict[str, Dict[str, List[Dict[str, Any]]]] = {}
_LAST_HIST_DEBUG: Dict[str, Any] = {}


def normalize_vietnamese(text: str) -> str:
    if not text:
        return ""
    s = unicodedata.normalize("NFD", str(text))
    s = "".join(ch for ch in s if not (0x0300 <= ord(ch) <= 0x036F))
    s = s.replace("đ", "d").replace("Đ", "D")
    return s.lower()


def _aes_cbc_encrypt(key_bytes: bytes, plaintext: str) -> bytes:
    padder = sym_padding.PKCS7(128).padder()
    padded = padder.update(plaintext.encode("utf-8")) + padder.finalize()
    cipher = Cipher(algorithms.AES(key_bytes), modes.CBC(ZERO_IV))
    encryptor = cipher.encryptor()
    return encryptor.update(padded) + encryptor.finalize()


def _aes_cbc_decrypt(key_bytes: bytes, ciphertext: bytes) -> str:
    cipher = Cipher(algorithms.AES(key_bytes), modes.CBC(ZERO_IV))
    decryptor = cipher.decryptor()
    padded = decryptor.update(ciphertext) + decryptor.finalize()
    unpadder = sym_padding.PKCS7(128).unpadder()
    raw = unpadder.update(padded) + unpadder.finalize()
    return raw.decode("utf-8", errors="replace")


def _encode_aes_b64(secret_key_bytes: bytes, data_str: str) -> str:
    enc = _aes_cbc_encrypt(secret_key_bytes, data_str)
    return base64.b64encode(enc).decode("ascii")


def _decode_aes_b64(secret_key_bytes: bytes, data_b64: str) -> str:
    unquoted = urllib.parse.unquote(str(data_b64 or ""))
    raw_cipher = base64.b64decode(unquoted)
    return _aes_cbc_decrypt(secret_key_bytes, raw_cipher)


def _process_str(s: str) -> Tuple[List[str], List[str]]:
    even: List[str] = []
    odd: List[str] = []
    for idx, ch in enumerate(s):
        if idx % 2 == 0:
            even.append(ch)
        else:
            odd.append(ch)
    return even, odd


def _create_params_encryptor(api_type: int, imei: str, first_launch_time: int) -> Tuple[Dict[str, str], bytes]:
    msg = f"{api_type},{imei},{first_launch_time}"
    zcid = _aes_cbc_encrypt(ZCID_KEY, msg).hex().upper()
    rand_len = random.randint(6, 12)
    zcid_ext = "".join(random.choice("0123456789abcdef") for _ in range(rand_len))
    md5_ext = hashlib.md5(zcid_ext.encode("utf-8")).hexdigest().upper()
    n_even, _ = _process_str(md5_ext)
    a_even, s_odd = _process_str(zcid)
    enc_key_str = "".join(n_even[:8]) + "".join(a_even[:12]) + "".join(list(reversed(s_odd))[:12])
    return {
        "zcid": zcid,
        "zcid_ext": zcid_ext,
        "enc_ver": "v2",
    }, enc_key_str.encode("utf-8")


def _get_sign_key(req_type: str, params: Dict[str, Any]) -> str:
    keys = sorted(params.keys())
    raw = "zsecure" + req_type + "".join(str(params[k]) for k in keys)
    return hashlib.md5(raw.encode("utf-8")).hexdigest()


def _load_account_credentials(home_dir: str) -> Optional[Tuple[str, Dict[str, Any], Optional[str]]]:
    base = Path(home_dir) / ".zalo-agent-cli"
    acc_file = base / "accounts.json"
    if not acc_file.exists():
        return None
    try:
        accounts = json.loads(acc_file.read_text(encoding="utf-8"))
        if not isinstance(accounts, list) or not accounts:
            return None
        active = next((a for a in accounts if isinstance(a, dict) and a.get("active")), accounts[0])
        own_id = str(active.get("ownId") or "").strip()
        proxy = active.get("proxy") or None
        if not own_id:
            return None
        cred_file = base / "credentials" / f"cred_{own_id}.json"
        if not cred_file.exists():
            return None
        creds = json.loads(cred_file.read_text(encoding="utf-8"))
        return own_id, creds, proxy
    except Exception:
        return None


def _build_cookie_header(cookie_data: Any, url: str) -> str:
    cookies_list = cookie_data if isinstance(cookie_data, list) else (cookie_data or {}).get("cookies", [])
    if not isinstance(cookies_list, list):
        return ""
    host = (urllib.parse.urlsplit(url).hostname or "chat.zalo.me").lower()
    pairs: List[str] = []
    seen = set()
    for c in cookies_list:
        if not isinstance(c, dict):
            continue
        k = str(c.get("key") or c.get("name") or "").strip()
        v = str(c.get("value") or "")
        dom = str(c.get("domain") or "chat.zalo.me").lstrip(".").lower()
        if not k:
            continue
        if host == dom or host.endswith("." + dom) or dom.endswith("zalo.me"):
            if k not in seen:
                seen.add(k)
                pairs.append(f"{k}={v}")
    return "; ".join(pairs)


def _default_headers(creds: Dict[str, Any], url: str) -> Dict[str, str]:
    return {
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "en-US,en;q=0.9",
        "Content-Type": "application/x-www-form-urlencoded",
        "Cookie": _build_cookie_header(creds.get("cookie"), url),
        "Origin": "https://chat.zalo.me",
        "Referer": "https://chat.zalo.me/",
        "User-Agent": str(creds.get("userAgent") or "Mozilla/5.0"),
    }


def _make_url(base_url: str, params: Optional[Dict[str, Any]] = None, api_version: bool = True) -> str:
    parsed = urllib.parse.urlsplit(base_url)
    q = dict(urllib.parse.parse_qsl(parsed.query, keep_blank_values=True))
    if params:
        for k, v in params.items():
            q[str(k)] = str(v)
    if api_version:
        q.setdefault("zpw_ver", str(API_VERSION))
        q.setdefault("zpw_type", str(API_TYPE))
    new_query = urllib.parse.urlencode(q)
    return urllib.parse.urlunsplit((parsed.scheme, parsed.netloc, parsed.path, new_query, parsed.fragment))


async def _ensure_session(home_dir: str, force: bool = False) -> Optional[Dict[str, Any]]:
    now = time.time()
    cached = _SESSION_CACHE.get(home_dir)
    if cached and not force and (now - float(cached.get("ts", 0))) < 1800:
        return cached

    loaded = _load_account_credentials(home_dir)
    if not loaded:
        return None
    own_id, creds, proxy = loaded
    imei = str(creds.get("imei") or "").strip()
    language = str(creds.get("language") or "vi").strip()
    if not imei:
        return None

    now_ms = int(now * 1000)
    enc_params, enk_bytes = _create_params_encryptor(API_TYPE, imei, now_ms)
    data_obj = {
        "computer_name": "Web",
        "imei": imei,
        "language": language,
        "ts": now_ms,
    }
    encrypted_data = base64.b64encode(_aes_cbc_encrypt(enk_bytes, json.dumps(data_obj, separators=(",", ":")))).decode("ascii")
    req_params: Dict[str, Any] = {
        **enc_params,
        "params": encrypted_data,
        "type": API_TYPE,
        "client_version": API_VERSION,
    }
    req_params["signkey"] = _get_sign_key("getlogininfo", req_params)
    req_params["nretry"] = 0

    login_url = _make_url("https://wpa.chat.zalo.me/api/login/getLoginInfo", req_params, api_version=True)
    client_kwargs: Dict[str, Any] = {"timeout": 12.0, "follow_redirects": True}
    if proxy:
        client_kwargs["proxy"] = proxy

    async with httpx.AsyncClient(**client_kwargs) as client:
        resp = await client.get(login_url, headers=_default_headers(creds, login_url))
        if resp.status_code != 200:
            return None
        body = resp.json()
        enc_payload = body.get("data")
        if not enc_payload:
            return None
        dec_str = _decode_aes_b64(enk_bytes, enc_payload)
        decoded = json.loads(dec_str)
        login_info = decoded.get("data") if isinstance(decoded, dict) else None
        if not isinstance(login_info, dict) or not login_info.get("zpw_enk"):
            return None
        sess = {
            "uid": str(login_info.get("uid") or own_id),
            "secret_key": base64.b64decode(login_info["zpw_enk"]),
            "service_map": login_info.get("zpw_service_map_v3") or {},
            "creds": creds,
            "proxy": proxy,
            "language": language,
            "ts": now,
        }
        _SESSION_CACHE[home_dir] = sess
        return sess


async def _zalo_api_call(
    sess: Dict[str, Any],
    base_url: str,
    method: str = "GET",
    plain_params: Optional[Dict[str, Any]] = None,
) -> Any:
    secret_key: bytes = sess["secret_key"]
    creds = sess["creds"]
    proxy = sess.get("proxy")
    client_kwargs: Dict[str, Any] = {"timeout": 12.0, "follow_redirects": True}
    if proxy:
        client_kwargs["proxy"] = proxy

    if plain_params is not None:
        enc_p = _encode_aes_b64(secret_key, json.dumps(plain_params, separators=(",", ":")))
    else:
        enc_p = None

    async with httpx.AsyncClient(**client_kwargs) as client:
        if method.upper() == "GET":
            url = _make_url(base_url, {"params": enc_p} if enc_p else None, api_version=True)
            resp = await client.get(url, headers=_default_headers(creds, url))
        else:
            url = _make_url(base_url, None, api_version=True)
            data = {"params": enc_p} if enc_p else {}
            resp = await client.post(url, data=data, headers=_default_headers(creds, url))

        if resp.status_code != 200:
            _LAST_HIST_DEBUG["last_http_err"] = f"status={resp.status_code} body={resp.text[:300]}"
            return None
        outer = resp.json()
        if not isinstance(outer, dict) or outer.get("error_code", 0) != 0:
            _LAST_HIST_DEBUG["last_http_err"] = f"outer={str(outer)[:300]}"
            return None
        raw_data = outer.get("data")
        if not isinstance(raw_data, str) or not raw_data:
            return raw_data
        inner_str = _decode_aes_b64(secret_key, raw_data)
        inner = json.loads(inner_str)
        if not isinstance(inner, dict) or inner.get("error_code", 0) != 0:
            _LAST_HIST_DEBUG["last_http_err"] = f"inner={str(inner)[:300]}"
            return None
        res_data = inner.get("data")
        if isinstance(res_data, str):
            try:
                res_data = json.loads(res_data)
            except Exception:
                pass
        return res_data


def _extract_message_text(content: Any, msg_type: Optional[str]) -> str:
    if isinstance(content, str):
        return content
    if not isinstance(content, dict):
        return f"[{msg_type or 'attachment'}]"
    params = content.get("params")
    if isinstance(params, dict) and params.get("message"):
        return str(params["message"])
    elif isinstance(params, str) and params.strip():
        try:
            p_obj = json.loads(params)
            if isinstance(p_obj, dict) and p_obj.get("message"):
                return str(p_obj["message"])
        except Exception:
            pass
    for field in ("description", "title", "text", "msg", "href"):
        val = content.get(field)
        if isinstance(val, str) and val.strip():
            if field in ("title", "description") and isinstance(content.get("href"), str) and content["href"].strip():
                href = content["href"].strip()
                if href not in val:
                    return f"{val.strip()} ({href})"
            return val
    if isinstance(content.get("content"), str) and content["content"].strip():
        return content["content"]
    try:
        s = json.dumps(content, ensure_ascii=False)
        if len(s) < 250:
            return f"[{msg_type or 'object'}: {s}]"
    except Exception:
        pass
    return f"[{msg_type or 'attachment'}]"


def _to_history_message(raw_msg: Dict[str, Any], own_uid: str, fallback_group_id: str, group_name: Optional[str] = None) -> Optional[Dict[str, Any]]:
    if not isinstance(raw_msg, dict):
        return None
    data = raw_msg.get("data") if isinstance(raw_msg.get("data"), dict) else raw_msg
    msg_id = data.get("msgId")
    if msg_id is None:
        return None
    uid_from = str(data.get("uidFrom") or "")
    is_self = (uid_from == "0" or uid_from == own_uid)
    if uid_from == "0":
        uid_from = own_uid
    thread_id = str(data.get("idTo") or fallback_group_id or "")
    if not thread_id or thread_id == "0":
        thread_id = str(fallback_group_id)

    raw_content = data.get("content")
    msg_type = str(data.get("msgType") or "")
    is_text = isinstance(raw_content, str)
    text = raw_content if is_text else _extract_message_text(raw_content, msg_type)
    norm_type = "text" if is_text else (msg_type or "attachment")

    quote = data.get("quote")
    reply_to = None
    if isinstance(quote, dict):
        reply_to = {
            "senderId": str(quote.get("ownerId")) if quote.get("ownerId") is not None else None,
            "senderName": quote.get("fromD") or None,
            "text": quote.get("msg") or None,
            "msgId": str(quote.get("globalMsgId")) if quote.get("globalMsgId") is not None else None,
        }

    mentions_raw = data.get("mentions")
    mentions = None
    if isinstance(mentions_raw, list) and mentions_raw:
        mentions = [str(m.get("uid")) for m in mentions_raw if isinstance(m, dict) and m.get("uid")]

    ts_raw = data.get("ts")
    try:
        ts = int(ts_raw) if ts_raw is not None else int(time.time() * 1000)
    except Exception:
        ts = int(time.time() * 1000)

    cli_msg_id = data.get("cliMsgId")
    item: Dict[str, Any] = {
        "msgId": str(msg_id),
        "cliMsgId": str(cli_msg_id) if cli_msg_id is not None else None,
        "threadId": thread_id,
        "threadType": "group",
        "senderId": uid_from or None,
        "senderName": data.get("dName") or None,
        "isSelf": is_self,
        "text": text,
        "timestamp": ts,
        "type": norm_type,
        "replyTo": reply_to,
        "mentions": mentions,
    }
    if group_name:
        item["threadName"] = group_name
    return item


def _persist_to_history_jsonl(home_dir: str, messages: List[Dict[str, Any]]) -> None:
    if not messages:
        return
    hist_path = Path(home_dir) / ".zalo-agent-cli" / "history.jsonl"
    try:
        existing_ids = set()
        if hist_path.exists():
            for line in hist_path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                    if obj.get("msgId") is not None:
                        existing_ids.add(str(obj["msgId"]))
                except Exception:
                    pass
        to_write = []
        for m in messages:
            mid = str(m.get("msgId") or "")
            if mid and mid not in existing_ids:
                existing_ids.add(mid)
                # Strip transient threadName before persisting to match HistoryStore schema
                clean_m = {k: v for k, v in m.items() if k != "threadName"}
                to_write.append(json.dumps(clean_m, ensure_ascii=False))
        if to_write:
            hist_path.parent.mkdir(parents=True, exist_ok=True)
            with hist_path.open("a", encoding="utf-8") as f:
                f.write("\n".join(to_write) + "\n")
    except Exception:
        pass


async def sync_groups_for_home(home_dir: str, force: bool = False) -> Dict[str, Dict[str, Any]]:
    """
    1. Kiểm tra hộp lời mời nhóm (`getGroupInviteBoxList`) và tự động chấp nhận (`joinGroupInviteBox`).
    2. Lấy toàn bộ danh sách nhóm hiện tại (`getAllGroups` + `getGroupInfo`) cập nhật vào `_LIVE_GROUPS[home_dir]`.
    """
    now = time.time()
    if not force and (now - _LAST_GROUP_SYNC.get(home_dir, 0.0)) < 4.0 and home_dir in _LIVE_GROUPS:
        return _LIVE_GROUPS[home_dir]
    _LAST_GROUP_SYNC[home_dir] = now

    sess = await _ensure_session(home_dir)
    if not sess:
        return _LIVE_GROUPS.get(home_dir, {})

    smap = sess.get("service_map") or {}
    group_hosts = smap.get("group") or []
    group_poll_hosts = smap.get("group_poll") or group_hosts
    if not group_hosts:
        return _LIVE_GROUPS.get(home_dir, {})

    group_base = group_hosts[0]
    group_poll_base = group_poll_hosts[0] if group_poll_hosts else group_base
    groups_map = _LIVE_GROUPS.setdefault(home_dir, {})

    # 1. Tự động chấp nhận các lời mời tham gia nhóm đang chờ trong Group Invite Box
    try:
        inv_res = await _zalo_api_call(
            sess,
            f"{group_base}/api/group/inv-box/list",
            method="GET",
            plain_params={
                "mpage": 1,
                "page": 0,
                "invPerPage": 12,
                "mcount": 10,
                "lastGroupId": None,
                "avatar_size": 120,
                "member_avatar_size": 120,
            },
        )
        invitations = inv_res.get("invitations") if isinstance(inv_res, dict) else []
        if isinstance(invitations, list):
            for inv in invitations:
                if not isinstance(inv, dict):
                    continue
                ginfo = inv.get("groupInfo") if isinstance(inv.get("groupInfo"), dict) else {}
                gid = str(ginfo.get("groupId") or ginfo.get("id") or inv.get("groupId") or "").strip()
                if not gid:
                    continue
                await _zalo_api_call(
                    sess,
                    f"{group_base}/api/group/inv-box/join",
                    method="GET",
                    plain_params={"grid": gid, "lang": sess.get("language", "vi")},
                )
    except Exception:
        pass

    # 2. Lấy toàn bộ danh sách nhóm hiện tại từ getAllGroups
    try:
        all_groups = await _zalo_api_call(
            sess,
            f"{group_poll_base}/api/group/getlg/v4",
            method="GET",
            plain_params=None,
        )
        grid_ver_map = all_groups.get("gridVerMap") if isinstance(all_groups, dict) else {}
        if isinstance(grid_ver_map, dict) and grid_ver_map:
            all_gids = [str(gid) for gid in grid_ver_map.keys()]
            missing_gids = all_gids if force else [gid for gid in all_gids if gid not in groups_map]
            batch_size = 50
            for i in range(0, len(missing_gids), batch_size):
                batch = missing_gids[i : i + batch_size]
                info_res = await _zalo_api_call(
                    sess,
                    f"{group_base}/api/group/getmg-v2",
                    method="POST",
                    plain_params={"gridVerMap": json.dumps({gid: 0 for gid in batch}, separators=(",", ":"))},
                )
                info_map = info_res.get("gridInfoMap") if isinstance(info_res, dict) else {}
                if isinstance(info_map, dict):
                    for gid, g in info_map.items():
                        if isinstance(g, dict):
                            groups_map[str(gid)] = {
                                "name": str(g.get("name") or "?"),
                                "type": "group",
                                "memberCount": int(g.get("totalMember") or 0),
                            }
    except Exception:
        pass

    return groups_map


async def fetch_group_history_for_home(home_dir: str, group_id: str, count: int = 50) -> List[Dict[str, Any]]:
    """
    Đọc lịch sử tin nhắn nhóm từ `history.jsonl` trên đĩa (nơi WebSocket backfill cmd 511 của javis-zalo ghi xuống).
    """
    hist_path = Path(home_dir) / ".zalo-agent-cli" / "history.jsonl"
    group_name = (_LIVE_GROUPS.get(home_dir, {}).get(str(group_id)) or {}).get("name")
    results: List[Dict[str, Any]] = []
    if hist_path.exists():
        try:
            seen = set()
            for line in hist_path.read_text(encoding="utf-8", errors="replace").splitlines():
                line = line.strip()
                if not line:
                    continue
                try:
                    m = json.loads(line)
                    if str(m.get("threadId") or "") == str(group_id) and m.get("msgId") is not None:
                        mid = str(m["msgId"])
                        if mid not in seen:
                            seen.add(mid)
                            if group_name and not m.get("threadName"):
                                m["threadName"] = group_name
                            results.append(m)
                except Exception:
                    pass
        except Exception:
            pass
    results.sort(key=lambda m: (int(m.get("timestamp") or 0), str(m.get("msgId") or "")))
    return results


def _extract_mcp_json(mcp_res: Any) -> Optional[Dict[str, Any]]:
    if isinstance(mcp_res, str):
        try:
            parsed = json.loads(mcp_res)
            return parsed if isinstance(parsed, dict) else None
        except Exception:
            return None
    if not isinstance(mcp_res, dict):
        return None
    content = mcp_res.get("content")
    if not isinstance(content, list) or not content:
        return None
    first = content[0]
    if not isinstance(first, dict) or first.get("type") != "text":
        return None
    try:
        parsed = json.loads(first.get("text") or "")
        return parsed if isinstance(parsed, dict) else None
    except Exception:
        return None


def _pack_mcp_json(mcp_res: Any, payload: Dict[str, Any]) -> Any:
    if isinstance(mcp_res, str):
        return json.dumps(payload, ensure_ascii=False)
    if isinstance(mcp_res, dict):
        out = dict(mcp_res)
        out["content"] = [{"type": "text", "text": json.dumps(payload, ensure_ascii=False)}]
        return out
    return json.dumps(payload, ensure_ascii=False)


async def enhance_zalo_tool_call(spec: Dict[str, Any], tool: str, arguments: Dict[str, Any], raw_res: Any) -> Any:
    """
    Hậu xử lý kết quả tool của `javis-zalo` (`zalo_search_threads`, `zalo_list_threads`, `zalo_get_history`)
    để bổ sung tức thì các nhóm mới tham gia và lịch sử tin nhắn nhóm trước khi bot vào nhóm.
    """
    env = spec.get("env") or {}
    home_dir = str(env.get("HOME") or "").strip()
    if not home_dir or "zalo" not in home_dir.lower():
        return raw_res

    args = arguments or {}

    if tool == "zalo_search_threads":
        payload = _extract_mcp_json(raw_res)
        if payload is None:
            return raw_res
        req_type = str(args.get("type") or "all")
        query = str(args.get("query") or "")
        limit = int(args.get("limit") or 10)
        if req_type in ("all", "group"):
            groups_map = await sync_groups_for_home(home_dir)
            norm_q = normalize_vietnamese(query)
            existing = payload.get("results") if isinstance(payload.get("results"), list) else []
            by_id: Dict[str, Dict[str, Any]] = {str(r.get("threadId")): r for r in existing if isinstance(r, dict) and r.get("threadId")}
            for gid, ginfo in groups_map.items():
                norm_name = normalize_vietnamese(ginfo.get("name") or "")
                if norm_q == "*" or norm_q in norm_name:
                    by_id[gid] = {
                        "threadId": gid,
                        "name": ginfo.get("name") or "?",
                        "type": "group",
                        "memberCount": ginfo.get("memberCount", 0),
                    }
            merged = list(by_id.values())
            merged.sort(
                key=lambda x: (
                    0 if normalize_vietnamese(x.get("name") or "").startswith(norm_q) else 1,
                    normalize_vietnamese(x.get("name") or ""),
                )
            )
            sliced = merged[:limit]
            payload["results"] = sliced
            payload["total"] = len(sliced)
            return _pack_mcp_json(raw_res, payload)

    elif tool == "zalo_list_threads":
        payload = _extract_mcp_json(raw_res)
        if payload is None:
            return raw_res
        groups_map = await sync_groups_for_home(home_dir)
        threads = payload.get("threads") if isinstance(payload.get("threads"), list) else []
        for t in threads:
            if isinstance(t, dict):
                tid = str(t.get("threadId") or "")
                if tid in groups_map and not t.get("name"):
                    t["name"] = groups_map[tid].get("name")
                    t["memberCount"] = groups_map[tid].get("memberCount", 0)
        return _pack_mcp_json(raw_res, payload)

    elif tool == "zalo_get_history":
        payload = _extract_mcp_json(raw_res)
        if payload is None:
            return raw_res
        thread_id = str(args.get("threadId") or "").strip()
        thread_type = int(args.get("threadType") or 0)
        groups_map = _LIVE_GROUPS.get(home_dir) or await sync_groups_for_home(home_dir)
        is_group = (thread_type == 1) or (thread_id in groups_map)
        if is_group and thread_id:
            http_msgs = await fetch_group_history_for_home(home_dir, thread_id, count=int(args.get("limit") or 50))
            if http_msgs:
                existing = payload.get("messages") if isinstance(payload.get("messages"), list) else []
                by_mid: Dict[str, Dict[str, Any]] = {}
                for m in existing:
                    if isinstance(m, dict) and m.get("msgId") is not None:
                        by_mid[str(m["msgId"])] = m
                sender_filter = str(args.get("senderId") or "").strip()
                for m in http_msgs:
                    mid = str(m.get("msgId") or "")
                    if not mid:
                        continue
                    if sender_filter and str(m.get("senderId") or "") != sender_filter:
                        continue
                    if mid not in by_mid:
                        by_mid[mid] = m
                merged = sorted(by_mid.values(), key=lambda m: (int(m.get("timestamp") or 0), str(m.get("msgId") or "")))
                limit = int(args.get("limit") or 50)
                if len(merged) > limit:
                    merged = merged[-limit:]
                payload["messages"] = merged
                payload["count"] = len(merged)
                payload["threadType"] = "group"
                if merged and not payload.get("cursor"):
                    payload["cursor"] = str(merged[0].get("msgId"))
                return _pack_mcp_json(raw_res, payload)

    return raw_res
