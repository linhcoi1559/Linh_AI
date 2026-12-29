import json
import os

SCRATCH = r"C:\Users\DELL\.gemini\antigravity\brain\52c2c96a-5827-4af5-b23c-e6c418706c33\scratch"
TIMELINE_PATH = os.path.join(SCRATCH, "miko_audio", "timeline.json")
HTML_OUT = os.path.join(SCRATCH, "miko_scene.html")

with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
    timeline_data = json.load(f)

TIMELINE_JSON = json.dumps(timeline_data, ensure_ascii=False)

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<title>Miko Style 3D Animation — Điều Gì Xảy Ra Nếu Ngủ Gật Là Mất Mạng?</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 1280px;
    height: 720px;
    overflow: hidden;
    background: #05050a;
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    user-select: none;
  }
  #stage {
    position: relative;
    width: 1280px;
    height: 720px;
    background: #05050a;
    overflow: hidden;
  }
  #webgl-canvas {
    position: absolute;
    top: 0; left: 0;
    width: 1280px;
    height: 720px;
    display: block;
  }
  #fx-canvas {
    position: absolute;
    top: 0; left: 0;
    width: 1280px;
    height: 720px;
    pointer-events: none;
  }
  /* Cinematic Letterbox Bars like @MikoIf (hq1, hq2, hq3) */
  .letterbox-top {
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 54px;
    background: #000000;
    z-index: 10;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding: 0 28px;
    border-bottom: 2px solid rgba(255,255,255,0.08);
  }
  .letterbox-bottom {
    position: absolute;
    bottom: 0; left: 0; right: 0;
    height: 78px;
    background: #000000;
    z-index: 10;
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 0 40px;
    border-top: 2px solid rgba(255,255,255,0.08);
  }
  .channel-badge {
    display: flex;
    align-items: center;
    gap: 10px;
    color: #e2e8f0;
    font-weight: 800;
    font-size: 14px;
    letter-spacing: 0.04em;
  }
  .channel-dot {
    width: 10px; height: 10px;
    border-radius: 50%;
    background: #facc15;
    box-shadow: 0 0 10px #facc15;
  }
  .scene-tag {
    color: #fde047;
    font-size: 13px;
    font-weight: 800;
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }
  .sub-box {
    background: rgba(15, 18, 30, 0.92);
    border: 2px solid rgba(250, 204, 21, 0.55);
    padding: 8px 28px;
    border-radius: 999px;
    color: #ffffff;
    font-size: 21px;
    font-weight: 800;
    letter-spacing: 0.015em;
    text-align: center;
    text-shadow: 0 2px 6px rgba(0,0,0,0.95);
    box-shadow: 0 8px 25px rgba(0,0,0,0.65);
    max-width: 1140px;
  }
</style>
<script src="three.min.js"></script>
</head>
<body>
<div id="stage">
  <canvas id="webgl-canvas" width="1280" height="720"></canvas>
  <canvas id="fx-canvas" width="1280" height="720"></canvas>
  <div class="letterbox-top">
    <div class="channel-badge">
      <span class="channel-dot"></span>
      <span>MIKO 3D CEL-SHADED STORYTELLING • GIẢ ĐỊNH KỊCH TÍNH</span>
    </div>
    <div class="scene-tag" id="scene-title-el">CẢNH 1: TIẾT HỌC THỨ 5 ĐỊNH MỆNH</div>
  </div>
  <div class="letterbox-bottom">
    <div class="sub-box" id="subtitle-el">Chuyện gì sẽ xảy ra... nếu chỉ cần chợp mắt ngủ gật, bạn sẽ mất mạng ngay lập tức?</div>
  </div>
</div>

<script>
const TIMELINE = __TIMELINE_JSON__;

const canvas = document.getElementById('webgl-canvas');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setSize(1280, 720, false);
renderer.setPixelRatio(1);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;

const fxCanvas = document.getElementById('fx-canvas');
const fxCtx = fxCanvas.getContext('2d');

const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(38, 1280 / 720, 0.1, 120);

function createToonGradient() {
  const c = document.createElement('canvas');
  c.width = 4; c.height = 1;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#434861'; ctx.fillRect(0, 0, 1, 1);
  ctx.fillStyle = '#7c83a3'; ctx.fillRect(1, 0, 1, 1);
  ctx.fillStyle = '#cbd2ec'; ctx.fillRect(2, 0, 1, 1);
  ctx.fillStyle = '#ffffff'; ctx.fillRect(3, 0, 1, 1);
  const tex = new THREE.CanvasTexture(c);
  tex.minFilter = THREE.NearestFilter;
  tex.magFilter = THREE.NearestFilter;
  return tex;
}
const toonGrad = createToonGradient();
const outlineMat = new THREE.MeshBasicMaterial({ color: 0x09080d, side: THREE.BackSide });
const thickOutlineMat = new THREE.MeshBasicMaterial({ color: 0x050408, side: THREE.BackSide });

function addToonMesh(parent, geom, colorHex, outlineScale = 1.055, castShadow = true, receiveShadow = true) {
  const group = new THREE.Group();
  const mat = new THREE.MeshToonMaterial({ color: colorHex, gradientMap: toonGrad });
  const mesh = new THREE.Mesh(geom, mat);
  mesh.castShadow = castShadow;
  mesh.receiveShadow = receiveShadow;
  group.add(mesh);

  if (outlineScale > 1.0) {
    const outMesh = new THREE.Mesh(geom, outlineMat);
    outMesh.scale.set(outlineScale, outlineScale, outlineScale);
    group.add(outMesh);
  }
  parent.add(group);
  return { group, mesh, mat };
}

// 2:1 Equirectangular CanvasTexture on 3D White Sphere Head -> Zero horizontal distortion!
class MikoCharacter {
  constructor(opts = {}) {
    this.opts = Object.assign({
      skinColor: '#ffffff',
      hoodieColor: 0xfacc15,
      pantsColor: 0x1e293b,
      hasPurpleCurl: false,
      hasDrawstrings: false,
      hairType: 'none',
      hairColor: 0x6b4423,
      scale: 1.0
    }, opts);

    this.root = new THREE.Group();
    this.root.scale.setScalar(this.opts.scale);

    // 1024x512 (2:1) matches SphereGeometry equirectangular UV mapping cleanly!
    this.faceCanvas = document.createElement('canvas');
    this.faceCanvas.width = 1024;
    this.faceCanvas.height = 512;
    this.faceCtx = this.faceCanvas.getContext('2d');
    this.faceTex = new THREE.CanvasTexture(this.faceCanvas);

    // Torso
    this.torsoGroup = new THREE.Group();
    this.torsoGroup.position.set(0, 1.05, 0);
    this.root.add(this.torsoGroup);

    const torsoGeom = new THREE.CylinderGeometry(0.46, 0.58, 1.28, 20);
    this.torsoObj = addToonMesh(this.torsoGroup, torsoGeom, this.opts.hoodieColor, 1.06);

    // Neck
    const neckGeom = new THREE.CylinderGeometry(0.16, 0.18, 0.28, 16);
    const neckObj = addToonMesh(this.torsoGroup, neckGeom, 0xf1f5f9, 1.08);
    neckObj.group.position.set(0, 0.72, 0);

    // White Hoodie Drawstrings (hq2, hq3, yt_thumb)
    if (this.opts.hasDrawstrings) {
      const strGeom = new THREE.CylinderGeometry(0.035, 0.035, 0.52, 10);
      const sL = addToonMesh(this.torsoGroup, strGeom, 0xffffff, 1.18);
      sL.group.position.set(-0.13, 0.22, 0.49);
      sL.group.rotation.z = 0.04;
      const sR = addToonMesh(this.torsoGroup, strGeom, 0xffffff, 1.18);
      sR.group.position.set(0.13, 0.22, 0.49);
      sR.group.rotation.z = -0.04;

      const hoodGeom = new THREE.TorusGeometry(0.38, 0.12, 12, 24);
      const hood = addToonMesh(this.torsoGroup, hoodGeom, this.opts.hoodieColor, 1.07);
      hood.group.position.set(0, 0.62, -0.04);
      hood.group.rotation.x = Math.PI / 2 + 0.15;
    }

    // Head Group
    this.headGroup = new THREE.Group();
    this.headGroup.position.set(0, 1.48, 0);
    this.torsoGroup.add(this.headGroup);

    const headGeom = new THREE.SphereGeometry(0.78, 36, 28);
    this.headMat = new THREE.MeshToonMaterial({
      map: this.faceTex,
      gradientMap: toonGrad
    });
    this.headMesh = new THREE.Mesh(headGeom, this.headMat);
    this.headMesh.rotation.y = -Math.PI / 2;
    this.headMesh.castShadow = true;
    this.headMesh.receiveShadow = true;
    this.headGroup.add(this.headMesh);

    const headOut = new THREE.Mesh(headGeom, thickOutlineMat);
    headOut.scale.setScalar(1.055);
    this.headGroup.add(headOut);

    // Signature Purple Hair Curl for Miko (yt_thumb)
    if (this.opts.hasPurpleCurl) {
      const curlGroup = new THREE.Group();
      curlGroup.position.set(0.04, 0.78, 0.25);
      const c1 = addToonMesh(curlGroup, new THREE.TorusGeometry(0.18, 0.075, 12, 24, Math.PI * 1.45), 0x7e22ce, 1.12);
      c1.group.rotation.z = 0.4;
      this.headGroup.add(curlGroup);
    }

    // Hair variations
    if (this.opts.hairType === 'brownBob') {
      const hairGeom = new THREE.SphereGeometry(0.83, 24, 20, 0, Math.PI * 2, 0, Math.PI * 0.56);
      const h = addToonMesh(this.headGroup, hairGeom, this.opts.hairColor, 1.05);
      h.group.rotation.x = -0.18;
      const sideGeom = new THREE.BoxGeometry(0.24, 0.68, 0.48);
      const s1 = addToonMesh(this.headGroup, sideGeom, this.opts.hairColor, 1.06);
      s1.group.position.set(-0.68, -0.08, 0.12);
      const s2 = addToonMesh(this.headGroup, sideGeom, this.opts.hairColor, 1.06);
      s2.group.position.set(0.68, -0.08, 0.12);
    } else if (this.opts.hairType === 'greenHijab') {
      const hijGeom = new THREE.SphereGeometry(0.85, 28, 24, 0, Math.PI * 2, 0, Math.PI * 0.72);
      const hij = addToonMesh(this.headGroup, hijGeom, 0x2dd4bf, 1.055);
      hij.group.rotation.x = -0.28;
      const wrapGeom = new THREE.CylinderGeometry(0.55, 0.62, 0.38, 20);
      const wrap = addToonMesh(this.headGroup, wrapGeom, 0x14b8a6, 1.06);
      wrap.group.position.set(0, -0.66, 0.04);
    } else if (this.opts.hairType === 'dadHair') {
      const dadGeom = new THREE.SphereGeometry(0.81, 24, 20, 0, Math.PI * 2, 0, Math.PI * 0.46);
      const dh = addToonMesh(this.headGroup, dadGeom, 0x27201c, 1.05);
      dh.group.rotation.x = -0.22;
    }

    // Arms
    this.leftArmPivot = new THREE.Group();
    this.leftArmPivot.position.set(-0.54, 0.46, 0);
    this.torsoGroup.add(this.leftArmPivot);
    const armGeom = new THREE.CylinderGeometry(0.14, 0.12, 0.92, 14);
    this.leftArm = addToonMesh(this.leftArmPivot, armGeom, this.opts.hoodieColor, 1.08);
    this.leftArm.group.position.set(0, -0.4, 0);
    this.leftHand = addToonMesh(this.leftArmPivot, new THREE.SphereGeometry(0.15, 16, 16), 0xffffff, 1.1);
    this.leftHand.group.position.set(0, -0.88, 0);

    this.rightArmPivot = new THREE.Group();
    this.rightArmPivot.position.set(0.54, 0.46, 0);
    this.torsoGroup.add(this.rightArmPivot);
    this.rightArm = addToonMesh(this.rightArmPivot, armGeom, this.opts.hoodieColor, 1.08);
    this.rightArm.group.position.set(0, -0.4, 0);
    this.rightHand = addToonMesh(this.rightArmPivot, new THREE.SphereGeometry(0.15, 16, 16), 0xffffff, 1.1);
    this.rightHand.group.position.set(0, -0.88, 0);

    this.updateFace({});
  }

  updateFace(state = {}) {
    const {
      eyeOpen = 1.0,
      mouthOpen = 0.0,
      mouthStyle = 'normal',
      eyeBags = 0.0,
      matchsticks = false,
      sweat = 0.0,
      cracks = 0.0,
      lookX = 0.0,
      lookY = 0.0
    } = state;

    const ctx = this.faceCtx;
    const W = 1024, H = 512;
    ctx.clearRect(0, 0, W, H);

    ctx.fillStyle = cracks > 0.2 ? '#9ca3af' : this.opts.skinColor;
    ctx.fillRect(0, 0, W, H);

    // Center of front hemisphere on 1024x512 equirectangular texture is (512, 260)
    const cx = 512, cy = 260;
    const eyeLX = cx - 54, eyeRX = cx + 54, eyeY = cy - 14;

    // 1. Purple Insomnia Eye Bags
    if (eyeBags > 0.01) {
      ctx.save();
      ctx.globalAlpha = Math.min(1, eyeBags);
      for (let ex of [eyeLX, eyeRX]) {
        const grad = ctx.createRadialGradient(ex, eyeY + 10, 8, ex, eyeY + 12, 44);
        grad.addColorStop(0, '#9333ea');
        grad.addColorStop(0.65, '#c084fc');
        grad.addColorStop(1, 'rgba(192,132,252,0)');
        ctx.fillStyle = grad;
        ctx.beginPath(); ctx.ellipse(ex, eyeY + 10, 42, 30, 0, 0, Math.PI * 2); ctx.fill();

        ctx.strokeStyle = '#581c87';
        ctx.lineWidth = 4;
        ctx.beginPath(); ctx.arc(ex, eyeY + 8, 28, 0.25, Math.PI - 0.25); ctx.stroke();
      }
      ctx.restore();
    }

    // 2. Eyes
    for (let side of [-1, 1]) {
      const ex = side === -1 ? eyeLX : eyeRX;
      ctx.save();
      if (eyeOpen <= 0.08) {
        ctx.strokeStyle = '#0f0e17';
        ctx.lineWidth = 7.5;
        ctx.lineCap = 'round';
        ctx.beginPath();
        ctx.arc(ex, eyeY + 4, 22, 0.15 * Math.PI, 0.85 * Math.PI);
        ctx.stroke();
      } else {
        const rx = 28;
        const ry = Math.max(5, Math.min(30, 24 * eyeOpen));
        ctx.fillStyle = matchsticks ? '#fee2e2' : '#ffffff';
        ctx.strokeStyle = '#0f0e17';
        ctx.lineWidth = 6;
        ctx.beginPath();
        ctx.ellipse(ex, eyeY, rx, ry, 0, 0, Math.PI * 2);
        ctx.fill();
        ctx.stroke();

        // Pupil
        const pRadius = eyeOpen > 1.1 ? 6.5 : 10.5;
        ctx.fillStyle = '#0f0e17';
        ctx.beginPath();
        ctx.arc(ex + lookX * 9, eyeY + lookY * 6, pRadius, 0, Math.PI * 2);
        ctx.fill();

        // Highlight
        ctx.fillStyle = '#ffffff';
        ctx.beginPath();
        ctx.arc(ex + lookX * 9 - 3.5, eyeY + lookY * 6 - 3.5, 3.2, 0, Math.PI * 2);
        ctx.fill();

        // Drowsy upper eyelid
        if (eyeOpen < 0.75 || matchsticks) {
          const lidDrop = matchsticks ? 0.32 : (1.0 - eyeOpen);
          ctx.fillStyle = eyeBags > 0.3 ? '#a855f7' : '#cbd5e1';
          ctx.beginPath();
          ctx.ellipse(ex, eyeY - ry * (1 - lidDrop * 0.85), rx, ry * 0.52, 0, Math.PI, Math.PI * 2);
          ctx.fill();
          ctx.stroke();
        }

        // Matchsticks propping eyes open (Scene 5 homage to yt_thumb.jpg)
        if (matchsticks) {
          const mx = ex + side * 11;
          ctx.fillStyle = '#fde047';
          ctx.strokeStyle = '#1e1b4b';
          ctx.lineWidth = 3.2;
          ctx.fillRect(mx - 4, eyeY - ry + 2, 8, ry * 2 - 4);
          ctx.strokeRect(mx - 4, eyeY - ry + 2, 8, ry * 2 - 4);
          ctx.fillStyle = '#ef4444';
          ctx.beginPath();
          ctx.arc(mx, eyeY - ry + 5, 5, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      ctx.restore();
    }

    // 3. Eyebrows
    ctx.save();
    ctx.strokeStyle = '#0f0e17';
    ctx.lineWidth = 9;
    ctx.lineCap = 'round';
    const browTilt = (mouthStyle === 'scream' || eyeBags > 0.4) ? 0.35 : -0.05;
    ctx.beginPath();
    ctx.moveTo(eyeLX - 26, eyeY - 30 + browTilt * 24);
    ctx.lineTo(eyeLX + 22, eyeY - 34 - browTilt * 18);
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(eyeRX - 22, eyeY - 34 - browTilt * 18);
    ctx.lineTo(eyeRX + 26, eyeY - 30 + browTilt * 24);
    ctx.stroke();
    ctx.restore();

    // 4. Mouth
    const my = cy + 42;
    ctx.save();
    ctx.strokeStyle = '#0f0e17';
    ctx.fillStyle = '#450a0a';
    ctx.lineWidth = 6.5;
    ctx.lineCap = 'round';

    if (mouthStyle === 'squiggly') {
      // Exact '~' mouth from hq3.jpg!
      ctx.beginPath();
      ctx.moveTo(cx - 22, my);
      ctx.bezierCurveTo(cx - 10, my - 15, cx + 10, my + 15, cx + 22, my - 4);
      ctx.stroke();
    } else if (mouthStyle === 'yawn') {
      ctx.beginPath();
      ctx.ellipse(cx, my + 4, 20, 26, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
    } else if (mouthStyle === 'scream') {
      const hOpen = 24 + mouthOpen * 14;
      ctx.beginPath();
      ctx.moveTo(cx - 42, my + 12);
      ctx.quadraticCurveTo(cx, my - hOpen, cx + 42, my + 12);
      ctx.quadraticCurveTo(cx, my + hOpen * 0.65, cx - 42, my + 12);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#f43f5e';
      ctx.beginPath();
      ctx.arc(cx, my + 9, 20, 0, Math.PI, true);
      ctx.fill();
    } else if (mouthOpen > 0.08) {
      const mh = 6 + mouthOpen * 20;
      const mw = 20 + mouthOpen * 10;
      ctx.beginPath();
      ctx.ellipse(cx, my, mw, mh, 0, 0, Math.PI * 2);
      ctx.fill();
      ctx.stroke();
      ctx.fillStyle = '#fb7185';
      ctx.beginPath();
      ctx.arc(cx, my + mh * 0.35, mw * 0.55, 0, Math.PI);
      ctx.fill();
    } else {
      ctx.beginPath();
      if (eyeBags > 0.3) {
        ctx.arc(cx, my + 14, 20, Math.PI * 1.18, Math.PI * 1.82);
      } else {
        ctx.arc(cx, my - 6, 18, Math.PI * 0.2, Math.PI * 0.8);
      }
      ctx.stroke();
    }
    ctx.restore();

    // 5. Sweat Drops
    if (sweat > 0.1) {
      ctx.save();
      ctx.fillStyle = '#bae6fd';
      ctx.strokeStyle = '#2563eb';
      ctx.lineWidth = 3;
      const drops = [
        [cx - 78, eyeY - 38],
        [cx + 80, eyeY - 24],
        [cx - 88, eyeY + 20],
        [cx + 84, eyeY + 28]
      ];
      for (let [dx, dy] of drops) {
        ctx.beginPath();
        ctx.moveTo(dx, dy - 12);
        ctx.quadraticCurveTo(dx + 9, dy + 5, dx, dy + 12);
        ctx.quadraticCurveTo(dx - 9, dy + 5, dx, dy - 12);
        ctx.fill();
        ctx.stroke();
      }
      ctx.restore();
    }

    // 6. Cracks
    if (cracks > 0.1) {
      ctx.save();
      ctx.strokeStyle = '#111827';
      ctx.lineWidth = 4.5;
      ctx.beginPath();
      ctx.moveTo(cx - 60, eyeY - 60);
      ctx.lineTo(cx - 42, eyeY - 28);
      ctx.lineTo(cx - 64, eyeY - 8);
      ctx.moveTo(cx - 42, eyeY - 28);
      ctx.lineTo(cx - 20, eyeY - 18);
      ctx.stroke();
      ctx.restore();
    }

    this.faceTex.needsUpdate = true;
  }
}

// Lights
const ambientLight = new THREE.AmbientLight(0x8b95c9, 0.72);
scene.add(ambientLight);
const keyLight = new THREE.DirectionalLight(0xfffbeb, 1.15);
keyLight.position.set(8, 12, 8);
keyLight.castShadow = true;
scene.add(keyLight);
const rimLight = new THREE.PointLight(0xa855f7, 0.9, 25);
rimLight.position.set(-6, 6, -4);
scene.add(rimLight);

function createDeskSet() {
  const g = new THREE.Group();
  const top = addToonMesh(g, new THREE.BoxGeometry(1.85, 0.12, 1.15), 0xc28e5c, 1.04);
  top.group.position.set(0, 1.15, 0.55);
  for (let lx of [-0.78, 0.78]) {
    for (let lz of [0.08, 0.98]) {
      const leg = addToonMesh(g, new THREE.CylinderGeometry(0.05, 0.05, 1.15, 8), 0x475569, 1.08);
      leg.group.position.set(lx, 0.57, lz);
    }
  }
  const back = addToonMesh(g, new THREE.BoxGeometry(1.25, 0.6, 0.12), 0x334155, 1.05);
  back.group.position.set(0, 1.08, -0.48);
  return g;
}

// ============================================================================
// SCENE 1 & 2: THE CLASSROOM (Homage to hq1.jpg)
// ============================================================================
const classroomGroup = new THREE.Group();
scene.add(classroomGroup);

const floor1 = addToonMesh(classroomGroup, new THREE.BoxGeometry(26, 0.4, 26), 0x3b4262, 1.0);
floor1.group.position.set(0, -0.2, 0);
const backWall1 = addToonMesh(classroomGroup, new THREE.BoxGeometry(26, 12, 0.4), 0x4b5578, 1.0);
backWall1.group.position.set(0, 5.8, -7.5);
const rightWall1 = addToonMesh(classroomGroup, new THREE.BoxGeometry(0.4, 12, 26), 0x5c678d, 1.0);
rightWall1.group.position.set(6.8, 5.8, 0);

// Bulletin board on back wall
const board = addToonMesh(classroomGroup, new THREE.BoxGeometry(6.2, 2.6, 0.18), 0x7c4a27, 1.03);
board.group.position.set(-3.2, 4.4, -7.2);
const paperColors = [0xef4444, 0x3b82f6, 0xfef08a, 0xffffff];
for (let i = 0; i < 4; i++) {
  const p = addToonMesh(classroomGroup, new THREE.BoxGeometry(0.95, 1.15, 0.06), paperColors[i], 1.04);
  p.group.position.set(-5.1 + i * 1.25, 4.4 + (i % 2) * 0.15, -7.08);
}

// Windows with Venetian Blinds on Right Wall
for (let wz of [-3.5, 1.2]) {
  const winFrame = addToonMesh(classroomGroup, new THREE.BoxGeometry(0.22, 3.8, 3.4), 0xdbeafe, 1.03);
  winFrame.group.position.set(6.55, 4.5, wz);
  const glass = new THREE.Mesh(new THREE.BoxGeometry(0.1, 3.4, 3.1), new THREE.MeshBasicMaterial({ color: 0xfde68a }));
  glass.position.set(6.48, 4.5, wz);
  classroomGroup.add(glass);
  for (let b = 0; b < 9; b++) {
    const slat = addToonMesh(classroomGroup, new THREE.BoxGeometry(0.16, 0.08, 3.2), 0x94a3b8, 1.0);
    slat.group.position.set(6.42, 2.9 + b * 0.38, wz);
  }
}

// Foreground Center Student in Grey Hoodie Yawning (hq1.jpg)
const fgYawner = new MikoCharacter({ hoodieColor: 0x94a3b8, hairType: 'brownBob', hairColor: 0x784421, scale: 0.96 });
fgYawner.root.position.set(-0.25, 0, 2.1);
classroomGroup.add(fgYawner.root);
const deskFg = createDeskSet();
deskFg.position.set(-0.25, 0, 2.1);
classroomGroup.add(deskFg);

// Foreground Right Girl in Green Hijab (hq1.jpg)
const hijabGirl = new MikoCharacter({ hoodieColor: 0x65a30d, hairType: 'greenHijab', scale: 0.94 });
hijabGirl.root.position.set(2.35, 0, 1.85);
hijabGirl.root.rotation.y = -0.18;
classroomGroup.add(hijabGirl.root);
const deskHijab = createDeskSet();
deskHijab.position.set(2.35, 0, 1.85);
classroomGroup.add(deskHijab);

// Miko in Middle Row Left (hq1.jpg)
const mikoClass = new MikoCharacter({
  hoodieColor: 0xfacc15,
  hasPurpleCurl: true,
  hasDrawstrings: true,
  scale: 0.95
});
mikoClass.root.position.set(-2.45, 0, -0.45);
classroomGroup.add(mikoClass.root);
const deskMiko = createDeskSet();
deskMiko.position.set(-2.45, 0, -0.45);
classroomGroup.add(deskMiko);

// Dozing Victim Classmate next to Miko (Scene 2 focus)
const victimStudent = new MikoCharacter({
  hoodieColor: 0x3b82f6,
  hairType: 'dadHair',
  scale: 0.95
});
victimStudent.root.position.set(0.35, 0, -0.45);
classroomGroup.add(victimStudent.root);
const deskVictim = createDeskSet();
deskVictim.position.set(0.35, 0, -0.45);
classroomGroup.add(deskVictim);

// Extra background classmates
const bgStudent1 = new MikoCharacter({ hoodieColor: 0xf97316, hairType: 'brownBob', hairColor: 0xfde047, scale: 0.9 });
bgStudent1.root.position.set(-3.2, 0, -3.4);
classroomGroup.add(bgStudent1.root);
const deskBg1 = createDeskSet();
deskBg1.position.set(-3.2, 0, -3.4);
classroomGroup.add(deskBg1);

const bgStudent2 = new MikoCharacter({ hoodieColor: 0xec4899, hairType: 'dadHair', scale: 0.9 });
bgStudent2.root.position.set(3.4, 0, -1.5);
classroomGroup.add(bgStudent2.root);
const deskBg2 = createDeskSet();
deskBg2.position.set(3.4, 0, -1.5);
classroomGroup.add(deskBg2);


// ============================================================================
// SCENE 3: THE MIDNIGHT KITCHEN (Homage to hq2.jpg)
// ============================================================================
const kitchenGroup = new THREE.Group();
kitchenGroup.visible = false;
scene.add(kitchenGroup);

const kWall = addToonMesh(kitchenGroup, new THREE.BoxGeometry(22, 12, 0.4), 0x1e1b2e, 1.0);
kWall.group.position.set(0, 5, -5.5);
const doorway = addToonMesh(kitchenGroup, new THREE.BoxGeometry(2.8, 6.2, 0.3), 0x090812, 1.04);
doorway.group.position.set(-0.6, 3.1, -5.3);
const counter = addToonMesh(kitchenGroup, new THREE.BoxGeometry(3.2, 2.2, 6.5), 0x475569, 1.03);
counter.group.position.set(4.5, 1.1, -1.0);

const kTable = addToonMesh(kitchenGroup, new THREE.BoxGeometry(3.8, 0.18, 2.2), 0x784421, 1.04);
kTable.group.position.set(-1.35, 1.05, 1.3);
const bowl = addToonMesh(kitchenGroup, new THREE.SphereGeometry(0.32, 18, 12, 0, Math.PI * 2, Math.PI * 0.45, Math.PI * 0.55), 0x64748b, 1.08);
bowl.group.position.set(-1.05, 1.34, 1.45);

const mikoKitchen = new MikoCharacter({
  hoodieColor: 0xd97706,
  hasPurpleCurl: true,
  hasDrawstrings: true,
  scale: 0.96
});
mikoKitchen.root.position.set(-1.65, 0.0, 0.45);
mikoKitchen.root.rotation.y = 0.22;
kitchenGroup.add(mikoKitchen.root);

const sugarCube = new THREE.Mesh(
  new THREE.BoxGeometry(0.22, 0.22, 0.22),
  new THREE.MeshBasicMaterial({ color: 0xffffff })
);
sugarCube.position.set(-0.98, 1.82, 1.15);
kitchenGroup.add(sugarCube);

const dadKitchen = new MikoCharacter({
  hoodieColor: 0x64748b,
  hairType: 'dadHair',
  scale: 1.0
});
dadKitchen.root.position.set(1.75, 0.15, 0.55);
dadKitchen.root.rotation.y = -0.45;
dadKitchen.leftArmPivot.rotation.z = -1.1;
dadKitchen.leftArmPivot.rotation.x = -0.65;
dadKitchen.rightArmPivot.rotation.z = 1.1;
dadKitchen.rightArmPivot.rotation.x = -0.65;
kitchenGroup.add(dadKitchen.root);


// ============================================================================
// SCENE 4: 3 AM BEDROOM PANIC (Homage to hq3.jpg)
// ============================================================================
const bedroomGroup = new THREE.Group();
bedroomGroup.visible = false;
scene.add(bedroomGroup);

const bWall = addToonMesh(bedroomGroup, new THREE.BoxGeometry(22, 12, 0.4), 0x3b1d38, 1.0);
bWall.group.position.set(0, 5, -5.0);

const lampPole = addToonMesh(bedroomGroup, new THREE.CylinderGeometry(0.05, 0.05, 4.2, 10), 0x0f172a, 1.1);
lampPole.group.position.set(1.15, 2.1, -3.2);
const lampShade = addToonMesh(bedroomGroup, new THREE.CylinderGeometry(0.28, 0.42, 0.85, 16), 0x64748b, 1.06);
lampShade.group.position.set(1.15, 4.2, -3.2);

const headboard = addToonMesh(bedroomGroup, new THREE.BoxGeometry(0.3, 2.8, 4.5), 0x7c2d12, 1.04);
headboard.group.position.set(4.2, 1.6, -1.8);
const pillow = addToonMesh(bedroomGroup, new THREE.BoxGeometry(1.8, 0.65, 2.6), 0x4c1d95, 1.04);
pillow.group.position.set(2.9, 1.1, -1.6);
pillow.group.rotation.z = 0.25;

const mikoBed = new MikoCharacter({
  hoodieColor: 0xeab308,
  hasPurpleCurl: true,
  hasDrawstrings: true,
  scale: 1.0
});
mikoBed.root.position.set(0.45, -0.1, 0.85);
bedroomGroup.add(mikoBed.root);

const shakerChar = new MikoCharacter({
  skinColor: '#475569',
  hoodieColor: 0x1e293b,
  scale: 1.02
});
shakerChar.root.position.set(-1.25, -0.05, 1.35);
shakerChar.root.rotation.y = 2.45;
bedroomGroup.add(shakerChar.root);


// ============================================================================
// SCENE 5: THE NIGHT STREET CLIMAX — SLEEP = DEAD (Homage to yt_thumb.jpg)
// ============================================================================
const streetGroup = new THREE.Group();
streetGroup.visible = false;
scene.add(streetGroup);

const road = addToonMesh(streetGroup, new THREE.BoxGeometry(14, 0.3, 36), 0x1e1b4b, 1.0);
road.group.position.set(0, -0.15, -6);
for (let side of [-1, 1]) {
  const curb = addToonMesh(streetGroup, new THREE.BoxGeometry(4.5, 0.55, 36), 0x312e81, 1.03);
  curb.group.position.set(side * 7.2, 0.0, -6);
  for (let bz = -18; bz <= -2; bz += 5.5) {
    const bldg = addToonMesh(streetGroup, new THREE.BoxGeometry(3.2, 10, 4.2), 0x1e1b4b, 1.02);
    bldg.group.position.set(side * 9.5, 5.0, bz);
    const pole = addToonMesh(streetGroup, new THREE.CylinderGeometry(0.07, 0.09, 4.2, 10), 0x0f172a, 1.08);
    pole.group.position.set(side * 5.0, 2.1, bz);
    const bulb = new THREE.Mesh(
      new THREE.SphereGeometry(0.28, 16, 16),
      new THREE.MeshBasicMaterial({ color: 0xe0f2fe })
    );
    bulb.position.set(side * 5.0, 4.3, bz);
    streetGroup.add(bulb);
  }
}

const slumpedCoords = [
  [-2.65, 0.1, 0.1, 0.4, 0x3b82f6],
  [2.65, 0.1, 0.1, -0.4, 0x9333ea],
  [-3.8, 0.2, -3.5, 0.2, 0x92400e],
  [3.6, 0.2, -3.8, -0.3, 0x334155]
];
for (let [sx, sy, sz, rotY, col] of slumpedCoords) {
  const sc = new MikoCharacter({ skinColor: '#9ca3af', hoodieColor: col, hairType: 'dadHair', scale: 0.9 });
  sc.root.position.set(sx, sy - 0.55, sz);
  sc.root.rotation.y = rotY;
  sc.torsoGroup.rotation.x = 0.85;
  sc.headGroup.rotation.z = 0.45;
  sc.updateFace({ eyeOpen: 0, mouthStyle: 'sad', cracks: 0.9, eyeBags: 0.8 });
  streetGroup.add(sc.root);
}

const mikoHero = new MikoCharacter({
  hoodieColor: 0xfacc15,
  hasPurpleCurl: true,
  hasDrawstrings: true,
  scale: 1.02
});
mikoHero.root.position.set(0, -0.35, 1.45);
streetGroup.add(mikoHero.root);


// ============================================================================
// DETERMINISTIC FRAME-BY-FRAME RENDERING & 2D CINEMATIC OVERLAYS
// ============================================================================
const titleEl = document.getElementById('scene-title-el');
const subEl = document.getElementById('subtitle-el');

window.renderAtTime = function(t) {
  let activeScene = TIMELINE.scenes[0];
  for (let sc of TIMELINE.scenes) {
    if (t >= sc.start && t <= sc.end + 0.05) {
      activeScene = sc;
      break;
    }
  }
  if (t > TIMELINE.scenes[TIMELINE.scenes.length - 1].end) {
    activeScene = TIMELINE.scenes[TIMELINE.scenes.length - 1];
  }

  const scId = activeScene.id;
  const localT = Math.max(0, t - activeScene.start);
  const progress = Math.min(1, localT / activeScene.duration);
  const frameIdx = Math.min(activeScene.lip_env.length - 1, Math.max(0, Math.floor(localT * 30)));
  const lipVal = activeScene.lip_env[frameIdx] || 0.0;

  titleEl.textContent = `CẢNH ${scId}/5 • ${activeScene.title}`;
  const subCount = activeScene.subtitles.length;
  const subIdx = Math.min(subCount - 1, Math.floor(progress * subCount));
  subEl.innerHTML = activeScene.subtitles[subIdx];

  classroomGroup.visible = (scId === 1 || scId === 2);
  kitchenGroup.visible = (scId === 3);
  bedroomGroup.visible = (scId === 4);
  streetGroup.visible = (scId === 5);

  fxCtx.clearRect(0, 0, 1280, 720);

  if (scId === 1) {
    // SCENE 1: Classroom Dolly Shot (Homage to hq1.jpg)
    fgYawner.root.visible = true;
    deskFg.visible = true;
    hijabGirl.root.visible = true;
    deskHijab.visible = true;

    scene.background = new THREE.Color(0x2b3048);
    ambientLight.color.setHex(0x94a3b8);
    ambientLight.intensity = 0.75;
    keyLight.color.setHex(0xfef08a);
    keyLight.position.set(9, 8, 4);

    // Wide framing showing full heads, desks, windows, and Miko in middle row
    camera.position.set(-0.4 + progress * 0.75, 2.95 - progress * 0.12, 7.6 - progress * 0.85);
    camera.lookAt(0.15, 2.05, 0.0);

    const yawnWave = Math.sin(localT * 2.2) * 0.5 + 0.5;
    fgYawner.leftArmPivot.rotation.x = -1.35 - yawnWave * 0.2;
    fgYawner.leftArmPivot.rotation.z = -0.45;
    fgYawner.headGroup.rotation.z = 0.06 * Math.sin(localT * 1.5);
    fgYawner.updateFace({ eyeOpen: 0.0, mouthStyle: 'yawn' });

    hijabGirl.headGroup.rotation.z = -0.1;
    hijabGirl.leftArmPivot.rotation.x = -1.25;
    hijabGirl.updateFace({ eyeOpen: 0.35, lookX: -0.6, mouthOpen: 0 });

    mikoClass.headGroup.rotation.y = 0.15;
    mikoClass.updateFace({
      eyeOpen: (Math.floor(localT * 2) % 5 === 0) ? 0.1 : 0.8,
      mouthOpen: lipVal,
      eyeBags: 0.2,
      lookX: 0.25
    });

    victimStudent.torsoGroup.rotation.x = 0.12;
    victimStudent.headGroup.rotation.z = 0;
    victimStudent.updateFace({ eyeOpen: 0.3, eyeBags: 0.3 });

    renderer.render(scene, camera);

    // Volumetric Warm Sunset Light Shafts from Right Windows
    fxCtx.save();
    const gradRay = fxCtx.createLinearGradient(1280, 120, 280, 620);
    gradRay.addColorStop(0, 'rgba(253, 224, 71, 0.24)');
    gradRay.addColorStop(0.5, 'rgba(253, 224, 71, 0.09)');
    gradRay.addColorStop(1, 'rgba(253, 224, 71, 0.0)');
    fxCtx.fillStyle = gradRay;
    for (let r = 0; r < 4; r++) {
      fxCtx.beginPath();
      fxCtx.moveTo(1280, 90 + r * 95);
      fxCtx.lineTo(180 + r * 120, 660);
      fxCtx.lineTo(310 + r * 120, 660);
      fxCtx.lineTo(1280, 145 + r * 95);
      fxCtx.closePath();
      fxCtx.fill();
    }
    fxCtx.restore();
    return;

  } else if (scId === 2) {
    // SCENE 2: Close-up on Miko & Dozing Victim Classmate (Hide foreground row so camera has unobstructed view!)
    fgYawner.root.visible = false;
    deskFg.visible = false;
    hijabGirl.root.visible = false;
    deskHijab.visible = false;

    scene.background = new THREE.Color(0x1e1b38);
    ambientLight.color.setHex(0x818cf8);
    ambientLight.intensity = 0.72;
    keyLight.color.setHex(0xfca5a5);

    camera.position.set(-1.05 + progress * 0.25, 2.75, 4.45 - progress * 0.55);
    camera.lookAt(-0.95, 2.0, -0.45);

    const isDead = localT > 3.6;
    const slump = Math.min(1, localT / 2.4);
    victimStudent.torsoGroup.rotation.x = 0.15 + slump * 0.55;
    victimStudent.headGroup.rotation.z = -slump * 0.32;
    victimStudent.updateFace({
      eyeOpen: 0.0,
      mouthStyle: 'sad',
      eyeBags: 0.85,
      cracks: isDead ? 1.0 : 0.0
    });

    mikoClass.headGroup.rotation.y = 0.35;
    mikoClass.updateFace({
      eyeOpen: 1.25,
      mouthOpen: lipVal,
      mouthStyle: isDead ? 'scream' : 'normal',
      sweat: isDead ? 1.0 : 0.45,
      eyeBags: 0.4,
      lookX: 0.65
    });

    renderer.render(scene, camera);

    // Floating Holographic Red Countdown Timer above Victim's Head
    const secLeft = Math.max(0, 5 - Math.floor(localT * 1.4));
    fxCtx.save();
    const boxX = 835, boxY = 148;
    fxCtx.fillStyle = isDead ? 'rgba(220, 38, 38, 0.94)' : 'rgba(15, 23, 42, 0.90)';
    fxCtx.strokeStyle = '#ef4444';
    fxCtx.lineWidth = 4;
    fxCtx.beginPath();
    fxCtx.roundRect(boxX - 140, boxY - 44, 280, 88, 18);
    fxCtx.fill();
    fxCtx.stroke();

    fxCtx.fillStyle = '#ffffff';
    fxCtx.font = '900 40px "Segoe UI", sans-serif';
    fxCtx.textAlign = 'center';
    fxCtx.fillText(isDead ? '💀 MẤT MẠNG!' : `⏱ 00:0${secLeft}`, boxX, boxY + 14);
    fxCtx.restore();
    return;

  } else if (scId === 3) {
    // SCENE 3: Midnight Kitchen with Dad & Sugar/Caffeine Cube (Homage to hq2.jpg)
    scene.background = new THREE.Color(0x0d0b18);
    ambientLight.color.setHex(0x6366f1);
    ambientLight.intensity = 0.62;
    keyLight.color.setHex(0xe0e7ff);
    keyLight.position.set(2, 6, 6);

    camera.position.set(-0.05 + progress * 0.35, 2.55, 6.2 - progress * 0.45);
    camera.lookAt(0.0, 2.05, 0.4);

    mikoKitchen.leftArmPivot.rotation.x = -1.55;
    mikoKitchen.leftArmPivot.rotation.z = 0.35;
    mikoKitchen.rightArmPivot.rotation.x = -0.65;
    mikoKitchen.headGroup.rotation.z = -0.04 + Math.sin(localT * 2) * 0.03;
    mikoKitchen.updateFace({
      eyeOpen: 0.55,
      mouthOpen: lipVal,
      eyeBags: 0.45,
      lookX: 0.45
    });

    dadKitchen.headGroup.rotation.x = 0.06 + Math.sin(localT * 2.5) * 0.04;
    dadKitchen.updateFace({
      eyeOpen: 0.12,
      mouthOpen: 0.0,
      eyeBags: 0.5
    });

  } else if (scId === 4) {
    // SCENE 4: 3 AM Bedroom Panic with Tilted Head & Squiggly '~' Mouth (Homage to hq3.jpg)
    scene.background = new THREE.Color(0x28132a);
    ambientLight.color.setHex(0xc084fc);
    ambientLight.intensity = 0.68;
    keyLight.color.setHex(0xfde68a);
    keyLight.position.set(4, 6, 5);

    camera.position.set(-0.15 + Math.sin(localT * 6) * 0.03, 2.48, 5.65 - progress * 0.4);
    camera.lookAt(-0.15, 2.0, 0.8);

    mikoBed.headGroup.rotation.z = -0.28 + Math.sin(localT * 8) * 0.05;
    mikoBed.torsoGroup.rotation.z = Math.sin(localT * 8) * 0.03;
    mikoBed.updateFace({
      eyeOpen: 0.95,
      mouthStyle: (lipVal > 0.38) ? 'normal' : 'squiggly',
      mouthOpen: lipVal,
      eyeBags: 0.65,
      lookX: -0.35,
      lookY: -0.22
    });

    shakerChar.rightArmPivot.rotation.x = -1.35 + Math.sin(localT * 8) * 0.12;
    shakerChar.leftArmPivot.rotation.x = -1.25 - Math.sin(localT * 8) * 0.12;

    renderer.render(scene, camera);

    fxCtx.save();
    fxCtx.fillStyle = 'rgba(254, 240, 138, 0.78)';
    for (let p = 0; p < 24; p++) {
      const px = ((p * 173 + localT * 28) % 1180) + 50;
      const py = ((p * 97 - localT * 18 + 700) % 520) + 90;
      const pr = 2 + (p % 3) * 1.5;
      fxCtx.beginPath();
      fxCtx.arc(px, py, pr, 0, Math.PI * 2);
      fxCtx.fill();
    }
    fxCtx.restore();
    return;

  } else if (scId === 5) {
    // SCENE 5: Street Climax — Matchsticks in Eyes & "NGỦ GẬT = MẤT MẠNG" (Homage to yt_thumb.jpg)
    scene.background = new THREE.Color(0x17153b);
    ambientLight.color.setHex(0x818cf8);
    ambientLight.intensity = 0.82;
    keyLight.color.setHex(0xffffff);
    keyLight.position.set(0, 7, 8);

    camera.position.set(0, 2.35, 6.2 - progress * 0.55);
    camera.lookAt(0, 1.85, 1.0);

    mikoHero.headGroup.position.x = Math.sin(localT * 18) * 0.02;
    mikoHero.updateFace({
      eyeOpen: 1.0,
      matchsticks: true,
      eyeBags: 0.95,
      sweat: 1.0,
      mouthStyle: 'scream',
      mouthOpen: lipVal
    });

    renderer.render(scene, camera);

    if (progress > 0.12) {
      const slamScale = Math.min(1.0, (progress - 0.12) * 5.5);
      fxCtx.save();
      fxCtx.translate(640, 128);
      fxCtx.scale(slamScale, slamScale);
      fxCtx.font = '900 68px "Segoe UI", Impact, sans-serif';
      fxCtx.lineJoin = 'round';
      fxCtx.lineWidth = 20;
      fxCtx.strokeStyle = '#090514';

      const t1 = 'NGỦ GẬT = ';
      const t2 = 'MẤT MẠNG';
      const w1 = fxCtx.measureText(t1).width;
      const w2 = fxCtx.measureText(t2).width;
      const totalW = w1 + w2;
      const startX = -totalW / 2;

      fxCtx.textAlign = 'left';
      fxCtx.strokeText(t1, startX, 0);
      fxCtx.fillStyle = '#ffffff';
      fxCtx.fillText(t1, startX, 0);

      fxCtx.strokeText(t2, startX + w1, 0);
      fxCtx.fillStyle = '#facc15';
      fxCtx.fillText(t2, startX + w1, 0);
      fxCtx.restore();
    }
    return;
  }

  renderer.render(scene, camera);
};

window.renderAtTime(0.5);
</script>
</body>
</html>
"""

with open(HTML_OUT, "w", encoding="utf-8") as f:
    f.write(HTML_TEMPLATE.replace("__TIMELINE_JSON__", TIMELINE_JSON))

print("miko_scene.html updated successfully.")
