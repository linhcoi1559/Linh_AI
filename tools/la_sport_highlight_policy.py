from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent.parent


def highlights_only(root=ROOT):
    policy = Path(root) / "data" / "channel_content_policy.json"
    try:
        return json.loads(policy.read_text(encoding="utf-8-sig"))["channel_formats"]["la-sport"]["highlight_only"] is True
    except (OSError, ValueError, KeyError, TypeError):
        return False


def highlight_path(path):
    return any(parent.name == "la-sport" for parent in Path(path).parents)


def _sha256(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def highlight_block_reason(path, root=ROOT):
    video = Path(path)
    if not highlight_path(video) or not highlights_only(root):
        return None
    try:
        record = json.loads(video.with_suffix(".highlight.json").read_text(encoding="utf-8"))
        if record.get("content_type") != "football_highlight" or not record.get("source_footage_used"):
            return "L&A Sport: chỉ nhận highlight bóng đá từ footage có quyền sử dụng."
        sources = record.get("sources", [])
        if not sources or not all(str(x.get("url", "")).startswith("https://") and x.get("creator")
                                  and x.get("license") and x.get("reuse_reviewed") is True for x in sources):
            return "L&A Sport: thiếu hồ sơ nguồn hoặc quyền sử dụng highlight."
        if not video.is_file() or record.get("sha256") != _sha256(video):
            return "L&A Sport: SHA256 không khớp MP4 đã duyệt."
        thumb = video.with_name(video.stem + "-thumb.jpg")
        if not thumb.is_file() or record.get("thumbnail_sha256") != _sha256(thumb):
            return "L&A Sport: thiếu ảnh bìa hoặc SHA256 ảnh bìa không khớp."
    except (OSError, ValueError, AttributeError, TypeError):
        return "L&A Sport: chỉ nhận gói highlight có hồ sơ nguồn và ảnh bìa đã duyệt."
    return None



def prepare_highlight_slots(slots):
    """Use the existing L&A preparation schedule to request missing approved packages."""
    from precheck_common import BRAIN_ROOT, DATA_DIR, is_dry_run, load_json, today_str, trigger_oneoff_task
    from nova_media_quality import editorial_block_reason

    day = today_str()
    state = load_json(DATA_DIR / "la_sport_publish_state.json", {})
    channel = BRAIN_ROOT / "la-sport"
    missing = []
    for code, time in slots:
        if code == "long":
            path = channel / f"long-{day}.mp4"
            receipt_path = DATA_DIR / f"evening-long-{day}" / "la-youtube-long-result.json"
            receipt = load_json(receipt_path, {})
            if receipt.get("video_url"):
                continue
        else:
            path = channel / f"{day}-{code}-yt-video.mp4"
            if any(state.get(f"{day}_{code}", {}).get(x) for x in ("youtube_done", "youtube_pending", "youtube_url")):
                continue
            metadata = channel / f"{day}-{code}-yt-meta.json"
            if not metadata.is_file():
                missing.append(f"{time}: {path.name} (cần kèm {metadata.name})")
                continue
        if not path.is_file() or editorial_block_reason(path):
            missing.append(f"{time}: {path.name}")
    if not missing:
        print("L&A Sport: highlight đã đủ cho các khung cần chuẩn bị.")
        return 0
    if is_dry_run():
        print("L&A Sport: cần chuẩn bị highlight cho " + ", ".join(missing))
        return 0
    label = f"L&A Sport — chuẩn bị highlight {day} " + "/".join(v.split(": ")[0] for v in missing)
    text = (
        "Chỉ chuẩn bị highlight bóng đá L&A Sport cho các khung sau: " + ", ".join(missing) + ". "
        "Tìm footage trực tuyến từ tác giả hoặc kho được xác nhận giấy phép. Đối chiếu trận và diễn biến với nguồn chính thức, "
        "ghi tác giả, URL, quyền dùng, nguồn đối chiếu, khoảng cắt và kiểm tra trùng trên đúng tài khoản Facebook, TikTok và YouTube hiện có. "
        "Dùng ảnh bìa riêng lấy từ đúng pha, ghi SHA256 ảnh và MP4 vào .highlight.json cùng content_type=football_highlight, "
        "source_footage_used=true và sources gồm url, creator, license, reuse_reviewed=true. "
        "Giữ mẫu L&A trong docs/video-content-quality.md: ảnh pha bóng phía trên, dải trắng L&A SPORT, mảng chéo cam, đỏ và hồng đậm với chữ trắng phía dưới. "
        "Chỉ chuyển vào kho khi xem từng cảnh, giải mã toàn file và hoàn thành .quality-review.json. "
        "Với Shorts, ghi tiêu đề và thông tin ghi công nguồn vào tệp -yt-meta.json của đúng khung. "
        "Nếu mục là long thì giữ mức tối thiểu 8 phút theo kế hoạch, chỉ dùng cảnh có nội dung, không chèn filler. "
        "Giữ lịch, tài khoản và các trạng thái đã đăng; chỉ chuẩn bị, không chạy uploader. Không sản xuất quảng cáo áo, poster hay bài bán hàng. "
        "Thiếu quyền dùng hoặc không xác minh được thumbnail thì giữ staging và nêu mục còn thiếu."
    )
    result = trigger_oneoff_task(label, text, muc_quyen="full")
    if not result.get("ok"):
        print("L&A Sport: không kích hoạt được lượt chuẩn bị highlight.")
        return 1
    print("L&A Sport: đã yêu cầu chuẩn bị các highlight còn thiếu.")
    return 0

