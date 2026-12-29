// NOVA x ChatGPT Live Cabin Bridge v3.6 (Immortal Stream + Multi-Session Orb Reopen without F5)
// 1. Hooks getUserMedia & RTCPeerConnection at document_start before OpenAI scripts load
// 2. Forces 100% Pure VB-Cable Zoom Audio (locks out physical PC Mic)
// 3. Returns a fresh cloned MediaStream (mixerDest.stream.clone()) and protects master VB-Cable tracks from .stop()
//    so closing the Live Orb, opening a new chat, and reopening the Live Orb works infinitely without reloading the page!
// 4. Captures real-time voice transcripts from WebRTC DataChannel / DOM & relays to http://127.0.0.1:7788

(function () {
  if (window.__NOVA_CHATGPT_BRIDGE_V36__) return;
  window.__NOVA_CHATGPT_BRIDGE_V36__ = true;

  const STAGE_URL = "http://127.0.0.1:7788";

  let mixerCtx = null;
  let mixerDest = null;
  let zoomGainNode = null;
  let cableStream = null;
  let cableSourceNode = null;
  let cableSinkId = "";
  let isCableConnected = false;
  let isOrbSpeaking = false;
  let lastSentSignature = "";
  let debounceTimer = null;
  let stageWin = null;
  let domObserver = null;
  let lastPageUrl = location.href;
  const activePeerConnections = new Set();

  // Protect master VB-Cable & mixer tracks so OpenAI's cleanup track.stop() when closing the Orb never kills our persistent audio bus
  const origTrackStop = MediaStreamTrack.prototype.stop;
  MediaStreamTrack.prototype.stop = function (...args) {
    if (this && this.__novaProtected) {
      return;
    }
    return origTrackStop.apply(this, args);
  };

  function protectStreamTracks(stream) {
    if (!stream) return;
    try {
      stream.getTracks().forEach((t) => {
        t.__novaProtected = true;
      });
    } catch (e) {}
  }

  function isStreamAlive(stream) {
    if (!stream || !stream.active) return false;
    const tracks = stream.getAudioTracks();
    return tracks.length > 0 && tracks.every((t) => t.readyState === "live");
  }

  const trackedMediaEls = new Set();
  function routeAudioElToCable(el) {
    if (!el) return;
    trackedMediaEls.add(el);
    if (cableSinkId && typeof el.setSinkId === "function" && el.sinkId !== cableSinkId) {
      el.setSinkId(cableSinkId).catch(() => {});
    }
  }

  // Hook both srcObject setter and play() so even detached new Audio() with autoplay routes 100% to CABLE Input
  const srcObjDesc = Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype, "srcObject");
  if (srcObjDesc && srcObjDesc.set) {
    Object.defineProperty(HTMLMediaElement.prototype, "srcObject", {
      configurable: true,
      enumerable: true,
      get: srcObjDesc.get,
      set: function (val) {
        srcObjDesc.set.call(this, val);
        routeAudioElToCable(this);
      },
    });
  }

  const origMediaPlay = HTMLMediaElement.prototype.play;
  HTMLMediaElement.prototype.play = function (...args) {
    routeAudioElToCable(this);
    return origMediaPlay.apply(this, args);
  };

  function ensureMixer() {
    if (!mixerCtx || mixerCtx.state === "closed") {
      const AC = window.AudioContext || window.webkitAudioContext;
      mixerCtx = new AC();
      zoomGainNode = mixerCtx.createGain();
      zoomGainNode.gain.value = 1.0;
      mixerDest = null;
    }
    if (!mixerDest || !isStreamAlive(mixerDest.stream)) {
      mixerDest = mixerCtx.createMediaStreamDestination();
      protectStreamTracks(mixerDest.stream);
      try {
        zoomGainNode.disconnect();
      } catch (e) {}
      zoomGainNode.connect(mixerDest);
      // Silent keepalive oscillator so WebRTC never times out during quiet pauses
      try {
        const osc = mixerCtx.createOscillator();
        const silentGain = mixerCtx.createGain();
        silentGain.gain.value = 0.00001;
        osc.connect(silentGain);
        silentGain.connect(mixerDest);
        osc.start();
      } catch (e) {}
    }
    if (mixerCtx.state === "suspended") {
      mixerCtx.resume().catch(() => {});
    }
    return { mixerCtx, mixerDest, zoomGainNode };
  }

  const origGetUserMedia = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);

  async function connectPureVbCable() {
    try {
      // Always unmute & reset speaking state when starting a new Voice Orb session
      isOrbSpeaking = false;
      const { mixerCtx, mixerDest, zoomGainNode } = ensureMixer();
      zoomGainNode.gain.value = 1.0;

      let devices = await navigator.mediaDevices.enumerateDevices();
      let cableDev = devices.find(
        (d) => d.kind === "audioinput" && /cable\s*output|vb-audio/i.test(d.label || "")
      );
      if (!cableDev || !cableDev.deviceId) {
        const temp = await origGetUserMedia({ audio: true });
        temp.getTracks().forEach((t) => origTrackStop.call(t));
        devices = await navigator.mediaDevices.enumerateDevices();
        cableDev = devices.find(
          (d) => d.kind === "audioinput" && /cable\s*output|vb-audio/i.test(d.label || "")
        );
      }
      if (!cableDev) {
        updateStatus("⚠ Không tìm thấy CABLE Output", "#fbbf24");
        return null;
      }

      const outDev = devices.find(
        (d) => d.kind === "audiooutput" && /cable\s*input|vb-audio/i.test(d.label || "")
      );
      if (outDev && outDev.deviceId) {
        cableSinkId = outDev.deviceId;
        document.querySelectorAll("audio").forEach(routeAudioElToCable);
        trackedMediaEls.forEach(routeAudioElToCable);
      }

      // Only re-open hardware CABLE Output stream if not yet open or if Windows reset it
      if (!isStreamAlive(cableStream)) {
        if (cableStream) {
          cableStream.getTracks().forEach((t) => {
            t.__novaProtected = false;
            origTrackStop.call(t);
          });
        }
        cableStream = await origGetUserMedia({
          audio: {
            deviceId: { exact: cableDev.deviceId },
            echoCancellation: false,
            noiseSuppression: false,
            autoGainControl: false,
          },
        });
        protectStreamTracks(cableStream);
        try {
          if (cableSourceNode) cableSourceNode.disconnect();
        } catch (e) {}
        cableSourceNode = mixerCtx.createMediaStreamSource(cableStream);
        cableSourceNode.connect(zoomGainNode);
      }

      isCableConnected = true;
      updateBtn(true);
      updateStatus("🔒 Đã khóa Mic Máy Cây — Chỉ nghe 100% từ Zoom", "#34d399");

      // Return an independent clone so when OpenAI closes the Orb and calls track.stop(),
      // only that session's clone ends while our master mixerDest.stream stays 100% live for the next Orb!
      return mixerDest.stream.clone();
    } catch (err) {
      console.warn("[NOVA Pure VB-Cable error]:", err);
      return null;
    }
  }

  // 1. Override getUserMedia at document_start: NEVER connect physical Microphone! Return fresh cloned VB-Cable stream every time Orb opens!
  navigator.mediaDevices.getUserMedia = async function (constraints) {
    if (!constraints || !constraints.audio) {
      return origGetUserMedia(constraints);
    }
    const pureZoomStream = await connectPureVbCable();
    if (pureZoomStream) {
      return pureZoomStream;
    }
    return origGetUserMedia(constraints);
  };

  // 2. Auto-duck VB-Cable input while ChatGPT Blue Orb is speaking (using WebRTC RTP SynchronizationSources + Analyser)
  setInterval(() => {
    let speakingNow = false;
    activePeerConnections.forEach((pc) => {
      try {
        if (pc.connectionState === "closed" || pc.connectionState === "failed") {
          activePeerConnections.delete(pc);
          return;
        }
        const receivers = pc.getReceivers ? pc.getReceivers() : [];
        for (const r of receivers) {
          if (r.track && r.track.kind === "audio" && typeof r.getSynchronizationSources === "function") {
            const ssrcs = r.getSynchronizationSources();
            for (const s of ssrcs) {
              if (typeof s.audioLevel === "number" && s.audioLevel > 0.006) {
                speakingNow = true;
              }
            }
          }
        }
      } catch (e) {}
    });
    if (speakingNow) {
      isOrbSpeaking = true;
      if (zoomGainNode) zoomGainNode.gain.value = 0.0;
    } else if (isOrbSpeaking) {
      isOrbSpeaking = false;
      if (zoomGainNode) zoomGainNode.gain.value = 1.0;
    }
  }, 40);

  const OrigPeerConnection = window.RTCPeerConnection;
  if (OrigPeerConnection) {
    window.RTCPeerConnection = function (...args) {
      const pc = new OrigPeerConnection(...args);
      activePeerConnections.add(pc);
      // Reset gain immediately when a new WebRTC Voice Orb session starts
      isOrbSpeaking = false;
      if (zoomGainNode) zoomGainNode.gain.value = 1.0;

      pc.addEventListener("connectionstatechange", () => {
        if (pc.connectionState === "closed" || pc.connectionState === "disconnected" || pc.connectionState === "failed") {
          activePeerConnections.delete(pc);
          isOrbSpeaking = false;
          if (zoomGainNode) zoomGainNode.gain.value = 1.0;
        }
      });

      pc.addEventListener("track", (event) => {
        if (event.track && event.track.kind === "audio") {
          try {
            if (cableSinkId) {
              setTimeout(() => {
                document.querySelectorAll("audio").forEach(routeAudioElToCable);
                trackedMediaEls.forEach(routeAudioElToCable);
              }, 50);
            }
          } catch (e) {}
        }
      });

      function attachChannelListener(ch) {
        if (!ch) return;
        ch.addEventListener("message", (ev) => {
          try {
            const raw = typeof ev.data === "string" ? ev.data : new TextDecoder().decode(ev.data);
            if (!raw || raw[0] !== "{") return;
            const msg = JSON.parse(raw);
            const t = String(msg.type || "");
            if (
              t === "response.audio_transcript.done" ||
              t === "response.text.done" ||
              t === "conversation.item.input_audio_transcription.completed"
            ) {
              const txt = String(msg.transcript || msg.text || "").trim();
              if (txt && txt.length > 1) {
                pushTurnPayload(
                  t.includes("input_audio") ? { user_text: txt } : { assistant_text: txt }
                );
              }
            }
          } catch (e) {}
        });
      }

      const origCreateDC = pc.createDataChannel.bind(pc);
      pc.createDataChannel = function (...dcArgs) {
        const ch = origCreateDC(...dcArgs);
        attachChannelListener(ch);
        return ch;
      };
      pc.addEventListener("datachannel", (ev) => attachChannelListener(ev.channel));

      return pc;
    };
    window.RTCPeerConnection.prototype = OrigPeerConnection.prototype;
  }

  let liveUserText = "";
  let liveAsstText = "";

  function pushTurnPayload(partial) {
    if (partial.user_text) liveUserText = partial.user_text;
    if (partial.assistant_text) liveAsstText = partial.assistant_text;
    const payload = {
      user_text: partial.user_text || liveUserText || "",
      assistant_text: partial.assistant_text || liveAsstText || "",
      text: partial.assistant_text || partial.user_text || "",
    };
    const sig = `${payload.user_text}|||${payload.assistant_text}`;
    if (!sig || sig === "|||" || sig === lastSentSignature) return;
    lastSentSignature = sig;

    if (stageWin && !stageWin.closed) {
      try {
        stageWin.postMessage({ type: "NOVA_CHATGPT_TURN", ...payload }, "*");
        updateStatus("✓ Đã chiếu sang Màn LED 2 Cột", "#34d399");
      } catch (e) {}
    }

    try {
      window.postMessage({ type: "NOVA_EXT_RELAY", payload }, "*");
    } catch (e) {}
  }

  function scanAndPushTurns() {
    const userNodes = Array.from(document.querySelectorAll('[data-message-author-role="user"]'));
    const asstNodes = Array.from(document.querySelectorAll('[data-message-author-role="assistant"]'));

    const lastUser = userNodes.length ? (userNodes[userNodes.length - 1].innerText || "").trim() : "";
    const lastAsst = asstNodes.length ? (asstNodes[asstNodes.length - 1].innerText || "").trim() : "";

    if (!lastUser && !lastAsst) return;
    if (lastAsst === "Mình nghe đây." && (!lastUser || lastUser.toLowerCase() === "alo")) return;

    pushTurnPayload({ user_text: lastUser, assistant_text: lastAsst });
  }

  window.addEventListener("message", (ev) => {
    if (ev.data && ev.data.type === "NOVA_EXT_ACK" && ev.data.seq) {
      updateStatus(`✓ Đã chiếu LED 2 Cột SEQ #${ev.data.seq}`, "#34d399");
    }
  });

  function updateStatus(msg, color) {
    const el = document.getElementById("nova-bridge-status");
    if (el) {
      el.textContent = msg;
      el.style.color = color || "#38bdf8";
    }
  }

  function updateBtn(on) {
    const b = document.getElementById("nova-zoom-audio-btn");
    if (!b) return;
    b.textContent = on
      ? "🚫 Đã Khóa Mic Máy Cây (Chỉ Nghe 100% Từ Zoom)"
      : "🔗 1. Khóa Mic Máy Cây & Chỉ Nghe Zoom";
    b.style.background = on ? "#059669" : "#0284c7";
  }

  function ensureMounted() {
    if (!document.body) return;
    // Detect SPA navigation (e.g., clicking "New chat" / Mở đoạn chat mới) and reset turn state + unmute gain
    if (location.href !== lastPageUrl) {
      lastPageUrl = location.href;
      liveUserText = "";
      liveAsstText = "";
      lastSentSignature = "";
      isOrbSpeaking = false;
      if (zoomGainNode) zoomGainNode.gain.value = 1.0;
      ensureMixer();
    }
    if (!document.getElementById("nova-chatgpt-cabin-bar")) {
      const bar = document.createElement("div");
      bar.id = "nova-chatgpt-cabin-bar";
      bar.style.cssText =
        "position:fixed;top:12px;right:16px;z-index:999999;display:flex;align-items:center;gap:8px;padding:8px 12px;border-radius:12px;background:rgba(15,23,42,0.95);border:1px solid #38bdf8;box-shadow:0 8px 25px rgba(0,0,0,0.5);font-family:system-ui,sans-serif;font-size:12px;color:#fff;";
      bar.innerHTML =
        '<span style="font-weight:800;color:#38bdf8">🔵 NOVA CABIN (CHỈ NGHE ZOOM)</span>' +
        '<button id="nova-zoom-audio-btn" style="padding:5px 10px;border-radius:8px;background:#059669;border:1px solid #34d399;color:#fff;font-weight:700;cursor:pointer">🚫 Đã Khóa Mic Máy Cây (Chỉ Nghe 100% Từ Zoom)</button>' +
        '<button id="nova-stage-btn" style="padding:5px 10px;border-radius:8px;background:#4f46e5;border:1px solid #818cf8;color:#fff;font-weight:700;cursor:pointer">🖥️ 2. Mở Màn LED 2 Cột</button>' +
        '<span id="nova-bridge-status" style="font-size:11px;color:#34d399;font-family:monospace">🔒 Đã ngắt Mic ngoài</span>';
      document.body.appendChild(bar);
      document.getElementById("nova-zoom-audio-btn").onclick = connectPureVbCable;
      document.getElementById("nova-stage-btn").onclick = () => {
        stageWin = window.open(STAGE_URL, "nova_stage");
        updateStatus("🖥️ Đã kết nối Màn LED 2 Cột!", "#34d399");
        setTimeout(scanAndPushTurns, 600);
      };
      connectPureVbCable();
    }
    if (!domObserver && document.body) {
      domObserver = new MutationObserver(() => {
        clearTimeout(debounceTimer);
        debounceTimer = setTimeout(scanAndPushTurns, 220);
      });
      domObserver.observe(document.body, { childList: true, subtree: true, characterData: true });
    }
  }

  // Self-healing mount loop (handles document_start, React hydration, and SPA navigation)
  setInterval(ensureMounted, 1000);
  if (document.readyState === "loading") {
    window.addEventListener("DOMContentLoaded", ensureMounted);
  } else {
    ensureMounted();
  }
})();
