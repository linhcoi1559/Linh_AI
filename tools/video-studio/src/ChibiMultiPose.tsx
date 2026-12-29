import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
  staticFile,
  useCurrentFrame,
} from "remotion";
import { loadFont } from "@remotion/google-fonts/BeVietnamPro";

const { fontFamily } = loadFont("normal", {
  weights: ["800"],
  subsets: ["vietnamese", "latin"],
});

export const ChibiMultiPose: React.FC = () => {
  const frame = useCurrentFrame();

  // Đổi tư thế nhanh tạo cảm giác hoạt hình 2D sống động
  let img = "media/chibi_p1.jpg";
  let caption = "Xin chào mọi người! Hôm nay trời đẹp quá...";

  if (frame < 240) {
    // Đoạn 1: Chào hỏi (luân phiên p1 nói chuyện & s1 đứng tự tin)
    img = Math.floor(frame / 22) % 2 === 0 ? "media/chibi_p1.jpg" : "media/chibi_s1.jpg";
    caption = "Xin chào mọi người! Hôm nay trời đẹp quá...";
  } else if (frame < 520) {
    // Đoạn 2: Đói bụng (luân phiên p2 xoa bụng, s2 ngửi mùi, s3 lo lắng)
    const idx = Math.floor((frame - 240) / 30) % 3;
    img = idx === 0 ? "media/chibi_p2.jpg" : idx === 1 ? "media/chibi_s2.jpg" : "media/chibi_s3.jpg";
    caption = "Nhưng mà bụng lại đói meo mất rồi!";
  } else {
    // Đoạn 3: Chốt đơn ăn chả cá (luân phiên s4 giơ ngón cái & s5 ăn chả cá)
    img = Math.floor((frame - 520) / 24) % 2 === 0 ? "media/chibi_s4.jpg" : "media/chibi_s5.jpg";
    caption = "Chốt đơn ngay chả cá nóng hổi giòn rụm thôi nào!";
  }

  const wobble = Math.sin(frame * 0.35) * 3;
  const scale = 1.03 + Math.sin(frame * 0.25) * 0.015;

  return (
    <AbsoluteFill style={{ backgroundColor: "#FFFFFF", fontFamily }}>
      <Audio src={staticFile("media/chibi_15s_voice.mp3")} />

      <AbsoluteFill
        style={{
          transform: `translateY(${wobble}px) scale(${scale})`,
        }}
      >
        <Img
          src={staticFile(img)}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>

      <div
        style={{
          position: "absolute",
          bottom: 130,
          left: 50,
          right: 50,
          textAlign: "center",
        }}
      >
        <div
          style={{
            display: "inline-block",
            backgroundColor: "#111827",
            color: "#FBBF24",
            padding: "22px 36px",
            borderRadius: 26,
            fontSize: 42,
            fontWeight: 800,
            lineHeight: 1.3,
            boxShadow: "8px 8px 0px #F59E0B",
          }}
        >
          {caption}
        </div>
      </div>
    </AbsoluteFill>
  );
};
