from _paths import DASHBOARD, ROOT  # noqa: E402,F401
from pathlib import Path
import json
import subprocess
import textwrap

runtime_src = (ROOT / "server" / "lark_ai_runtime.py").read_text(encoding="utf-8")
main_src = (ROOT / "server" / "main.py").read_text(encoding="utf-8")
index_html = (DASHBOARD / "index.html").read_text(encoding="utf-8")
app_js = (DASHBOARD / "app.js").read_text(encoding="utf-8")
console_js = (DASHBOARD / "console.js").read_text(encoding="utf-8")
settings_js = (DASHBOARD / "lark-ai-settings.js").read_text(encoding="utf-8") if (DASHBOARD / "lark-ai-settings.js").exists() else ""

assert 'id="larkAiSettingsHost"' in index_html
assert 'src="/static/lark-ai-settings.js' in index_html
assert 'model-picker.js' in index_html and index_html.index('model-picker.js') < index_html.index('lark-ai-settings.js')
assert "window.JavisLarkAISettings" in settings_js
assert 'section=lark_ai' in settings_js or 'section", "lark_ai"' in settings_js or 'section", "lark_ai"' in settings_js
assert "API key" not in settings_js
assert "credential" not in settings_js.lower()
assert 'JavisLarkAISettings?.mount' in app_js
assert 'larkAiSettingsHost' in app_js
assert 's.lark_ai || {}' in app_js
assert 'id="larkAiSettingsPageHost"' in console_js
assert 'JavisLarkAISettings?.mount' in console_js
assert 's.lark_ai || {}' in console_js
assert 'fast_chat' in settings_js
assert 'internal_knowledge' in settings_js
assert 'creative_analysis' in settings_js
assert 'agent_task' in settings_js
assert 'Codex Agent + MCP' in settings_js
assert 'timeout_seconds' in settings_js
assert 'max_retries' in settings_js
assert 'status_cards' in settings_js
assert 'provider availability' not in settings_js.lower()
assert '"provider", "model", "enabled", "timeout_seconds", "max_retries", "cost_class"' in runtime_src
assert '_valid_provider_list' in runtime_src and '_normalize_provider_row' in runtime_src
assert '"mode": "agent", "providers": []' in runtime_src
assert 'safe_lark_ai = lark_ai_runtime.normalize_lark_ai_settings' in main_src
for status_field in ('status_cards_created', 'status_cards_updated', 'status_card_errors', 'last_status_at'):
    assert status_field in main_src

# Behaviour guard: mounting and saving must preserve a normalized cost class, and
# editing the rendered field must change the payload without exposing credentials.
node_script = textwrap.dedent(f"""
    const fs = require("fs");
    const vm = require("vm");
    const assert = require("assert");
    global.window = global;
    let captured = null;
    class FakeFormData {{
      constructor() {{ this.data = {{}}; }}
      append(key, value) {{ this.data[key] = value; }}
    }}
    global.FormData = FakeFormData;
    global.fetch = async (_url, options) => {{
      captured = JSON.parse(options.body.data.data);
      return {{ json: async () => ({{ ok: true }}) }};
    }};
    const listeners = {{}};
    const costInput = {{
      dataset: {{ field: "cost_class" }},
      value: "free",
      addEventListener(type, fn) {{ listeners[type] = fn; }},
      closest() {{ return {{ dataset: {{ index: "0" }} }}; }},
    }};
    const block = {{
      dataset: {{ routeBlock: "fast_chat" }},
      querySelectorAll(selector) {{
        return selector === "[data-field]" ? [costInput] : [];
      }},
    }};
    const root = {{
      innerHTML: "",
      querySelectorAll(selector) {{
        return selector === "[data-route-block]" ? [block] : [];
      }},
      querySelector() {{ return null; }},
    }};
    vm.runInThisContext(fs.readFileSync({json.dumps(str(DASHBOARD / 'lark-ai-settings.js'))}, "utf8"));
    window.JavisLarkAISettings.mount(root, {{
      enabled: true,
      status_cards: true,
      routes: {{
        fast_chat: {{ mode: "api", providers: [{{
          provider: "gemini", model: "flash", enabled: true,
          timeout_seconds: 20, max_retries: 1, cost_class: " FREE ",
        }}] }},
      }},
    }});
    (async () => {{
      await window.JavisLarkAISettings.save();
      assert.strictEqual(captured.routes.fast_chat.providers[0].cost_class, "free");
      costInput.value = "local";
      listeners.change();
      await window.JavisLarkAISettings.save();
      assert.strictEqual(captured.routes.fast_chat.providers[0].cost_class, "local");
    }})().catch((error) => {{ console.error(error); process.exit(1); }});
""")
node_result = subprocess.run(
    ["node", "-e", node_script], capture_output=True, text=True, encoding="utf-8"
)
assert node_result.returncode == 0, node_result.stdout + node_result.stderr
print("PASS: Lark AI settings UI wiring")
