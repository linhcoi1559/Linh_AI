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
    badge: "100% CÁ TƯƠI NGUYÊN CHẤT",
    title: "Chả Cá Tươi Ngon",
    subtitle: "Chuẩn vị truyền thống, làm sạch mỗi ngày",
    speech: "Chả cá tươi ngon chuẩn vị truyền thống!",
    img: "media/cha_ca_1.jpg",
  },
  {
    badge: "CHIÊN VÀNG GIÒN RỤM",
    title: "Giòn Dai Bên Ngoài",
    subtitle: "Ngọt thịt thơm lừng từng thớ cá bên trong",
    speech: "Vàng ruộm giòn dai, thơm ngọt từng thớ cá!",
    img: "media/cha_ca_2.jpg",
  },
  {
    badge: "GIAO NÓNG TRONG 30 PHÚT",
    title: "Đặt Ngay Hôm Nay",
    subtitle: "Nhận ngay ưu đãi hấp dẫn, giao tận tay",
    speech: "Đặt ngay hôm nay để nhận ưu đãi nhé!",
    img: "media/cha_ca_3.jpg",
  },
];

const ChefCharacter2DPro: React.FC<{ frame: number; fps: number }> = ({
  frame,
  fps,
}) => {
  const bob = Math.sin(frame / 14) * 5;
  const blink = frame % 105 > 99 ? 0.1 : 1;
  const isSpeaking = frame < 510;
  const mouthOpen = isSpeaking
    ? 3 + Math.abs(Math.sin(frame * 0.42) * 9 + Math.cos(frame * 0.25) * 4)
    : 2;
  const browLift = isSpeaking ? Math.sin(frame * 0.2) * 2.5 : 0;
  const handWave = Math.sin(frame / 12) * 8;

  const enter = spring({
    frame,
    fps,
    config: { damping: 15, stiffness: 110 },
  });
  const translateY = interpolate(enter, [0, 1], [100, 0]);

  return (
    <div
      style={{
        transform: `translateY(${translateY + bob}px)`,
        width: 340,
        height: 410,
        display: "flex",
        justifyContent: "center",
        alignItems: "flex-end",
        filter: "drop-shadow(0 18px 28px rgba(0,0,0,0.45))",
      }}
    >
      <svg viewBox="0 0 320 380" width="330" height="395">
        <defs>
          <linearGradient id="skinGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FED7AA" />
            <stop offset="100%" stopColor="#FDBA74" />
          </linearGradient>
          <linearGradient id="coatGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FFFFFF" />
            <stop offset="100%" stopColor="#E2E8F0" />
          </linearGradient>
          <linearGradient id="hatGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FFFFFF" />
            <stop offset="100%" stopColor="#CBD5E1" />
          </linearGradient>
        </defs>

        {/* Thân áo đầu bếp */}
        <path
          d="M65 380 C65 268, 255 268, 255 380 Z"
          fill="url(#coatGrad)"
        />
        {/* Tạp dề cam nổi bật */}
        <path d="M105 310 L215 310 L225 380 L95 380 Z" fill="#F59E0B" />
        {/* Khăn quàng cổ */}
        <path d="M122 272 L160 316 L198 272 L160 286 Z" fill="#EA580C" />

        {/* Tay phải giơ lên giới thiệu */}
        <g transform={`rotate(${handWave}, 235, 305)`}>
          <path
            d="M228 295 Q278 255 272 212"
            fill="none"
            stroke="#F8FAFC"
            strokeWidth="26"
            strokeLinecap="round"
          />
          <circle cx="272" cy="206" r="16" fill="url(#skinGrad)" />
        </g>

        {/* Cổ */}
        <rect x="142" y="245" width="36" height="34" rx="12" fill="#FB923C" />

        {/* Tai */}
        <circle cx="88" cy="196" r="14" fill="#FB923C" />
        <circle cx="232" cy="196" r="14" fill="#FB923C" />

        {/* Đầu */}
        <circle cx="160" cy="192" r="72" fill="url(#skinGrad)" />

        {/* Tóc mái */}
        <path
          d="M95 162 C110 125, 210 125, 225 162 C205 142, 175 148, 160 138 C145 148, 115 142, 95 162 Z"
          fill="#1E293B"
        />

        {/* Mũ đầu bếp */}
        <path
          d="M98 136 C82 90, 128 58, 160 68 C192 58, 238 90, 222 136 Z"
          fill="url(#hatGrad)"
        />
        <rect x="100" y="126" width="120" height="22" rx="8" fill="#F1F5F9" />

        {/* Lông mày biểu cảm */}
        <path
          d={`M116 ${162 - browLift} Q132 ${156 - browLift} 146 ${162 - browLift}`}
          fill="none"
          stroke="#1E293B"
          strokeWidth="5"
          strokeLinecap="round"
        />
        <path
          d={`M174 ${162 - browLift} Q188 ${156 - browLift} 204 ${162 - browLift}`}
          fill="none"
          stroke="#1E293B"
          strokeWidth="5"
          strokeLinecap="round"
        />

        {/* Mắt */}
        <g transform={`translate(0, ${182 * (1 - blink)}) scale(1, ${blink})`}>
          <circle cx="132" cy="182" r="9.5" fill="#0F172A" />
          <circle cx="188" cy="182" r="9.5" fill="#0F172A" />
          <circle cx="135" cy="178" r="3.5" fill="#FFFFFF" />
          <circle cx="191" cy="178" r="3.5" fill="#FFFFFF" />
        </g>

        {/* Má hồng */}
        <ellipse cx="114" cy="206" rx="13" ry="7" fill="#FB7185" opacity="0.4" />
        <ellipse cx="206" cy="206" rx="13" ry="7" fill="#FB7185" opacity="0.4" />

        {/* Miệng nhép tự nhiên */}
        <ellipse
          cx="160"
          cy="226"
          rx="17"
          ry={mouthOpen}
          fill="#7F1D1D"
        />
        {mouthOpen > 7 && (
          <>
            <rect x="148" y={226 - mouthOpen + 1} width="24" height="4" rx="2" fill="#FFFFFF" />
            <ellipse cx="160" cy="230" rx="9" ry={mouthOpen * 0.38} fill="#F87171" />
          </>
        )}
      </svg>
    </div>
  );
};

export const ChaCa2DCharacter: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const sceneIndex = Math.min(2, Math.floor(frame / 200));
  const sceneFrame = frame % 200;
  const currentScene = SCENES[sceneIndex];

  const cardSpring = spring({
    frame: sceneFrame,
    fps,
    config: { damping: 14, stiffness: 100 },
  });
  const imgScale = interpolate(sceneFrame, [0, 200], [1, 1.1]);
  const cardY = interpolate(cardSpring, [0, 1], [30, 0]);
  const cardOpacity = interpolate(cardSpring, [0, 1], [0, 1]);

  return (
    <AbsoluteFill
      style={{
        backgroundColor: "#090D16",
        fontFamily,
        overflow: "hidden",
      }}
    >
      <Audio src={staticFile("media/cha_ca_voice.mp3")} />

      {/* Nền ánh sáng ấm sang trọng */}
      <AbsoluteFill
        style={{
          background:
            "radial-gradient(circle at 50% 28%, rgba(245,158,11,0.32) 0%, rgba(234,88,12,0.1) 45%, transparent 75%)",
        }}
      />

      {/* Hạt bokeh bay nhẹ */}
      {[0, 1, 2, 3, 4].map((i) => {
        const y = ((frame * (1.2 + i * 0.3) + i * 320) % 1920);
        const x = 120 + i * 210 + Math.sin(frame / 25 + i) * 30;
        return (
          <div
            key={i}
            style={{
              position: "absolute",
              left: x,
              bottom: y,
              width: 10 + i * 3,
              height: 10 + i * 3,
              borderRadius: "50%",
              backgroundColor: "rgba(251,191,36,0.28)",
              filter: "blur(2px)",
            }}
          />
        );
      })}

      {/* Header */}
      <div
        style={{
          position: "absolute",
          top: 64,
          left: 56,
          right: 56,
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
        }}
      >
        <div
          style={{
            padding: "12px 26px",
            borderRadius: 999,
            backgroundColor: "rgba(245,158,11,0.18)",
            border: "2px solid #F59E0B",
            color: "#FCD34D",
            fontSize: 25,
            fontWeight: 800,
            letterSpacing: 0.5,
          }}
        >
          {currentScene.badge}
        </div>
        <div
          style={{
            color: "#CBD5E1",
            fontSize: 24,
            fontWeight: 800,
            letterSpacing: 2,
          }}
        >
          MYB KITCHEN
        </div>
      </div>

      {/* Khung ảnh món ăn */}
      <div
        style={{
          position: "absolute",
          top: 160,
          left: 56,
          right: 56,
          height: 760,
          borderRadius: 40,
          overflow: "hidden",
          border: "3px solid rgba(251,191,36,0.55)",
          boxShadow: "0 30px 70px rgba(0,0,0,0.6)",
          transform: `translateY(${cardY}px)`,
          opacity: cardOpacity,
        }}
      >
        <Img
          src={staticFile(currentScene.img)}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${imgScale})`,
          }}
        />
        <div
          style={{
            position: "absolute",
            bottom: 0,
            left: 0,
            right: 0,
            padding: "70px 40px 36px",
            background:
              "linear-gradient(to top, rgba(9,13,22,0.96) 10%, rgba(9,13,22,0.6) 55%, transparent 100%)",
          }}
        >
          <div
            style={{
              color: "#FBBF24",
              fontSize: 52,
              fontWeight: 800,
              lineHeight: 1.15,
              marginBottom: 10,
            }}
          >
            {currentScene.title}
          </div>
          <div
            style={{
              color: "#F8FAFC",
              fontSize: 30,
              fontWeight: 500,
              lineHeight: 1.35,
            }}
          >
            {currentScene.subtitle}
          </div>
        </div>
      </div>

      {/* Nhân vật 2D + Bong bóng thoại Glassmorphism */}
      <div
        style={{
          position: "absolute",
          bottom: 36,
          left: 36,
          right: 48,
          display: "flex",
          alignItems: "flex-end",
          gap: 16,
        }}
      >
        <ChefCharacter2DPro frame={frame} fps={fps} />

        <div
          style={{
            flex: 1,
            marginBottom: 130,
            backgroundColor: "rgba(255, 255, 255, 0.96)",
            color: "#0F172A",
            padding: "28px 32px",
            borderRadius: "32px 32px 32px 6px",
            boxShadow: "0 20px 45px rgba(0,0,0,0.4)",
            fontSize: 32,
            fontWeight: 800,
            lineHeight: 1.35,
            border: "3px solid #F59E0B",
          }}
        >
          {currentScene.speech}
        </div>
      </div>
    </AbsoluteFill>
  );
};
