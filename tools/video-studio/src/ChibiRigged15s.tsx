import React from "react";
import {
  AbsoluteFill,
  Audio,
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

export const ChibiRigged15s: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  // Rigging parameters (60fps)
  const breath = Math.sin(frame / 18) * 4;
  const headTilt = Math.sin(frame / 24) * 3.5;
  const armWave = frame < 300 ? Math.sin(frame / 10) * 18 - 10 : Math.sin(frame / 14) * 8;
  const blink = frame % 120 > 113 ? 0.08 : 1;
  const isSpeaking = frame < 780;
  const mouthH = isSpeaking
    ? 4 + Math.abs(Math.sin(frame * 0.38) * 16 + Math.cos(frame * 0.22) * 8)
    : 3;

  const enter = spring({ frame, fps, config: { damping: 14, stiffness: 100 } });
  const charY = interpolate(enter, [0, 1], [150, 0]);

  let caption = "Xin chào mọi người! Hôm nay trời đẹp quá...";
  if (frame >= 240 && frame < 520) {
    caption = "Nhưng mà bụng lại đói meo mất rồi!";
  } else if (frame >= 520) {
    caption = "Chốt đơn ngay chả cá nóng hổi giòn rụm thôi nào!";
  }

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#FFFFFF",
        fontFamily,
        overflow: "hidden",
      }}
    >
      <Audio src={staticFile("media/chibi_15s_voice.mp3")} />

      {/* Phụ đề kiểu Webtoon */}
      <div
        style={{
          position: "absolute",
          top: 150,
          left: 60,
          right: 60,
          textAlign: "center",
        }}
      >
        <div
          style={{
            display: "inline-block",
            backgroundColor: "#FEF3C7",
            color: "#111827",
            border: "6px solid #111827",
            borderRadius: 32,
            padding: "28px 40px",
            fontSize: 44,
            fontWeight: 800,
            lineHeight: 1.3,
            boxShadow: "10px 10px 0px #111827",
          }}
        >
          {caption}
        </div>
      </div>

      {/* Nhân vật Chibi tách khớp (SVG Rigged) */}
      <div
        style={{
          position: "absolute",
          bottom: 120,
          left: 0,
          right: 0,
          display: "flex",
          justifyContent: "center",
          transform: `translateY(${charY}px)`,
        }}
      >
        <svg viewBox="0 0 500 620" width="760" height="940">
          {/* Bóng dưới chân */}
          <ellipse cx="250" cy="590" rx="130" ry="20" fill="#E2E8F0" />

          {/* Thân (bodyGroup) */}
          <g transform={`translate(0, ${breath})`}>
            {/* Áo khoác đen ngoài áo trắng */}
            <path
              d="M150 580 C150 390, 350 390, 350 580 Z"
              fill="#1E293B"
              stroke="#111827"
              strokeWidth="12"
              strokeLinejoin="round"
            />
            <path
              d="M210 415 L290 415 L275 580 L225 580 Z"
              fill="#FFFFFF"
              stroke="#111827"
              strokeWidth="10"
            />

            {/* Tay trái */}
            <path
              d="M165 440 Q110 500 135 550"
              fill="none"
              stroke="#1E293B"
              strokeWidth="36"
              strokeLinecap="round"
            />
            <path
              d="M165 440 Q110 500 135 550"
              fill="none"
              stroke="#111827"
              strokeWidth="10"
              strokeLinecap="round"
            />
            <circle cx="135" cy="555" r="24" fill="#FDE68A" stroke="#111827" strokeWidth="10" />

            {/* Tay phải vẫy (armRight) */}
            <g transform={`rotate(${armWave}, 335, 440)`}>
              <path
                d="M335 440 Q410 380 415 310"
                fill="none"
                stroke="#1E293B"
                strokeWidth="36"
                strokeLinecap="round"
              />
              <circle cx="415" cy="305" r="24" fill="#FDE68A" stroke="#111827" strokeWidth="10" />
            </g>
          </g>

          {/* Đầu (headGroup) */}
          <g transform={`translate(0, ${breath * 1.2}) rotate(${headTilt}, 250, 380)`}>
            {/* Tai */}
            <circle cx="120" cy="260" r="26" fill="#FDE68A" stroke="#111827" strokeWidth="10" />
            <circle cx="380" cy="260" r="26" fill="#FDE68A" stroke="#111827" strokeWidth="10" />

            {/* Khuôn mặt */}
            <circle cx="250" cy="250" r="130" fill="#FEF3C7" stroke="#111827" strokeWidth="12" />

            {/* Tóc nâu bổ luống */}
            <path
              d="M115 230 C115 100, 385 100, 385 230 C350 175, 290 170, 250 205 C210 170, 150 175, 115 230 Z"
              fill="#78350F"
              stroke="#111827"
              strokeWidth="12"
              strokeLinejoin="round"
            />

            {/* Mắt (eyeLeft, eyeRight) */}
            <g transform={`translate(0, ${255 * (1 - blink)}) scale(1, ${blink})`}>
              <circle cx="195" cy="255" r="18" fill="#111827" />
              <circle cx="305" cy="255" r="18" fill="#111827" />
              <circle cx="201" cy="249" r="6" fill="#FFFFFF" />
              <circle cx="311" cy="249" r="6" fill="#FFFFFF" />
            </g>

            {/* Kính vuông đen */}
            <rect
              x="152"
              y="222"
              width="84"
              height="68"
              rx="14"
              fill="none"
              stroke="#111827"
              strokeWidth="10"
            />
            <rect
              x="264"
              y="222"
              width="84"
              height="68"
              rx="14"
              fill="none"
              stroke="#111827"
              strokeWidth="10"
            />
            <line x1="236" y1="252" x2="264" y2="252" stroke="#111827" strokeWidth="10" />

            {/* Má hồng */}
            <ellipse cx="165" cy="298" rx="18" ry="10" fill="#FB7185" opacity="0.55" />
            <ellipse cx="335" cy="298" rx="18" ry="10" fill="#FB7185" opacity="0.55" />

            {/* Miệng nhép (mouthGroup) */}
            <ellipse
              cx="250"
              cy="325"
              rx="26"
              ry={mouthH}
              fill="#991B1B"
              stroke="#111827"
              strokeWidth="8"
            />
            {mouthH > 10 && (
              <ellipse cx="250" cy="332" rx="14" ry={mouthH * 0.4} fill="#F87171" />
            )}
          </g>
        </svg>
      </div>
    </AbsoluteFill>
  );
};
