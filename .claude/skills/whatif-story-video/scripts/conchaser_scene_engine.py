import json
import os

SCRATCH = r"C:\Users\DELL\.gemini\antigravity\brain\52c2c96a-5827-4af5-b23c-e6c418706c33\scratch"
TIMELINE_PATH = os.path.join(SCRATCH, "conchaser_v3_audio", "timeline_v3.json")
HTML_OUT = os.path.join(SCRATCH, "conchaser_scene_v3.html")

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="vi">
<head>
<meta charset="UTF-8" />
<title>ConChaser Director V3 — 11 Cinematic Shots & Detailed Environments</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 1280px;
    height: 720px;
    overflow: hidden;
    background: #000000;
    font-family: 'Segoe UI', Impact, system-ui, -apple-system, sans-serif;
    user-select: none;
  }
  #stage {
    position: relative;
    width: 1280px;
    height: 720px;
    background: #000000;
    overflow: hidden;
  }
  canvas {
    position: absolute;
    top: 0; left: 0;
    width: 1280px;
    height: 720px;
    display: block;
  }
  .letterbox-top {
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 44px;
    background: #000000;
    z-index: 10;
  }
  .letterbox-bottom {
    position: absolute;
    bottom: 0; left: 0; right: 0;
    height: 44px;
    background: #000000;
    z-index: 10;
  }
</style>
</head>
<body>
<div id="stage">
  <canvas id="bg-canvas" width="1280" height="720"></canvas>
  <canvas id="fg-canvas" width="1280" height="720"></canvas>
  <div class="letterbox-top"></div>
  <div class="letterbox-bottom"></div>
</div>

<script>
const TIMELINE = __TIMELINE_JSON__;

const bgCanvas = document.getElementById('bg-canvas');
const bgCtx = bgCanvas.getContext('2d');
const fgCanvas = document.getElementById('fg-canvas');
const fgCtx = fgCanvas.getContext('2d');

// ============================================================================
// SHARED PROPS & CHARACTER HELPERS
// ============================================================================

function drawWallClock(ctx, cx, cy, r = 28, hAngle = -0.8, mAngle = 0.4) {
  ctx.save();
  ctx.translate(cx, cy);
  ctx.fillStyle = '#f8fafc';
  ctx.strokeStyle = '#27272a';
  ctx.lineWidth = 4;
  ctx.beginPath(); ctx.arc(0, 0, r, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  // Tick marks
  ctx.lineWidth = 1.5;
  for (let i = 0; i < 12; i++) {
    const a = (i / 12) * Math.PI * 2;
    ctx.beginPath();
    ctx.moveTo(Math.cos(a) * (r - 6), Math.sin(a) * (r - 6));
    ctx.lineTo(Math.cos(a) * (r - 2), Math.sin(a) * (r - 2));
    ctx.stroke();
  }
  // Hands
  ctx.lineWidth = 2.5;
  ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(hAngle) * (r * 0.5), Math.sin(hAngle) * (r * 0.5)); ctx.stroke();
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(0, 0); ctx.lineTo(Math.cos(mAngle) * (r * 0.72), Math.sin(mAngle) * (r * 0.72)); ctx.stroke();
  ctx.restore();
}

function drawGossipBubble(ctx, cx, cy, scale = 1.0, alpha = 1.0, pulse = 0.0) {
  if (alpha <= 0.01) return;
  ctx.save();
  ctx.globalAlpha = Math.min(1, alpha);
  ctx.translate(cx, cy);
  const s = scale * (1 + pulse * 0.045);
  ctx.scale(s, s);

  // Red ambient glow
  const glow = ctx.createRadialGradient(0, 6, 4, 0, 6, 85);
  glow.addColorStop(0, 'rgba(239, 68, 68, 0.38)');
  glow.addColorStop(0.55, 'rgba(239, 68, 68, 0.12)');
  glow.addColorStop(1, 'rgba(239, 68, 68, 0)');
  ctx.fillStyle = glow;
  ctx.beginPath(); ctx.arc(0, 6, 85, 0, Math.PI * 2); ctx.fill();

  // Bubble rounded rect with glossy top highlight (exact ConChaser style!)
  const bw = 88, bh = 58, br = 18;
  ctx.fillStyle = '#dc2626';
  ctx.strokeStyle = '#ef4444';
  ctx.lineWidth = 2;
  ctx.beginPath();
  ctx.roundRect(-bw / 2, -bh / 2, bw, bh, br);
  ctx.fill();
  ctx.stroke();

  // Top glossy highlight bar inside red bubble
  ctx.fillStyle = 'rgba(255, 255, 255, 0.22)';
  ctx.beginPath();
  ctx.roundRect(-bw / 2 + 8, -bh / 2 + 5, bw - 16, 11, 6);
  ctx.fill();

  // Pointer tail
  ctx.fillStyle = '#dc2626';
  ctx.beginPath();
  ctx.moveTo(-14, bh / 2 - 2);
  ctx.lineTo(-22, bh / 2 + 16);
  ctx.lineTo(-1, bh / 2 - 2);
  ctx.closePath();
  ctx.fill();

  // 2 White Silhouettes Whispering inside bubble
  ctx.fillStyle = '#ffffff';
  // Left figure
  ctx.beginPath(); ctx.arc(-18, -6, 9, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.roundRect(-29, 5, 22, 17, 7); ctx.fill();
  // Whisper dash between them
  ctx.beginPath(); ctx.roundRect(-7, -7, 10, 4, 2); ctx.fill();
  // Right figure
  ctx.beginPath(); ctx.arc(16, -6, 9, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.roundRect(5, 5, 22, 17, 7); ctx.fill();

  ctx.restore();
}

function drawHangingLamp(ctx, x, yBottom) {
  ctx.strokeStyle = '#475569';
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.moveTo(x, 44); ctx.lineTo(x, yBottom - 16); ctx.stroke();
  ctx.fillStyle = '#94a3b8';
  ctx.beginPath();
  ctx.arc(x, yBottom, 26, Math.PI, Math.PI * 2);
  ctx.fill();
  ctx.fillStyle = '#fef9c3';
  ctx.beginPath();
  ctx.ellipse(x, yBottom, 26, 5, 0, 0, Math.PI * 2);
  ctx.fill();
}

function drawPlateWithFood(ctx, x, y, type = 'salad') {
  ctx.fillStyle = '#f1f5f9';
  ctx.strokeStyle = '#cbd5e1';
  ctx.lineWidth = 1.5;
  ctx.beginPath(); ctx.ellipse(x, y, 22, 6, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();
  if (type === 'salad') {
    ctx.fillStyle = '#ef4444';
    ctx.beginPath(); ctx.arc(x - 6, y - 3, 5, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#4ade80';
    ctx.beginPath(); ctx.arc(x + 1, y - 4, 6, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#22c55e';
    ctx.beginPath(); ctx.arc(x + 7, y - 3, 5, 0, Math.PI * 2); ctx.fill();
  } else {
    ctx.fillStyle = '#facc15';
    ctx.beginPath(); ctx.ellipse(x, y - 2, 12, 3.5, 0, 0, Math.PI * 2); ctx.fill();
  }
}

// ============================================================================
// SHOT 1 (0.0s - 3.0s): BEDROOM WIDE SIDE-VIEW (WAKING UP IN BED — shot_1 & shot_2)
// ============================================================================
function renderShot1(localT, progress, lipVal) {
  const ctx = fgCtx;
  ctx.save();
  // Subtle slow zoom-in on the bedroom
  const z = 1.0 + progress * 0.04;
  ctx.translate(640, 360); ctx.scale(z, z); ctx.translate(-640, -360);

  // Wall & Baseboard
  ctx.fillStyle = '#a89984';
  ctx.fillRect(0, 44, 1280, 520);
  ctx.fillStyle = '#8c7d6a';
  ctx.fillRect(0, 545, 1280, 22);

  // Wood Plank Floor with perspective lines
  ctx.fillStyle = '#5c4632';
  ctx.fillRect(0, 567, 1280, 110);
  ctx.strokeStyle = 'rgba(0,0,0,0.18)';
  ctx.lineWidth = 1.5;
  for (let fx = -100; fx <= 1380; fx += 75) {
    ctx.beginPath(); ctx.moveTo(fx, 567); ctx.lineTo(fx + (fx - 640) * 0.25, 677); ctx.stroke();
  }

  // Left Window with City Silhouette & Brown Curtain (shot_1.jpg)
  ctx.fillStyle = '#423329';
  ctx.fillRect(0, 102, 210, 255);
  ctx.fillStyle = '#9eb1b8';
  ctx.fillRect(28, 114, 170, 230);
  // Blurred city buildings outside window
  ctx.fillStyle = '#83979e';
  ctx.fillRect(45, 210, 55, 134);
  ctx.fillRect(115, 245, 70, 99);
  // Window mullion
  ctx.fillStyle = '#423329';
  ctx.fillRect(24, 110, 10, 238);
  // Brown Curtain Pillar on right of window
  ctx.fillStyle = '#5c4338';
  ctx.fillRect(202, 48, 76, 338);

  // Nightstand & Lamp & Framed Photo on Left (shot_1.jpg)
  ctx.fillStyle = '#705b43';
  ctx.fillRect(38, 465, 158, 175);
  ctx.fillStyle = '#574532';
  ctx.fillRect(38, 465, 158, 35);
  ctx.fillRect(52, 512, 130, 55);
  ctx.fillStyle = '#d6cfc2';
  ctx.beginPath(); ctx.arc(117, 538, 4.5, 0, Math.PI * 2); ctx.fill();
  // Framed blue-yellow picture on nightstand
  ctx.fillStyle = '#d6d3c9';
  ctx.fillRect(58, 418, 52, 62);
  ctx.fillStyle = '#60a5fa';
  ctx.fillRect(65, 425, 38, 26);
  ctx.fillStyle = '#facc15';
  ctx.fillRect(65, 451, 38, 22);
  // Nightstand small lamp
  ctx.strokeStyle = '#3f3226'; ctx.lineWidth = 4;
  ctx.beginPath(); ctx.moveTo(158, 465); ctx.lineTo(158, 392); ctx.stroke();
  ctx.fillStyle = '#615040';
  ctx.beginPath(); ctx.moveTo(135, 395); ctx.lineTo(181, 395); ctx.lineTo(172, 348); ctx.lineTo(144, 348); ctx.closePath(); ctx.fill();

  // Wall Clock (top-left of posters)
  drawWallClock(ctx, 438, 115, 29, -2.2, 0.8);

  // Blue Poster "LEVEL UP" & Red Poster "HAWKS" (shot_1.jpg!)
  ctx.fillStyle = '#2d5fa1';
  ctx.beginPath(); ctx.roundRect(476, 118, 125, 178, 6); ctx.fill();
  ctx.fillStyle = '#ecc028';
  ctx.beginPath(); ctx.arc(538, 172, 32, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#ffffff';
  ctx.font = '900 18px "Segoe UI", sans-serif';
  ctx.textAlign = 'center';
  ctx.fillText('LEVEL UP', 538, 255);

  ctx.fillStyle = '#bf393b';
  ctx.beginPath(); ctx.roundRect(618, 96, 136, 178, 6); ctx.fill();
  ctx.fillStyle = '#ffffff';
  ctx.font = '900 22px "Segoe UI", sans-serif';
  ctx.fillText('HAWKS', 686, 200);

  // Vertical Mirror with Reflection Streaks
  ctx.fillStyle = '#9e8c6c';
  ctx.fillRect(835, 120, 134, 285);
  ctx.fillStyle = '#c4d7d9';
  ctx.fillRect(841, 126, 122, 273);
  ctx.strokeStyle = 'rgba(255,255,255,0.55)';
  ctx.lineWidth = 5;
  ctx.beginPath();
  ctx.moveTo(892, 192); ctx.lineTo(868, 278);
  ctx.moveTo(908, 218); ctx.lineTo(880, 322);
  ctx.stroke();

  // Floor Lamp & Right Bedroom Door
  ctx.fillStyle = '#877865';
  ctx.fillRect(1126, 95, 154, 485);
  ctx.fillStyle = '#523e2d';
  ctx.fillRect(1140, 108, 140, 472);
  ctx.fillStyle = '#cbd5e1';
  ctx.fillRect(1156, 355, 18, 5);

  ctx.strokeStyle = '#1e1b18'; ctx.lineWidth = 5;
  ctx.beginPath(); ctx.moveTo(1096, 290); ctx.lineTo(1096, 585); ctx.stroke();
  ctx.fillStyle = '#1e1b18';
  ctx.beginPath(); ctx.ellipse(1096, 585, 38, 6, 0, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#6e5e4d';
  ctx.beginPath(); ctx.moveTo(1042, 295); ctx.lineTo(1150, 295); ctx.lineTo(1134, 224); ctx.lineTo(1058, 224); ctx.closePath(); ctx.fill();

  // Bed (Headboard, Grey Mattress, Pillow, Blue Scalloped Blanket)
  ctx.fillStyle = '#57412d';
  ctx.fillRect(262, 435, 34, 235);
  ctx.fillRect(290, 588, 745, 82);
  ctx.fillStyle = '#787772';
  ctx.fillRect(290, 460, 745, 135);
  // Grey oval pillow
  ctx.fillStyle = '#bababa';
  ctx.strokeStyle = '#999999'; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.ellipse(412, 475, 86, 32, 0, 0, Math.PI * 2); ctx.fill(); ctx.stroke();

  // Protagonist Lying Horizontally on the Bed (shot_1 & shot_2!)
  // Legs in black pants + shoes sticking up on right
  ctx.fillStyle = '#d9b382'; // 2.5D top rim on feet/legs
  ctx.beginPath(); ctx.roundRect(795, 428, 235, 28, 12); ctx.fill();
  ctx.beginPath(); ctx.roundRect(1002, 402, 28, 55, 12); ctx.fill();
  ctx.fillStyle = '#0f0f12';
  ctx.beginPath(); ctx.roundRect(795, 434, 235, 28, 12); ctx.fill();
  ctx.beginPath(); ctx.roundRect(1006, 408, 26, 55, 12); ctx.fill();

  // Yellow Hoodie Torso & Arm lying horizontally
  ctx.fillStyle = '#d9b382';
  ctx.beginPath(); ctx.roundRect(598, 422, 205, 58, 18); ctx.fill();
  ctx.fillStyle = '#eab308';
  ctx.beginPath(); ctx.roundRect(598, 428, 205, 58, 18); ctx.fill();
  // Horizontal arm resting on side
  ctx.strokeStyle = '#ca9a0c'; ctx.lineWidth = 4;
  ctx.fillStyle = '#facc15';
  ctx.beginPath(); ctx.roundRect(606, 444, 198, 34, 14); ctx.fill(); ctx.stroke();

  // Black Neck & Head on Pillow (with warm tan 2.5D top rim!)
  ctx.fillStyle = '#0f0f12';
  ctx.fillRect(555, 442, 52, 26);
  ctx.fillStyle = '#d9b382';
  ctx.beginPath(); ctx.arc(526, 452, 50, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#0f0f12';
  ctx.beginPath(); ctx.arc(526, 458, 50, 0, Math.PI * 2); ctx.fill();

  // Face waking up (eyes closed in first 0.9s -> blinking open wide like shot_2.jpg!)
  const isAwake = localT > 0.85;
  ctx.strokeStyle = '#f8fafc'; ctx.fillStyle = '#f8fafc'; ctx.lineWidth = 4.5; ctx.lineCap = 'round';
  if (!isAwake) {
    // Sleeping eye lines
    ctx.beginPath(); ctx.moveTo(532, 432); ctx.lineTo(532, 448); ctx.stroke();
    ctx.beginPath(); ctx.moveTo(556, 436); ctx.lineTo(556, 448); ctx.stroke();
  } else {
    // Waking up wide eyes (shot_2.jpg!)
    ctx.beginPath(); ctx.arc(514, 434, 6, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.arc(544, 425, 6, 0, Math.PI * 2); ctx.stroke();
    // Eyebrow & Mouth
    ctx.beginPath(); ctx.arc(498, 438, 12, Math.PI * 0.7, Math.PI * 1.4); ctx.stroke();
    ctx.beginPath(); ctx.roundRect(552, 434, 5, 14, 2); ctx.fill();
  }

  // Blue Blanket with Scalloped White Trim covering lower bed
  ctx.fillStyle = '#2b6cb0';
  ctx.beginPath(); ctx.roundRect(582, 472, 468, 72, 16); ctx.fill();
  ctx.fillStyle = '#d6d3c9';
  ctx.fillRect(584, 535, 464, 24);
  for (let sx = 598; sx < 1045; sx += 28) {
    ctx.beginPath(); ctx.arc(sx, 559, 14, 0, Math.PI); ctx.fill();
  }

  ctx.restore();
}


// ============================================================================
// SHOT 2 (3.0s - 6.2s): BEDROOM MEDIUM PROFILE BOKEH SHOT (shot_3.jpg)
// ============================================================================
function renderShot2(localT, progress, lipVal) {
  // 1. Slightly Blurred Bedroom Background shifted right to show PC Desk on left (shot_3.jpg!)
  bgCtx.save();
  bgCtx.filter = 'blur(4.5px)';
  bgCtx.fillStyle = '#a89984'; bgCtx.fillRect(0, 44, 1280, 540);
  bgCtx.fillStyle = '#5c4632'; bgCtx.fillRect(0, 584, 1280, 100);

  // Computer Desk & Gaming PC Tower on far left (shot_3.jpg!)
  bgCtx.fillStyle = '#2e3846';
  bgCtx.fillRect(0, 435, 180, 25);
  bgCtx.fillRect(78, 460, 92, 175);
  // PC Tower with pink LED strip
  bgCtx.fillStyle = '#1e242b';
  bgCtx.fillRect(118, 342, 48, 95);
  bgCtx.fillStyle = '#f472b6';
  bgCtx.fillRect(150, 355, 6, 72);
  // White monitor on left
  bgCtx.fillStyle = '#e2e8f0';
  bgCtx.fillRect(0, 348, 42, 72);

  // Yellow Backpack on floor (shot_3.jpg!)
  bgCtx.fillStyle = '#eab308';
  bgCtx.beginPath(); bgCtx.roundRect(240, 558, 74, 108, 12); bgCtx.fill();
  bgCtx.fillStyle = '#ca9a0c';
  bgCtx.fillRect(252, 605, 50, 42);

  // Window with two panes & brown curtains in center-left (shot_3.jpg!)
  bgCtx.fillStyle = '#5c4338';
  bgCtx.fillRect(148, 132, 65, 295);
  bgCtx.fillRect(512, 132, 68, 295);
  bgCtx.fillStyle = '#9eb1b8';
  bgCtx.fillRect(213, 178, 299, 215);
  bgCtx.strokeStyle = '#423329'; bgCtx.lineWidth = 8;
  bgCtx.strokeRect(213, 178, 299, 215);
  bgCtx.beginPath(); bgCtx.moveTo(362, 178); bgCtx.lineTo(362, 393); bgCtx.stroke();

  // Clock, LEVEL UP, HAWKS, Mirror in background right
  drawWallClock(bgCtx, 718, 192, 26);
  bgCtx.fillStyle = '#2d5fa1'; bgCtx.fillRect(754, 192, 108, 152);
  bgCtx.fillStyle = '#ecc028'; bgCtx.beginPath(); bgCtx.arc(808, 238, 26, 0, Math.PI * 2); bgCtx.fill();
  bgCtx.fillStyle = '#bf393b'; bgCtx.fillRect(878, 172, 118, 152);
  bgCtx.fillStyle = '#c4d7d9'; bgCtx.fillRect(1070, 192, 112, 240);

  // Nightstand & Bed on bottom right
  bgCtx.fillStyle = '#705b43'; bgCtx.fillRect(462, 535, 135, 140);
  bgCtx.fillStyle = '#787772'; bgCtx.fillRect(748, 542, 532, 135);
  bgCtx.fillStyle = '#bababa'; bgCtx.beginPath(); bgCtx.ellipse(875, 538, 82, 28, 0, 0, Math.PI * 2); bgCtx.fill();
  bgCtx.fillStyle = '#2b6cb0'; bgCtx.beginPath(); bgCtx.roundRect(1042, 565, 240, 62, 14); bgCtx.fill();
  bgCtx.restore();

  // 2. Crisp Foreground Protagonist in Side-Profile Shrugging / Looking at Hands (shot_3.jpg!)
  fgCtx.save();
  const bob = Math.sin(localT * 3) * 3;
  fgCtx.translate(645, 425 + bob);

  // Back Hood & Torso (with 2.5D warm tan extrusion on right edge)
  fgCtx.fillStyle = '#d9b382';
  fgCtx.beginPath(); fgCtx.roundRect(-55, -25, 112, 245, 22); fgCtx.fill();
  fgCtx.fillStyle = '#eab308';
  fgCtx.beginPath(); fgCtx.roundRect(-65, -25, 108, 245, 22); fgCtx.fill();
  // Hood behind neck
  fgCtx.fillStyle = '#d4a71c';
  fgCtx.beginPath(); fgCtx.arc(-42, -45, 38, Math.PI * 0.5, Math.PI * 1.6); fgCtx.fill();
  // Kangaroo pocket outline
  const ctx = fgCtx;
  ctx.strokeStyle = '#785a0c'; ctx.lineWidth = 2.5;
  ctx.beginPath(); ctx.roundRect(-25, 175, 52, 62, 8); ctx.stroke();
  // White drawstring
  ctx.strokeStyle = '#f8fafc'; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(18, -18); ctx.lineTo(18, 45); ctx.stroke();

  // Black Neck & Side-Profile Head (with warm tan 2.5D front-right rim!)
  ctx.fillStyle = '#0f0f12';
  ctx.fillRect(-24, -75, 38, 65);
  ctx.fillStyle = '#d9b382';
  ctx.beginPath(); ctx.arc(8, -125, 70, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#0f0f12';
  ctx.beginPath(); ctx.arc(0, -125, 70, 0, Math.PI * 2); ctx.fill();

  // Facial Expression facing right (2 white slanted eyebrows + lip-synced 'o' mouth like shot_3.jpg!)
  ctx.strokeStyle = '#f8fafc'; ctx.lineWidth = 7.5; ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.moveTo(10, -138); ctx.lineTo(30, -135);
  ctx.moveTo(52, -133); ctx.lineTo(66, -131);
  ctx.stroke();
  ctx.lineWidth = 5.5;
  ctx.beginPath();
  ctx.arc(36, -98, 5 + lipVal * 6, 0, Math.PI * 2);
  ctx.stroke();

  // Forearms & Spread 5-Finger Black Hands (shot_3.jpg!)
  const handWave = Math.sin(localT * 5) * 6;
  for (let armIdx of [0, 1]) {
    const ax = armIdx === 0 ? 15 : -8;
    const ay = armIdx === 0 ? 105 : 112;
    // Black 5-finger hand
    ctx.save();
    ctx.translate(ax + 135, ay + handWave * (armIdx === 0 ? 1 : -0.7));
    ctx.fillStyle = '#0f0f12';
    ctx.beginPath(); ctx.arc(0, 0, 18, 0, Math.PI * 2); ctx.fill();
    ctx.strokeStyle = '#0f0f12'; ctx.lineWidth = 7;
    for (let fAngle of [-0.9, -0.35, 0.05, 0.42, 0.78]) {
      ctx.beginPath();
      ctx.moveTo(0, 0);
      ctx.lineTo(Math.cos(fAngle) * 32, Math.sin(fAngle) * 32);
      ctx.stroke();
    }
    ctx.restore();

    // Yellow Forearm Sleeve
    ctx.fillStyle = armIdx === 0 ? '#d4a71c' : '#eab308';
    ctx.strokeStyle = '#5c4509'; ctx.lineWidth = 2.5;
    ctx.beginPath();
    ctx.moveTo(ax - 35, ay - 95);
    ctx.lineTo(ax - 2, ay + 18);
    ctx.lineTo(ax + 118, ay + 8 + handWave * 0.5);
    ctx.lineTo(ax + 118, ay - 22 + handWave * 0.5);
    ctx.lineTo(ax + 18, ay - 14);
    ctx.lineTo(ax - 6, ay - 95);
    ctx.closePath();
    ctx.fill(); ctx.stroke();
  }

  fgCtx.restore();
}


// ============================================================================
// SHOT 3 (6.2s - 9.2s): 1-POINT CORRIDOR TRACKING WALK (shot_4.jpg)
// ============================================================================
function renderShot3(localT, progress, lipVal) {
  const ctx = fgCtx;
  ctx.save();

  // Walls, Ceiling, Floor
  ctx.fillStyle = '#d3d1c6'; ctx.fillRect(0, 44, 1280, 632);
  ctx.fillStyle = '#e7e6dd';
  ctx.beginPath(); ctx.moveTo(290, 44); ctx.lineTo(990, 44); ctx.lineTo(750, 255); ctx.lineTo(530, 255); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#f7f7f2';
  for (let i = 0; i < 5; i++) {
    const y0 = 72 + i * 36, h = 22 - i * 3, w = 130 - i * 16;
    ctx.fillRect(640 - w / 2, y0, w, h);
  }
  ctx.fillStyle = '#b5b4aa';
  ctx.beginPath(); ctx.moveTo(260, 676); ctx.lineTo(1020, 676); ctx.lineTo(750, 465); ctx.lineTo(530, 465); ctx.closePath(); ctx.fill();

  // Slate-blue chair rail stripe & Wooden doors
  ctx.strokeStyle = '#688699'; ctx.lineWidth = 12;
  ctx.beginPath();
  ctx.moveTo(0, 528); ctx.lineTo(530, 392);
  ctx.moveTo(1280, 528); ctx.lineTo(750, 392);
  ctx.stroke();

  // Blue Bin on Left & Red Bag on Right
  ctx.fillStyle = '#2563eb'; ctx.fillRect(390, 445, 72, 138);
  ctx.fillStyle = '#3b82f6'; ctx.fillRect(386, 432, 80, 18);
  ctx.fillStyle = '#dc2626'; ctx.beginPath(); ctx.roundRect(830, 525, 54, 72, 8); ctx.fill();

  // Dark silhouette crowd of students ahead in the corridor (shot_4.jpg!)
  const crowdX = [476, 522, 572, 590, 632, 668, 692, 718];
  for (let i = 0; i < crowdX.length; i++) {
    const cx = crowdX[i], cy = 355 + (i % 2) * 14;
    ctx.fillStyle = '#271f24';
    ctx.beginPath(); ctx.arc(cx, cy - 35, 20, 0, Math.PI * 2); ctx.fill();
    ctx.beginPath(); ctx.roundRect(cx - 14, cy - 14, 28, 68, 8); ctx.fill();
    ctx.fillRect(cx - 11, cy + 52, 8, 65);
    ctx.fillRect(cx + 3, cy + 52, 8, 65);
  }

  // Red Whispering Bubbles floating above the crowd
  drawGossipBubble(ctx, 480, 272, 0.72, Math.min(1, localT * 2.5), Math.sin(localT * 6));
  drawGossipBubble(ctx, 522, 268, 0.72, Math.min(1, Math.max(0, (localT - 0.3) * 2.5)), Math.cos(localT * 6));
  drawGossipBubble(ctx, 682, 305, 0.52, Math.min(1, Math.max(0, (localT - 0.6) * 2.5)), Math.sin(localT * 5));

  // Foreground Protagonist Walking with Bent Knees (exact pose from shot_4.jpg!)
  const stride = Math.sin(localT * 8) * 8;
  ctx.save();
  ctx.translate(648, 468);
  // Bent black legs walking
  ctx.strokeStyle = '#0f0f12'; ctx.lineWidth = 16; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.beginPath();
  ctx.moveTo(-8, 45); ctx.lineTo(14, 92 + stride * 0.4); ctx.lineTo(-14, 155);
  ctx.moveTo(6, 45);  ctx.lineTo(26, 94 - stride * 0.4); ctx.lineTo(2, 160);
  ctx.stroke();

  // Yellow Hoodie Back & Arms
  ctx.fillStyle = '#eab308';
  ctx.strokeStyle = '#5c4509'; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.roundRect(-24, -45, 48, 96, 12); ctx.fill(); ctx.stroke();
  // Swinging arms
  ctx.beginPath(); ctx.roundRect(-36, -32, 16, 82, 8); ctx.fill(); ctx.stroke();
  ctx.beginPath(); ctx.roundRect(20, -32, 16, 82, 8); ctx.fill(); ctx.stroke();
  // Hood collar
  ctx.fillStyle = '#ca9a0c';
  ctx.beginPath(); ctx.roundRect(-22, -62, 44, 24, 10); ctx.fill();
  // Head with white rim
  ctx.fillStyle = '#f8fafc'; ctx.beginPath(); ctx.arc(0, -88, 29, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#0f0f12'; ctx.beginPath(); ctx.arc(0, -86, 28, 0, Math.PI * 2); ctx.fill();
  ctx.restore();

  ctx.restore();
}


// ============================================================================
// HELPER: DRAW THE LOCKER HALLWAY SET (Used in Shot 4 Wide, Shot 5/6 Whip-Pans, Shot 10 Bokeh, Shot 11 Dark Climax)
// ============================================================================
function drawLockerHallwaySet(ctx, opts = {}) {
  const { darkMode = false } = opts;
  // Upper wall & lower wainscot
  ctx.fillStyle = darkMode ? '#1a0f1e' : '#e2e6ea';
  ctx.fillRect(-350, -150, 2100, 574);
  ctx.fillStyle = darkMode ? '#120a16' : '#bcc5ce';
  ctx.fillRect(-350, 424, 2100, 105);
  // Floor
  ctx.fillStyle = darkMode ? '#0d0710' : '#b8a98a';
  ctx.fillRect(-350, 529, 2100, 320);

  if (!darkMode) {
    // 3 Hanging Ceiling Dome Lamps & 3 Upper Transom Windows (shot_5.jpg!)
    for (let lx of [200, 588, 976]) drawHangingLamp(ctx, lx, 112);
    for (let wx of [115, 330, 545]) {
      ctx.fillStyle = '#646b63'; ctx.fillRect(wx, 190, 170, 68);
      ctx.fillStyle = '#eaefd8'; ctx.fillRect(wx + 6, 196, 158, 56);
    }
  }

  // Row of 10 Alternating Blue & Red Metal Lockers (shot_5.jpg!)
  const lockerColors = ['#29558f', '#29558f', '#b33434', '#b33434', '#29558f', '#29558f', '#b33434', '#b33434', '#29558f', '#29558f'];
  const darkLockerColors = ['#070b30', '#070b30', '#7a0606', '#7a0606', '#070b30', '#070b30', '#7a0606', '#7a0606', '#070b30', '#070b30'];
  const lStartX = 64, lW = 58, lH = 245, lY = 284;
  for (let i = 0; i < 10; i++) {
    const lx = lStartX + i * lW;
    ctx.fillStyle = darkMode ? darkLockerColors[i] : lockerColors[i];
    ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 2;
    ctx.fillRect(lx, lY, lW, lH); ctx.strokeRect(lx, lY, lW, lH);
    // Louver vents at top of locker
    ctx.fillStyle = 'rgba(0,0,0,0.22)';
    for (let v = 0; v < 4; v++) {
      ctx.fillRect(lx + 12, lY + 18 + v * 9, lW - 24, 4);
    }
    // White keyhole plate
    ctx.fillStyle = '#e2e8f0';
    ctx.fillRect(lx + lW - 12, lY + 118, 4, 15);
  }

  if (!darkMode) {
    // Blue "GO HAWKS!" Poster & Red "NEWS" Corkboard & Trophy Cabinet (shot_5.jpg!)
    ctx.fillStyle = '#4c6ef5';
    ctx.beginPath(); ctx.roundRect(680, 282, 90, 112, 5); ctx.fill();
    ctx.fillStyle = '#fde047'; ctx.font = '900 15px "Segoe UI", sans-serif'; ctx.textAlign = 'center';
    ctx.fillText('GO', 725, 315); ctx.fillText('HAWKS!', 725, 338);

    drawWallClock(ctx, 912, 198, 19);
    ctx.fillStyle = '#bf393b';
    ctx.beginPath(); ctx.roundRect(844, 218, 136, 34, 5); ctx.fill();
    ctx.fillStyle = '#ffffff'; ctx.font = '900 17px "Segoe UI", sans-serif';
    ctx.fillText('NEWS', 912, 241);

    // Corkboard
    ctx.fillStyle = '#7c5836'; ctx.fillRect(808, 270, 206, 112);
    ctx.fillStyle = '#ba925e'; ctx.fillRect(816, 278, 190, 96);
    ctx.fillStyle = '#f8fafc'; ctx.fillRect(832, 286, 46, 56);
    ctx.fillStyle = '#fef08a'; ctx.fillRect(906, 304, 42, 54);
    ctx.fillStyle = '#f8fafc'; ctx.fillRect(962, 290, 38, 46);

    // Trophy Cabinet on Right with 5 Gold Trophies (shot_5.jpg!)
    ctx.fillStyle = '#634832'; ctx.fillRect(1022, 315, 114, 214);
    ctx.fillStyle = '#e2e8f0'; ctx.fillRect(1032, 328, 94, 132);
    for (let tx of [1048, 1078, 1108]) {
      ctx.fillStyle = '#eab308';
      ctx.beginPath(); ctx.arc(tx, 442, 6, 0, Math.PI); ctx.fill();
      ctx.fillRect(tx - 2, 442, 4, 12);
      ctx.fillStyle = '#475569'; ctx.fillRect(tx - 5, 454, 10, 5);
    }

    // Locker Bench in Foreground Left
    ctx.fillStyle = '#261c14';
    ctx.fillRect(160, 498, 302, 12);
    ctx.fillRect(175, 510, 6, 48);
    ctx.fillRect(442, 510, 6, 48);
  }
}

function drawSideStickman(ctx, x, y, scale, shirtCol, opts = {}) {
  const {
    facingRight = false,
    hasCap = false,
    hasCurlyHair = false,
    hasBeanie = false,
    hasSkirt = false,
    waving = false,
    holdingPencil = false
  } = opts;
  ctx.save();
  ctx.translate(x, y);
  ctx.scale(scale * (facingRight ? 1 : -1), scale);

  // Legs
  ctx.fillStyle = '#0f0f12';
  ctx.fillRect(-7, 25, 7, 82);
  ctx.fillRect(3, 25, 7, 82);
  // Shoes
  ctx.beginPath(); ctx.roundRect(-7, 102, 16, 7, 3); ctx.roundRect(3, 102, 16, 7, 3); ctx.fill();

  // Torso
  ctx.fillStyle = shirtCol;
  ctx.strokeStyle = 'rgba(0,0,0,0.28)'; ctx.lineWidth = 1.5;
  if (hasSkirt) {
    ctx.beginPath();
    ctx.moveTo(-12, -38); ctx.lineTo(12, -38);
    ctx.lineTo(24, 34); ctx.lineTo(-24, 34);
    ctx.closePath(); ctx.fill(); ctx.stroke();
  } else {
    ctx.beginPath(); ctx.roundRect(-16, -38, 32, 68, 8); ctx.fill(); ctx.stroke();
  }

  // Arms
  if (waving) {
    ctx.strokeStyle = shirtCol; ctx.lineWidth = 12; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(-8, -28); ctx.lineTo(-14, -75); ctx.stroke();
    // 5 spread fingers waving!
    ctx.fillStyle = '#0f0f12'; ctx.beginPath(); ctx.arc(-14, -84, 8, 0, Math.PI * 2); ctx.fill();
  } else if (holdingPencil) {
    ctx.strokeStyle = '#0f0f12'; ctx.lineWidth = 10; ctx.lineCap = 'round';
    ctx.beginPath(); ctx.moveTo(0, -20); ctx.lineTo(0, 18); ctx.lineTo(35, 18); ctx.stroke();
    // Yellow pencil
    ctx.strokeStyle = '#facc15'; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(28, 30); ctx.lineTo(46, -2); ctx.stroke();
  } else {
    ctx.fillStyle = shirtCol;
    ctx.beginPath(); ctx.roundRect(-6, -34, 12, 58, 6); ctx.fill(); ctx.stroke();
  }

  // Head & Neck
  ctx.fillStyle = '#0f0f12';
  ctx.fillRect(-5, -52, 10, 18);
  ctx.fillStyle = '#f8fafc';
  ctx.beginPath(); ctx.arc(2, -68, 22, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#0f0f12';
  ctx.beginPath(); ctx.arc(0, -68, 22, 0, Math.PI * 2); ctx.fill();

  if (hasCap) {
    ctx.fillStyle = '#dc2626';
    ctx.beginPath(); ctx.arc(0, -73, 22, Math.PI, Math.PI * 2); ctx.fill();
  } else if (hasBeanie) {
    ctx.fillStyle = '#475569';
    ctx.beginPath(); ctx.arc(0, -74, 22, Math.PI, Math.PI * 2); ctx.fill();
  } else if (hasCurlyHair) {
    ctx.fillStyle = '#452c1e';
    for (let a = -2.8; a <= 0.2; a += 0.45) {
      ctx.beginPath(); ctx.arc(Math.cos(a) * 20, -68 + Math.sin(a) * 20, 8, 0, Math.PI * 2); ctx.fill();
    }
  }

  // Narrowed suspicious eyes
  ctx.fillStyle = '#f8fafc';
  ctx.fillRect(2, -72, 6, 2.5);
  ctx.fillRect(11, -72, 6, 2.5);
  ctx.fillRect(5, -62, 8, 2);

  ctx.restore();
}


// ============================================================================
// SHOT 4 (9.2s - 12.2s): WIDE LOCKER HALLWAY WITH 10 STUDENTS (shot_5.jpg)
// ============================================================================
function renderShot4(localT, progress) {
  const ctx = fgCtx;
  ctx.save();
  drawLockerHallwaySet(ctx, { darkMode: false });

  // Orange backpack on left floor
  ctx.fillStyle = '#d97706';
  ctx.beginPath(); ctx.roundRect(92, 522, 46, 68, 8); ctx.fill();

  // 9 Students along the locker hallway + Protagonist in Yellow Hoodie on left (shot_5.jpg!)
  const students = [
    [122, 456, 0.85, '#4ade80', { facingRight: true }],
    [416, 476, 0.92, '#f97316', { facingRight: true, hasCap: true }],
    [572, 478, 0.92, '#10b981', { facingRight: false }],
    [728, 478, 0.92, '#3b82f6', { facingRight: true }],
    [746, 456, 0.86, '#38bdf8', { facingRight: false }],
    [848, 456, 0.86, '#4ade80', { facingRight: true }],
    [876, 478, 0.92, '#7e57c2', { facingRight: false, hasBeanie: true }],
    [976, 456, 0.84, '#db2777', { facingRight: false }],
    [1036, 478, 0.92, '#10b981', { facingRight: true, hasSkirt: true }]
  ];
  for (let i = 0; i < students.length; i++) {
    const [sx, sy, sc, col, opts] = students[i];
    drawSideStickman(ctx, sx, sy, sc, col, opts);
    const bAlpha = Math.min(1, Math.max(0, (localT - i * 0.16) * 4.0));
    drawGossipBubble(ctx, sx, sy - 118 * sc, 0.52, bAlpha, Math.sin(localT * 6 + i));
  }

  // Protagonist in Yellow Hoodie on Left walking & looking around in shock (shot_5.jpg!)
  drawSideStickman(ctx, 195 + progress * 22, 488, 0.98, '#eab308', { facingRight: true });

  ctx.restore();
}


// ============================================================================
// SHOT 5 & SHOT 6 (12.2s - 17.2s): WHIP-PAN LOCKER CLOSE-UPS (shot_6.jpg & shot_7.jpg)
// ============================================================================
function renderShot5(localT, progress) {
  // Shot 5: Medium Close-up on Blue Hoodie Friend with Curly Hair Waving (shot_6.jpg!)
  bgCtx.save();
  bgCtx.filter = 'blur(2.5px)';
  bgCtx.translate(-380, -240);
  bgCtx.scale(1.65, 1.65);
  drawLockerHallwaySet(bgCtx, { darkMode: false });
  // Background students in Shot 5
  drawSideStickman(bgCtx, 680, 485, 0.95, '#38bdf8', { facingRight: true });
  drawSideStickman(bgCtx, 790, 488, 0.92, '#db2777', { facingRight: true });
  drawSideStickman(bgCtx, 980, 488, 0.92, '#4ade80', { facingRight: false });
  drawGossipBubble(bgCtx, 785, 365, 0.65, 1.0, Math.sin(localT * 5));
  drawGossipBubble(bgCtx, 980, 365, 0.65, 1.0, Math.cos(localT * 5));
  bgCtx.restore();

  // Foreground Waving Friend with Curly Hair + Giant Red Bubble (shot_6.jpg!)
  const ctx = fgCtx;
  ctx.save();
  ctx.translate(635, 585);
  // Blue Hoodie Torso
  ctx.fillStyle = '#2563eb';
  ctx.strokeStyle = '#1e3a8a'; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.roundRect(-62, -95, 118, 220, 22); ctx.fill(); ctx.stroke();

  // Curly Hair & Head
  ctx.fillStyle = '#452c1e';
  for (let a = -3.0; a <= 0.3; a += 0.38) {
    ctx.beginPath(); ctx.arc(Math.cos(a) * 86, -182 + Math.sin(a) * 78, 26, 0, Math.PI * 2); ctx.fill();
  }
  ctx.fillStyle = '#0f0f12';
  ctx.fillRect(-16, -125, 32, 48);
  ctx.beginPath(); ctx.arc(0, -172, 76, 0, Math.PI * 2); ctx.fill();
  // White curl detail arcs on forehead (exact shot_6.jpg!)
  ctx.strokeStyle = '#d6d3c9'; ctx.lineWidth = 2.2;
  for (let row = 0; row < 3; row++) {
    for (let col = -2; col <= 2; col++) {
      ctx.beginPath(); ctx.arc(col * 18 + (row % 2) * 8, -225 + row * 14, 5, 0, Math.PI); ctx.stroke();
    }
  }
  // Smiling Eyes & Mouth
  ctx.strokeStyle = '#f8fafc'; ctx.fillStyle = '#f8fafc'; ctx.lineWidth = 7;
  ctx.beginPath();
  ctx.moveTo(-62, -172); ctx.lineTo(-36, -170);
  ctx.moveTo(-14, -170); ctx.lineTo(14, -174);
  ctx.stroke();
  ctx.beginPath(); ctx.arc(-26, -152, 18, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke();

  // Waving left arm raised beside head!
  const waveAng = -0.28 + Math.sin(localT * 10) * 0.14;
  ctx.save();
  ctx.translate(-92, -35);
  ctx.rotate(waveAng);
  ctx.fillStyle = '#0f0f12';
  // 5-finger waving hand
  ctx.beginPath(); ctx.arc(0, -135, 22, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = '#0f0f12'; ctx.lineWidth = 8; ctx.lineCap = 'round';
  for (let fa of [-1.95, -1.6, -1.25, -0.9, -0.5]) {
    ctx.beginPath(); ctx.moveTo(0, -135); ctx.lineTo(Math.cos(fa) * 44, -135 + Math.sin(fa) * 44); ctx.stroke();
  }
  ctx.fillStyle = '#2563eb';
  ctx.strokeStyle = '#1e3a8a'; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.roundRect(-22, -125, 44, 128, 16); ctx.fill(); ctx.stroke();
  ctx.restore();

  // Giant Pulsing Red Bubble above his head!
  drawGossipBubble(ctx, -28, -425, 2.25, 1.0, Math.sin(localT * 8));
  ctx.restore();
}

function renderShot6(localT, progress) {
  // Shot 6: Whip-Pan to the Guy in Green Shirt holding "MY PENCIL" (shot_7.jpg!)
  const whipOffset = Math.max(0, (1 - Math.min(1, localT * 6.5)) * 420);
  bgCtx.save();
  bgCtx.filter = whipOffset > 20 ? 'blur(12px)' : 'blur(2px)';
  bgCtx.translate(-80 - whipOffset, -220);
  bgCtx.scale(1.65, 1.65);
  drawLockerHallwaySet(bgCtx, { darkMode: false });
  drawSideStickman(bgCtx, 75, 488, 0.95, '#4ade80', { facingRight: true });
  drawSideStickman(bgCtx, 175, 495, 0.90, '#38bdf8', { facingRight: true });
  drawGossipBubble(bgCtx, 75, 365, 0.65, 1.0, Math.sin(localT * 5));
  drawGossipBubble(bgCtx, 175, 375, 0.62, 1.0, Math.cos(localT * 5));
  bgCtx.restore();

  const ctx = fgCtx;
  ctx.save();
  ctx.translate(645 + whipOffset, 585);

  // Olive-Green Shirt Torso (with 2.5D cream rim on right)
  ctx.fillStyle = '#e2d9c5';
  ctx.beginPath(); ctx.roundRect(-45, -88, 108, 210, 22); ctx.fill();
  ctx.fillStyle = '#709749';
  ctx.strokeStyle = '#3f5926'; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.roundRect(-55, -88, 108, 210, 22); ctx.fill(); ctx.stroke();

  // Black Neck & Head with 2.5D cream rim
  ctx.fillStyle = '#0f0f12'; ctx.fillRect(-16, -135, 32, 55);
  ctx.fillStyle = '#e2d9c5'; ctx.beginPath(); ctx.arc(10, -185, 72, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#0f0f12'; ctx.beginPath(); ctx.arc(0, -185, 72, 0, Math.PI * 2); ctx.fill();

  // Happy eyes & smile
  ctx.fillStyle = '#f8fafc'; ctx.strokeStyle = '#f8fafc'; ctx.lineWidth = 6.5; ctx.lineCap = 'round';
  ctx.beginPath(); ctx.arc(8, -175, 7.5, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.arc(52, -175, 6.5, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.arc(28, -152, 16, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke();

  // Bent Black Arm holding Yellow Pencil + Pink Eraser (exact shot_7.jpg!)
  ctx.strokeStyle = '#0f0f12'; ctx.lineWidth = 26; ctx.lineJoin = 'round';
  ctx.beginPath(); ctx.moveTo(-36, -12); ctx.lineTo(-36, 85); ctx.lineTo(96, 85); ctx.stroke();
  // Yellow Pencil
  ctx.save();
  ctx.translate(105, 68);
  ctx.rotate(0.52);
  ctx.fillStyle = '#fde047'; ctx.fillRect(-5, -48, 10, 78);
  ctx.fillStyle = '#f472b6'; ctx.fillRect(-5, -58, 10, 12);
  ctx.restore();

  // Giant Pulsing Red Bubble above his head!
  drawGossipBubble(ctx, -4, -408, 2.25, 1.0, Math.sin(localT * 8));
  ctx.restore();
}


// ============================================================================
// HELPER: DRAW THE RICH CAFETERIA ENVIRONMENT (Used in Shot 7 Wide, Shot 8 Table Group, Shot 9 Pan Right)
// ============================================================================
function drawCafeteriaEnvironment(ctx, opts = {}) {
  const { showBubbles = true, bubbleAlpha = 1.0, localT = 0, showProtagonistWalking = false, walkProgress = 0 } = opts;

  // Mint-green upper wall & darker sage wainscot & warm grey floor
  ctx.fillStyle = '#cfe5dd'; ctx.fillRect(-200, 44, 1900, 390);
  ctx.fillStyle = '#9bb5ac'; ctx.fillRect(-200, 434, 1900, 95);
  ctx.fillStyle = '#b5b2a8'; ctx.fillRect(-200, 529, 1900, 150);

  // Hanging ceiling lamps
  for (let lx of [250, 640, 1030]) drawHangingLamp(ctx, lx, 145);

  // 1. Far Left Blue Vending Machine & Serving Window with Wooden Blinds (exact user screenshot!)
  ctx.fillStyle = '#2563eb'; ctx.fillRect(0, 295, 98, 234);
  ctx.fillStyle = '#dbeafe'; ctx.fillRect(28, 312, 58, 155);
  const vCols = ['#db2777', '#10b981', '#eab308', '#db2777'];
  for (let r = 0; r < 4; r++) {
    ctx.fillStyle = vCols[r];
    ctx.fillRect(34, 318 + r * 36, 18, 24);
    ctx.fillStyle = vCols[(r + 1) % 4];
    ctx.fillRect(58, 318 + r * 36, 18, 24);
  }

  // Serving Window with Horizontal Wooden Blinds
  ctx.fillStyle = '#261c18'; ctx.fillRect(34, 192, 238, 198);
  ctx.fillStyle = '#d49b6a'; ctx.fillRect(42, 200, 222, 182);
  ctx.fillStyle = '#261c18'; ctx.fillRect(42, 292, 222, 10);
  ctx.strokeStyle = 'rgba(0,0,0,0.12)'; ctx.lineWidth = 2;
  for (let by = 212; by < 375; by += 14) {
    ctx.beginPath(); ctx.moveTo(42, by); ctx.lineTo(264, by); ctx.stroke();
  }

  // 2. Yellow "PIZZA FRIDAY" Poster, Red "CAFETERIA" Banner with Glossy Streak, Clock, Blue "SPIRIT WEEK" Poster
  ctx.fillStyle = '#f3dc65';
  ctx.beginPath(); ctx.roundRect(306, 240, 114, 142, 5); ctx.fill();
  ctx.fillStyle = '#eab308'; ctx.beginPath(); ctx.arc(363, 344, 26, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#991b1b'; ctx.font = '900 18px "Segoe UI", sans-serif'; ctx.textAlign = 'center';
  ctx.fillText('PIZZA', 363, 285); ctx.fillText('FRIDAY', 363, 310);

  // Red CAFETERIA Banner
  ctx.fillStyle = '#c84646';
  ctx.beginPath(); ctx.roundRect(376, 148, 390, 66, 6); ctx.fill();
  // Diagonal glossy highlight streak across banner (exact user screenshot!)
  ctx.fillStyle = 'rgba(255,255,255,0.12)';
  ctx.beginPath(); ctx.moveTo(445, 148); ctx.lineTo(505, 148); ctx.lineTo(465, 214); ctx.lineTo(405, 214); ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#f8fafc'; ctx.font = '900 38px "Segoe UI", sans-serif';
  ctx.fillText('CAFETERIA', 571, 195);

  // Wall Clock
  drawWallClock(ctx, 668, 250, 23, -1.1, 0.4);

  // Blue SPIRIT WEEK Poster
  ctx.fillStyle = '#2d5fa1';
  ctx.beginPath(); ctx.roundRect(720, 245, 104, 134, 5); ctx.fill();
  ctx.fillStyle = '#ecc028'; ctx.beginPath(); ctx.arc(772, 345, 22, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#ffffff'; ctx.font = '900 16px "Segoe UI", sans-serif';
  ctx.fillText('SPIRIT', 772, 285); ctx.fillText('WEEK', 772, 306);

  // 3. Right Side: Dark Menu Board ("TODAY PIZZA $2.50 / SALAD $2.00") & Salad Bar Counter
  ctx.fillStyle = '#38423b';
  ctx.beginPath(); ctx.roundRect(928, 222, 275, 94, 6); ctx.fill();
  ctx.fillStyle = '#eab308'; ctx.font = '900 15px "Segoe UI", sans-serif';
  ctx.fillText('TODAY', 1065, 252);
  ctx.fillStyle = '#ffffff'; ctx.font = '800 16px "Segoe UI", sans-serif';
  ctx.fillText('PIZZA  $2.50', 1065, 282);
  ctx.fillText('SALAD $2.00', 1065, 304);

  // Salad bar counter on right
  ctx.fillStyle = '#abb5b8'; ctx.fillRect(920, 412, 342, 128);
  ctx.fillStyle = '#d6cfc2'; ctx.fillRect(916, 396, 350, 20);
  for (let px of [965, 1045, 1135, 1215]) {
    drawPlateWithFood(ctx, px, 405, px % 2 === 0 ? 'pasta' : 'salad');
  }

  // 4. Back Row: Long Dark Grey Cafeteria Counter with 6 Squinting Background Students (exact user screenshot!)
  const bgStudentX = [152, 275, 425, 578, 695, 805];
  for (let bx of bgStudentX) {
    ctx.fillStyle = '#141417';
    ctx.beginPath(); ctx.arc(bx, 398, 16, 0, Math.PI * 2); ctx.fill();
    ctx.fillRect(bx - 5, 410, 10, 22);
    // Narrowed squinting eyes (- _ -)
    ctx.fillStyle = '#f8fafc';
    ctx.fillRect(bx - 9, 395, 5, 2);
    ctx.fillRect(bx + 4, 395, 5, 2);
    ctx.fillRect(bx - 3, 403, 6, 1.8);
  }
  // Long Dark Grey Counter
  ctx.fillStyle = '#475257'; ctx.fillRect(92, 418, 788, 125);
  ctx.fillStyle = '#5c686e'; ctx.fillRect(88, 416, 796, 18);
  drawPlateWithFood(ctx, 138, 425, 'pasta');
  drawPlateWithFood(ctx, 810, 425, 'pasta');

  // Empty Yellow Chair on Right of Table (exact user screenshot!)
  ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(690, 502); ctx.lineTo(690, 560);
  ctx.moveTo(748, 502); ctx.lineTo(748, 560);
  ctx.moveTo(748, 502); ctx.lineTo(756, 442);
  ctx.stroke();
  ctx.fillStyle = '#d6a329';
  ctx.fillRect(688, 498, 64, 7);
  ctx.beginPath(); ctx.roundRect(748, 440, 10, 32, 4); ctx.fill();

  // Green Backpack on right floor
  ctx.fillStyle = '#2d8a6e';
  ctx.beginPath(); ctx.roundRect(786, 506, 45, 68, 8); ctx.fill();

  // 5. Foreground Row: The 5 Friends Sitting at the White Lunch Table (100% Match to User's Screenshot!)
  const friends = [
    { x: 238, col: '#2563eb', hair: 'curly', happyArc: true },
    { x: 336, col: '#ec4899', hair: 'blondeLong', happyArc: false, hasTote: true },
    { x: 435, col: '#7e57c2', hair: 'bald', happyArc: true },
    { x: 532, col: '#d97706', hair: 'redCap', happyArc: false },
    { x: 632, col: '#2d8a6e', hair: 'balding', happyArc: true }
  ];

  for (let i = 0; i < friends.length; i++) {
    const f = friends[i];
    ctx.save();
    ctx.translate(f.x, 430);

    // Blue Chair behind friend
    ctx.fillStyle = '#1e40af';
    ctx.fillRect(-26, 62, 52, 8);
    ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 3;
    ctx.beginPath();
    ctx.moveTo(-22, 70); ctx.lineTo(-22, 128);
    ctx.moveTo(22, 70);  ctx.lineTo(22, 128);
    ctx.stroke();

    // Black Stick Legs under table (with white 2.5D left rim!)
    ctx.fillStyle = '#e2e8f0';
    ctx.fillRect(-13, 62, 7, 66);
    ctx.fillStyle = '#0f0f12';
    ctx.fillRect(-10, 62, 8, 66);
    ctx.fillRect(4, 62, 8, 66);

    // Blonde hair behind head if girl
    if (f.hair === 'blondeLong') {
      ctx.fillStyle = '#eab308';
      ctx.beginPath(); ctx.roundRect(-26, -65, 52, 65, 20); ctx.fill();
    }

    // Hoodie Torso & Arms resting on table
    ctx.fillStyle = f.col;
    ctx.strokeStyle = 'rgba(0,0,0,0.22)'; ctx.lineWidth = 1.5;
    ctx.beginPath(); ctx.roundRect(-22, -16, 44, 82, 10); ctx.fill(); ctx.stroke();
    // Arms angled onto table
    ctx.beginPath();
    ctx.moveTo(-20, -12); ctx.lineTo(-48, 2); ctx.lineTo(-42, 12); ctx.lineTo(-16, 2);
    ctx.moveTo(20, -12);  ctx.lineTo(48, 2);  ctx.lineTo(42, 12);  ctx.lineTo(16, 2);
    ctx.fill();

    // Pink tote bag hanging on chair for friend #2 (exact user screenshot!)
    if (f.hasTote) {
      ctx.fillStyle = '#db2777';
      ctx.beginPath();
      ctx.moveTo(0, 38); ctx.lineTo(42, 52); ctx.lineTo(22, 96); ctx.lineTo(-12, 68);
      ctx.closePath(); ctx.fill();
    }

    // Curly hair behind head for friend #1
    if (f.hair === 'curly') {
      ctx.fillStyle = '#452c1e';
      for (let a = -3.0; a <= 0.2; a += 0.45) {
        ctx.beginPath(); ctx.arc(Math.cos(a) * 24, -44 + Math.sin(a) * 22, 8, 0, Math.PI * 2); ctx.fill();
      }
    }

    // Neck & Head
    ctx.fillStyle = '#0f0f12';
    ctx.fillRect(-5, -28, 10, 18);
    ctx.fillStyle = '#e2e8f0';
    ctx.beginPath(); ctx.arc(-2, -44, 22, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = '#0f0f12';
    ctx.beginPath(); ctx.arc(0, -44, 22, 0, Math.PI * 2); ctx.fill();

    if (f.hair === 'redCap') {
      ctx.fillStyle = '#dc2626';
      ctx.beginPath(); ctx.arc(0, -48, 22, Math.PI, Math.PI * 2); ctx.fill();
    } else if (f.hair === 'curly') {
      ctx.strokeStyle = '#d6d3c9'; ctx.lineWidth = 1.4;
      for (let c = -1; c <= 1; c++) {
        ctx.beginPath(); ctx.arc(c * 8, -56, 3, 0, Math.PI); ctx.stroke();
      }
    }

    // Happy Talking Faces (^ o ^ or • u • — exact user screenshot!)
    ctx.strokeStyle = '#f8fafc'; ctx.fillStyle = '#f8fafc'; ctx.lineWidth = 2.5;
    if (f.happyArc) {
      ctx.beginPath(); ctx.arc(-8, -46, 4.5, Math.PI, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.arc(8, -46, 4.5, Math.PI, Math.PI * 2); ctx.stroke();
      ctx.beginPath(); ctx.arc(0, -34, 4.5, 0, Math.PI * 2); ctx.stroke();
    } else {
      ctx.beginPath(); ctx.arc(-8, -46, 2.8, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.arc(8, -46, 2.8, 0, Math.PI * 2); ctx.fill();
      ctx.beginPath(); ctx.arc(0, -36, 5.5, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke();
    }

    ctx.restore();

    // Red Gossip Bubble above each of the 5 friends!
    if (showBubbles) {
      const bA = Math.min(1, Math.max(0, (bubbleAlpha - i * 0.14) * 3.0));
      drawGossipBubble(ctx, f.x, 322, 0.72, bA, Math.sin(localT * 6 + i));
    }
  }

  // 6. Long White Foreground Lunch Table + Props on Table (Water bottle, Plates, Ketchup bottle) + Red Backpack
  // Table surface & legs
  ctx.fillStyle = '#e2e8f0';
  ctx.beginPath();
  ctx.moveTo(192, 428); ctx.lineTo(656, 428);
  ctx.lineTo(668, 456); ctx.lineTo(178, 456);
  ctx.closePath(); ctx.fill();
  ctx.fillStyle = '#cbd5e1';
  ctx.fillRect(178, 456, 490, 14);
  ctx.fillRect(184, 470, 8, 98);
  ctx.fillRect(654, 470, 8, 98);

  // Props on table: Water bottle on left, 4 food plates, Red Ketchup bottle on right (exact user screenshot!)
  ctx.fillStyle = '#dbeafe'; ctx.fillRect(184, 412, 13, 28);
  ctx.fillStyle = '#3b82f6'; ctx.fillRect(184, 420, 13, 8);
  drawPlateWithFood(ctx, 232, 442, 'pasta');
  drawPlateWithFood(ctx, 322, 442, 'salad');
  drawPlateWithFood(ctx, 425, 442, 'pasta');
  drawPlateWithFood(ctx, 524, 442, 'salad');
  // Red ketchup bottle
  ctx.fillStyle = '#dc2626';
  ctx.beginPath(); ctx.roundRect(622, 414, 11, 26, 3); ctx.fill();
  ctx.fillRect(625, 406, 5, 10);

  // Red Backpack on Floor at Front-Left of Table (exact user screenshot!)
  ctx.fillStyle = '#dc2626';
  ctx.beginPath(); ctx.roundRect(172, 506, 48, 68, 8); ctx.fill();
  ctx.fillStyle = '#b91c1c';
  ctx.fillRect(180, 535, 32, 28);

  // Optional: Protagonist in Yellow Hoodie walking up to the table (Shot 7!)
  if (showProtagonistWalking) {
    const px = 625 - walkProgress * 45;
    drawSideStickman(ctx, px, 478, 1.05, '#eab308', { facingRight: false });
  }
}


// ============================================================================
// SHOT 7 (17.2s - 20.5s): CAFETERIA WIDE MASTER SHOT (shot_8.jpg)
// ============================================================================
function renderShot7(localT, progress) {
  const ctx = fgCtx;
  ctx.save();
  drawCafeteriaEnvironment(ctx, {
    showBubbles: true,
    bubbleAlpha: Math.min(1, localT * 0.9),
    localT,
    showProtagonistWalking: true,
    walkProgress: progress
  });
  ctx.restore();
}


// ============================================================================
// SHOT 8 (20.5s - 24.5s): CAFETERIA LUNCH TABLE MEDIUM GROUP SHOT (100% User Screenshot!)
// ============================================================================
function renderShot8(localT, progress) {
  const ctx = fgCtx;
  ctx.save();
  // Exact camera crop & zoom onto the 5 friends at the white lunch table (matching media_1794296553434_f4fe12f1.jpg!)
  const z = 1.48 + progress * 0.04;
  ctx.translate(640, 390);
  ctx.scale(z, z);
  ctx.translate(-445, -405);

  drawCafeteriaEnvironment(ctx, {
    showBubbles: true,
    bubbleAlpha: 1.5,
    localT,
    showProtagonistWalking: false
  });
  ctx.restore();
}


// ============================================================================
// SHOT 9 (24.5s - 29.0s): CAMERA PAN RIGHT TO OUTCAST GIRL ("NO SYMBOL" — shot_9.jpg)
// ============================================================================
function renderShot9(localT, progress) {
  const ctx = fgCtx;
  ctx.save();
  // Smooth camera pan from center-right over to the lone girl at the small round table!
  const panX = 560 + Math.min(1, progress * 1.6) * 285;
  ctx.translate(640, 390);
  ctx.scale(1.42, 1.42);
  ctx.translate(-panX, -415);

  drawCafeteriaEnvironment(ctx, {
    showBubbles: true,
    bubbleAlpha: 1.5,
    localT,
    showProtagonistWalking: false
  });

  // Draw the Lone Outcast Girl sitting at the Small Round Table on the Right (exact shot_9.jpg!)
  ctx.save();
  ctx.translate(960, 488);

  // Left Chair & Right Empty Chair
  ctx.strokeStyle = '#1e293b'; ctx.lineWidth = 3.5;
  ctx.beginPath();
  ctx.moveTo(-72, 22); ctx.lineTo(-72, 92);
  ctx.moveTo(-24, 22); ctx.lineTo(-24, 92);
  ctx.moveTo(-72, 22); ctx.lineTo(-82, -38);
  ctx.moveTo(85, 22);  ctx.lineTo(85, 92);
  ctx.moveTo(132, 22); ctx.lineTo(132, 92);
  ctx.moveTo(132, 22); ctx.lineTo(140, -38);
  ctx.stroke();
  ctx.fillStyle = '#94a3b8';
  ctx.beginPath(); ctx.roundRect(-86, -42, 10, 38, 4); ctx.roundRect(134, -42, 10, 38, 4); ctx.fill();

  // Lone Girl sitting hunched over reading a blue book (shot_9.jpg!)
  // Black legs
  ctx.strokeStyle = '#0f0f12'; ctx.lineWidth = 12; ctx.lineCap = 'round'; ctx.lineJoin = 'round';
  ctx.beginPath(); ctx.moveTo(-58, 16); ctx.lineTo(-22, 22); ctx.lineTo(-16, 86); ctx.stroke();

  // Long brown hair
  ctx.fillStyle = '#5c3a24';
  ctx.beginPath();
  ctx.roundRect(-68, -88, 52, 68, 22);
  ctx.fill();

  // Cream sweater torso & bent arm
  ctx.fillStyle = '#e5dec9';
  ctx.strokeStyle = '#78716c'; ctx.lineWidth = 2;
  ctx.beginPath(); ctx.roundRect(-72, -35, 36, 58, 10); ctx.fill(); ctx.stroke();
  ctx.beginPath(); ctx.roundRect(-62, -25, 45, 14, 6); ctx.fill(); ctx.stroke();

  // Black Head tilted down with sad tired eyes
  ctx.fillStyle = '#0f0f12';
  ctx.beginPath(); ctx.arc(-40, -62, 22, 0, Math.PI * 2); ctx.fill();
  ctx.strokeStyle = '#f8fafc'; ctx.lineWidth = 2.2;
  ctx.beginPath();
  ctx.moveTo(-42, -68); ctx.lineTo(-34, -66);
  ctx.moveTo(-28, -64); ctx.lineTo(-22, -62);
  ctx.stroke();
  ctx.fillStyle = '#f8fafc';
  ctx.beginPath(); ctx.arc(-38, -58, 3, 0, Math.PI * 2); ctx.arc(-26, -55, 3, 0, Math.PI * 2); ctx.fill();
  ctx.beginPath(); ctx.arc(-34, -46, 4.5, Math.PI * 1.15, Math.PI * 1.85); ctx.stroke();

  // Small White Round Table & Blue Book
  ctx.fillStyle = '#cbd5e1'; ctx.fillRect(22, -2, 8, 92);
  ctx.fillStyle = '#f1f5f9';
  ctx.beginPath(); ctx.ellipse(26, -4, 58, 9, 0, 0, Math.PI * 2); ctx.fill();
  drawPlateWithFood(ctx, 22, -6, 'pasta');
  // Blue standing book
  ctx.fillStyle = '#2b547e';
  ctx.fillRect(28, -42, 28, 36);
  ctx.fillStyle = '#cbd5e1';
  ctx.fillRect(34, -36, 16, 6);

  ctx.restore();
  ctx.restore();
}


// ============================================================================
// SHOT 10 (29.0s - 31.5s): LOCKER BOKEH REACTION CLOSE-UP (ref_contact_sheet #11)
// ============================================================================
function renderShot10(localT, progress, lipVal) {
  bgCtx.save();
  bgCtx.filter = 'blur(9px)';
  bgCtx.translate(-220, -180);
  bgCtx.scale(1.5, 1.5);
  drawLockerHallwaySet(bgCtx, { darkMode: false });
  drawSideStickman(bgCtx, 740, 488, 0.92, '#4ade80', { facingRight: false });
  drawSideStickman(bgCtx, 830, 488, 0.92, '#db2777', { facingRight: true });
  bgCtx.restore();

  const ctx = fgCtx;
  ctx.save();
  ctx.translate(785, 535);
  // Yellow Hoodie Torso & Hood with 2.5D white/gold rim on right
  ctx.fillStyle = '#f8fafc';
  ctx.beginPath(); ctx.roundRect(-52, -45, 114, 210, 24); ctx.fill();
  ctx.fillStyle = '#eab308';
  ctx.strokeStyle = '#785a0c'; ctx.lineWidth = 2.5;
  ctx.beginPath(); ctx.roundRect(-58, -45, 112, 210, 24); ctx.fill(); ctx.stroke();
  // White drawstrings
  ctx.strokeStyle = '#f8fafc'; ctx.lineWidth = 3;
  ctx.beginPath(); ctx.moveTo(-24, -18); ctx.lineTo(-24, 52); ctx.moveTo(8, -18); ctx.lineTo(8, 52); ctx.stroke();

  // Black Neck & Head with 2.5D white rim on right
  ctx.fillStyle = '#0f0f12'; ctx.fillRect(-20, -95, 36, 65);
  ctx.fillStyle = '#f8fafc'; ctx.beginPath(); ctx.arc(8, -142, 74, 0, Math.PI * 2); ctx.fill();
  ctx.fillStyle = '#0f0f12'; ctx.beginPath(); ctx.arc(0, -142, 74, 0, Math.PI * 2); ctx.fill();

  // Suspicious narrowed eyes & grey eye-bags looking left
  ctx.strokeStyle = '#f8fafc'; ctx.fillStyle = '#f8fafc'; ctx.lineWidth = 5.5; ctx.lineCap = 'round';
  ctx.beginPath();
  ctx.arc(-44, -162, 16, Math.PI * 1.15, Math.PI * 1.85);
  ctx.stroke();
  ctx.beginPath();
  ctx.arc(-8, -162, 16, Math.PI * 1.15, Math.PI * 1.85);
  ctx.stroke();
  ctx.fillRect(-52, -146, 16, 5);
  ctx.fillRect(-16, -146, 16, 5);
  // Grey tired bags
  ctx.strokeStyle = '#64748b'; ctx.lineWidth = 4.5;
  ctx.beginPath(); ctx.arc(-44, -142, 12, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke();
  ctx.beginPath(); ctx.arc(-8, -142, 12, 0.15 * Math.PI, 0.85 * Math.PI); ctx.stroke();
  // Mouth
  ctx.strokeStyle = '#f8fafc'; ctx.lineWidth = 5;
  ctx.beginPath(); ctx.moveTo(-36, -118); ctx.lineTo(-16, -118); ctx.stroke();

  ctx.restore();
}


// ============================================================================
// SHOT 11 (31.5s - 34.5s): CRIMSON RIM-LIT LOCKER CLIMAX ("THREE WEEKS LATER" — shot_10.jpg)
// ============================================================================
function renderShot11(localT, progress) {
  const ctx = fgCtx;
  ctx.save();
  const z = 1.38 + progress * 0.08;
  ctx.translate(640, 360); ctx.scale(z, z); ctx.translate(-420, -395);

  drawLockerHallwaySet(ctx, { darkMode: true });

  // Crimson-Red Aura Rim-Lit Girl standing in center with back turned (exact shot_10.jpg!)
  ctx.save();
  ctx.translate(422, 488);

  // Red Aura Rim Light shifted +6px right
  ctx.fillStyle = '#ef4444';
  ctx.beginPath(); ctx.roundRect(-14, 38, 12, 95, 5); ctx.roundRect(6, 38, 12, 95, 5); ctx.fill();
  ctx.beginPath(); ctx.roundRect(-24, -45, 56, 88, 12); ctx.fill();
  ctx.beginPath(); ctx.roundRect(-38, -42, 18, 84, 8); ctx.roundRect(24, -42, 18, 84, 8); ctx.fill();
  ctx.beginPath(); ctx.roundRect(-34, -115, 74, 78, 28); ctx.fill();

  // Main Girl Silhouette (Back turned: dark crimson hair, peach-cream sweater, black legs)
  ctx.fillStyle = '#09090b';
  ctx.fillRect(-16, 38, 11, 95);
  ctx.fillRect(3, 38, 11, 95);
  ctx.fillStyle = '#f5cbb7';
  ctx.beginPath(); ctx.roundRect(-26, -45, 52, 88, 12); ctx.fill();
  ctx.beginPath(); ctx.roundRect(-40, -42, 16, 84, 8); ctx.roundRect(22, -42, 16, 84, 8); ctx.fill();
  ctx.fillStyle = '#6b0505';
  ctx.beginPath(); ctx.roundRect(-36, -115, 72, 78, 28); ctx.fill();

  ctx.restore();
  ctx.restore();
}


// ============================================================================
// MASTER DETERMINISTIC RENDER ENTRY POINT (30fps)
// ============================================================================
window.renderAtTime = function(t) {
  let activeShot = TIMELINE.shots[0];
  for (let sh of TIMELINE.shots) {
    if (t >= sh.start && t <= sh.end + 0.02) {
      activeShot = sh;
      break;
    }
  }
  if (t > TIMELINE.shots[TIMELINE.shots.length - 1].end) {
    activeShot = TIMELINE.shots[TIMELINE.shots.length - 1];
  }

  const shId = activeShot.shot;
  const localT = Math.max(0, t - activeShot.start);
  const dur = Math.max(0.1, activeShot.end - activeShot.start);
  const progress = Math.min(1, localT / dur);
  const frameIdx = Math.min(TIMELINE.lip_env.length - 1, Math.max(0, Math.floor(t * 30)));
  const lipVal = TIMELINE.lip_env[frameIdx] || 0.0;

  bgCtx.clearRect(0, 0, 1280, 720);
  fgCtx.clearRect(0, 0, 1280, 720);

  if (shId === 1) renderShot1(localT, progress, lipVal);
  else if (shId === 2) renderShot2(localT, progress, lipVal);
  else if (shId === 3) renderShot3(localT, progress, lipVal);
  else if (shId === 4) renderShot4(localT, progress);
  else if (shId === 5) renderShot5(localT, progress);
  else if (shId === 6) renderShot6(localT, progress);
  else if (shId === 7) renderShot7(localT, progress);
  else if (shId === 8) renderShot8(localT, progress);
  else if (shId === 9) renderShot9(localT, progress);
  else if (shId === 10) renderShot10(localT, progress, lipVal);
  else renderShot11(localT, progress);
};

window.renderAtTime(0.5);
</script>
</body>
</html>
"""

with open(TIMELINE_PATH, "r", encoding="utf-8") as f:
    timeline_data = json.load(f)

with open(HTML_OUT, "w", encoding="utf-8") as f:
    f.write(HTML_TEMPLATE.replace("__TIMELINE_JSON__", json.dumps(timeline_data, ensure_ascii=False)))

print("conchaser_scene_v3.html generated successfully.")
