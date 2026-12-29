import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  interpolate,
  spring,
  staticFile,
  useCurrentFrame,
  useVideoConfig,
} from "remotion";
import { loadFont } from "@remotion/google-fonts/BeVietnamPro";

const { fontFamily } = loadFont("normal", {
  weights: ["500", "700", "800"],
  subsets: ["vietnamese", "latin"],
});

const SCENES = [
  {
    img: "media/arg_p1.jpg",
    badge: "HOT TREND 2026",
    title: "CỰC CHẤT - CHUẨN FORM",
    sub: "Mặc đi đá bóng hay dạo phố đều nổi bật",
  },
  {
    img: "media/arg_p2.jpg",
    badge: "VẢI THUN LẠNH",
    title: "THOÁNG MÁT CO GIÃN",
    sub: "Thấm hút mồ hôi cực tốt, mặc cả ngày không bí",
  },
  {
    img: "media/arg_p3.jpg",
    badge: "LOGO SẮC NÉT",
    title: "HOÀN THIỆN TỈ MỈ",
    sub: "Đường may chắc chắn, giặt máy thoải mái",
  },
  {
    img: "media/arg_p4.jpg",
    badge: "ĐỦ SIZE S - XXL",
    title: "PHÙ HỢP MỌI DÁNG",
    sub: "Nam nữ mặc đôi hay mặc nhóm đều cực đẹp",
  },
  {
    img: "media/arg_p5.jpg",
    badge: "KIỂM TRA HÀNG",
    title: "ƯNG Ý MỚI THANH TOÁN",
    sub: "Cam kết đúng hình 100%, đổi trả dễ dàng",
  },
  {
    img: "media/arg_p6.jpg",
    badge: "ƯU ĐÃI HÔM NAY",
    title: "ĐẶT NGAY - FREESHIP",
    sub: "Số lượng có hạn, chốt đơn ngay kẻo lỡ!",
  },
];

export const ArgMultiPhotoPromo: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const sceneLen = 150; // 2.5s per photo -> 6 * 2.5s = 15s
  const idx = Math.min(5, Math.floor(frame / sceneLen));
  const localFrame = frame % sceneLen;
  const sc = SCENES[idx];

  const enter = spring({
    frame: localFrame,
    fps,
    config: { damping: 14, stiffness: 120 },
  });
  const scale = interpolate(localFrame, [0, sceneLen], [1.02, 1.12]);
  const cardY = interpolate(enter, [0, 1], [35, 0]);
  const opacity = interpolate(enter, [0, 1], [0.4, 1]);

  return (
    <AbsoluteFill style={{ backgroundColor: "#090D16", fontFamily }}>
      <Audio src={staticFile("media/arg_voice.mp3")} />

      {/* Ảnh nền mờ tạo chiều sâu */}
      <AbsoluteFill style={{ opacity: 0.25, filter: "blur(24px)" }}>
        <Img
          src={staticFile(sc.img)}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>

      {/* Khung ảnh chính 3D */}
      <div
        style={{
          position: "absolute",
          top: 150,
          left: 56,
          right: 56,
          bottom: 340,
          borderRadius: 40,
          overflow: "hidden",
          border: "4px solid #38BDF8",
          boxShadow: "0 30px 70px rgba(0,0,0,0.65)",
          transform: `translateY(${cardY}px)`,
          opacity,
        }}
      >
        <Img
          src={staticFile(sc.img)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${scale})`,
          }}
        />
        {/* Nhãn Badge */}
        <div
          style={{
            position: "absolute",
            top: 32,
            left: 32,
            backgroundColor: "#0284C7",
            color: "#FFFFFF",
            padding: "12px 26px",
            borderRadius: 999,
            fontSize: 28,
            fontWeight: 800,
            boxShadow: "0 8px 20px rgba(0,0,0,0.4)",
          }}
        >
          {sc.badge}
        </div>
      </div>

      {/* Khối chữ chốt đơn bên dưới */}
      <div
        style={{
          position: "absolute",
          bottom: 80,
          left: 56,
          right: 56,
          textAlign: "center",
        }}
      >
        <div
          style={{
            color: "#38BDF8",
            fontSize: 52,
            fontWeight: 800,
            lineHeight: 1.15,
            marginBottom: 14,
            textShadow: "0 4px 16px rgba(0,0,0,0.6)",
          }}
        >
          {sc.title}
        </div>
        <div
          style={{
            color: "#F8FAFC",
            fontSize: 30,
            fontWeight: 500,
            lineHeight: 1.35,
          }}
        >
          {sc.sub}
        </div>
      </div>
    </AbsoluteFill>
  );
};
