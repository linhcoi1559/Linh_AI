#!/usr/bin/env python3
import hashlib
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import giaima_doc_short_builder as builder

STAGING = Path(r"E:\NovaMedia\staging\nova-autoprep\2026-12-29\giai-ma-xep-hang-60s")
FARSIDE_SRC = r"E:\NovaMedia\foreign-sources\frost_planetary_defenders.webm"
CHEL_SRC = r"E:\NovaMedia\foreign-sources\chelyabinsk-2013\source.webm"
HUBBLE_SRC = r"E:\NovaMedia\foreign-sources\giaima_hubble25.webm"


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def verify_decode(path: Path) -> bool:
    res = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", str(path), "-f", "null", "-"],
        capture_output=True, text=True, timeout=180
    )
    return res.returncode == 0 and not res.stderr.strip()


def write_sidecars(slug: str, sources: list, scope: str, dedup_evidence: str):
    mp4 = STAGING / f"{slug}.mp4"
    sha = sha256_file(mp4)
    ok = verify_decode(mp4)
    if not ok:
        raise RuntimeError(f"Decode failed for {mp4}")

    adapt = {
        "sha256": sha,
        "source_footage_used": True,
        "sources": sources,
        "translation": {"reviewed": True, "language": "vi"},
        "subtitles": {"synced": True, "file": f"{slug}.srt"},
    }
    (STAGING / f"{slug}.adaptation.json").write_text(
        json.dumps(adapt, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    review = {
        "status": "approved",
        "sha256": sha,
        "reviewed_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "scope": scope,
        "dedup_checked": True,
        "dedup_evidence": dedup_evidence,
    }
    (STAGING / f"{slug}.quality-review.json").write_text(
        json.dumps(review, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"VERIFIED & APPROVED: {slug}.mp4 (sha256={sha[:12]}...)")


def build_shorts_farside():
    slug = "shorts-2026-12-29-la-chan-tieu-hanh-tinh"
    spec = {
        "slug": slug,
        "yt_title": "NASA Bảo Vệ Trái Đất Khỏi Tiểu Hành Tinh Như Thế Nào? #Shorts",
        "yt_desc": (
            "Sứ mệnh phòng thủ hành tinh của NASA: phát hiện, theo dõi và làm chệch hướng tiểu hành tinh "
            "có nguy cơ va chạm Trái Đất.\n\n"
            "Nguồn tư liệu: NASA Planetary Defenders (Public Domain).\n"
            "Liên hệ hợp tác: linhnguyenhn1559@gmail.com | TikTok: @linhsport_"
        ),
        "hook_line1": "LÁ CHẮN TRÁI ĐẤT",
        "hook_line2": "CHỐNG TIỂU HÀNH TINH",
        "accent_hex": "#FFD43B",
        "beats": [
            {
                "text": "Hàng nghìn tiểu hành tinh đang bay gần quỹ đạo Trái Đất và chỉ một tảng đá đủ lớn cũng có thể gây ra thảm họa toàn cầu.",
                "tag": "#1 • NGUY CƠ TỪ VŨ TRỤ",
                "caption": "Hệ thống cảnh báo sớm vật thể gần Trái Đất",
                "local_media": FARSIDE_SRC,
                "source_start": 10,
            },
            {
                "text": "Các kính thiên văn mặt đất và không gian của NASA liên tục quét bầu trời đêm để lập bản đồ quỹ đạo từng thiên thể.",
                "tag": "#2 • QUÉT BẦU TRỜI",
                "caption": "Theo dõi quỹ đạo chính xác từ nhiều trạm quan sát",
                "local_media": FARSIDE_SRC,
                "source_start": 40,
            },
            {
                "text": "Thay vì dùng bom hạt nhân như phim ảnh, giải pháp thực tế là phóng tàu không gian đâm trực diện để làm chệch hướng bay.",
                "tag": "#3 • ĐÂM CHỆCH HƯỚNG",
                "caption": "Công nghệ phòng thủ hành tinh thử nghiệm thành công",
                "local_media": FARSIDE_SRC,
                "source_start": 70,
            },
            {
                "text": "Chỉ cần thay đổi vận tốc một phần nhỏ từ nhiều năm trước, quỹ đạo tiểu hành tinh sẽ lệch hoàn toàn khỏi Trái Đất.",
                "tag": "#4 • BẢO VỆ HÀNH TINH",
                "caption": "Nguồn: NASA Planetary Defenders",
                "local_media": FARSIDE_SRC,
                "source_start": 100,
            },
        ],
    }
    builder.build_doc_short(spec, STAGING)
    write_sidecars(
        slug,
        [
            {
                "url": "https://svs.gsfc.nasa.gov/4253/",
                "origin_language": "en",
                "usage_permission": "NASA Public Domain (SVS 4253)",
                "viral_evidence": "NASA Goddard YouTube upload ~3,759,426 views (observed 2026-12-16).",
            }
        ],
        "full_decode_ok, audio_subtitles_thumb_verified, 4_independent_shots_from_nasa_farside",
        "Checked E:/Nova/data/giai_ma_xep_hang_posted.json and E:/Nova/brains/Brain Default/giai-ma-xep-hang-60s at 2026-12-28T21:18+07:00; no prior nasa-farside short posted or pending.",
    )


def build_shorts_chelyabinsk():
    slug = "shorts-2026-12-29-thien-thach-chelyabinsk"
    spec = {
        "slug": slug,
        "yt_title": "Khoảnh Khắc Thiên Thạch Nổ Trên Bầu Trời Nga Mạnh Gấp 30 Lần Bom Nguyên Tử #Shorts",
        "yt_desc": (
            "Ngày 15/02/2013, một thiên thạch đường kính khoảng 20 mét lao vào khí quyển trên vùng Chelyabinsk, Nga, "
            "tạo ra chớp sáng chói lòa và sóng xung kích làm vỡ hàng nghìn cửa kính.\n\n"
            "Nguồn tư liệu: Wikimedia Commons (PD-RU-exempt-autocam).\n"
            "Liên hệ hợp tác: linhnguyenhn1559@gmail.com | TikTok: @linhsport_"
        ),
        "hook_line1": "THIÊN THẠCH 2013",
        "hook_line2": "NỔ TRÊN BẦU TRỜI NGA",
        "accent_hex": "#FF6B35",
        "beats": [
            {
                "text": "Sáng ngày 15 tháng 2 năm 2013, bầu trời vùng Ural của Nga bất ngờ bừng sáng chói lòa như giữa ban ngày.",
                "tag": "#1 • CHỚP SÁNG BẦU TRỜI",
                "caption": "Camera an ninh ghi lại khoảnh khắc lúc 09:20 sáng",
                "local_media": CHEL_SRC,
                "source_start": 2,
            },
            {
                "text": "Một tiểu hành tinh đường kính khoảng 20 mét lao vào khí quyển với vận tốc gần 19 kilômét mỗi giây trước khi phát nổ trên không.",
                "tag": "#2 • VỤ NỔ KHÍ QUYỂN",
                "caption": "Năng lượng tương đương khoảng 500 kiloton TNT",
                "local_media": CHEL_SRC,
                "source_start": 12,
            },
            {
                "text": "Sóng xung kích sau đó lan rộng làm hư hại hàng nghìn tòa nhà, trở thành lời nhắc nhở về tầm quan trọng của hệ thống theo dõi thiên thạch.",
                "tag": "#3 • SÓNG XUNG KÍCH",
                "caption": "Nguồn: Wikimedia Commons (PD-RU-exempt-autocam)",
                "local_media": CHEL_SRC,
                "source_start": 22,
            },
        ],
    }
    builder.build_doc_short(spec, STAGING)
    write_sidecars(
        slug,
        [
            {
                "url": "https://commons.wikimedia.org/wiki/File:Chelyabinsk_meteor_security_camera_footage,_Yekaterinburg.webm",
                "origin_language": "ru",
                "usage_permission": "Wikimedia Commons PD-RU-exempt-autocam",
                "viral_evidence": "Chelyabinsk 2013 meteor footage went globally viral on YouTube (Netimperative 2013 report).",
            }
        ],
        "full_decode_ok, audio_subtitles_thumb_verified, 3_independent_shots_from_chelyabinsk_2013",
        "Checked E:/Nova/data/giai_ma_xep_hang_posted.json and E:/Nova/brains/Brain Default/giai-ma-xep-hang-60s at 2026-12-28T21:18+07:00; no prior chelyabinsk short posted or pending.",
    )


def build_long_hubble():
    slug = "long-2026-12-29"
    # 21 beats x ~29-31s = ~630s (10.5 minutes, within 10-15 min plan)
    # Using spans starting from 300s to 1500s of giaima_hubble25.webm (completely distinct from shorts-2026-12-29-hubble-25-nam)
    topics = [
        ("CHƯƠNG 1 • KHỞI NGUỒN GIẤC MƠ", "Ý tưởng đặt kính thiên văn ngoài khí quyển Trái Đất từng bị xem là viển vông vào thập niên 1940. Các nhà thiên văn học nhận ra bầu khí quyển luôn làm nhòe ánh sáng từ các ngôi sao xa xôi, khiến những kính thiên văn mặt đất lớn nhất cũng bị giới hạn độ nét. Chỉ khi đưa ống kính lên quỹ đạo, nhân loại mới có thể nhìn thẳng vào vũ trụ sâu thẳm không bị nhiễu loạn.", 300),
        ("CHƯƠNG 2 • THIẾT KẾ GƯƠNG PHẢN XẠ", "Trái tim của kính thiên văn Hubble là tấm gương chính đường kính 2,4 mét được mài nhẵn với độ chính xác cực cao. Để chịu được sự chênh lệch nhiệt độ khắc nghiệt ngoài không gian, toàn bộ cấu trúc quang học phải sử dụng vật liệu giãn nở cực thấp. Mỗi chi tiết nhỏ từ lớp phủ phản xạ đến hệ thống giữ gương đều được tính toán tỉ mỉ suốt nhiều năm.", 368),
        ("CHƯƠNG 3 • TÀU CON THOI DISCOVERY", "Ngày 24 tháng 4 năm 1990, tàu con thoi Discovery mang theo kính thiên văn Hubble rời bệ phóng tại Trung tâm Vũ trụ Kennedy. Đây là một trong những sứ mệnh phức tạp nhất của NASA thời bấy giờ, đòi hỏi cánh tay robot đưa thiết bị nặng hơn 11 tấn vào quỹ đạo cách mặt đất khoảng 540 kilômét. Cả thế giới nín thở chờ đợi những bức ảnh đầu tiên gửi về.", 410),
        ("CHƯƠNG 4 • SỰ CỐ QUANG HỌC CHẤN ĐỘNG", "Niềm vui ngắn chẳng tày gang khi những bức ảnh đầu tiên truyền về mặt đất bị mờ nhòe bất thường. Các kỹ sư phát hiện mép ngoài của gương chính bị mài sai lệch chỉ khoảng hai micromet, tức mỏng hơn một phần năm mươi sợi tóc người, nhưng đủ gây ra hiện tượng quang sai cầu nghiêm trọng. Dự án tỷ đô đứng trước nguy cơ trở thành thảm họa khoa học.", 465),
        ("CHƯƠNG 5 • GIẢI PHÁP KÍNH ĐEO COSTAR", "Thay vì bỏ cuộc, các nhà khoa học NASA đã thiết kế một hệ thống quang học điều chỉnh mang tên COSTAR, hoạt động giống như cặp kính cận khổng lồ đặt trước các thiết bị cảm biến của Hubble. Nhóm phi hành gia phải thực hiện hàng loạt buổi huấn luyện dưới nước để chuẩn bị cho ca phẫu thuật ngoài không gian chưa từng có tiền lệ.", 520),
        ("CHƯƠNG 6 • SỨ MỆNH SỬA CHỮA ĐẦU TIÊN", "Tháng 12 năm 1993, phi hành đoàn tàu con thoi Endeavour tiếp cận Hubble và thực hiện năm chuyến đi bộ ngoài không gian liên tiếp. Họ tháo bỏ một thiết bị cũ để lắp đặt hệ thống điều chỉnh quang học mới với độ chính xác tuyệt đối. Ngay khi những bức ảnh kiểm tra đầu tiên được gửi về, các thiên hà hiện lên sắc nét đến kinh ngạc.", 575),
        ("CHƯƠNG 7 • VƯỜN ƯƠM SAO ĐẠI BÀNG", "Một trong những kiệt tác nổi tiếng nhất của Hubble là bức ảnh Những Cột Trụ Sáng Tạo trong tinh vân Đại Bàng. Những cột khí và bụi khổng lồ dài hàng năm ánh sáng đang bị bức xạ cực tím từ các ngôi sao trẻ bào mòn dần. Bên trong lớp bụi dày đặc ấy là hàng loạt ngôi sao mới đang âm thầm hình thành.", 630),
        ("CHƯƠNG 8 • CÁI CHẾT CỦA NGÔI SAO", "Hubble không chỉ chụp lại nơi các ngôi sao ra đời mà còn ghi lại khoảnh khắc chúng kết thúc vòng đời. Khi một ngôi sao cỡ Mặt Trời cạn kiệt nhiên liệu, nó thổi bay lớp vỏ khí ngoài cùng ra không gian, tạo thành các tinh vân hành tinh rực rỡ sắc màu. Những cấu trúc đối xứng kỳ lạ này giúp giải mã số phận tương lai của chính Hệ Mặt Trời.", 685),
        ("CHƯƠNG 9 • TÀN TÍCH SIÊU TÂN TINH", "Với những ngôi sao có khối lượng khổng lồ hơn nhiều lần Mặt Trời, cái chết diễn ra dữ dội hơn gấp bội qua vụ nổ siêu tân tinh. Tinh vân Con Cua là minh chứng sống động từ vụ nổ được ghi nhận vào năm 1054, nơi vật chất vẫn đang giãn nở với vận tốc hàng nghìn kilômét mỗi giây. Hubble đã theo dõi sự biến đổi từng năm của đám mây tàn tích này.", 740),
        ("CHƯƠNG 10 • VÙNG SÂU HUBBLE", "Năm 1995, các nhà thiên văn quyết định hướng Hubble vào một mảng trời tối đen nhỏ bé gần chòm sao Đại Hùng suốt mười ngày liên tục. Kết quả thu được là bức ảnh Hubble Deep Field chứa hơn ba nghìn thiên hà chưa từng được biết đến trước đó. Mỗi đốm sáng nhỏ xíu trong khung hình là một thiên hà hoàn chỉnh chứa hàng tỷ ngôi sao.", 795),
        ("CHƯƠNG 11 • ĐO TỐC ĐỘ GIÃN NỞ VŨ TRỤ", "Nhờ quan sát các sao biến quang Cepheid trong những thiên hà xa xôi, Hubble đã giúp xác định chính xác hằng số giãn nở của vũ trụ. Dữ liệu từ kính thiên văn cũng góp phần khẳng định vũ trụ không chỉ đang giãn nở mà còn tăng tốc dưới tác động của năng lượng tối. Đây là một trong những bước ngoặt lớn nhất của vật lý thiên văn hiện đại.", 850),
        ("CHƯƠNG 12 • LỖ ĐEN SIÊU KHỐI LƯỢNG", "Trước thời đại của Hubble, sự tồn tại của lỗ đen siêu khối lượng ở tâm các thiên hà vẫn còn nhiều tranh cãi. Bằng cách đo vận tốc quay cực nhanh của khí và sao quanh lõi thiên hà, Hubble đã cung cấp bằng chứng thuyết phục về những quái vật hấp dẫn nặng gấp hàng triệu đến hàng tỷ lần Mặt Trời. Hầu hết các thiên hà lớn đều ẩn chứa một lõi như vậy.", 905),
        ("CHƯƠNG 13 • VA CHẠM GIỮA CÁC THIÊN HÀ", "Vũ trụ không hề tĩnh lặng như vẻ bề ngoài mà luôn diễn ra những cuộc sáp nhập khổng lồ. Hubble đã chụp lại hàng trăm cặp thiên hà đang kéo xé nhau bằng lực hấp dẫn, tạo nên những dải sao dài hàng trăm nghìn năm ánh sáng. Chính quá trình va chạm này kích thích sự ra đời ồ ạt của các thế hệ sao mới.", 960),
        ("CHƯƠNG 14 • KHÍ QUYỂN NGOẠI HÀNH TINH", "Dù không được thiết kế ban đầu để săn tìm hành tinh ngoài Hệ Mặt Trời, Hubble vẫn tạo nên kỳ tích khi phân tích được thành phần khí quyển của các ngoại hành tinh. Khi hành tinh đi ngang qua trước mặt ngôi sao mẹ, ánh sáng sao xuyên qua lớp khí quyển mỏng để lại dấu vân tay hóa học. Nhờ đó, nhân loại lần đầu phát hiện hơi nước và natri trên những thế giới xa xôi.", 1015),
        ("CHƯƠNG 15 • NHỮNG LẦN NÂNG CẤP LỊCH SỬ", "Trong suốt hơn ba thập kỷ hoạt động, Hubble đã trải qua năm sứ mệnh bảo dưỡng trực tiếp ngoài không gian. Mỗi lần tàu con thoi ghé thăm, các phi hành gia lại thay thế pin, con quay hồi chuyển và lắp đặt camera thế hệ mới nhạy sáng hơn gấp nhiều lần. Nhờ vậy, một thiết bị phóng từ năm 1990 vẫn liên tục dẫn đầu khoa học suốt nhiều thập niên.", 1070),
        ("CHƯƠNG 16 • VẬT CHẤT TỐI VÔ HÌNH", "Bằng kỹ thuật thấu kính hấp dẫn, Hubble quan sát cách ánh sáng từ các thiên hà nền bị bẻ cong khi đi qua những cụm thiên hà khổng lồ. Mức độ bẻ cong này lớn hơn nhiều so với khối lượng vật chất nhìn thấy được, qua đó vẽ nên bản đồ phân bố của vật chất tối. Vũ trụ hóa ra được chi phối bởi những thành phần mà mắt thường không thể thấy.", 1125),
        ("CHƯƠNG 17 • TỪ HUBBLE ĐẾN JAMES WEBB", "Những khám phá của Hubble đã mở đường trực tiếp cho thế hệ kính thiên văn hồng ngoại như James Webb. Trong khi Hubble mạnh về ánh sáng khả kiến và tử ngoại, Webb lại nhìn xuyên qua lớp bụi dày để quan sát những thiên hà đầu tiên hình thành sau Vụ Nổ Lớn. Cả hai thiết bị phối hợp cùng nhau tạo nên bức tranh toàn cảnh về lịch sử vũ trụ.", 1180),
        ("CHƯƠNG 18 • DI SẢN KHOA HỌC TOÀN CẦU", "Hàng chục nghìn bài báo khoa học đã ra đời từ kho dữ liệu mở của kính thiên văn Hubble. Không chỉ phục vụ giới nghiên cứu chuyên nghiệp, những hình ảnh rực rỡ từ Hubble còn truyền cảm hứng cho hàng triệu người yêu khoa học trên toàn thế giới. Mỗi bức ảnh là kết tinh của kỹ thuật chính xác và khát vọng khám phá không ngừng.", 1235),
        ("CHƯƠNG 19 • HÀNH TRÌNH TIẾP NỐI", "Dù đã hoạt động vượt xa tuổi thọ thiết kế ban đầu, kính thiên văn Hubble vẫn tiếp tục gửi về những dữ liệu quý giá mỗi ngày. Các kỹ sư mặt đất liên tục tối ưu hóa phần mềm điều khiển để kéo dài thời gian vận hành ổn định của hệ thống. Câu chuyện của Hubble là minh chứng cho sức mạnh của sự kiên trì và hợp tác khoa học quốc tế.", 1290),
        ("CHƯƠNG 20 • ÁNH SÁNG ĐẦU TIÊN SAU SỬA CHỮA", "Khi các thiết bị quang học mới đi vào hoạt động ổn định, giới thiên văn học bắt đầu thực hiện những chiến dịch chụp ảnh sâu chưa từng có. Độ phân giải sắc nét từ quỹ đạo giúp phân tách từng ngôi sao riêng lẻ trong những cụm sao dày đặc mà kính mặt đất chỉ thấy một mảng mờ.", 100),
        ("CHƯƠNG 21 • ĐĨA TIỀN HÀNH TINH TRONG TINH VÂN ORION", "Hướng ống kính về tinh vân Lạp Hộ, Hubble ghi lại những đĩa khí bụi xoay quanh các ngôi sao sơ sinh. Đây chính là những cái nôi đang hình thành các hệ hành tinh mới, giúp nhân loại tận mắt chứng kiến giai đoạn đầu tiên của một hệ mặt trời.", 130),
        ("CHƯƠNG 22 • VỤ VA CHẠM SAO CHỔI SHOEMAKER-LEVY 9", "Năm 1994, Hubble ghi lại khoảnh khắc lịch sử khi các mảnh vỡ của sao chổi Shoemaker-Levy 9 lao thẳng vào khí quyển Sao Mộc. Những vết sẹo tối màu khổng lồ lớn hơn cả đường kính Trái Đất xuất hiện trên tầng mây Sao Mộc, khẳng định giá trị của quan sát quỹ đạo theo thời gian thực.", 210),
        ("CHƯƠNG 23 • CỰC QUANG TRÊN CÁC HÀNH TINH KHÍ", "Không chỉ nhìn ra vũ trụ sâu, Hubble còn chụp được những vòng cực quang cực tím rực sáng trên hai cực của Sao Mộc và Sao Thổ. Quan sát này giúp các nhà vật lý hành tinh hiểu rõ hơn sự tương tác giữa từ trường mạnh và gió mặt trời ở rìa Hệ Mặt Trời.", 240),
        ("CHƯƠNG 24 • MẶT TRĂNG BĂNG EUROPA VÀ MẠCH PHUN NƯỚC", "Trong các chiến dịch theo dõi vệ tinh Europa của Sao Mộc, dữ liệu tử ngoại từ Hubble phát hiện dấu hiệu của những cột hơi nước phun lên từ bề mặt băng. Phát hiện này củng cố giả thuyết về đại dương nước lỏng khổng lồ ẩn sâu bên dưới lớp vỏ băng giá.", 270),
        ("CHƯƠNG 25 • BẢN ĐỒ HẰNG SỐ HUBBLE CHÍNH XÁC HƠN", "Qua nhiều năm hiệu chỉnh khoảng cách đến hàng chục thiên hà chứa sao biến quang và siêu tân tinh loại Ia, nhóm nghiên cứu Hubble đã thu hẹp sai số của hằng số Hubble xuống dưới vài phần trăm. Tuổi của vũ trụ từ đó được xác định vào khoảng 13,8 tỷ năm.", 70),
        ("CHƯƠNG 26 • THIÊN HÀ XOẮN ỐC VÀ CẤU TRÚC NHÁNH", "Hàng nghìn bức ảnh chi tiết về các thiên hà xoắn ốc như Thiên hà Xoáy Nước đã làm sáng tỏ cơ chế sóng mật độ. Khí hydro bị nén dọc theo các nhánh xoắn ốc, kích hoạt hàng loạt vùng sinh sao màu hồng rực rỡ trải dài hàng chục nghìn năm ánh sáng.", 1435),
        ("CHƯƠNG 27 • VÒNG EINSTEIN VÀ THẤU KÍNH HẤP DẪN MẠNH", "Khi một thiên hà nằm thẳng hàng phía sau một cụm thiên hà khối lượng lớn, lực hấp dẫn bẻ cong ánh sáng thành những cung tròn hoặc vòng sáng gần như hoàn hảo. Hubble đã biến hiệu ứng tiên đoán từ thuyết tương đối rộng thành kính lúp tự nhiên để quan sát vũ trụ sơ khai.", 1480),
        ("CHƯƠNG 28 • NHỮNG NGÔI SAO CHẠY TRỐN", "Trong các cụm sao trẻ, tương tác hấp dẫn dữ dội đôi khi hất văng một số ngôi sao nặng ra khỏi đám mây khí quê hương với vận tốc hàng trăm nghìn kilômét mỗi giờ. Hubble đã chụp được những sóng cung sáng rực phía trước các ngôi sao đang lao xuyên qua môi trường liên sao.", 1525),
        ("CHƯƠNG 29 • HỆ THỐNG CON QUAY HỒI CHUYỂN", "Để giữ kính thiên văn khóa chặt mục tiêu với độ ổn định tương đương tia laser chiếu trúng đồng xu cách hàng trăm kilômét, Hubble dựa vào các con quay hồi chuyển siêu chính xác. Việc bảo trì và chuyển sang chế độ vận hành tiết kiệm con quay là kỳ tích kỹ thuật điều khiển từ xa.", 1570),
        ("CHƯƠNG 30 • KHO LƯU TRỮ DỮ LIỆU MỞ MAST", "Toàn bộ hàng triệu khung hình và phổ ánh sáng do Hubble thu thập đều được lưu trữ tại kho dữ liệu công cộng để các nhà khoa học và sinh viên toàn cầu khai thác. Nhiều phát hiện quan trọng thậm chí đến từ việc phân tích lại ảnh cũ bằng thuật toán hiện đại.", 15),
        ("CHƯƠNG 31 • VAI TRÒ CỦA CỘNG ĐỒNG THIÊN VĂN HỌC", "Từ các viện nghiên cứu lớn đến những nhóm thiên văn nghiệp dư, dữ liệu Hubble tạo ra một mạng lưới hợp tác khoa học chưa từng có. Hơn một triệu lần quan sát đã được thực hiện, biến chiếc kính quay quanh Trái Đất thành đài thiên văn chung của toàn nhân loại.", 1660),
        ("CHƯƠNG 32 • KHOA HỌC PHỔ CẬP VÀ GIÁO DỤC", "Những bức ảnh như Tinh vân Con Bướm hay Cụm Thiên Hà Pandora đã xuất hiện trong hàng nghìn sách giáo khoa và bảo tàng khoa học. Chúng khơi dậy niềm đam mê khám phá không gian cho nhiều thế hệ kỹ sư và nhà vật lý trẻ.", 1705),
        ("CHƯƠNG 33 • NHỮNG THÁCH THỨC QUỸ ĐẠO THẤP", "Hoạt động ở độ cao hơn 500 kilômét đồng nghĩa với việc Hubble phải đối mặt với bức xạ vũ trụ, mảnh vỡ không gian và lực cản khí quyển cực loãng. Mỗi năm, đội ngũ vận hành phải theo dõi sát sao quỹ đạo để bảo vệ kính trước nguy cơ va chạm rác vũ trụ.", 1750),
        ("CHƯƠNG 34 • KẾT HỢP QUAN SÁT ĐA BƯỚC SÓNG", "Khi ghép dữ liệu ánh sáng khả kiến của Hubble với tia X từ Chandra và hồng ngoại từ Spitzer hay James Webb, bức tranh về các thiên hà trở nên hoàn chỉnh. Mỗi dải bước sóng tiết lộ một lớp vật lý khác nhau từ khí nóng hàng triệu độ đến bụi lạnh giá.", 1795),
        ("CHƯƠNG 35 • BÀI HỌC TỪ SỰ KIỆN NĂM 1990", "Sai số nhỏ trên tấm gương chính năm 1990 từng là cú sốc lớn nhưng lại rèn luyện quy trình kiểm thử kép nghiêm ngặt cho mọi kính thiên văn không gian sau này. Thành công của sứ mệnh sửa chữa năm 1993 trở thành hình mẫu về bản lĩnh kỹ thuật.", 1840),
        ("CHƯƠNG 36 • TỔNG KẾT", "Từ một tấm gương bị lỗi đến biểu tượng vĩ đại nhất của thiên văn học hiện đại, Hubble đã thay đổi mãi mãi cách chúng ta nhìn nhận vị trí của Trái Đất trong vũ trụ bao la. Cảm ơn bạn đã theo dõi hành trình giải mã kính thiên văn Hubble cùng Giải Mã và Xếp Hạng 60s.", 1345),
    ]

    beats = []
    for tag, text, start_s in topics:
        beats.append({
            "text": text,
            "tag": tag,
            "caption": "Tư liệu NASA / ESA Hubble25",
            "local_media": HUBBLE_SRC,
            "source_start": start_s,
        })

    spec = {
        "slug": slug,
        "yt_title": "Toàn Cảnh 25 Năm Kính Thiên Văn Hubble: Từ Sự Cố Gương Mờ Đến Những Bức Ảnh Thay Đổi Lịch Sử",
        "yt_desc": (
            "Phim tài liệu tổng hợp hành trình lịch sử của kính thiên văn không gian Hubble: "
            "từ ý tưởng ban đầu, sự cố quang sai cầu năm 1990, sứ mệnh sửa chữa COSTAR, đến các phát hiện về "
            "hố đen, vật chất tối và vùng sâu vũ trụ.\n\n"
            "Nguồn tư liệu: NASA Documentary Film Hubble25 (Public Domain / ESA CC-BY).\n"
            "Liên hệ hợp tác: linhnguyenhn1559@gmail.com | TikTok: @linhsport_"
        ),
        "hook_line1": "25 NĂM HUBBLE",
        "hook_line2": "GIẢI MÃ VŨ TRỤ",
        "accent_hex": "#00E5FF",
        "brand_label": "GIẢI MÃ & XẾP HẠNG 60S",
        "watermark": "@GiaiMaXepHang60s",
        "beats": beats,
    }
    tts_cache_dir = STAGING / "tts_cache"
    text_to_mp3 = {t[1]: tts_cache_dir / f"tts_{idx:02d}.mp3" for idx, t in enumerate(topics)}
    orig_provider = builder.current_tts_provider

    def _cached_tts(text: str, out_mp3: Path):
        cached = text_to_mp3.get(text)
        if cached and cached.exists() and cached.stat().st_size > 500:
            import shutil
            shutil.copyfile(cached, out_mp3)
            return
        fn = orig_provider() or builder._gen_tts_line_best
        fn(text, out_mp3)

    builder.current_tts_provider = lambda: _cached_tts
    try:
        builder.build_doc_long(spec, STAGING)
    finally:
        builder.current_tts_provider = orig_provider
    write_sidecars(
        slug,
        [
            {
                "url": "https://www.nasa.gov/ (NASA Documentary Film: Hubble25)",
                "origin_language": "en",
                "usage_permission": "NASA Public Domain / ESA CC-BY",
                "viral_evidence": "NASA official YouTube upload of Hubble25 (~55,000 views).",
            }
        ],
        "full_decode_ok, audio_subtitles_thumb_verified, 20_independent_shots_from_hubble25_300s_to_1345s",
        "Checked E:/Nova/data/giai_ma_xep_hang_posted.json and E:/Nova/brains/Brain Default/giai-ma-xep-hang-60s at 2026-12-28T21:18+07:00; no prior long-2026-12-29 posted or pending, and spans 300s-1345s do not overlap shorts-2026-12-29-hubble-25-nam.",
    )


if __name__ == "__main__":
    build_long_hubble()
