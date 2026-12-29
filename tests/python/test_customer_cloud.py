# -*- coding: utf-8 -*-
"""
Bộ Test Kiểm thử Toàn diện cho Server Khách Hàng Độc Lập (MYBIS Customer Cloud).
"""
import sys
from pathlib import Path

# Thêm thư mục gốc vào sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from fastapi.testclient import TestClient

from server.customer_cloud.core.ai_engine import clean_no_markdown, generate_customer_reply, load_tenant_context
from server.customer_cloud.core.channel_publisher import format_facebook_caption_clean
from server.customer_cloud.core.db import (
    get_recent_conversation_messages,
    get_tenant_db_path,
    save_customer_lead,
    save_customer_message,
)
from server.customer_cloud.core.phone_masker import (
    extract_vietnamese_phone_numbers,
    format_hot_lead_alert,
    mask_phone_number,
)
from server.customer_cloud.core.security import (
    decrypt_token,
    encrypt_token,
    generate_company_bridge_signature,
    verify_meta_webhook_signature,
)
from server.customer_cloud.main import app


def test_aes256_encryption_decryption():
    """Kiểm tra mã hóa & giải mã Token AES-256-GCM."""
    sample_token = "EAAQZCVxyz123456789_SampleMetaPageAccessToken_Safe"
    enc = encrypt_token(sample_token)
    assert enc != sample_token
    assert len(enc) > 30

    dec = decrypt_token(enc)
    assert dec == sample_token


def test_meta_webhook_signature_verification():
    """Kiểm tra xác thực chữ ký Meta HMAC-SHA256."""
    import hashlib
    import hmac

    secret = "test_meta_app_secret_123"
    body = b'{"object":"page","entry":[]}'
    sig_hex = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    header_val = f"sha256={sig_hex}"

    assert verify_meta_webhook_signature(body, header_val, secret) is True
    assert verify_meta_webhook_signature(body, "sha256=wrong_signature", secret) is False


def test_database_per_tenant_isolation():
    """Kiểm tra tính cô lập của Database-per-Tenant."""
    tenant = "sen_xanh"
    db_file = get_tenant_db_path(tenant)
    assert "sen_xanh" in str(db_file)

    msg_id = save_customer_message(
        tenant_slug=tenant,
        external_user_id="user_test_99",
        user_name="Nguyễn Văn A",
        sender_type="user",
        text="Xin chào bên mình có tour Cát Bà không ạ?",
        channel="messenger",
    )
    assert msg_id > 0

    recent = get_recent_conversation_messages(tenant, "user_test_99")
    assert len(recent) >= 1
    assert recent[0]["text"] == "Xin chào bên mình có tour Cát Bà không ạ?"


def test_phone_masker_and_hot_lead():
    """Kiểm tra phát hiện và che số điện thoại trong 2 giây."""
    sample_text = "Em muốn đặt tour cho 40 người, liên hệ em số 0986444888 hoặc 0912.345.678 nhé!"
    phones = extract_vietnamese_phone_numbers(sample_text)
    assert "0986444888" in phones
    assert "0912345678" in phones

    masked = mask_phone_number("0986444888")
    assert masked == "098****888"

    lead_id = save_customer_lead(
        tenant_slug="sen_xanh",
        customer_name="Trần Thị B",
        phone_number="0986444888",
        intent="Đặt tour 40 người",
    )
    assert lead_id > 0

    alert = format_hot_lead_alert("Sen Xanh", "Trần Thị B", "0986444888", "Đặt tour 40 người")
    assert "098****888" in alert
    assert "LEAD NÓNG 24/7" in alert


def test_channel_publisher_caption_formatting():
    """Kiểm tra định dạng bài viết Fanpage không chứa markdown rác."""
    raw_title = "Tour Du Lịch Cát Bà 2N1Đ **Siêu Hot**"
    raw_body = "Chương trình **bùng nổ** dành cho *doanh nghiệp* hè này!\nLiên hệ ngay."
    caption = format_facebook_caption_clean(raw_title, raw_body, ["SenXanh", "Teambuilding"])

    assert "**" not in caption
    assert "*" not in caption
    assert "🔥 TOUR DU LỊCH CÁT BÀ 2N1Đ SIÊU HOT" in caption
    assert "#SenXanh #Teambuilding" in caption


def test_fastapi_endpoints_health_and_chat():
    """Kiểm tra các API endpoint của FastAPI."""
    client = TestClient(app)

    # 1. Health check
    res_health = client.get("/health")
    assert res_health.status_code == 200
    data_health = res_health.json()
    assert data_health["status"] == "healthy"
    assert "sen_xanh" in data_health["tenants"]

    # 2. Tenants list
    res_tenants = client.get("/api/tenants")
    assert res_tenants.status_code == 200
    data_tenants = res_tenants.json()
    assert any(t["slug"] == "sen_xanh" for t in data_tenants["tenants"])

    # 3. Direct Chat API
    res_chat = client.post(
        "/api/chat/sen_xanh",
        json={
            "user_id": "test_client_001",
            "user_name": "Anh Hoàng",
            "message": "Cho em hỏi giá tour Cát Bà 2 ngày 1 đêm bên mình bao nhiêu ạ?",
        },
    )
    assert res_chat.status_code == 200
    data_chat = res_chat.json()
    assert data_chat["ok"] is True
    assert len(data_chat["reply"]) > 10
    assert "**" not in data_chat["reply"]  # Khóa chặn Markdown thành công


if __name__ == "__main__":
    print("Testing AES-256 encryption/decryption...")
    test_aes256_encryption_decryption()
    print("-> PASS")

    print("Testing Meta webhook signature...")
    test_meta_webhook_signature_verification()
    print("-> PASS")

    print("Testing Database-per-tenant isolation...")
    test_database_per_tenant_isolation()
    print("-> PASS")

    print("Testing Phone masker and hot lead...")
    test_phone_masker_and_hot_lead()
    print("-> PASS")

    print("Testing Channel publisher caption formatting...")
    test_channel_publisher_caption_formatting()
    print("-> PASS")

    print("Testing FastAPI endpoints...")
    test_fastapi_endpoints_health_and_chat()
    print("-> PASS")

    print("\nALL 6 TESTS PASSED SUCCESSFULLY! 100% OPERATIONAL.")

