import React from "react";
import {
  AbsoluteFill,
  Audio,
  Img,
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

export interface MotionScene {
  title: string;
  subtitle: string;
  badge?: string;
  tag?: string;
  imageSrc?: string;
}

export interface DynamicMotionProps {
  brandName: string;
  hookTitle: string;
  hookSubtitle: string;
  ctaText: string;
  accentColor: string;
  bgColor: string;
  audioSrc?: string;
  bgmSrc?: string;
  scenes: MotionScene[];
}

export const defaultDynamicMotionProps: DynamicMotionProps = {
  brandName: "MYB KITCHEN",
  hookTitle: "CHẢ CÁ THƯỢNG HẠNG",
  hookSubtitle: "Giòn rụm bên ngoài • Thơm ngọt từng thớ cá",
  ctaText: "ĐẶT NGAY HÔM NAY",
  accentColor: "#F59E0B",
  bgColor: "#090D16",
  scenes: [
    {
      badge: "100% CÁ TƯƠI",
      tag: "CHẾ BIẾN MỖI NGÀY",
      title: "Nguyên Liệu Tuyển Chọn",
      subtitle: "Thịt cá tươi nguyên chất, giữ trọn vị ngọt tự nhiên",
      imageSrc: "media/cha_ca_1.jpg",
    },
    {
      badge: "CHIÊN VÀNG GIÒN",
      tag: "THƠM LỪNG HÀNH THÌ LÀ",
      title: "Nóng Hổi Chuẩn Vị",
      subtitle: "Chấm tương ớt hoặc ăn kèm bún đều xuất sắc",
      imageSrc: "media/cha_ca_2.jpg",
    },
    {
      badge: "GIAO NHANH 30P",
      tag: "ĐÓNG GÓI SẠCH SẼ",
      title: "Tận Tay Vẫn Còn Nóng",
      subtitle: "Hút chân không tiện lợi, đặt ngay nhận ưu đãi",
      imageSrc: "media/cha_ca_3.jpg",
    },
  ],
};

function resolveMedia(src?: string): string {
  if (!src) return "";
  if (src.startsWith("http") || src.startsWith("data:")) return src;
  return staticFile(src);
}

const FullBleedBackdrop: React.FC<{
  imageSrc?: string;
  accent: string;
  bg: string;
}> = ({ imageSrc, accent, bg }) => {
  const frame = useCurrentFrame();
  const resolved = resolveMedia(imageSrc);
  const bgScale = interpolate(frame, [0, 150], [1.18, 1.3], {
    extrapolateRight: "clamp",
  });
  const orbX = Math.sin(frame * 0.025) * 110;
  const orbY = Math.cos(frame * 0.02) * 140;

  return (
    <AbsoluteFill style={{ backgroundColor: bg, overflow: "hidden" }}>
      {resolved ? (
        <Img
          src={resolved}
          style={{
            width: "100%",
            height: "100%",
            objectFit: "cover",
            transform: `scale(${bgScale})`,
            filter: "blur(34px) brightness(0.32) saturate(1.25)",
          }}
        />
      ) : null}
      <AbsoluteFill
        style={{
          background: `radial-gradient(circle at 50% 35%, ${accent}28 0%, rgba(9,13,22,0.82) 70%, rgba(9,13,22,0.96) 100%)`,
        }}
      />
      <div
        style={{
          position: "absolute",
          width: 640,
          height: 640,
          borderRadius: "50%",
          background: `radial-gradient(circle, ${accent}44 0%, transparent 70%)`,
          top: 120 + orbY,
          left: 220 + orbX,
          filter: "blur(40px)",
        }}
      />
    </AbsoluteFill>
  );
};

const HookIntro: React.FC<{
  brandName: string;
  hookTitle: string;
  hookSubtitle: string;
  accent: string;
  heroImage?: string;
}> = ({ brandName, hookTitle, hookSubtitle, accent, heroImage }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const cardSpring = spring({
    frame,
    fps,
    config: { damping: 12, stiffness: 120 },
  });
  const tiltY = interpolate(frame, [0, 120], [-10, 8], {
    extrapolateRight: "clamp",
  });
  const tiltX = Math.sin(frame * 0.06) * 3;
  const shimmerX = interpolate(frame, [10, 65], [-500, 1200], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });
  const words = hookTitle.split(" ");
  const resolved = resolveMedia(heroImage);

  return (
    <AbsoluteFill
      style={{
        justifyContent: "center",
        alignItems: "center",
        padding: "90px 56px",
        fontFamily,
      }}
    >
      <div
        style={{
          width: "100%",
          transform: `perspective(1200px) rotateY(${tiltY}deg) rotateX(${tiltX}deg) scale(${cardSpring})`,
          background: "rgba(15, 23, 42, 0.72)",
          border: `2px solid ${accent}99`,
          borderRadius: 42,
          padding: "48px 42px",
          boxShadow: `0 30px 90px ${accent}33`,
          position: "relative",
          overflow: "hidden",
          textAlign: "center",
        }}
      >
        <div
          style={{
            position: "absolute",
            top: 0,
            bottom: 0,
            width: 180,
            left: shimmerX,
            background:
              "linear-gradient(90deg, transparent, rgba(255,255,255,0.22), transparent)",
            transform: "skewX(-20deg)",
          }}
        />

        <div
          style={{
            display: "inline-block",
            padding: "12px 32px",
            borderRadius: 999,
            background: accent,
            color: "#090D16",
            fontWeight: 800,
            fontSize: 28,
            letterSpacing: 2,
            marginBottom: 30,
          }}
        >
          {brandName}
        </div>

        {resolved ? (
          <div
            style={{
              width: "100%",
              height: 540,
              borderRadius: 28,
              overflow: "hidden",
              marginBottom: 34,
              border: `2px solid ${accent}66`,
            }}
          >
            <Img
              src={resolved}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                transform: `scale(${interpolate(frame, [0, 120], [1.04, 1.15])})`,
              }}
            />
          </div>
        ) : null}

        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            justifyContent: "center",
            gap: "12px 18px",
            marginBottom: 24,
          }}
        >
          {words.map((w, idx) => {
            const ws = spring({
              frame: Math.max(0, frame - idx * 4),
              fps,
              config: { damping: 11, stiffness: 150 },
            });
            return (
              <span
                key={idx}
                style={{
                  fontSize: 74,
                  fontWeight: 800,
                  lineHeight: 1.12,
                  color: "#FFFFFF",
                  transform: `translateY(${(1 - ws) * 36}px) scale(${ws})`,
                  opacity: ws,
                }}
              >
                {w}
              </span>
            );
          })}
        </div>

        <div
          style={{
            fontSize: 34,
            fontWeight: 500,
            color: "#E2E8F0",
            lineHeight: 1.4,
            opacity: interpolate(frame, [16, 40], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            }),
          }}
        >
          {hookSubtitle}
        </div>
      </div>
    </AbsoluteFill>
  );
};

const SceneCard: React.FC<{
  scene: MotionScene;
  index: number;
  total: number;
  brandName: string;
  accent: string;
}> = ({ scene, index, total, brandName, accent }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();

  const enter = spring({
    frame,
    fps,
    config: { damping: 13, stiffness: 120 },
  });
  const badgePop = spring({
    frame: Math.max(0, frame - 8),
    fps,
    config: { damping: 10, stiffness: 150 },
  });
  const tagPop = spring({
    frame: Math.max(0, frame - 16),
    fps,
    config: { damping: 11, stiffness: 140 },
  });

  const floatY = Math.sin(frame * 0.055 + index) * 10;
  const rotY = interpolate(
    frame,
    [0, 130],
    [index % 2 === 0 ? -7 : 7, index % 2 === 0 ? 6 : -6]
  );
  const zoomImg = interpolate(frame, [0, 130], [1.02, 1.14]);
  const resolvedSrc = resolveMedia(scene.imageSrc);
  const words = scene.title.split(" ");

  return (
    <AbsoluteFill
      style={{
        padding: "70px 52px 80px",
        justifyContent: "space-between",
        fontFamily,
      }}
    >
      {/* Top header bar */}
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          opacity: enter,
        }}
      >
        <div
          style={{
            padding: "10px 26px",
            borderRadius: 999,
            background: "rgba(255,255,255,0.12)",
            border: `1.5px solid ${accent}88`,
            color: accent,
            fontWeight: 800,
            fontSize: 26,
            letterSpacing: 1.5,
          }}
        >
          {brandName}
        </div>
        <div
          style={{
            fontSize: 28,
            fontWeight: 800,
            color: "rgba(255,255,255,0.78)",
            letterSpacing: 2,
          }}
        >
          0{index + 1} / 0{total}
        </div>
      </div>

      {/* Centerpiece 3D floating photo card with pop-out tags */}
      <div
        style={{
          position: "relative",
          width: "100%",
          transform: `perspective(1200px) translateY(${(1 - enter) * 90 + floatY}px) rotateY(${rotY}deg) scale(${0.88 + enter * 0.12})`,
          opacity: enter,
        }}
      >
        <div
          style={{
            width: "100%",
            height: 920,
            borderRadius: 38,
            overflow: "hidden",
            border: `2.5px solid ${accent}AA`,
            boxShadow: `0 32px 90px rgba(0,0,0,0.65), 0 0 60px ${accent}33`,
            background: "rgba(15, 23, 42, 0.9)",
          }}
        >
          {resolvedSrc ? (
            <Img
              src={resolvedSrc}
              style={{
                width: "100%",
                height: "100%",
                objectFit: "cover",
                transform: `scale(${zoomImg})`,
              }}
            />
          ) : (
            <div
              style={{
                width: "100%",
                height: "100%",
                background: `linear-gradient(135deg, ${accent}33, #38BDF822)`,
                display: "flex",
                justifyContent: "center",
                alignItems: "center",
              }}
            >
              <div
                style={{
                  width: 260,
                  height: 260,
                  borderRadius: "50%",
                  border: `10px dashed ${accent}`,
                  transform: `rotate(${frame * 2.2}deg)`,
                }}
              />
            </div>
          )}
        </div>

        {/* Pop-out top-left badge */}
        {scene.badge ? (
          <div
            style={{
              position: "absolute",
              top: -22,
              left: 28,
              transform: `scale(${badgePop}) rotate(-2deg)`,
              background: accent,
              color: "#090D16",
              fontWeight: 800,
              fontSize: 30,
              padding: "14px 32px",
              borderRadius: 999,
              boxShadow: `0 12px 30px ${accent}66`,
            }}
          >
            {scene.badge}
          </div>
        ) : null}

        {/* Pop-out bottom-right glass tag */}
        {scene.tag ? (
          <div
            style={{
              position: "absolute",
              bottom: -22,
              right: 28,
              transform: `scale(${tagPop}) rotate(1.5deg)`,
              background: "rgba(15, 23, 42, 0.92)",
              border: `2px solid ${accent}`,
              color: "#FFFFFF",
              fontWeight: 700,
              fontSize: 26,
              padding: "14px 30px",
              borderRadius: 22,
              boxShadow: "0 14px 35px rgba(0,0,0,0.5)",
            }}
          >
            ✦ {scene.tag}
          </div>
        ) : null}
      </div>

      {/* Bottom kinetic typography block (fills lower third cleanly) */}
      <div
        style={{
          background: "rgba(15, 23, 42, 0.78)",
          border: "1.5px solid rgba(255,255,255,0.14)",
          borderRadius: 32,
          padding: "34px 38px",
          backdropFilter: "blur(12px)",
        }}
      >
        <div
          style={{
            display: "flex",
            flexWrap: "wrap",
            gap: "8px 14px",
            marginBottom: 14,
          }}
        >
          {words.map((w, idx) => {
            const ws = spring({
              frame: Math.max(0, frame - 6 - idx * 3),
              fps,
              config: { damping: 12, stiffness: 150 },
            });
            return (
              <span
                key={idx}
                style={{
                  fontSize: 58,
                  fontWeight: 800,
                  color: "#FFFFFF",
                  lineHeight: 1.15,
                  transform: `translateY(${(1 - ws) * 24}px)`,
                  opacity: ws,
                }}
              >
                {w}
              </span>
            );
          })}
        </div>

        <div
          style={{
            fontSize: 33,
            fontWeight: 500,
            color: "#E2E8F0",
            lineHeight: 1.38,
            marginBottom: 22,
            opacity: interpolate(frame, [14, 34], [0, 1], {
              extrapolateLeft: "clamp",
              extrapolateRight: "clamp",
            }),
          }}
        >
          {scene.subtitle}
        </div>

        {/* Animated progress dots */}
        <div style={{ display: "flex", gap: 12, alignItems: "center" }}>
          {Array.from({ length: total }).map((_, di) => (
            <div
              key={di}
              style={{
                height: 10,
                width: di === index ? 56 : 16,
                borderRadius: 999,
                background: di === index ? accent : "rgba(255,255,255,0.28)",
              }}
            />
          ))}
        </div>
      </div>
    </AbsoluteFill>
  );
};

const CtaOutro: React.FC<{
  brandName: string;
  ctaText: string;
  accent: string;
}> = ({ brandName, ctaText, accent }) => {
  const frame = useCurrentFrame();
  const { fps } = useVideoConfig();
  const pop = spring({
    frame,
    fps,
    config: { damping: 10, stiffness: 130 },
  });
  const pulse = 1 + Math.sin(frame * 0.16) * 0.04;
  const shimmerX = interpolate(frame, [8, 55], [-400, 1000], {
    extrapolateLeft: "clamp",
    extrapolateRight: "clamp",
  });

  return (
    <AbsoluteFill
      style={{
        justifyContent: "center",
        alignItems: "center",
        padding: "0 64px",
        fontFamily,
      }}
    >
      <div style={{ textAlign: "center", transform: `scale(${pop})` }}>
        <div
          style={{
            fontSize: 44,
            fontWeight: 800,
            color: accent,
            letterSpacing: 3,
            marginBottom: 38,
          }}
        >
          {brandName}
        </div>
        <div
          style={{
            position: "relative",
            overflow: "hidden",
            padding: "46px 68px",
            borderRadius: 999,
            background: accent,
            color: "#090D16",
            fontSize: 54,
            fontWeight: 800,
            transform: `scale(${pulse})`,
            boxShadow: `0 24px 80px ${accent}88`,
          }}
        >
          <div
            style={{
              position: "absolute",
              top: 0,
              bottom: 0,
              width: 140,
              left: shimmerX,
              background:
                "linear-gradient(90deg, transparent, rgba(255,255,255,0.45), transparent)",
              transform: "skewX(-20deg)",
            }}
          />
          {ctaText}
        </div>
      </div>
    </AbsoluteFill>
  );
};

export const DynamicMotionPromo: React.FC<DynamicMotionProps> = (props) => {
  const frame = useCurrentFrame();
  const { durationInFrames } = useVideoConfig();
  const scenes = props.scenes?.length
    ? props.scenes
    : defaultDynamicMotionProps.scenes;

  const introFrames = 120;
  const perSceneFrames = 130;
  const outroStart = introFrames + scenes.length * perSceneFrames;

  // Pick active background photo so the ambient blur matches each scene
  let activeImg = scenes[0]?.imageSrc;
  if (frame >= introFrames && frame < outroStart) {
    const idx = Math.min(
      scenes.length - 1,
      Math.floor((frame - introFrames) / perSceneFrames)
    );
    activeImg = scenes[idx]?.imageSrc;
  } else if (frame >= outroStart) {
    activeImg = scenes[scenes.length - 1]?.imageSrc;
  }

  const topProgress = Math.min(100, (frame / Math.max(1, durationInFrames)) * 100);

  return (
    <AbsoluteFill>
      <FullBleedBackdrop
        imageSrc={activeImg}
        accent={props.accentColor}
        bg={props.bgColor}
      />
      {props.bgmSrc ? (
        <Audio src={staticFile(props.bgmSrc)} volume={0.16} />
      ) : null}
      {props.audioSrc ? <Audio src={staticFile(props.audioSrc)} /> : null}

      <Sequence from={0} durationInFrames={introFrames}>
        <HookIntro
          brandName={props.brandName}
          hookTitle={props.hookTitle}
          hookSubtitle={props.hookSubtitle}
          accent={props.accentColor}
          heroImage={scenes[0]?.imageSrc}
        />
      </Sequence>

      {scenes.map((sc, i) => (
        <Sequence
          key={i}
          from={introFrames + i * perSceneFrames}
          durationInFrames={perSceneFrames}
        >
          <SceneCard
            scene={sc}
            index={i}
            total={scenes.length}
            brandName={props.brandName}
            accent={props.accentColor}
          />
        </Sequence>
      ))}

      <Sequence from={outroStart} durationInFrames={90}>
        <CtaOutro
          brandName={props.brandName}
          ctaText={props.ctaText}
          accent={props.accentColor}
        />
      </Sequence>

      {/* Top edge progress bar */}
      <div
        style={{
          position: "absolute",
          top: 0,
          left: 0,
          height: 8,
          width: `${topProgress}%`,
          background: props.accentColor,
        }}
      />
    </AbsoluteFill>
  );
};
