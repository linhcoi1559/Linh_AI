import React from "react";
import {
  AbsoluteFill,
  Audio,
  Sequence,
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

const CaptionPill: React.FC<{ text: string; highlight?: string; dark?: boolean }> = ({
  text,
  highlight,
  dark,
}) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 14, stiffness: 160 } });
  const parts = highlight ? text.split(highlight) : [text];

  return (
    <div
      style={{
        position: "absolute",
        bottom: 130,
        left: 60,
        right: 60,
        display: "flex",
        justifyContent: "center",
        transform: `translateY(${(1 - pop) * 26}px) scale(${0.92 + pop * 0.08})`,
        opacity: pop,
      }}
    >
      <div
        style={{
          background: dark ? "rgba(15,23,42,0.92)" : "#FFFFFF",
          border: dark ? "1.5px solid rgba(255,255,255,0.16)" : "1px solid #E2E8F0",
          borderRadius: 999,
          padding: "22px 44px",
          boxShadow: "0 18px 45px rgba(15, 23, 42, 0.14)",
          fontSize: 38,
          fontWeight: 800,
          color: dark ? "#F8FAFC" : "#0F172A",
          textAlign: "center",
          fontFamily,
        }}
      >
        {parts.length === 2 ? (
          <>
            {parts[0]}
            <span style={{ color: "#F97316" }}>{highlight}</span>
            {parts[1]}
          </>
        ) : (
          text
        )}
      </div>
    </div>
  );
};

// Scene 1: Light Paper Aesthetic (matching @khanhvu_ai video-shotcraft)
const SceneLightSearchNode: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const card1 = spring({ frame, fps, config: { damping: 12, stiffness: 130 } });
  const lineProg = interpolate(frame, [18, 48], [0, 1], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const nodeL = spring({
    frame: Math.max(0, frame - 32),
    fps,
    config: { damping: 12, stiffness: 140 },
  });
  const nodeR = spring({
    frame: Math.max(0, frame - 42),
    fps,
    config: { damping: 12, stiffness: 140 },
  });
  const typedCount = Math.floor(
    interpolate(frame, [8, 44], [0, 15], {
      extrapolateLeft: "clamp",
      extrapolateRight: "clamp",
    })
  );
  const titleText = "video-shotcraft".slice(0, typedCount);

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 30%, #FFFFFF 0%, #EFF6FF 100%)",
        fontFamily,
        justifyContent: "center",
        alignItems: "center",
        padding: "0 60px",
      }}
    >
      <div
        style={{
          fontSize: 28,
          fontWeight: 700,
          letterSpacing: 6,
          color: "#64748B",
          marginBottom: 28,
          opacity: card1,
        }}
      >
        MYB STUDIO • SHOTCRAFT
      </div>

      {/* Main Search-style Pill Box */}
      <div
        style={{
          width: "100%",
          background: "#FFFFFF",
          border: "4px solid #2563EB",
          borderRadius: 34,
          padding: "36px 48px",
          boxShadow: "0 24px 60px rgba(37, 99, 235, 0.14)",
          textAlign: "center",
          transform: `scale(${card1})`,
          marginBottom: 40,
        }}
      >
        <span
          style={{
            fontSize: 78,
            fontWeight: 800,
            color: "#0F172A",
            letterSpacing: -1,
          }}
        >
          {titleText}
        </span>
        <span
          style={{
            display: "inline-block",
            width: 10,
            height: 74,
            background: "#2563EB",
            marginLeft: 8,
            verticalAlign: "middle",
            opacity: Math.floor(frame / 15) % 2 === 0 ? 1 : 0,
          }}
        />
      </div>

      {/* Animated SVG Connector Wires */}
      <svg width="860" height="120" viewBox="0 0 860 120" style={{ marginBottom: 10 }}>
        <path
          d="M 430 0 C 430 60, 200 40, 200 120"
          fill="none"
          stroke="#60A5FA"
          strokeWidth="6"
          strokeDasharray="360"
          strokeDashoffset={360 * (1 - lineProg)}
        />
        <path
          d="M 430 0 C 430 60, 660 40, 660 120"
          fill="none"
          stroke="#60A5FA"
          strokeWidth="6"
          strokeDasharray="360"
          strokeDashoffset={360 * (1 - lineProg)}
        />
      </svg>

      {/* Two Connected Nodes */}
      <div style={{ display: "flex", gap: 36, width: "100%" }}>
        <div
          style={{
            flex: 1,
            background: "#0F172A",
            borderRadius: 30,
            padding: "38px 36px",
            boxShadow: "0 24px 55px rgba(15,23,42,0.22)",
            transform: `translateY(${(1 - nodeL) * 40}px) scale(${nodeL})`,
            opacity: nodeL,
          }}
        >
          <div style={{ color: "#94A3B8", fontSize: 24, fontWeight: 700, marginBottom: 14 }}>
            ENGINE 01
          </div>
          <div style={{ color: "#4ADE80", fontSize: 44, fontWeight: 800, marginBottom: 10 }}>
            Remotion 60fps
          </div>
          <div style={{ color: "#CBD5E1", fontSize: 28, fontWeight: 500 }}>
            Dựng chuyển động mượt
          </div>
        </div>

        <div
          style={{
            flex: 1,
            background: "#0F172A",
            borderRadius: 30,
            padding: "38px 36px",
            boxShadow: "0 24px 55px rgba(15,23,42,0.22)",
            transform: `translateY(${(1 - nodeR) * 40}px) scale(${nodeR})`,
            opacity: nodeR,
          }}
        >
          <div style={{ color: "#94A3B8", fontSize: 24, fontWeight: 700, marginBottom: 14 }}>
            ENGINE 02
          </div>
          <div style={{ color: "#38BDF8", fontSize: 44, fontWeight: 800, marginBottom: 10 }}>
            Vbee + SFX
          </div>
          <div style={{ color: "#CBD5E1", fontSize: 28, fontWeight: 500 }}>
            Giọng đọc & nhạc nền
          </div>
        </div>
      </div>

      <CaptionPill text="Bộ công cụ làm video tự động 0 đồng" highlight="0 đồng" />
    </AbsoluteFill>
  );
};

// Scene 2: Dark Repo Review Aesthetic (matching @aidev.repo)
const SceneDarkRepoCard: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const pop = spring({ frame, fps, config: { damping: 12, stiffness: 125 } });
  const stat1 = spring({
    frame: Math.max(0, frame - 12),
    fps,
    config: { damping: 12, stiffness: 140 },
  });
  const stat2 = spring({
    frame: Math.max(0, frame - 24),
    fps,
    config: { damping: 12, stiffness: 140 },
  });
  const term = spring({
    frame: Math.max(0, frame - 36),
    fps,
    config: { damping: 14, stiffness: 130 },
  });

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 20% 20%, #0F292E 0%, #070D14 75%)",
        fontFamily,
        padding: "160px 64px",
        justifyContent: "flex-start",
      }}
    >
      <div
        style={{
          display: "inline-block",
          alignSelf: "flex-start",
          padding: "12px 28px",
          borderRadius: 999,
          background: "rgba(249, 115, 22, 0.14)",
          border: "1.5px solid rgba(249, 115, 22, 0.45)",
          color: "#FB923C",
          fontSize: 26,
          fontWeight: 700,
          letterSpacing: 2,
          marginBottom: 34,
          opacity: pop,
        }}
      >
        ● MYB MEDIA • AUTOMATION
      </div>

      <div
        style={{
          fontSize: 108,
          fontWeight: 800,
          color: "#FFFFFF",
          lineHeight: 1.05,
          letterSpacing: -2,
          marginBottom: 32,
          transform: `translateY(${(1 - pop) * 40}px)`,
          opacity: pop,
        }}
      >
        SHOTCRAFT
      </div>

      {/* Badges row */}
      <div
        style={{
          display: "flex",
          flexWrap: "wrap",
          gap: 16,
          marginBottom: 46,
          opacity: stat1,
          transform: `translateY(${(1 - stat1) * 20}px)`,
        }}
      >
        {["★ 124+ Shot Recipes", "60 FPS", "Tiếng Việt Chuẩn", "Tự Động 100%"].map(
          (b, idx) => (
            <div
              key={idx}
              style={{
                padding: "14px 26px",
                borderRadius: 999,
                background: "rgba(255,255,255,0.08)",
                border: "1px solid rgba(255,255,255,0.16)",
                color: idx === 0 ? "#FACC15" : "#E2E8F0",
                fontSize: 28,
                fontWeight: 700,
              }}
            >
              {b}
            </div>
          )
        )}
      </div>

      <div
        style={{
          fontSize: 78,
          fontWeight: 800,
          color: "#F97316",
          marginBottom: 18,
          opacity: stat1,
        }}
      >
        Miễn phí 100%
      </div>
      <div
        style={{
          fontSize: 38,
          fontWeight: 500,
          color: "#CBD5E1",
          lineHeight: 1.4,
          marginBottom: 52,
          opacity: stat1,
        }}
      >
        Tạo video Motion Graphics trực tiếp trên máy, xuất bản gửi thẳng Telegram.
      </div>

      {/* Stat highlight box */}
      <div
        style={{
          background: "rgba(16, 185, 129, 0.1)",
          border: "1.5px solid rgba(16, 185, 129, 0.4)",
          borderRadius: 28,
          padding: "32px 38px",
          display: "flex",
          alignItems: "center",
          gap: 28,
          marginBottom: 44,
          transform: `scale(${stat2})`,
          opacity: stat2,
        }}
      >
        <div style={{ fontSize: 82, fontWeight: 800, color: "#34D399" }}>317+</div>
        <div style={{ fontSize: 32, fontWeight: 600, color: "#E2E8F0", lineHeight: 1.35 }}>
          Skill tự động hóa nội dung, dựng video & kiểm soát chất lượng
        </div>
      </div>

      {/* Terminal command card */}
      <div
        style={{
          background: "#0B111A",
          border: "1.5px solid rgba(255,255,255,0.14)",
          borderRadius: 22,
          padding: "28px 34px",
          fontFamily: "monospace",
          fontSize: 32,
          color: "#FBBF24",
          transform: `translateY(${(1 - term) * 30}px)`,
          opacity: term,
        }}
      >
        $ mybis render --60fps --auto-send
      </div>

      <CaptionPill text="Chạy mượt ngay trên laptop hiện tại" highlight="ngay trên laptop" dark />
    </AbsoluteFill>
  );
};

// Scene 3: Clean End CTA Card
const SceneCleanOutro: React.FC = () => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({ frame, fps, config: { damping: 11, stiffness: 130 } });
  const pulse = 1 + Math.sin(frame * 0.16) * 0.035;

  return (
    <AbsoluteFill
      style={{
        background: "radial-gradient(circle at 50% 45%, #1E293B 0%, #090D16 100%)",
        fontFamily,
        justifyContent: "center",
        alignItems: "center",
        padding: "0 72px",
      }}
    >
      <div style={{ textAlign: "center", transform: `scale(${pop})` }}>
        <div
          style={{
            fontSize: 38,
            fontWeight: 700,
            color: "#38BDF8",
            letterSpacing: 4,
            marginBottom: 28,
          }}
        >
          MYB MEDIA AI
        </div>
        <div
          style={{
            fontSize: 84,
            fontWeight: 800,
            color: "#FFFFFF",
            lineHeight: 1.15,
            marginBottom: 56,
          }}
        >
          Nhắn 1 câu,
          <br />
          <span style={{ color: "#F97316" }}>Xong video ngay!</span>
        </div>
        <div
          style={{
            display: "inline-block",
            background: "#F97316",
            color: "#FFFFFF",
            fontSize: 46,
            fontWeight: 800,
            padding: "36px 64px",
            borderRadius: 999,
            transform: `scale(${pulse})`,
            boxShadow: "0 20px 60px rgba(249, 115, 22, 0.5)",
          }}
        >
          THỬ NGAY TRÊN TELEGRAM
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const ShotcraftCleanDemo: React.FC = () => {
  return (
    <AbsoluteFill>
      <Audio src={staticFile("audio/bgm-tech-house.mp3")} volume={0.18} />
      <Sequence from={0} durationInFrames={1}>
        <Audio src={staticFile("audio/whoosh.wav")} volume={0.6} />
      </Sequence>
      <Sequence from={180} durationInFrames={1}>
        <Audio src={staticFile("audio/impact.wav")} volume={0.5} />
      </Sequence>
      <Sequence from={390} durationInFrames={1}>
        <Audio src={staticFile("audio/pop.wav")} volume={0.6} />
      </Sequence>

      <Sequence from={0} durationInFrames={180}>
        <SceneLightSearchNode />
      </Sequence>
      <Sequence from={180} durationInFrames={210}>
        <SceneDarkRepoCard />
      </Sequence>
      <Sequence from={390} durationInFrames={150}>
        <SceneCleanOutro />
      </Sequence>
    </AbsoluteFill>
  );
};
