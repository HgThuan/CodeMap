"""Self-contained interactive HTML visual architecture map (`architecture-map.html`).

Designed primarily for human readers (Non-Tech / PM / BA / Founders AND Developers):
- Zero external CDN dependencies, zero backend server required (double-click to open).
- Interactive 3-column flow map with live SVG Bezier connectors (Click-to-Trace).
- Top-level toggle switching between Non-Tech (plain language, zero code paths) and Dev mode.
"""

from __future__ import annotations

from arch_lens.generators.humanizer import HumanArchitectureView


def _safe_json_for_script(raw_json: str) -> str:
    """Escape characters that could prematurely terminate an inline `<script>` tag."""
    return (
        raw_json.replace("<", "\\u003c")
        .replace(">", "\\u003e")
        .replace("&", "\\u0026")
        .replace("\u2028", "\\u2028")
        .replace("\u2029", "\\u2029")
    )


def render_interactive_html_map(view: HumanArchitectureView) -> str:
    """Render a standalone, self-contained HTML interactive architecture map."""
    safe_json = _safe_json_for_script(view.model_dump_json())
    safe_title = (
        view.project_title.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )
    return _HTML_TEMPLATE.replace("__PROJECT_TITLE__", safe_title).replace(
        "__VIEW_DATA_JSON__", safe_json
    )


_HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="vi">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1" />
  <meta name="color-scheme" content="light dark" />
  <title>Bản Đồ Kiến Trúc — __PROJECT_TITLE__</title>
  <style>
    :root {
      --bg: #f6f8fc;
      --surface: #ffffff;
      --surface-soft: #f1f5f9;
      --border: #e2e8f0;
      --border-strong: #cbd5e1;
      --text: #0f172a;
      --text-muted: #475569;
      --text-subtle: #64748b;
      --accent: #4f46e5;
      --accent-soft: #eef2ff;
      --accent-border: #818cf8;
      --ok-bg: #ecfdf5;
      --ok-text: #065f46;
      --ok-border: #6ee7b7;
      --warn-bg: #fffbeb;
      --warn-text: #92400e;
      --warn-border: #fcd34d;
      --danger-bg: #fef2f2;
      --danger-text: #991b1b;
      --danger-border: #fca5a5;
      --shadow: 0 2px 10px rgba(15, 23, 42, 0.06);
      --radius: 14px;
      --wire: #cbd5e1;
      --wire-active: #4f46e5;
      --wire-risk: #dc2626;
    }

    [data-theme="dark"] {
      --bg: #0b1120;
      --surface: #111827;
      --surface-soft: #1e293b;
      --border: #1f2937;
      --border-strong: #334155;
      --text: #f8fafc;
      --text-muted: #cbd5e1;
      --text-subtle: #94a3b8;
      --accent: #818cf8;
      --accent-soft: #1e1b4b;
      --accent-border: #6366f1;
      --ok-bg: #052e16;
      --ok-text: #6ee7b7;
      --ok-border: #059669;
      --warn-bg: #451a03;
      --warn-text: #fde68a;
      --warn-border: #d97706;
      --danger-bg: #450a0a;
      --danger-text: #fecaca;
      --danger-border: #dc2626;
      --shadow: 0 4px 16px rgba(0, 0, 0, 0.35);
      --wire: #334155;
      --wire-active: #818cf8;
      --wire-risk: #f87171;
    }

    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
        "Helvetica Neue", Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
      line-height: 1.5;
    }

    .container {
      max-width: 1360px;
      margin: 0 auto;
      padding: 20px 24px 56px;
    }

    /* Header */
    .topbar {
      display: flex;
      flex-wrap: wrap;
      gap: 16px;
      align-items: flex-start;
      justify-content: space-between;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px 24px;
      box-shadow: var(--shadow);
      margin-bottom: 18px;
    }

    .brand h1 {
      margin: 0 0 6px;
      font-size: 1.5rem;
      letter-spacing: -0.02em;
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }

    .brand p {
      margin: 0;
      color: var(--text-muted);
      max-width: 700px;
      font-size: 0.96rem;
    }

    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: 10px;
      align-items: center;
    }

    .segmented {
      display: inline-flex;
      background: var(--surface-soft);
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 3px;
    }

    .segmented button {
      border: 0;
      background: transparent;
      color: var(--text-muted);
      padding: 7px 14px;
      border-radius: 8px;
      font-weight: 600;
      font-size: 0.88rem;
      cursor: pointer;
      transition: background 0.15s ease, color 0.15s ease;
    }

    .segmented button[aria-pressed="true"] {
      background: var(--accent);
      color: #ffffff;
    }

    .icon-btn {
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      border-radius: 10px;
      padding: 8px 12px;
      font-size: 0.88rem;
      font-weight: 600;
      cursor: pointer;
    }

    .icon-btn:hover { border-color: var(--accent-border); }

    .search-box {
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      border-radius: 10px;
      padding: 8px 14px;
      font-size: 0.9rem;
      min-width: 240px;
    }

    .pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 0.78rem;
      font-weight: 700;
      padding: 4px 10px;
      border-radius: 999px;
      border: 1px solid transparent;
    }
    .pill.ok { background: var(--ok-bg); color: var(--ok-text); border-color: var(--ok-border); }
    .pill.warning {
      background: var(--warn-bg); color: var(--warn-text); border-color: var(--warn-border);
    }
    .pill.danger {
      background: var(--danger-bg); color: var(--danger-text); border-color: var(--danger-border);
    }
    .pill.neutral {
      background: var(--surface-soft); color: var(--text-muted); border-color: var(--border);
    }

    /* KPI Stats */
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(210px, 1fr));
      gap: 14px;
      margin-bottom: 20px;
    }

    .kpi-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 14px 18px;
      box-shadow: var(--shadow);
    }

    .kpi-label { font-size: 0.82rem; color: var(--text-subtle); font-weight: 600; }
    .kpi-val { font-size: 1.65rem; font-weight: 800; margin-top: 4px; }
    .kpi-sub { font-size: 0.8rem; color: var(--text-muted); margin-top: 2px; }

    /* 3-Column Visual Map */
    .section-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      margin: 22px 0 12px;
    }

    .section-head h2 { margin: 0; font-size: 1.15rem; }
    .section-hint { font-size: 0.88rem; color: var(--text-muted); }

    .map-stage {
      position: relative;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px;
      box-shadow: var(--shadow);
      overflow: hidden;
    }

    .wire-layer {
      position: absolute;
      inset: 0;
      width: 100%;
      height: 100%;
      pointer-events: none;
      z-index: 1;
    }

    .columns {
      position: relative;
      z-index: 2;
      display: grid;
      grid-template-columns: 1fr 1.25fr 1fr;
      gap: 44px;
      align-items: start;
    }

    @media (max-width: 960px) {
      .columns { grid-template-columns: 1fr; gap: 20px; }
      .wire-layer { display: none; }
    }

    .col-title {
      font-size: 0.8rem;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-subtle);
      margin-bottom: 12px;
      padding-bottom: 8px;
      border-bottom: 2px solid var(--border);
    }

    .col-list { display: flex; flex-direction: column; gap: 10px; }

    .node-card {
      width: 100%;
      text-align: left;
      background: var(--surface);
      border: 1.5px solid var(--border);
      border-radius: 12px;
      padding: 12px 14px;
      cursor: pointer;
      color: var(--text);
      transition: transform 0.12s ease, border-color 0.15s ease,
        opacity 0.15s ease, box-shadow 0.15s ease;
    }

    .node-card:hover {
      border-color: var(--accent-border);
      transform: translateY(-1px);
      box-shadow: var(--shadow);
    }

    .node-card.selected {
      border-color: var(--accent);
      background: var(--accent-soft);
      box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.18);
    }

    .node-card.connected {
      border-color: var(--accent-border);
    }

    .node-card.dimmed { opacity: 0.28; }
    .node-card.risk-border { border-color: var(--danger-border); }

    .node-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-weight: 700;
      font-size: 0.95rem;
    }

    .node-sub {
      margin-top: 4px;
      font-size: 0.82rem;
      color: var(--text-muted);
    }

    .node-badges {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 8px;
    }

    /* Inspector Panel */
    .inspector {
      margin-top: 18px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 20px 24px;
      box-shadow: var(--shadow);
    }

    .inspector-empty {
      text-align: center;
      padding: 14px 8px;
      color: var(--text-muted);
    }

    .quick-pills {
      display: flex;
      flex-wrap: wrap;
      justify-content: center;
      gap: 8px;
      margin-top: 12px;
    }

    .quick-pills button {
      border: 1px solid var(--border);
      background: var(--surface-soft);
      color: var(--text);
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 0.85rem;
      font-weight: 600;
      cursor: pointer;
    }
    .quick-pills button:hover { border-color: var(--accent); color: var(--accent); }

    .feature-list {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(340px, 1fr));
      gap: 14px;
      margin-top: 14px;
    }

    .feature-card {
      background: var(--surface-soft);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 14px 16px;
    }

    .feature-title { font-weight: 700; font-size: 0.96rem; margin-bottom: 4px; }
    .feature-trigger { font-size: 0.82rem; color: var(--accent); font-weight: 600; }

    .step-list {
      margin: 10px 0 0;
      padding-left: 18px;
      font-size: 0.88rem;
      color: var(--text-muted);
    }
    .step-list li { margin-bottom: 4px; }

    .tech-block {
      margin-top: 12px;
      padding-top: 10px;
      border-top: 1px dashed var(--border-strong);
      font-size: 0.82rem;
    }

    .mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 0.8rem;
      background: var(--surface);
      padding: 2px 6px;
      border-radius: 6px;
      border: 1px solid var(--border);
      word-break: break-all;
    }

    /* Health Cards */
    .health-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
      gap: 14px;
    }

    .health-card {
      border-radius: var(--radius);
      padding: 16px 18px;
      border: 1px solid var(--border);
      background: var(--surface);
      box-shadow: var(--shadow);
    }

    .health-card.danger { border-left: 5px solid var(--danger-border); }
    .health-card.warning { border-left: 5px solid var(--warn-border); }
    .health-card.ok { border-left: 5px solid var(--ok-border); }

    .health-card h3 { margin: 8px 0 6px; font-size: 0.98rem; }
    .health-card p { margin: 0; font-size: 0.88rem; color: var(--text-muted); }

    /* Dev Appendix */
    .tech-only { display: none; }
    body[data-mode="dev"] .tech-only { display: block; }
    body[data-mode="dev"] .tech-only-inline { display: inline-flex; }
    .tech-only-inline { display: none; }

    .table-wrap {
      overflow-x: auto;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
    }

    table { width: 100%; border-collapse: collapse; font-size: 0.86rem; }
    th, td {
      padding: 10px 14px;
      text-align: left;
      border-bottom: 1px solid var(--border);
    }
    th {
      background: var(--surface-soft);
      font-size: 0.78rem;
      text-transform: uppercase;
      color: var(--text-subtle);
    }

    .banner-warn {
      background: var(--warn-bg);
      color: var(--warn-text);
      border: 1px solid var(--warn-border);
      border-radius: 10px;
      padding: 10px 14px;
      font-size: 0.88rem;
      margin-top: 10px;
    }

    .banner-danger {
      background: var(--danger-bg);
      color: var(--danger-text);
      border: 1px solid var(--danger-border);
      border-radius: 10px;
      padding: 10px 14px;
      font-size: 0.88rem;
      margin-top: 10px;
    }
  </style>
</head>
<body data-mode="nontech" data-theme="light">
  <div class="container">
    <header class="topbar">
      <div class="brand">
        <h1 id="proj-title"></h1>
        <p id="proj-summary"></p>
      </div>
      <div class="controls">
        <input
          id="search-input"
          class="search-box"
          type="search"
          placeholder="Tìm nghiệp vụ, dữ liệu, API..."
          aria-label="Tìm kiếm trong bản đồ kiến trúc"
        />
        <div class="segmented" role="group" aria-label="Chọn chế độ xem">
          <button id="btn-nontech" type="button" aria-pressed="true">📖 Non-Tech</button>
          <button id="btn-dev" type="button" aria-pressed="false">🛠️ Kỹ thuật</button>
        </div>
        <button id="btn-reset" class="icon-btn" type="button">Hiện tất cả</button>
        <button id="btn-theme" class="icon-btn" type="button" aria-label="Đổi giao diện sáng tối">
          🌙
        </button>
      </div>
    </header>

    <section class="kpi-grid" id="kpi-grid" aria-label="Thống kê nhanh"></section>

    <div class="section-head">
      <h2>Bản Đồ Hoạt Động 3 Cột (Bấm vào bất kỳ thẻ nào để soi luồng)</h2>
      <span class="section-hint" id="selection-status">
        Đang hiện toàn bộ hệ thống — bấm 1 thẻ để lọc chính xác đường đi
      </span>
    </div>

    <section class="map-stage" id="map-stage">
      <svg class="wire-layer" id="wire-layer" aria-hidden="true"></svg>
      <div class="columns">
        <div>
          <div class="col-title">1. Nguồn gọi vào</div>
          <div class="col-list" id="col-inputs"></div>
        </div>
        <div>
          <div class="col-title">2. Hệ thống làm gì?</div>
          <div class="col-list" id="col-capabilities"></div>
        </div>
        <div>
          <div class="col-title">3. Dữ liệu &amp; Kết nối ngoài</div>
          <div class="col-list" id="col-resources"></div>
        </div>
      </div>
    </section>

    <section class="inspector" id="inspector" aria-live="polite"></section>

    <div class="section-head">
      <h2>Sức Khỏe Hệ Thống &amp; Điểm Cần Lưu Ý</h2>
      <span class="section-hint" id="arch-label"></span>
    </div>
    <section class="health-grid" id="health-grid"></section>

    <div class="tech-only">
      <div class="section-head">
        <h2>Chi Tiết Kỹ Thuật Cho Lập Trình Viên</h2>
        <span class="section-hint" id="tech-stack-line"></span>
      </div>
      <div id="di-box" style="margin-bottom: 14px;"></div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Tệp mã nguồn</th>
              <th>Vai trò</th>
              <th>Rủi ro</th>
              <th>Phụ thuộc (Trực tiếp / Gián tiếp)</th>
              <th>Mô tả</th>
            </tr>
          </thead>
          <tbody id="files-tbody"></tbody>
        </table>
      </div>
    </div>
  </div>

  <script id="arch-lens-data" type="application/json">__VIEW_DATA_JSON__</script>
  <script>
    (function () {
      const DATA = JSON.parse(document.getElementById("arch-lens-data").textContent);
      let mode = "nontech";
      let selected = null; // { col: "input" | "cap" | "res", id: string }
      let query = "";

      function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
      }

      function initTheme() {
        const prefersDark =
          window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
        document.body.dataset.theme = prefersDark ? "dark" : "light";
        document.getElementById("btn-theme").textContent = prefersDark ? "☀️" : "🌙";
      }

      function getRelatedSets(sel) {
        if (!sel) return null;
        const inputs = new Set();
        const caps = new Set();
        const resources = new Set();

        if (sel.col === "input") {
          inputs.add(sel.id);
          const inp = DATA.inputs.find((x) => x.id === sel.id);
          if (inp) {
            inp.connected_capabilities.forEach((cid) => {
              caps.add(cid);
              const cap = DATA.capabilities.find((c) => c.id === cid);
              if (cap) cap.resource_ids.forEach((rid) => resources.add(rid));
            });
          }
        } else if (sel.col === "cap") {
          caps.add(sel.id);
          const cap = DATA.capabilities.find((c) => c.id === sel.id);
          if (cap) {
            cap.input_ids.forEach((iid) => inputs.add(iid));
            cap.resource_ids.forEach((rid) => resources.add(rid));
          }
        } else if (sel.col === "res") {
          resources.add(sel.id);
          const res = DATA.resources.find((r) => r.id === sel.id);
          if (res) {
            res.connected_capabilities.forEach((cid) => {
              caps.add(cid);
              const cap = DATA.capabilities.find((c) => c.id === cid);
              if (cap) cap.input_ids.forEach((iid) => inputs.add(iid));
            });
          }
        }
        return { inputs, caps, resources };
      }

      function matchesQuery(text) {
        if (!query) return true;
        return String(text || "").toLowerCase().includes(query);
      }

      function renderHeaderAndKpis() {
        const titleEl = document.getElementById("proj-title");
        titleEl.textContent = "";
        titleEl.appendChild(document.createTextNode(DATA.project_title));

        const healthMap = {
          ok: ["ok", "🟢 Ổn định"],
          warning: ["warning", "🟡 Cần lưu ý"],
          danger: ["danger", "🔴 Có rủi ro cao"],
        };
        const [hCls, hText] = healthMap[DATA.overall_health] || healthMap.ok;
        titleEl.appendChild(el("span", "pill " + hCls, hText));

        document.getElementById("proj-summary").textContent = DATA.project_summary;
        document.getElementById("arch-label").textContent = DATA.architecture_label;

        const totalFeats = DATA.capabilities.reduce((acc, c) => acc + c.feature_count, 0);
        const attentionCount = DATA.health_cards.filter((h) => h.level !== "ok").length;

        const kpiData = [
          ["Nhóm chức năng", DATA.capabilities.length, "Các mảng nghiệp vụ chính"],
          ["Chức năng / Luồng", totalFeats, "API, lịch chạy & tác vụ nền"],
          ["Dữ liệu & Kết nối", DATA.resources.length, "Bảng DB, hàng đợi, dịch vụ ngoài"],
          [
            "Điểm cần lưu ý",
            attentionCount,
            attentionCount === 0 ? "Không phát hiện rủi ro lớn" : "Xem mục Đèn giao thông bên dưới",
          ],
        ];

        const grid = document.getElementById("kpi-grid");
        grid.textContent = "";
        kpiData.forEach(([label, val, sub]) => {
          const card = el("div", "kpi-card");
          card.appendChild(el("div", "kpi-label", label));
          card.appendChild(el("div", "kpi-val", val));
          card.appendChild(el("div", "kpi-sub", sub));
          grid.appendChild(card);
        });
      }

      function renderColumns() {
        const rel = getRelatedSets(selected);

        // Column 1: Inputs
        const colIn = document.getElementById("col-inputs");
        colIn.textContent = "";
        if (!DATA.inputs.length) {
          colIn.appendChild(el("div", "node-sub", "Chưa phát hiện cổng gọi vào tường minh."));
        }
        DATA.inputs.forEach((inp) => {
          const hay = inp.title + " " + inp.subtitle;
          const card = el("button", "node-card");
          card.type = "button";
          card.dataset.nodeId = inp.id;
          if (selected && selected.col === "input" && selected.id === inp.id) {
            card.classList.add("selected");
          } else if (rel && !rel.inputs.has(inp.id)) {
            card.classList.add("dimmed");
          } else if (rel) {
            card.classList.add("connected");
          }
          if (query && !matchesQuery(hay)) card.classList.add("dimmed");

          const top = el("div", "node-top");
          top.appendChild(el("span", "", inp.icon + " " + inp.title));
          top.appendChild(el("span", "pill neutral", inp.count));
          card.appendChild(top);
          card.appendChild(el("div", "node-sub", inp.subtitle));

          card.addEventListener("click", () => toggleSelect("input", inp.id));
          colIn.appendChild(card);
        });

        // Column 2: Capabilities
        const colCap = document.getElementById("col-capabilities");
        colCap.textContent = "";
        DATA.capabilities.forEach((cap) => {
          const hay =
            cap.title +
            " " +
            cap.summary +
            " " +
            cap.features.map((f) => f.title + " " + f.trigger_technical).join(" ");
          const card = el("button", "node-card");
          card.type = "button";
          card.dataset.nodeId = cap.id;
          if (selected && selected.col === "cap" && selected.id === cap.id) {
            card.classList.add("selected");
          } else if (rel && !rel.caps.has(cap.id)) {
            card.classList.add("dimmed");
          } else if (rel) {
            card.classList.add("connected");
          }
          if (query && !matchesQuery(hay)) card.classList.add("dimmed");

          const top = el("div", "node-top");
          top.appendChild(el("span", "", cap.icon + " " + cap.title));
          top.appendChild(el("span", "pill neutral", cap.feature_count + " luồng"));
          card.appendChild(top);
          card.appendChild(el("div", "node-sub", cap.summary));

          if (cap.overlaps_with.length > 0) {
            const badges = el("div", "node-badges");
            badges.appendChild(
              el("span", "pill warning", "⚠️ Dùng chung với: " + cap.overlaps_with.join(", "))
            );
            card.appendChild(badges);
          }

          card.addEventListener("click", () => toggleSelect("cap", cap.id));
          colCap.appendChild(card);
        });

        // Column 3: Resources
        const colRes = document.getElementById("col-resources");
        colRes.textContent = "";
        if (!DATA.resources.length) {
          colRes.appendChild(el("div", "node-sub", "Xử lý hoàn toàn trong bộ nhớ nội bộ."));
        }
        DATA.resources.forEach((res) => {
          const hay = res.title + " " + res.subtitle + " " + res.category;
          const card = el("button", "node-card");
          card.type = "button";
          card.dataset.nodeId = res.id;
          if (res.has_risk) card.classList.add("risk-border");
          if (selected && selected.col === "res" && selected.id === res.id) {
            card.classList.add("selected");
          } else if (rel && !rel.resources.has(res.id)) {
            card.classList.add("dimmed");
          } else if (rel) {
            card.classList.add("connected");
          }
          if (query && !matchesQuery(hay)) card.classList.add("dimmed");

          const top = el("div", "node-top");
          top.appendChild(el("span", "", res.icon + " " + res.title));
          if (res.has_risk) {
            top.appendChild(el("span", "pill danger", "⚠️ Rủi ro"));
          }
          card.appendChild(top);
          card.appendChild(el("div", "node-sub", res.subtitle));

          card.addEventListener("click", () => toggleSelect("res", res.id));
          colRes.appendChild(card);
        });

        requestAnimationFrame(drawWires);
      }

      function drawWires() {
        const svg = document.getElementById("wire-layer");
        const stage = document.getElementById("map-stage");
        if (!svg || !stage) return;
        const stageRect = stage.getBoundingClientRect();
        svg.setAttribute("viewBox", "0 0 " + stageRect.width + " " + stageRect.height);
        svg.textContent = "";

        const rel = getRelatedSets(selected);

        function cardPos(id) {
          const n = stage.querySelector('[data-node-id="' + id + '"]');
          if (!n) return null;
          const r = n.getBoundingClientRect();
          return {
            left: r.left - stageRect.left,
            right: r.right - stageRect.left,
            cy: r.top - stageRect.top + r.height / 2,
          };
        }

        function addCurve(x1, y1, x2, y2, active, risky) {
          const dx = Math.max(40, (x2 - x1) * 0.45);
          const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
          const d =
            "M " + x1 + " " + y1 +
            " C " + (x1 + dx) + " " + y1 + ", " + (x2 - dx) + " " + y2 + ", " + x2 + " " + y2;
          path.setAttribute("d", d);
          path.setAttribute("fill", "none");
          const stroke = risky
            ? "var(--wire-risk)"
            : active
              ? "var(--wire-active)"
              : "var(--wire)";
          path.setAttribute("stroke", stroke);
          path.setAttribute("stroke-width", active ? "2.6" : "1.4");
          path.setAttribute("stroke-opacity", rel ? (active ? "0.95" : "0.14") : "0.55");
          svg.appendChild(path);
        }

        DATA.inputs.forEach((inp) => {
          const p1 = cardPos(inp.id);
          if (!p1) return;
          inp.connected_capabilities.forEach((cid) => {
            const p2 = cardPos(cid);
            if (!p2) return;
            const active = Boolean(rel && rel.inputs.has(inp.id) && rel.caps.has(cid));
            addCurve(p1.right, p1.cy, p2.left, p2.cy, active, false);
          });
        });

        DATA.capabilities.forEach((cap) => {
          const p1 = cardPos(cap.id);
          if (!p1) return;
          cap.resource_ids.forEach((rid) => {
            const p2 = cardPos(rid);
            if (!p2) return;
            const res = DATA.resources.find((r) => r.id === rid);
            const active = Boolean(rel && rel.caps.has(cap.id) && rel.resources.has(rid));
            const risky = Boolean(active && res && res.has_risk);
            addCurve(p1.right, p1.cy, p2.left, p2.cy, active, risky);
          });
        });
      }

      function renderInspector() {
        const box = document.getElementById("inspector");
        const status = document.getElementById("selection-status");
        box.textContent = "";

        if (!selected) {
          status.textContent = "Đang hiện toàn bộ hệ thống — bấm 1 thẻ để lọc đường đi";
          const empty = el("div", "inspector-empty");
          empty.appendChild(
            el(
              "div",
              "",
              "👆 Bấm vào bất kỳ nhóm chức năng hoặc bảng dữ liệu nào ở 3 cột phía trên " +
                "để xem luồng hoạt động từng bước."
            )
          );
          const pills = el("div", "quick-pills");
          DATA.capabilities.forEach((cap) => {
            const btn = el("button", "", cap.icon + " " + cap.title);
            btn.type = "button";
            btn.addEventListener("click", () => toggleSelect("cap", cap.id));
            pills.appendChild(btn);
          });
          empty.appendChild(pills);
          box.appendChild(empty);
          return;
        }

        if (selected.col === "cap") {
          const cap = DATA.capabilities.find((c) => c.id === selected.id);
          if (!cap) return;
          status.textContent = "Đang soi nghiệp vụ: " + cap.title;
          renderCapabilityDetail(box, cap);
          return;
        }

        if (selected.col === "res") {
          const res = DATA.resources.find((r) => r.id === selected.id);
          if (!res) return;
          status.textContent = "Đang soi dữ liệu / kết nối: " + res.title;
          box.appendChild(el("h3", "", res.icon + " " + res.title));
          box.appendChild(el("div", "node-sub", res.subtitle));
          if (res.has_risk) {
            box.appendChild(el("div", "banner-danger", "🔴 " + res.risk_note));
          }
          const linkedCaps = DATA.capabilities.filter((c) =>
            res.connected_capabilities.includes(c.id)
          );
          box.appendChild(
            el(
              "p",
              "",
              "Các nhóm chức năng đang tương tác với thành phần này (" + linkedCaps.length + "):"
            )
          );
          const list = el("div", "feature-list");
          linkedCaps.forEach((cap) => {
            const fc = el("div", "feature-card");
            fc.appendChild(el("div", "feature-title", cap.icon + " " + cap.title));
            fc.appendChild(el("div", "node-sub", cap.summary));
            const matchingFeats = cap.features.filter((f) =>
              f.touched_resource_ids.includes(res.id)
            );
            if (matchingFeats.length) {
              const ul = el("ul", "step-list");
              matchingFeats.forEach((f) => {
                ul.appendChild(el("li", "", f.title + " (" + f.trigger_plain + ")"));
              });
              fc.appendChild(ul);
            }
            list.appendChild(fc);
          });
          box.appendChild(list);
          return;
        }

        if (selected.col === "input") {
          const inp = DATA.inputs.find((i) => i.id === selected.id);
          if (!inp) return;
          status.textContent = "Đang soi nguồn gọi vào: " + inp.title;
          box.appendChild(el("h3", "", inp.icon + " " + inp.title + " (" + inp.count + ")"));
          box.appendChild(el("div", "node-sub", inp.subtitle));
          const linkedCaps = DATA.capabilities.filter((c) =>
            inp.connected_capabilities.includes(c.id)
          );
          const pills = el("div", "quick-pills");
          pills.style.justifyContent = "flex-start";
          linkedCaps.forEach((cap) => {
            const btn = el("button", "", "Xem chi tiết: " + cap.icon + " " + cap.title);
            btn.type = "button";
            btn.addEventListener("click", () => toggleSelect("cap", cap.id));
            pills.appendChild(btn);
          });
          box.appendChild(pills);
        }
      }

      function renderCapabilityDetail(box, cap) {
        const titleText = cap.icon + " " + cap.title + " — " + cap.feature_count + " luồng";
        const heading = el("h3", "", titleText);
        heading.style.margin = "0 0 6px";
        box.appendChild(heading);
        box.appendChild(el("div", "node-sub", cap.summary));

        if (cap.overlaps_with.length > 0) {
          box.appendChild(
            el(
              "div",
              "banner-warn",
              "⚠️ Nhóm này đang dùng chung logic xử lý với: " +
                cap.overlaps_with.join(", ") +
                ". Khi chỉnh sửa nên kiểm tra chéo cả hai bên."
            )
          );
        }

        if (!cap.features.length) {
          box.appendChild(el("p", "node-sub", "Nhóm này là thành phần xử lý nội bộ."));
        } else {
          const grid = el("div", "feature-list");
          cap.features.forEach((feat) => {
            const fc = el("div", "feature-card");
            fc.appendChild(el("div", "feature-title", feat.title));
            fc.appendChild(
              el(
                "div",
                "feature-trigger",
                mode === "dev" ? feat.trigger_technical : feat.trigger_plain
              )
            );

            const ol = el("ol", "step-list");
            feat.plain_steps.forEach((st) => ol.appendChild(el("li", "", st)));
            fc.appendChild(ol);

            if (mode === "dev") {
              const tb = el("div", "tech-block");
              const fileRow = el("div", "", "Tệp đầu vào: ");
              fileRow.appendChild(el("span", "mono", feat.entry_file));
              tb.appendChild(fileRow);
              if (feat.linear_path) {
                const pathRow = el("div", "", "Chuỗi gọi: " + feat.linear_path.replace(/`/g, ""));
                pathRow.style.marginTop = "6px";
                tb.appendChild(pathRow);
              }
              if (feat.has_unresolved) {
                const dynMsg = "⚠️ Có lời gọi động (DI/callback) cần kiểm tra trong code.";
                tb.appendChild(el("div", "banner-warn", dynMsg));
              }
              fc.appendChild(tb);
            }
            grid.appendChild(fc);
          });
          box.appendChild(grid);
        }

        if (mode === "dev" && (cap.exclusive_files.length || cap.overlapping_files.length)) {
          const tb = el("div", "tech-block");
          if (cap.exclusive_files.length) {
            const ex = el("div", "", "Tệp riêng của nghiệp vụ: ");
            cap.exclusive_files.forEach((fp) => {
              ex.appendChild(el("span", "mono", fp));
              ex.appendChild(document.createTextNode(" "));
            });
            tb.appendChild(ex);
          }
          if (cap.overlapping_files.length) {
            const ov = el("div", "", "Tệp chồng chéo đa nghiệp vụ: ");
            ov.style.marginTop = "6px";
            cap.overlapping_files.forEach((fp) => {
              ov.appendChild(el("span", "mono", fp));
              ov.appendChild(document.createTextNode(" "));
            });
            tb.appendChild(ov);
          }
          box.appendChild(tb);
        }
      }

      function renderHealthCards() {
        const grid = document.getElementById("health-grid");
        grid.textContent = "";
        DATA.health_cards.forEach((card) => {
          const div = el("div", "health-card " + card.level);
          div.appendChild(el("span", "pill " + card.level, card.badge));
          div.appendChild(el("h3", "", card.title));
          div.appendChild(el("p", "", card.plain_explanation));
          if (card.technical_detail) {
            const td = el("div", "tech-block tech-only");
            td.appendChild(el("span", "mono", card.technical_detail));
            div.appendChild(td);
          }
          grid.appendChild(div);
        });
      }

      function renderTechAppendix() {
        document.getElementById("tech-stack-line").textContent =
          "Ngôn ngữ: " +
          DATA.languages.join(", ") +
          " | Thư viện: " +
          (DATA.frameworks.join(", ") || "Standard Library") +
          " | " +
          DATA.total_files +
          " files (" +
          DATA.total_lines +
          " lines)";

        const diBox = document.getElementById("di-box");
        diBox.textContent = "";
        if (DATA.di_bindings.length) {
          const wrap = el("div", "kpi-card");
          wrap.appendChild(el("div", "kpi-label", "Liên kết Interface → Implementation (DI)"));
          DATA.di_bindings.forEach((b) => {
            const row = el("div", "", "• " + b);
            row.style.marginTop = "4px";
            row.style.fontSize = "0.86rem";
            wrap.appendChild(row);
          });
          diBox.appendChild(wrap);
        }

        const tbody = document.getElementById("files-tbody");
        tbody.textContent = "";
        DATA.files_table.forEach((row) => {
          const tr = document.createElement("tr");
          const tdFile = document.createElement("td");
          tdFile.appendChild(el("span", "mono", row.file_path));
          tr.appendChild(tdFile);
          tr.appendChild(el("td", "", row.role));
          const tdRisk = document.createElement("td");
          const rCls = row.risk === "HIGH" ? "danger" : row.risk === "MEDIUM" ? "warning" : "ok";
          tdRisk.appendChild(el("span", "pill " + rCls, row.risk));
          tr.appendChild(tdRisk);
          tr.appendChild(el("td", "", row.direct_dependents + " / " + row.indirect_dependents));
          tr.appendChild(el("td", "", row.summary));
          tbody.appendChild(tr);
        });
      }

      function toggleSelect(col, id) {
        if (selected && selected.col === col && selected.id === id) {
          selected = null;
        } else {
          selected = { col, id };
        }
        renderColumns();
        renderInspector();
      }

      function setMode(nextMode) {
        mode = nextMode;
        document.body.dataset.mode = nextMode;
        const isNonTech = String(mode === "nontech");
        document.getElementById("btn-nontech").setAttribute("aria-pressed", isNonTech);
        document.getElementById("btn-dev").setAttribute("aria-pressed", String(mode === "dev"));
        renderInspector();
        requestAnimationFrame(drawWires);
      }

      document.getElementById("btn-nontech").addEventListener("click", () => setMode("nontech"));
      document.getElementById("btn-dev").addEventListener("click", () => setMode("dev"));
      document.getElementById("btn-reset").addEventListener("click", () => {
        selected = null;
        query = "";
        document.getElementById("search-input").value = "";
        renderColumns();
        renderInspector();
      });
      document.getElementById("search-input").addEventListener("input", (e) => {
        query = e.target.value.trim().toLowerCase();
        renderColumns();
      });
      document.getElementById("btn-theme").addEventListener("click", () => {
        const next = document.body.dataset.theme === "dark" ? "light" : "dark";
        document.body.dataset.theme = next;
        document.getElementById("btn-theme").textContent = next === "dark" ? "☀️" : "🌙";
      });
      window.addEventListener("resize", () => requestAnimationFrame(drawWires));

      initTheme();
      renderHeaderAndKpis();
      renderColumns();
      renderInspector();
      renderHealthCards();
      renderTechAppendix();
    })();
  </script>
</body>
</html>
"""
