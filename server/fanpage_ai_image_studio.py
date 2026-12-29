"""
Fanpage AI Image Studio (4-Tier Flexible Reference & Image Editing Engine)
Phục vụ toàn bộ Bot Fanpage Messenger của Nova:
- Tầng 1: Ưu tiên ảnh ngoài do Chủ Page gửi trực tiếp vào Messenger (bám bố cục/phong cách hoặc chỉnh sửa trực tiếp).
- Tầng 2: Bám theo bức ảnh vừa trao đổi ngay trước đó trong hội thoại (Multi-turn Image Edit / Reference).
- Tầng 3: Tự động lấy ảnh gốc tương tự trong kho Google Drive / Fanpage (qua Vision Catalog) làm mẫu tham chiếu khi vẽ sản phẩm của quán.
- Tầng 4: Vẽ sáng tạo tự do 100% (Text-to-Image) khi Chủ Page yêu cầu concept mới ngoài kho.
"""
from __future__ import annotations

import asyncio
import base64
import io
import json
import re
import time
import unicodedata
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests

OUT_DIR = Path(r"C:/Users/Admin/Desktop/Nova\data\ai_studio_outputs")
OUT_DIR.mkdir(parents=True, exist_ok=True)


def _strip_accents(s: str) -> str:
    s = str(s or "").replace("đ", "d").replace("Đ", "D")
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


def _encode_ref_image_to_data_url(img_ref: str, max_dim: int = 1280) -> Optional[str]:
    """Tải hoặc đọc ảnh từ đường dẫn local / URL Facebook Messenger và nén chuẩn JPEG data URL cho gpt-image-2."""
    s = str(img_ref or "").strip()
    if not s:
        return None
    if s.startswith("data:image/"):
        return s
    raw: Optional[bytes] = None
    try:
        p = Path(s)
        if p.exists() and p.is_file():
            raw = p.read_bytes()
        elif s.startswith("http://") or s.startswith("https://"):
            r = requests.get(s, timeout=20)
            if r.status_code == 200 and r.content:
                raw = r.content
    except Exception:
        raw = None
    if not raw:
        return None
    try:
        from PIL import Image
        with Image.open(io.BytesIO(raw)) as im:
            im = im.convert("RGB")
            im.thumbnail((max_dim, max_dim), Image.Resampling.LANCZOS)
            buf = io.BytesIO()
            im.save(buf, format="JPEG", quality=85, optimize=True)
            return f"data:image/jpeg;base64,{base64.b64encode(buf.getvalue()).decode('ascii')}"
    except Exception:
        return None


def detect_ai_image_intent(
    msg_text: str,
    ai_clean: str,
    owner_attached_imgs: List[str],
    state: Dict[str, Any],
) -> Tuple[str, str, str]:
    """
    Trả về (mode, instruction_prompt, cleaned_ai_text).
    mode thuộc: '', 'EDIT', 'REF_EXT', 'REF_CHAT', 'REF_DRIVE', 'FREE'.
    """
    cleaned = str(ai_clean or "").strip()
    m_tag = re.search(r"\[\s*ACTION\s*:\s*AI_IMAGE\s*:\s*([^\]]+)\]", cleaned, flags=re.IGNORECASE)
    tag_mode = ""
    tag_prompt = ""
    if m_tag:
        raw_spec = m_tag.group(1).strip()
        cleaned = re.sub(r"\[\s*ACTION\s*:\s*AI_IMAGE\s*:[^\]]+\]", "", cleaned, flags=re.IGNORECASE).strip()
        if "|" in raw_spec:
            p1, p2 = raw_spec.split("|", 1)
            tag_mode = p1.strip().upper()
            tag_prompt = p2.strip()
        else:
            tag_mode = "AUTO"
            tag_prompt = raw_spec.strip()

    msg_norm = _strip_accents(msg_text)

    # Phát hiện tự nhiên nếu AI quên gắn tag [ACTION:AI_IMAGE:...]
    if not tag_mode:
        # Không kích hoạt nếu đây chỉ là lệnh duyệt đăng bài ngắn
        if any(k in msg_norm for k in ("duyet", "ok dang", "dang di", "dang luon", "len bai di")) and len(msg_norm) < 45:
            return "", "", cleaned

        edit_keywords = (
            "sua anh", "chinh anh", "edit anh", "chinh sua anh", "sua lai anh", "sua buc anh",
            "chinh buc anh", "chinh lai buc anh", "sua lai buc anh", "lam giong anh nay",
            "bam theo anh nay", "bam theo buc nay", "bam theo anh", "lam giong anh",
            "lam theo anh nay", "dua vao anh nay", "thay nen", "doi nen",
            "xoa chi tiet", "cho anh sang", "them khoi", "chinh mau anh",
            "thiet ke lai", "design lai", "lam lai thiet ke", "sua thiet ke", "xao lai anh",
        )
        create_ai_keywords = (
            "tao anh ai", "ve anh ai", "tao cho anh 1 anh", "tao cho anh 1 buc anh",
            "tao cho chi 1 anh", "tao cho chi 1 buc anh", "tao 1 anh", "tao mot anh",
            "tao buc anh", "tao anh chu de", "tao anh lien quan", "tao anh minh hoa",
            "thiet ke anh", "sinh anh", "ve anh minh hoa", "ve 1 anh", "ve mot anh",
            "ve 1 buc anh", "ve cho anh", "ve cho chi", "tao anh giong", "tao anh bam theo",
            "tao anh dua vao", "dung ai tao anh", "ai ve anh", "tao hinh anh", "kem anh ai",
            "kem 1 anh", "kem 1 hinh", "kem mot hinh", "kem hinh minh hoa", "1 hinh minh hoa",
            "ve hinh minh hoa", "tao 1 hinh", "tao mot hinh",
        )
        if any(k in msg_norm for k in edit_keywords):
            tag_mode = "EDIT"
            tag_prompt = msg_text.strip()
        elif any(k in msg_norm for k in create_ai_keywords):
            tag_mode = "AUTO"
            tag_prompt = msg_text.strip()
        elif owner_attached_imgs and any(
            k in msg_norm
            for k in (
                "lam giong", "bam theo", "dua theo", "theo phong cach", "theo bo cuc",
                "chinh giup", "sua giup", "edit giup", "tao anh tuong tu", "ve lai",
                "thiet ke lai", "xao lai", "lam lai",
            )
        ):
            tag_mode = "REF_EXT"
            tag_prompt = msg_text.strip()

    if not tag_mode:
        return "", "", cleaned

    # Phân giải chính xác tầng nguồn ảnh (4 tầng linh hoạt)
    if owner_attached_imgs:
        return ("EDIT" if tag_mode == "EDIT" else "REF_EXT"), (tag_prompt or msg_text), cleaned

    # Kiểm tra xem Chủ Page có đang yêu cầu sửa/bám theo bức ảnh vừa chat ở lượt trước không
    refers_previous_img = (
        tag_mode in ("EDIT", "REF_CHAT")
        or any(
            k in msg_norm
            for k in (
                "anh vua roi", "anh tren", "buc anh tren", "anh nay", "buc nay",
                "anh vua gui", "anh vua tao", "sua lai", "chinh lai", "cho am hon",
                "cho sang hon", "doi goc", "doi nen", "thay nen",
            )
        )
    )
    if refers_previous_img and (state.get("last_preview_image_urls") or state.get("last_ai_generated_image")):
        return "REF_CHAT", (tag_prompt or msg_text), cleaned

    # Kiểm tra xem có phải yêu cầu sáng tạo tự do không bám kho
    is_free_concept = (
        tag_mode == "FREE"
        or any(
            k in msg_norm
            for k in (
                "tu do", "sang tao moi", "khong can bam kho", "khong theo kho",
                "ngoai kho", "hoan toan moi", "banner su kien", "tranh ve", "3d",
            )
        )
    )
    if is_free_concept:
        return "FREE", (tag_prompt or msg_text), cleaned

    return "REF_DRIVE", (tag_prompt or msg_text), cleaned


def _call_gpt_image_2_with_refs(prompt: str, ref_data_urls: List[str], aspect: str = "square") -> Optional[bytes]:
    """Gọi trực tiếp gpt-image-2 qua gói ChatGPT OAuth (hỗ trợ tối đa 4 ảnh mẫu input_image),
    tự động fallback sang Antigravity CLI (`image-generator`) nếu token ChatGPT OAuth hết hạn hoặc lỗi."""
    import image_gen
    from publishing_safety import admit_editorial

    try:
        import openai_oauth

        creds = openai_oauth.valid_creds()
        if creds and creds.get("access_token"):
            cur_tok = str(creds.get("access_token") or "")
            if cur_tok != getattr(image_gen, "_OAUTH_401_LAST_TOKEN", "") or time.time() >= getattr(image_gen, "_OAUTH_401_SKIP_UNTIL", 0.0):
                headers = image_gen._headers(cur_tok, creds.get("account_id") or "")
                size = image_gen.resolve_size(aspect)
                models = image_gen.host_model_candidates() or ["gpt-5.6-sol"]

                for model in models[:3]:
                    if not admit_editorial("openai",creds.get("account_id") or "default"):return None
                    payload = image_gen.build_payload(
                        prompt=prompt,
                        size=size,
                        quality="medium",
                        images=ref_data_urls[:4] if ref_data_urls else None,
                        model=model,
                    )
                    try:
                        loop = asyncio.get_running_loop()
                    except RuntimeError:
                        loop = None
                    if loop and loop.is_running():
                        import concurrent.futures
                        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as _pool:
                            b64, err, status = _pool.submit(
                                lambda: asyncio.run(image_gen._mot_luot(payload, headers, 120.0))
                            ).result(timeout=125.0)
                    else:
                        b64, err, status = asyncio.run(image_gen._mot_luot(payload, headers, 120.0))
                    if b64:
                        return base64.b64decode(b64)
                    if status == 401:
                        image_gen._OAUTH_401_LAST_TOKEN = cur_tok
                        image_gen._OAUTH_401_SKIP_UNTIL = time.time() + 600.0
                        break
    except Exception as e:
        print(f"[fanpage_ai_image_studio gpt-image-2] {e}")

    try:
        agy_bytes = image_gen.generate_antigravity_image_bytes(
            prompt=prompt,
            aspect_ratio=aspect,
            ref_images=ref_data_urls[:4] if ref_data_urls else None,
            timeout_s=95.0,
            admit_attempt=lambda:admit_editorial("antigravity","default"),
        )
        if agy_bytes and len(agy_bytes) > 1000:
            return agy_bytes
    except Exception as ae:
        print(f"[fanpage_ai_image_studio antigravity_fallback] {ae}")
    return None


def _call_grok_imagine_fallback(prompt: str, ref_data_urls: List[str], page_name: str) -> Optional[bytes]:
    """Fallback sang grok-imagine-image-2.0 (kèm phân tích thị giác ảnh gốc nếu có)."""
    try:
        import grok_engine

        final_prompt = prompt
        if ref_data_urls:
            vis_desc = grok_engine.call_grok_chat(
                prompt=(
                    f"Hãy quan sát kỹ bức ảnh mẫu đính kèm và yêu cầu của Chủ Page '{page_name}': '{prompt}'. "
                    f"Viết 1 đoạn mô tả nhiếp ảnh thương mại chi tiết (bằng tiếng Anh, 90-130 từ) giữ đúng món ăn/sản phẩm, "
                    f"màu sắc, chất liệu bát đĩa/trang phục, ánh sáng và bố cục của ảnh mẫu kết hợp đúng yêu cầu chỉnh sửa/tạo mới."
                ),
                system_prompt="You are an expert commercial photography director.",
                temperature=0.3,
                max_tokens=300,
                image_urls=ref_data_urls[:2],
            )
            if vis_desc and len(vis_desc.strip()) > 20:
                final_prompt = vis_desc.strip()

        api_key = grok_engine.get_xai_api_key()
        if not api_key:
            return None
        r = requests.post(
            "https://api.x.ai/v1/images/generations",
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
            json={
                "model": "grok-imagine-image-2.0",
                "prompt": f"Photorealistic commercial photography for {page_name}, no text, no watermark: {final_prompt}",
                "n": 1,
                "response_format": "b64_json",
            },
            timeout=60,
        )
        if r.status_code == 200:
            data = (r.json().get("data") or [{}])[0]
            if data.get("b64_json"):
                return base64.b64decode(data["b64_json"])
            if data.get("url"):
                ir = requests.get(data["url"], timeout=30)
                if ir.status_code == 200:
                    return ir.content
    except Exception as e:
        print(f"[fanpage_ai_image_studio grok_fallback] {e}")
    return None


def generate_or_edit_fanpage_image(
    page_key: str,
    page_name: str,
    brand_context: str,
    mode: str,
    user_instruction: str,
    owner_attached_imgs: List[str],
    state: Dict[str, Any],
    all_conv_messages: Optional[List[Dict[str, Any]]] = None,
    drive_resolver_fn: Optional[Callable[[str], List[str]]] = None,
    watermark_fn: Optional[Callable[[str], str]] = None,
) -> Tuple[Optional[str], str]:
    """
    Thực thi tạo/sửa ảnh AI theo 4 tầng linh hoạt:
    - Trả về (local_image_path, source_note_vi).
    """
    ref_paths_or_urls: List[str] = []
    source_note = ""

    # Tầng 1: Ảnh ngoài do Chủ Page gửi trực tiếp trong tin nhắn hiện tại
    if owner_attached_imgs:
        ref_paths_or_urls = list(owner_attached_imgs[:3])
        source_note = "bám theo ảnh mẫu Chủ Page vừa gửi trực tiếp"
    # Tầng 2: Ảnh vừa trao đổi ở lượt chat ngay trước đó
    elif mode in ("EDIT", "REF_CHAT"):
        prev_imgs = list(state.get("last_preview_image_urls") or [])
        if not prev_imgs and state.get("last_ai_generated_image"):
            prev_imgs = [str(state["last_ai_generated_image"])]
        if prev_imgs:
            ref_paths_or_urls = prev_imgs[:2]
            source_note = "chỉnh sửa từ bức ảnh vừa trao đổi trong khung chat"
    # Tầng 3: Tự động chọn ảnh thật tương tự trong kho Google Drive / Fanpage làm mẫu tham chiếu
    elif mode == "REF_DRIVE" and drive_resolver_fn is not None:
        try:
            d_imgs = drive_resolver_fn(user_instruction) or []
            if d_imgs:
                ref_paths_or_urls = d_imgs[:2]
                source_note = "tham chiếu từ ảnh sản phẩm thật trong kho của Page"
        except Exception:
            pass
    # Tầng 4: Vẽ sáng tạo tự do 100%
    if not source_note:
        source_note = "vẽ sáng tạo mới theo mô tả của Chủ Page"

    ref_data_urls: List[str] = []
    for r_item in ref_paths_or_urls:
        du = _encode_ref_image_to_data_url(r_item)
        if du:
            ref_data_urls.append(du)

    if ref_data_urls:
        if mode in ("EDIT", "REF_CHAT"):
            full_prompt = (
                f"Edit the provided reference image for '{page_name}' ({brand_context}) according to this instruction: "
                f"{user_instruction}. Preserve the authentic subject identity, realistic textures, and natural lighting. "
                f"Do not add any random text or garbled letters on the image."
            )
        else:
            full_prompt = (
                f"Create a photorealistic commercial photograph for '{page_name}' ({brand_context}) inspired by and matching "
                f"the authentic product look, dishware/styling, and atmosphere of the provided reference image(s). "
                f"Owner request: {user_instruction}. Ultra-realistic photography, natural lighting, no text or watermarks."
            )
    else:
        full_prompt = (
            f"Create a high-end photorealistic commercial photograph for '{page_name}' ({brand_context}). "
            f"Owner request: {user_instruction}. Authentic Vietnamese context, natural lighting, no text or watermarks."
        )

    raw_bytes = _call_gpt_image_2_with_refs(full_prompt, ref_data_urls, aspect="square")
    if not raw_bytes:
        raw_bytes = _call_grok_imagine_fallback(full_prompt, ref_data_urls, page_name)

    if not raw_bytes:
        return None, source_note

    _client_folder_map = {
        "theraphyto_skin_lab": "theraphyto",
        "theraphyto": "theraphyto",
        "map_studio": "map_studio",
        "sao_ly_beauty": "sao_ly_beauty",
        "cha_ca_pho_hang": "cha_ca_pho_hang",
        "van_dam_trung_hoa": "van_dam_trung_hoa",
    }
    if page_key in _client_folder_map:
        target_out_dir = Path(r"C:/Users/Admin/Desktop/Nova\data\clients") / _client_folder_map[page_key] / "ai_studio_outputs"
        target_out_dir.mkdir(parents=True, exist_ok=True)
    else:
        target_out_dir = OUT_DIR
    out_file = target_out_dir / f"{page_key}_ai_{int(time.time())}.jpg"
    try:
        from PIL import Image
        with Image.open(io.BytesIO(raw_bytes)) as im:
            im = im.convert("RGB")
            im.save(out_file, format="JPEG", quality=92, optimize=True)
    except Exception:
        out_file.write_bytes(raw_bytes)

    final_path = str(out_file)
    msg_norm = _strip_accents(user_instruction)
    if watermark_fn is not None and "khong logo" not in msg_norm and "bo logo" not in msg_norm:
        try:
            wm_path = watermark_fn(final_path)
            if wm_path and Path(wm_path).exists():
                final_path = str(wm_path)
        except Exception:
            pass

    state["last_ai_generated_image"] = final_path
    state["last_preview_image_urls"] = [final_path]
    return final_path, source_note
