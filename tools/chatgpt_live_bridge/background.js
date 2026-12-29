// MV3 Background Service Worker - relays ChatGPT Live turns to http://127.0.0.1:7777/api/zoom/chatgpt-bridge (immune to page CSP)
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  fetch("http://127.0.0.1:7777/api/zoom/chatgpt-bridge", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(msg || {}),
  })
    .then((r) => r.json())
    .then((data) => sendResponse(data))
    .catch((err) => sendResponse({ success: false, error: String(err) }));
  return true;
});
