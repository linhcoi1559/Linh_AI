// Isolated-world relay that forwards turn events & Zoom PCM audio pulls between MAIN world bridge.js and MV3 background service worker (bypasses CSP 100%)
window.addEventListener("message", (event) => {
  if (event.source !== window || !event.data || event.data.type !== "NOVA_EXT_RELAY") return;
  const reqId = event.data.reqId || "";
  try {
    chrome.runtime.sendMessage(event.data.payload, (res) => {
      if (res) {
        if (res.seq) {
          window.postMessage({ type: "NOVA_EXT_ACK", seq: res.seq }, "*");
        }
        if (reqId || res.audio_b64 !== undefined) {
          window.postMessage({ type: "NOVA_EXT_RES", reqId, res }, "*");
        }
      }
    });
  } catch (e) {}
});
