(function (global) {
  "use strict";

  const ROUTES = {
    fast_chat: "Chat nhanh",
    internal_knowledge: "Kiến thức nội bộ",
    creative_analysis: "Sáng tạo và phân tích",
    agent_task: "Agent thực hiện công việc",
  };
  const EDITABLE_ROUTES = ["fast_chat", "internal_knowledge", "creative_analysis"];
  const DEFAULT_PROVIDERS = ["gemini", "groq", "openrouter", "openai", "anthropic-api"];
  const COST_CLASSES = ["paid", "free", "subscription", "local"];
  let root = null;
  let state = null;

  const esc = (value) => String(value == null ? "" : value)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;")
    .replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  const clamp = (value, low, high, fallback) => {
    const n = Number(value);
    return Number.isFinite(n) ? Math.max(low, Math.min(high, Math.round(n))) : fallback;
  };
  const clone = (value) => JSON.parse(JSON.stringify(value || {}));
  const providerLabel = (id) => String(id || "")
    .replace(/[-_]/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
  const normalizeCostClass = (value) => {
    const normalized = String(value || "paid").trim().toLowerCase();
    return COST_CLASSES.includes(normalized) ? normalized : "paid";
  };

  function normalize(settings) {
    const source = clone(settings);
    const routes = {};
    EDITABLE_ROUTES.forEach((route) => {
      const input = source.routes && source.routes[route] || {};
      routes[route] = {
        mode: input.mode || "api",
        providers: Array.isArray(input.providers) ? input.providers.map((row) => ({
          provider: String(row && row.provider || ""),
          model: String(row && row.model || ""),
          enabled: row && row.enabled !== false,
          timeout_seconds: clamp(row && row.timeout_seconds, 5, 120, 30),
          max_retries: clamp(row && row.max_retries, 0, 2, 0),
          cost_class: normalizeCostClass(row && row.cost_class),
        })) : [],
      };
    });
    routes.agent_task = { mode: "agent", providers: [] };
    return {
      enabled: source.enabled === true,
      status_cards: source.status_cards !== false,
      members: clone(source.members),
      provider_availability: clone(source.provider_availability),
      routes,
    };
  }

  function providerOptions(route, current) {
    const available = Object.keys(state.provider_availability || {});
    const configured = (state.routes[route].providers || []).map((row) => row.provider);
    const ids = [...new Set(DEFAULT_PROVIDERS.concat(available, configured, current).filter(Boolean))];
    return ids.map((id) => {
      const selected = id === current ? " selected" : "";
      const ready = state.provider_availability && state.provider_availability[id] === true;
      return `<option value="${esc(id)}"${selected}>${esc(providerLabel(id))}${ready ? " · sẵn sàng" : " · chưa kết nối"}</option>`;
    }).join("");
  }

  function renderRow(route, row, index) {
    const ready = state.provider_availability && state.provider_availability[row.provider] === true;
    return `<div class="lark-ai-provider-row" data-route="${esc(route)}" data-index="${index}">
      <label class="lark-ai-provider-cell"><span>Nhà cung cấp</span><select data-field="provider">${providerOptions(route, row.provider)}</select><small>${ready ? "Sẵn sàng" : "Chưa kết nối"}</small></label>
      <label class="lark-ai-provider-cell"><span>Model</span><input data-field="model" value="${esc(row.model)}" placeholder="Mặc định"></label>
      <label class="lark-ai-provider-cell lark-ai-check"><span>Bật</span><input data-field="enabled" type="checkbox"${row.enabled ? " checked" : ""}></label>
      <label class="lark-ai-provider-cell"><span>Timeout (giây)</span><input data-field="timeout_seconds" type="number" min="5" max="120" step="1" value="${row.timeout_seconds}"></label>
      <label class="lark-ai-provider-cell"><span>Retry</span><input data-field="max_retries" type="number" min="0" max="2" step="1" value="${row.max_retries}"></label>
      <label class="lark-ai-provider-cell"><span>Chi phí</span><select data-field="cost_class">${COST_CLASSES.map((value) => `<option value="${value}"${row.cost_class === value ? " selected" : ""}>${value}</option>`).join("")}</select></label>
      <div class="lark-ai-order"><button type="button" data-move="up"${index === 0 ? " disabled" : ""}>↑</button><button type="button" data-move="down"${index === state.routes[route].providers.length - 1 ? " disabled" : ""}>↓</button></div>
    </div>`;
  }

  function render() {
    if (!root || !state) return;
    root.innerHTML = `<section class="set-sec lark-ai-settings" data-lark-ai-settings>
      <h4>AI cho Lark</h4>
      <label class="loop-row" style="padding:0"><span>Bật định tuyến thông minh</span><label class="toggle"><input type="checkbox" data-setting="enabled"${state.enabled ? " checked" : ""}><span></span></label></label>
      <label class="loop-row" style="padding:0"><span>Thẻ trạng thái tiến độ</span><label class="toggle"><input type="checkbox" data-setting="status_cards"${state.status_cards ? " checked" : ""}><span></span></label></label>
      <div class="set-note">Chỉ hiển thị trạng thái sẵn sàng của nhà cung cấp. Thông tin xác thực không được đưa vào trình chỉnh sửa.</div>
      ${EDITABLE_ROUTES.map((route) => `<details class="lark-ai-route" open data-route-block="${route}">
        <summary>${esc(ROUTES[route])}</summary>
        <div class="lark-ai-provider-list">${state.routes[route].providers.map((row, index) => renderRow(route, row, index)).join("") || "<div class=\"set-note\">Chưa có dòng provider.</div>"}</div>
        <button type="button" class="s-btn-ghost" data-add="${route}">+ Thêm provider</button>
      </details>`).join("")}
      <div class="lark-ai-route lark-ai-fixed"><b>${esc(ROUTES.agent_task)}</b><span>Codex Agent + MCP</span></div>
      <div class="set-actions"><button type="button" class="s-btn" data-save>Lưu AI cho Lark</button><span class="set-note" data-message></span></div>
    </section>`;
    bind();
  }

  function bind() {
    root.querySelectorAll("[data-setting]").forEach((input) => {
      input.addEventListener("change", () => { state[input.dataset.setting] = input.checked; });
    });
    root.querySelectorAll("[data-route-block]").forEach((block) => {
      const route = block.dataset.routeBlock;
      block.querySelectorAll("[data-field]").forEach((input) => {
        input.addEventListener("change", () => {
          const row = state.routes[route].providers[Number(input.closest("[data-index]").dataset.index)];
          const field = input.dataset.field;
          row[field] = field === "enabled" ? input.checked : field === "timeout_seconds"
            ? clamp(input.value, 5, 120, 30) : field === "max_retries" ? clamp(input.value, 0, 2, 0) : input.value;
        });
      });
      block.querySelectorAll("[data-move]").forEach((button) => {
        button.addEventListener("click", () => {
          const row = button.closest("[data-index]");
          const index = Number(row.dataset.index);
          const next = button.dataset.move === "up" ? index - 1 : index + 1;
          if (next < 0 || next >= state.routes[route].providers.length) return;
          const rows = state.routes[route].providers;
          [rows[index], rows[next]] = [rows[next], rows[index]];
          render();
        });
      });
    });
    root.querySelectorAll("[data-add]").forEach((button) => {
      button.addEventListener("click", () => {
        state.routes[button.dataset.add].providers.push({
          provider: DEFAULT_PROVIDERS[0], model: "", enabled: true,
          timeout_seconds: 30, max_retries: 0, cost_class: "paid",
        });
        render();
      });
    });
    const saveButton = root.querySelector("[data-save]");
    if (saveButton) saveButton.addEventListener("click", save);
  }

  async function save() {
    if (!state) return { ok: false, error: "Chưa mount cài đặt Lark" };
    const payload = {
      enabled: !!state.enabled,
      status_cards: !!state.status_cards,
      members: clone(state.members),
      routes: clone(state.routes),
    };
    const fd = new FormData();
    fd.append("section", "lark_ai");
    fd.append("data", JSON.stringify(payload));
    const button = root && root.querySelector("[data-save]");
    const message = root && root.querySelector("[data-message]");
    if (button) button.disabled = true;
    try {
      const response = await fetch("/settings", { method: "POST", body: fd });
      const result = await response.json();
      if (message) message.textContent = result.ok ? "Đã lưu" : (result.error || "Không lưu được");
      return result;
    } catch (error) {
      const result = { ok: false, error: String(error && error.message || error) };
      if (message) message.textContent = result.error;
      return result;
    } finally {
      if (button) button.disabled = false;
    }
  }

  window.JavisLarkAISettings = { mount: function (target, settings) {
    root = target;
    state = normalize(settings);
    render();
    return { save: save };
  }, save: save, ROUTES: ROUTES };
})(window);
