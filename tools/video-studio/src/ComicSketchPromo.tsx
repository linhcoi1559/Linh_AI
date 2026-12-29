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

const SCENES = [
  {
    caption: "Ủa sao hôm nay lại thèm chả cá thế nhỉ?",
    sub: "Đang yên đang lành tự nhiên thèm...",
  },
  {
    caption: "Mở tủ ra thì HẾT SẠCH RỒI!",
    sub: "Trống trơn không còn một miếng nào...",
  },
  {
    caption: "May quá đặt 30 phút CÓ NGAY!",
    sub: "Nóng hổi giòn rụm tận tay luôn!",
  },
];

const Scene1Drawing: React.FC<{ frame: number }> = ({ frame }) => {
  const wobble = Math.sin(frame * 0.35) * 1.5;
  return (
    <svg viewBox="0 0 800 900" width="800" height="900">
      {/* Bong bóng suy nghĩ */}
      <g transform={`translate(0, ${wobble})`}>
        <ellipse
          cx="540"
          cy="220"
          rx="180"
          ry="110"
          fill="#FFFBEB"
          stroke="#111827"
          strokeWidth="10"
        />
        <circle cx="380" cy="360" r="22" fill="#FFFBEB" stroke="#111827" strokeWidth="8" />
        <circle cx="330" cy="420" r="14" fill="#FFFBEB" stroke="#111827" strokeWidth="7" />
        {/* Miếng chả cá trong suy nghĩ */}
        <ellipse cx="540" cy="220" rx="95" ry="50" fill="#F59E0B" stroke="#111827" strokeWidth="8" />
        <path d="M490 210 Q520 200 540 215 M550 225 Q580 215 595 230" stroke="#92400E" strokeWidth="6" fill="none" strokeLinecap="round" />
      </g>

      {/* Nhân vật nét đen ngồi suy nghĩ */}
      <g transform={`translate(${wobble * 0.5}, 0)`}>
        {/* Thân */}
        <path
          d="M180 860 C180 620, 420 620, 420 860"
          fill="#64748B"
          stroke="#111827"
          strokeWidth="12"
          strokeLinejoin="round"
        />
        {/* Đầu */}
        <circle cx="300" cy="520" r="105" fill="#FFFFFF" stroke="#111827" strokeWidth="12" />
        {/* Tóc */}
        <path
          d="M200 490 C220 400, 380 400, 400 490 C360 450, 240 450, 200 490 Z"
          fill="#111827"
        />
        {/* Mắt liếc lên */}
        <circle cx="265" cy="510" r="10" fill="#111827" />
        <circle cx="335" cy="510" r="10" fill="#111827" />
        {/* Miệng suy tư */}
        <path d="M275 565 Q300 555 325 565" stroke="#111827" strokeWidth="9" fill="none" strokeLinecap="round" />
        {/* Tay chống cằm */}
        <path
          d="M230 680 L255 590 L285 605"
          stroke="#111827"
          strokeWidth="12"
          fill="none"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </g>
    </svg>
  );
};

const Scene2Drawing: React.FC<{ frame: number }> = ({ frame }) => {
  const shake = Math.sin(frame * 0.8) * 4;
  return (
    <svg viewBox="0 0 800 900" width="800" height="900">
      {/* Tủ lạnh mở toang trống rỗng */}
      <rect x="400" y="200" width="300" height="540" rx="20" fill="#E2E8F0" stroke="#111827" strokeWidth="12" />
      <rect x="425" y="230" width="250" height="480" fill="#FFFFFF" stroke="#111827" strokeWidth="8" />
      <line x1="425" y1="380" x2="675" y2="380" stroke="#111827" strokeWidth="8" />
      <line x1="425" y1="530" x2="675" y2="530" stroke="#111827" strokeWidth="8" />
      {/* Dấu X trống rỗng */}
      <path d="M510 420 L590 490 M590 420 L510 490" stroke="#EF4444" strokeWidth="12" strokeLinecap="round" />

      {/* Nhân vật hốt hoảng */}
      <g transform={`translate(${shake}, 0)`}>
        <path
          d="M110 860 C110 620, 330 620, 330 860"
          fill="#64748B"
          stroke="#111827"
          strokeWidth="12"
        />
        <circle cx="220" cy="520" r="105" fill="#FFFFFF" stroke="#111827" strokeWidth="12" />
        <path d="M120 490 C140 400, 300 400, 320 490 Z" fill="#111827" />
        {/* Mắt chữ O */}
        <circle cx="185" cy="510" r="18" fill="#FFFFFF" stroke="#111827" strokeWidth="8" />
        <circle cx="255" cy="510" r="18" fill="#FFFFFF" stroke="#111827" strokeWidth="8" />
        <circle cx="185" cy="510" r="5" fill="#111827" />
        <circle cx="255" cy="510" r="5" fill="#111827" />
        {/* Miệng há hốc */}
        <ellipse cx="220" cy="575" rx="26" ry="32" fill="#EF4444" stroke="#111827" strokeWidth="9" />
        {/* Giọt mồ hôi */}
        <path d="M335 450 Q355 480 335 500 Q315 480 335 450 Z" fill="#38BDF8" stroke="#111827" strokeWidth="6" />
      </g>
    </svg>
  );
};

const Scene3Drawing: React.FC<{ frame: number }> = ({ frame }) => {
  const bounce = Math.abs(Math.sin(frame * 0.25)) * -14;
  return (
    <svg viewBox="0 0 800 900" width="800" height="900">
      {/* Đĩa chả cá nóng hổi */}
      <g transform={`translate(0, ${bounce})`}>
        <ellipse cx="550" cy="520" rx="170" ry="60" fill="#F8FAFC" stroke="#111827" strokeWidth="12" />
        <ellipse cx="510" cy="480" rx="70" ry="38" fill="#F59E0B" stroke="#111827" strokeWidth="10" />
        <ellipse cx="590" cy="490" rx="70" ry="38" fill="#D97706" stroke="#111827" strokeWidth="10" />
        {/* Khói bốc lên */}
        <path d="M490 420 Q470 370 500 330" stroke="#94A3B8" strokeWidth="8" fill="none" strokeLinecap="round" />
        <path d="M560 410 Q540 360 570 320" stroke="#94A3B8" strokeWidth="8" fill="none" strokeLinecap="round" />
        <path d="M620 425 Q600 375 630 335" stroke="#94A3B8" strokeWidth="8" fill="none" strokeLinecap="round" />
      </g>

      {/* Nhân vật vui vẻ */}
      <g transform={`translate(0, ${bounce * 0.5})`}>
        <path
          d="M120 860 C120 620, 350 620, 350 860"
          fill="#64748B"
          stroke="#111827"
          strokeWidth="12"
        />
        <circle cx="235" cy="520" r="105" fill="#FFFFFF" stroke="#111827" strokeWidth="12" />
        <path d="M135 490 C155 400, 315 400, 335 490 Z" fill="#111827" />
        {/* Mắt cười tít */}
        <path d="M180 515 Q200 495 220 515" stroke="#111827" strokeWidth="9" fill="none" strokeLinecap="round" />
        <path d="M250 515 Q270 495 290 515" stroke="#111827" strokeWidth="9" fill="none" strokeLinecap="round" />
        {/* Miệng cười tươi */}
        <path d="M195 555 Q235 605 275 555 Z" fill="#EF4444" stroke="#111827" strokeWidth="9" />
      </g>
    </svg>
  );
};

export const ComicSketchPromo: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const sceneIndex = Math.min(2, Math.floor(frame / 180));
  const sceneFrame = frame % 180;
  const current = SCENES[sceneIndex];

  const pop = spring({
    frame: sceneFrame,
    fps,
    config: { damping: 12, stiffness: 140 },
  });
  const scale = interpolate(pop, [0, 1], [0.92, 1]);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#FFFFFF",
        fontFamily,
        overflow: "hidden",
      }}
    >
      <Audio src={staticFile("media/comic_voice.mp3")} />

      {/* Khung vẽ chính */}
      <div
        style={{
          flex: 1,
          display: "flex",
          justifyContent: "center",
          alignItems: "center",
          transform: `scale(${scale})`,
          marginTop: 120,
        }}
      >
        {sceneIndex === 0 && <Scene1Drawing frame={frame} />}
        {sceneIndex === 1 && <Scene2Drawing frame={frame} />}
        {sceneIndex === 2 && <Scene3Drawing frame={frame} />}
      </div>

      {/* Phụ đề kiểu TikTok nổi bật */}
      <div
        style={{
          position: "absolute",
          top: 120,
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
            padding: "20px 36px",
            borderRadius: 24,
            fontSize: 44,
            fontWeight: 800,
            lineHeight: 1.25,
            boxShadow: "8px 8px 0px #F59E0B",
          }}
        >
          {current.caption}
        </div>
        <div
          style={{
            marginTop: 22,
            color: "#475569",
            fontSize: 30,
            fontWeight: 700,
          }}
        >
          {current.sub}
        </div>
      </div>
    </AbsoluteFill>
  );
};
