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
  weights: ["700", "800"],
  subsets: ["vietnamese", "latin"],
});

const SCENES = [
  { img: "media/arg_p1.jpg", big: "CHẤT LỪ!", tag: "ARGENTINA 2026" },
  { img: "media/arg_p2.jpg", big: "MÁT LẠNH", tag: "VẢI THUN THỂ THAO" },
  { img: "media/arg_p3.jpg", big: "SẮC NÉT", tag: "LOGO 3 SAO" },
  { img: "media/arg_p4.jpg", big: "ĐỦ SIZE", tag: "TỪ S ĐẾN XXL" },
  { img: "media/arg_p5.jpg", big: "BAO CHECK", tag: "NHẬN HÀNG MỚI TRẢ" },
  { img: "media/arg_p6.jpg", big: "CHỐT ĐƠN!", tag: "FREESHIP HÔM NAY" },
];

export const ArgSportLookbook: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const sceneLen = 120; // 2s per scene -> 12s total
  const idx = Math.min(5, Math.floor(frame / sceneLen));
  const local = frame % sceneLen;
  const sc = SCENES[idx];

  const slide = spring({
    frame: local,
    fps,
    config: { damping: 16, stiffness: 180 },
  });
  const translateX = interpolate(slide, [0, 1], [idx % 2 === 0 ? 180 : -180, 0]);
  const zoom = interpolate(local, [0, sceneLen], [1.05, 1.18]);
  const flashOpacity = local < 6 ? interpolate(local, [0, 6], [0.7, 0]) : 0;

  return (
    <AbsoluteFill style={{ backgroundColor: "#000000", fontFamily }}>
      <Audio src={staticFile("media/arg_voice.mp3")} />

      {/* Ảnh tràn viền 100% */}
      <AbsoluteFill style={{ transform: `translateX(${translateX}px) scale(${zoom})` }}>
        <Img
          src={staticFile(sc.img)}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </AbsoluteFill>

      {/* Lớp phủ tối nhẹ để chữ nổi bật */}
      <AbsoluteFill
        style={{
          background:
            "linear-gradient(to bottom, rgba(0,0,0,0.45) 0%, transparent 35%, rgba(0,0,0,0.75) 100%)",
        }}
      />

      {/* Flash chuyển cảnh */}
      {flashOpacity > 0 && (
        <AbsoluteFill style={{ backgroundColor: "#FFFFFF", opacity: flashOpacity }} />
      )}

      {/* Tag góc trên */}
      <div
        style={{
          position: "absolute",
          top: 90,
          left: 50,
          backgroundColor: "#FACC15",
          color: "#0F172A",
          padding: "14px 30px",
          borderRadius: 12,
          fontSize: 30,
          fontWeight: 800,
          letterSpacing: 1,
        }}
      >
        ⚡ {sc.tag}
      </div>

      {/* Chữ Kinetic to đùng */}
      <div
        style={{
          position: "absolute",
          bottom: 140,
          left: 50,
          right: 50,
        }}
      >
        <div
          style={{
            color: "#FFFFFF",
            fontSize: 96,
            fontWeight: 800,
            lineHeight: 1.05,
            textShadow: "0 10px 30px rgba(0,0,0,0.8)",
            transform: `scale(${interpolate(slide, [0, 1], [0.85, 1])})`,
          }}
        >
          {sc.big}
        </div>
      </div>
    </AbsoluteFill>
  );
};
