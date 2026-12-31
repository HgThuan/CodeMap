"""Self-contained interactive HTML visual architecture map (`architecture-map.html`).

Optimized for large real-world backend systems:
- Focus-first Parent Node picker: starts from a chosen root node and HIDES all unrelated nodes.
- Zero DOM/SVG explosion: only renders visible connected cards and batched SVG Bezier wires.
- Progressive lazy-loading (IntersectionObserver + Load More) for large lists & Dev file table.
- 2-mode toggle: Non-Tech (zero code paths/jargon) vs Technical (Dev details rendered lazily).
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
      padding: 18px 24px 60px;
    }

    /* Header */
    .topbar {
      display: flex;
      flex-wrap: wrap;
      gap: 14px;
      align-items: flex-start;
      justify-content: space-between;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px 22px;
      box-shadow: var(--shadow);
      margin-bottom: 16px;
    }

    .brand h1 {
      margin: 0 0 6px;
      font-size: 1.45rem;
      letter-spacing: -0.02em;
      display: flex;
      align-items: center;
      gap: 10px;
      flex-wrap: wrap;
    }

    .brand p {
      margin: 0;
      color: var(--text-muted);
      max-width: 720px;
      font-size: 0.94rem;
    }

    .controls {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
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
      padding: 6px 13px;
      border-radius: 8px;
      font-weight: 600;
      font-size: 0.86rem;
      cursor: pointer;
    }

    .segmented button[aria-pressed="true"] {
      background: var(--accent);
      color: #ffffff;
    }

    .btn {
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      border-radius: 10px;
      padding: 7px 12px;
      font-size: 0.85rem;
      font-weight: 600;
      cursor: pointer;
    }

    .btn:hover { border-color: var(--accent-border); color: var(--accent); }
    .btn.primary { background: var(--accent); color: #ffffff; border-color: var(--accent); }

    .search-box {
      border: 1px solid var(--border);
      background: var(--surface);
      color: var(--text);
      border-radius: 10px;
      padding: 7px 13px;
      font-size: 0.88rem;
      min-width: 230px;
    }

    .pill {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      font-size: 0.76rem;
      font-weight: 700;
      padding: 3px 9px;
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

    /* Compact KPI bar */
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(190px, 1fr));
      gap: 12px;
      margin-bottom: 16px;
    }

    .kpi-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 12px 16px;
      box-shadow: var(--shadow);
    }

    .kpi-label { font-size: 0.8rem; color: var(--text-subtle); font-weight: 600; }
    .kpi-val { font-size: 1.5rem; font-weight: 800; margin-top: 2px; }
    .kpi-sub { font-size: 0.78rem; color: var(--text-muted); margin-top: 2px; }

    /* Parent Node Focus Picker */
    .picker-panel {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 16px 20px;
      box-shadow: var(--shadow);
      margin-bottom: 16px;
    }

    .picker-top {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin-bottom: 12px;
    }

    .picker-title {
      font-weight: 700;
      font-size: 0.95rem;
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }

    .picker-chips {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      align-items: center;
    }

    .chip {
      border: 1.5px solid var(--border);
      background: var(--surface-soft);
      color: var(--text);
      padding: 6px 12px;
      border-radius: 999px;
      font-size: 0.84rem;
      font-weight: 600;
      cursor: pointer;
      display: inline-flex;
      align-items: center;
      gap: 6px;
      transition: border-color 0.12s ease, background 0.12s ease;
    }

    .chip:hover { border-color: var(--accent-border); }
    .chip.active {
      background: var(--accent);
      color: #ffffff;
      border-color: var(--accent);
    }
    .chip.risk { border-color: var(--danger-border); }

    .breadcrumb {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 6px;
      margin-top: 10px;
      padding-top: 10px;
      border-top: 1px dashed var(--border);
      font-size: 0.82rem;
      color: var(--text-muted);
    }

    .breadcrumb button {
      border: 0;
      background: var(--surface-soft);
      color: var(--accent);
      border-radius: 6px;
      padding: 2px 8px;
      font-size: 0.8rem;
      font-weight: 600;
      cursor: pointer;
    }

    /* Focused 3-Column Visual Map */
    .section-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
      margin: 18px 0 10px;
    }

    .section-head h2 { margin: 0; font-size: 1.1rem; }
    .section-hint { font-size: 0.85rem; color: var(--text-muted); }

    .map-stage {
      position: relative;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px 20px;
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
      .columns { grid-template-columns: 1fr; gap: 18px; }
      .wire-layer { display: none; }
    }

    .col-title {
      font-size: 0.78rem;
      font-weight: 800;
      text-transform: uppercase;
      letter-spacing: 0.06em;
      color: var(--text-subtle);
      margin-bottom: 10px;
      padding-bottom: 6px;
      border-bottom: 2px solid var(--border);
      display: flex;
      justify-content: space-between;
      align-items: center;
    }

    .col-list { display: flex; flex-direction: column; gap: 10px; }

    .node-card {
      width: 100%;
      text-align: left;
      background: var(--surface);
      border: 1.5px solid var(--border);
      border-radius: 12px;
      padding: 11px 14px;
      cursor: pointer;
      color: var(--text);
      transition: transform 0.12s ease, border-color 0.12s ease, box-shadow 0.12s ease;
    }

    .node-card:hover {
      border-color: var(--accent-border);
      transform: translateY(-1px);
      box-shadow: var(--shadow);
    }

    .node-card.root-node {
      border-color: var(--accent);
      background: var(--accent-soft);
      box-shadow: 0 0 0 3px rgba(79, 70, 229, 0.18);
    }

    .node-card.risk-border { border-color: var(--danger-border); }

    .node-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      font-weight: 700;
      font-size: 0.93rem;
    }

    .node-sub {
      margin-top: 4px;
      font-size: 0.81rem;
      color: var(--text-muted);
    }

    .node-badges {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 8px;
    }

    /* Load-more sentinel bar */
    .load-more-bar {
      display: flex;
      justify-content: center;
      margin-top: 12px;
    }

    /* Inspector Panel */
    .inspector {
      margin-top: 16px;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      padding: 18px 22px;
      box-shadow: var(--shadow);
    }

    .inspector-head {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      justify-content: space-between;
      gap: 10px;
    }

    .feature-list {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(330px, 1fr));
      gap: 12px;
      margin-top: 12px;
    }

    .feature-card {
      background: var(--surface-soft);
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 13px 15px;
    }

    .feature-title { font-weight: 700; font-size: 0.94rem; margin-bottom: 3px; }
    .feature-trigger { font-size: 0.8rem; color: var(--accent); font-weight: 600; }

    .step-list {
      margin: 8px 0 0;
      padding-left: 18px;
      font-size: 0.86rem;
      color: var(--text-muted);
    }
    .step-list li { margin-bottom: 3px; }

    .tech-block {
      margin-top: 10px;
      padding-top: 8px;
      border-top: 1px dashed var(--border-strong);
      font-size: 0.8rem;
    }

    .mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 0.79rem;
      background: var(--surface);
      padding: 2px 6px;
      border-radius: 6px;
      border: 1px solid var(--border);
      word-break: break-all;
    }

    /* Health Cards */
    .health-grid {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(290px, 1fr));
      gap: 12px;
    }

    .health-card {
      border-radius: var(--radius);
      padding: 14px 16px;
      border: 1px solid var(--border);
      background: var(--surface);
      box-shadow: var(--shadow);
    }

    .health-card.danger { border-left: 5px solid var(--danger-border); }
    .health-card.warning { border-left: 5px solid var(--warn-border); }
    .health-card.ok { border-left: 5px solid var(--ok-border); }
    .health-card h3 { margin: 6px 0 4px; font-size: 0.95rem; }
    .health-card p { margin: 0; font-size: 0.86rem; color: var(--text-muted); }

    /* Dev Appendix (lazy rendered) */
    .tech-only { display: none; }
    body[data-mode="dev"] .tech-only { display: block; }

    .table-wrap {
      overflow-x: auto;
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: var(--radius);
      box-shadow: var(--shadow);
    }

    table { width: 100%; border-collapse: collapse; font-size: 0.85rem; }
    th, td {
      padding: 9px 13px;
      text-align: left;
      border-bottom: 1px solid var(--border);
    }
    th {
      background: var(--surface-soft);
      font-size: 0.76rem;
      text-transform: uppercase;
      color: var(--text-subtle);
    }

    .banner-warn {
      background: var(--warn-bg);
      color: var(--warn-text);
      border: 1px solid var(--warn-border);
      border-radius: 10px;
      padding: 9px 13px;
      font-size: 0.85rem;
      margin-top: 10px;
    }

    .banner-danger {
      background: var(--danger-bg);
      color: var(--danger-text);
      border: 1px solid var(--danger-border);
      border-radius: 10px;
      padding: 9px 13px;
      font-size: 0.85rem;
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
        <div class="segmented" role="group" aria-label="Chọn chế độ xem">
          <button id="btn-nontech" type="button" aria-pressed="true">📖 Non-Tech</button>
          <button id="btn-dev" type="button" aria-pressed="false">🛠️ Kỹ thuật</button>
        </div>
        <button id="btn-theme" class="btn" type="button" aria-label="Đổi giao diện sáng tối">
          🌙
        </button>
      </div>
    </header>

    <section class="kpi-grid" id="kpi-grid" aria-label="Thống kê nhanh"></section>

    <!-- Focus Parent Node Picker -->
    <section class="picker-panel" aria-label="Chọn node khởi đầu">
      <div class="picker-top">
        <div class="picker-title">
          <span>🎯 Chọn Node Khởi Đầu (chỉ hiện luồng liên quan, ẩn phần thừa):</span>
          <div class="segmented" role="group" aria-label="Loại node khởi đầu">
            <button id="tab-cap" type="button" aria-pressed="true">📦 Nghiệp vụ</button>
            <button id="tab-input" type="button" aria-pressed="false">🌐 Nguồn vào</button>
            <button id="tab-res" type="button" aria-pressed="false">🗄️ Dữ liệu</button>
          </div>
        </div>
        <input
          id="picker-search"
          class="search-box"
          type="search"
          placeholder="Tìm nhanh node khởi đầu..."
          aria-label="Tìm nhanh node khởi đầu"
        />
      </div>
      <div class="picker-chips" id="picker-chips"></div>
      <div class="breadcrumb" id="breadcrumb" style="display: none;"></div>
    </section>

    <div class="section-head">
      <h2>Luồng Liên Kết Từ Node Đang Chọn</h2>
      <span class="section-hint" id="focus-stats"></span>
    </div>

    <section class="map-stage" id="map-stage">
      <svg class="wire-layer" id="wire-layer" aria-hidden="true"></svg>
      <div class="columns">
        <div>
          <div class="col-title">
            <span>1. Nguồn gọi vào</span>
            <span id="cnt-inputs"></span>
          </div>
          <div class="col-list" id="col-inputs"></div>
        </div>
        <div>
          <div class="col-title">
            <span>2. Hệ thống làm gì?</span>
            <span id="cnt-caps"></span>
          </div>
          <div class="col-list" id="col-capabilities"></div>
        </div>
        <div>
          <div class="col-title">
            <span>3. Dữ liệu &amp; Kết nối ngoài</span>
            <span id="cnt-res"></span>
          </div>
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
    <div class="load-more-bar" id="health-more-bar"></div>

    <div class="tech-only" id="tech-section">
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
      <div class="load-more-bar" id="files-more-bar"></div>
    </div>
  </div>

  <script id="arch-lens-data" type="application/json">__VIEW_DATA_JSON__</script>
  <script>
    (function () {
      const DATA = JSON.parse(document.getElementById("arch-lens-data").textContent);

      // Fast O(1) lookup indexes
      const INPUT_BY_ID = new Map(DATA.inputs.map((x) => [x.id, x]));
      const CAP_BY_ID = new Map(DATA.capabilities.map((x) => [x.id, x]));
      const RES_BY_ID = new Map(DATA.resources.map((x) => [x.id, x]));

      const SORTED_CAPS = [...DATA.capabilities].sort(
        (a, b) => b.feature_count - a.feature_count || a.title.localeCompare(b.title)
      );

      let mode = "nontech";
      let pickerTab = "cap"; // "cap" | "input" | "res"
      let pickerQuery = "";
      let pickerLimit = 14;

      let selected = pickInitialRoot(); // { col: "cap" | "input" | "res", id: string }
      const historyTrail = selected ? [selected] : [];

      // Progressive lazy limits per view (prevents DOM lag on huge systems)
      let colLimits = { input: 12, cap: 12, res: 12 };
      let featureLimit = 8;
      let featureFilter = "";
      let healthLimit = 6;
      let filesRendered = 0;
      let techInitialized = false;
      const FILES_BATCH = 25;

      const activeObservers = [];
      let wireRaf = 0;

      function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined && text !== null) node.textContent = String(text);
        return node;
      }

      function pickInitialRoot() {
        if (SORTED_CAPS.length) return { col: "cap", id: SORTED_CAPS[0].id };
        if (DATA.inputs.length) return { col: "input", id: DATA.inputs[0].id };
        if (DATA.resources.length) return { col: "res", id: DATA.resources[0].id };
        return null;
      }

      function nodeLabel(ref) {
        if (!ref) return "";
        if (ref.col === "cap") {
          const c = CAP_BY_ID.get(ref.id);
          return c ? c.icon + " " + c.title : ref.id;
        }
        if (ref.col === "input") {
          const i = INPUT_BY_ID.get(ref.id);
          return i ? i.icon + " " + i.title : ref.id;
        }
        const r = RES_BY_ID.get(ref.id);
        return r ? r.icon + " " + r.title : ref.id;
      }

      function initTheme() {
        const prefersDark =
          window.matchMedia && window.matchMedia("(prefers-color-scheme: dark)").matches;
        document.body.dataset.theme = prefersDark ? "dark" : "light";
        document.getElementById("btn-theme").textContent = prefersDark ? "☀️" : "🌙";
      }

      function clearObservers() {
        while (activeObservers.length) {
          activeObservers.pop().disconnect();
        }
      }

      function attachAutoLoad(sentinelEl, onLoadMore) {
        if (!("IntersectionObserver" in window)) return;
        const obs = new IntersectionObserver(
          (entries) => {
            if (entries.some((e) => e.isIntersecting)) {
              obs.disconnect();
              onLoadMore();
            }
          },
          { rootMargin: "140px" }
        );
        obs.observe(sentinelEl);
        activeObservers.push(obs);
      }

      function getFocusedSubgraph(rootRef) {
        const inIds = new Set();
        const capIds = new Set();
        const resIds = new Set();
        if (!rootRef) return { inputs: [], caps: [], resources: [] };

        if (rootRef.col === "cap") {
          const cap = CAP_BY_ID.get(rootRef.id);
          if (cap) {
            capIds.add(cap.id);
            cap.input_ids.forEach((id) => inIds.add(id));
            cap.resource_ids.forEach((id) => resIds.add(id));
          }
        } else if (rootRef.col === "input") {
          const inp = INPUT_BY_ID.get(rootRef.id);
          if (inp) {
            inIds.add(inp.id);
            inp.connected_capabilities.forEach((cid) => {
              capIds.add(cid);
              const cap = CAP_BY_ID.get(cid);
              if (cap) cap.resource_ids.forEach((rid) => resIds.add(rid));
            });
          }
        } else if (rootRef.col === "res") {
          const res = RES_BY_ID.get(rootRef.id);
          if (res) {
            resIds.add(res.id);
            res.connected_capabilities.forEach((cid) => {
              capIds.add(cid);
              const cap = CAP_BY_ID.get(cid);
              if (cap) cap.input_ids.forEach((iid) => inIds.add(iid));
            });
          }
        }

        return {
          inputs: DATA.inputs.filter((x) => inIds.has(x.id)),
          caps: SORTED_CAPS.filter((x) => capIds.has(x.id)),
          resources: DATA.resources.filter((x) => resIds.has(x.id)),
        };
      }

      function selectRoot(col, id, pushTrail) {
        selected = { col, id };
        colLimits = { input: 12, cap: 12, res: 12 };
        featureLimit = 8;
        featureFilter = "";

        if (pushTrail !== false) {
          const last = historyTrail[historyTrail.length - 1];
          if (!last || last.col !== col || last.id !== id) {
            historyTrail.push(selected);
            if (historyTrail.length > 8) historyTrail.shift();
          }
        }

        renderPicker();
        renderFocusedMap();
        renderInspector();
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
          ["Nhóm chức năng", DATA.capabilities.length, "Chọn 1 nhóm để xem luồng riêng"],
          ["Chức năng / Luồng", totalFeats, "API, lịch chạy & tác vụ nền"],
          ["Dữ liệu & Kết nối", DATA.resources.length, "Bảng DB, hàng đợi, dịch vụ ngoài"],
          [
            "Điểm cần lưu ý",
            attentionCount,
            attentionCount === 0 ? "Chưa phát hiện rủi ro lớn" : "Xem mục sức khỏe bên dưới",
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

        document.getElementById("tab-cap").textContent =
          "📦 Nghiệp vụ (" + DATA.capabilities.length + ")";
        document.getElementById("tab-input").textContent =
          "🌐 Nguồn vào (" + DATA.inputs.length + ")";
        document.getElementById("tab-res").textContent =
          "🗄️ Dữ liệu (" + DATA.resources.length + ")";
      }

      function renderPicker() {
        const chipsBox = document.getElementById("picker-chips");
        chipsBox.textContent = "";

        let pool = [];
        if (pickerTab === "cap") {
          pool = SORTED_CAPS.map((c) => ({
            col: "cap",
            id: c.id,
            label: c.icon + " " + c.title,
            badge: String(c.feature_count),
            hay: (c.title + " " + c.summary + " " + c.raw_name).toLowerCase(),
            risk: false,
          }));
        } else if (pickerTab === "input") {
          pool = DATA.inputs.map((i) => ({
            col: "input",
            id: i.id,
            label: i.icon + " " + i.title,
            badge: String(i.count),
            hay: (i.title + " " + i.subtitle).toLowerCase(),
            risk: false,
          }));
        } else {
          pool = DATA.resources.map((r) => ({
            col: "res",
            id: r.id,
            label: r.icon + " " + r.title,
            badge: String(r.connected_capabilities.length),
            hay: (r.title + " " + r.subtitle + " " + r.category).toLowerCase(),
            risk: r.has_risk,
          }));
        }

        const filtered = pickerQuery ? pool.filter((p) => p.hay.includes(pickerQuery)) : pool;
        const visible = filtered.slice(0, pickerLimit);

        if (!visible.length) {
          chipsBox.appendChild(el("span", "section-hint", "Không tìm thấy node khớp từ khóa."));
        } else {
          const frag = document.createDocumentFragment();
          visible.forEach((item) => {
            const btn = el("button", "chip");
            btn.type = "button";
            if (selected && selected.col === item.col && selected.id === item.id) {
              btn.classList.add("active");
            }
            if (item.risk) btn.classList.add("risk");
            btn.appendChild(document.createTextNode(item.label + " "));
            btn.appendChild(el("span", "pill neutral", item.badge));
            btn.addEventListener("click", () => selectRoot(item.col, item.id));
            frag.appendChild(btn);
          });

          const rem = filtered.length - visible.length;
          if (rem > 0) {
            const moreBtn = el("button", "btn", "+ Xem thêm (" + rem + " mục)");
            moreBtn.type = "button";
            moreBtn.addEventListener("click", () => {
              pickerLimit += 18;
              renderPicker();
            });
            frag.appendChild(moreBtn);
          }
          chipsBox.appendChild(frag);
        }

        // Breadcrumb trail for effortless pivot navigation
        const bc = document.getElementById("breadcrumb");
        if (historyTrail.length > 1) {
          bc.style.display = "flex";
          bc.textContent = "";
          bc.appendChild(el("span", "", "Đường đi vừa xem:"));
          historyTrail.forEach((ref, idx) => {
            if (idx > 0) bc.appendChild(el("span", "", "→"));
            const b = el("button", "", nodeLabel(ref));
            b.type = "button";
            b.addEventListener("click", () => {
              historyTrail.splice(idx + 1);
              selectRoot(ref.col, ref.id, false);
            });
            bc.appendChild(b);
          });
        } else {
          bc.style.display = "none";
        }
      }

      function renderFocusedMap() {
        clearObservers();
        const sub = getFocusedSubgraph(selected);

        const totalAll = DATA.inputs.length + DATA.capabilities.length + DATA.resources.length;
        const shownRelated = sub.inputs.length + sub.caps.length + sub.resources.length;
        const hiddenCount = Math.max(0, totalAll - shownRelated);

        document.getElementById("focus-stats").textContent =
          "Gốc: " +
          nodeLabel(selected) +
          " · Đang hiện " +
          shownRelated +
          "/" +
          totalAll +
          " thành phần (đã ẩn " +
          hiddenCount +
          " phần không liên quan)";

        document.getElementById("cnt-inputs").textContent = String(sub.inputs.length);
        document.getElementById("cnt-caps").textContent = String(sub.caps.length);
        document.getElementById("cnt-res").textContent = String(sub.resources.length);

        renderColumnCards("col-inputs", sub.inputs, "input", colLimits.input, (inp) => {
          const card = makeBaseNodeCard("input", inp.id);
          const top = el("div", "node-top");
          top.appendChild(el("span", "", inp.icon + " " + inp.title));
          top.appendChild(el("span", "pill neutral", inp.count));
          card.appendChild(top);
          card.appendChild(el("div", "node-sub", inp.subtitle));
          return card;
        });

        renderColumnCards("col-capabilities", sub.caps, "cap", colLimits.cap, (cap) => {
          const card = makeBaseNodeCard("cap", cap.id);
          const top = el("div", "node-top");
          top.appendChild(el("span", "", cap.icon + " " + cap.title));
          top.appendChild(el("span", "pill neutral", cap.feature_count + " luồng"));
          card.appendChild(top);
          card.appendChild(el("div", "node-sub", cap.summary));
          if (cap.overlaps_with.length > 0) {
            const badges = el("div", "node-badges");
            badges.appendChild(
              el("span", "pill warning", "⚠️ Dùng chung: " + cap.overlaps_with.join(", "))
            );
            card.appendChild(badges);
          }
          return card;
        });

        renderColumnCards("col-resources", sub.resources, "res", colLimits.res, (res) => {
          const card = makeBaseNodeCard("res", res.id);
          if (res.has_risk) card.classList.add("risk-border");
          const top = el("div", "node-top");
          top.appendChild(el("span", "", res.icon + " " + res.title));
          if (res.has_risk) top.appendChild(el("span", "pill danger", "⚠️ Rủi ro"));
          card.appendChild(top);
          card.appendChild(el("div", "node-sub", res.subtitle));
          return card;
        });

        scheduleDrawWires();
      }

      function makeBaseNodeCard(col, id) {
        const card = el("button", "node-card");
        card.type = "button";
        card.dataset.nodeId = id;
        if (selected && selected.col === col && selected.id === id) {
          card.classList.add("root-node");
        }
        card.addEventListener("click", () => selectRoot(col, id));
        return card;
      }

      function renderColumnCards(containerId, items, colKey, limit, builder) {
        const box = document.getElementById(containerId);
        box.textContent = "";
        if (!items.length) {
          box.appendChild(el("div", "node-sub", "Không có kết nối ở cột này."));
          return;
        }
        const frag = document.createDocumentFragment();
        const slice = items.slice(0, limit);
        slice.forEach((item) => frag.appendChild(builder(item)));

        const rem = items.length - slice.length;
        if (rem > 0) {
          const moreLbl = "Tải thêm " + Math.min(12, rem) + " (còn " + rem + ")";
          const moreBtn = el("button", "btn", moreLbl);
          moreBtn.type = "button";
          const loadMore = () => {
            colLimits[colKey] += 12;
            renderFocusedMap();
          };
          moreBtn.addEventListener("click", loadMore);
          frag.appendChild(moreBtn);
          box.appendChild(frag);
          attachAutoLoad(moreBtn, loadMore);
        } else {
          box.appendChild(frag);
        }
      }

      function scheduleDrawWires() {
        if (wireRaf) cancelAnimationFrame(wireRaf);
        wireRaf = requestAnimationFrame(drawWires);
      }

      function drawWires() {
        wireRaf = 0;
        const svg = document.getElementById("wire-layer");
        const stage = document.getElementById("map-stage");
        if (!svg || !stage) return;

        const stageRect = stage.getBoundingClientRect();
        svg.setAttribute("viewBox", "0 0 " + stageRect.width + " " + stageRect.height);
        svg.textContent = "";

        // Batch read all visible node rects in 1 pass (zero layout thrashing)
        const posMap = new Map();
        stage.querySelectorAll("[data-node-id]").forEach((node) => {
          const r = node.getBoundingClientRect();
          posMap.set(node.dataset.nodeId, {
            left: r.left - stageRect.left,
            right: r.right - stageRect.left,
            cy: r.top - stageRect.top + r.height / 2,
          });
        });

        const sub = getFocusedSubgraph(selected);
        const frag = document.createDocumentFragment();

        function addCurve(x1, y1, x2, y2, risky) {
          const dx = Math.max(36, (x2 - x1) * 0.45);
          const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
          const d =
            "M " + x1 + " " + y1 +
            " C " + (x1 + dx) + " " + y1 + ", " + (x2 - dx) + " " + y2 + ", " + x2 + " " + y2;
          path.setAttribute("d", d);
          path.setAttribute("fill", "none");
          path.setAttribute("stroke", risky ? "var(--wire-risk)" : "var(--wire-active)");
          path.setAttribute("stroke-width", "2.1");
          path.setAttribute("stroke-opacity", "0.72");
          frag.appendChild(path);
        }

        sub.inputs.forEach((inp) => {
          const p1 = posMap.get(inp.id);
          if (!p1) return;
          inp.connected_capabilities.forEach((cid) => {
            const p2 = posMap.get(cid);
            if (p2) addCurve(p1.right, p1.cy, p2.left, p2.cy, false);
          });
        });

        sub.caps.forEach((cap) => {
          const p1 = posMap.get(cap.id);
          if (!p1) return;
          cap.resource_ids.forEach((rid) => {
            const p2 = posMap.get(rid);
            if (!p2) return;
            const res = RES_BY_ID.get(rid);
            addCurve(p1.right, p1.cy, p2.left, p2.cy, Boolean(res && res.has_risk));
          });
        });

        svg.appendChild(frag);
      }

      function renderInspector() {
        const box = document.getElementById("inspector");
        box.textContent = "";
        if (!selected) return;

        if (selected.col === "cap") {
          const cap = CAP_BY_ID.get(selected.id);
          if (cap) renderCapabilityDetail(box, cap);
          return;
        }

        if (selected.col === "res") {
          const res = RES_BY_ID.get(selected.id);
          if (!res) return;
          box.appendChild(el("h3", "", res.icon + " " + res.title));
          box.appendChild(el("div", "node-sub", res.subtitle));
          if (res.has_risk) {
            box.appendChild(el("div", "banner-danger", "🔴 " + res.risk_note));
          }
          const linkedCaps = SORTED_CAPS.filter((c) => res.connected_capabilities.includes(c.id));
          box.appendChild(
            el("p", "", "Các nghiệp vụ đang chạm tới thành phần này (" + linkedCaps.length + "):")
          );
          const list = el("div", "feature-list");
          linkedCaps.slice(0, featureLimit).forEach((cap) => {
            const fc = el("div", "feature-card");
            const top = el("div", "node-top");
            top.appendChild(el("span", "feature-title", cap.icon + " " + cap.title));
            const goBtn = el("button", "btn", "Soi nghiệp vụ →");
            goBtn.type = "button";
            goBtn.addEventListener("click", () => selectRoot("cap", cap.id));
            top.appendChild(goBtn);
            fc.appendChild(top);
            fc.appendChild(el("div", "node-sub", cap.summary));
            list.appendChild(fc);
          });
          box.appendChild(list);
          if (linkedCaps.length > featureLimit) {
            const bar = el("div", "load-more-bar");
            const rem = linkedCaps.length - featureLimit;
            const btn = el("button", "btn", "Tải thêm nghiệp vụ liên quan (còn " + rem + ")");
            btn.type = "button";
            const loadMore = () => {
              featureLimit += 8;
              renderInspector();
            };
            btn.addEventListener("click", loadMore);
            bar.appendChild(btn);
            box.appendChild(bar);
            attachAutoLoad(btn, loadMore);
          }
          return;
        }

        if (selected.col === "input") {
          const inp = INPUT_BY_ID.get(selected.id);
          if (!inp) return;
          const inHead = inp.icon + " " + inp.title + " (" + inp.count + " đầu vào)";
          box.appendChild(el("h3", "", inHead));
          box.appendChild(el("div", "node-sub", inp.subtitle));
          box.appendChild(
            el(
              "p",
              "node-sub",
              "Bấm vào bất kỳ thẻ Nghiệp vụ nào ở Cột 2 phía trên để xem luồng xử lý chi tiết."
            )
          );
        }
      }

      function renderCapabilityDetail(box, cap) {
        const head = el("div", "inspector-head");
        const left = el("div", "");
        const h3 = el("h3", "", cap.icon + " " + cap.title + " — " + cap.feature_count + " luồng");
        h3.style.margin = "0 0 4px";
        left.appendChild(h3);
        left.appendChild(el("div", "node-sub", cap.summary));
        head.appendChild(left);

        if (cap.features.length > 6) {
          const fSearch = el("input", "search-box");
          fSearch.type = "search";
          fSearch.value = featureFilter;
          fSearch.placeholder =
            "Lọc trong " + cap.features.length + " luồng của " + cap.title + "...";
          fSearch.addEventListener("input", (e) => {
            featureFilter = e.target.value.trim().toLowerCase();
            featureLimit = 8;
            renderCapabilityFeatures(gridWrap, cap);
          });
          head.appendChild(fSearch);
        }
        box.appendChild(head);

        if (cap.overlaps_with.length > 0) {
          box.appendChild(
            el(
              "div",
              "banner-warn",
              "⚠️ Nhóm này dùng chung logic với: " +
                cap.overlaps_with.join(", ") +
                ". Khi chỉnh sửa cần kiểm tra chéo cả hai bên."
            )
          );
        }

        const gridWrap = el("div", "");
        box.appendChild(gridWrap);
        renderCapabilityFeatures(gridWrap, cap);

        if (mode === "dev" && (cap.exclusive_files.length || cap.overlapping_files.length)) {
          const tb = el("div", "tech-block");
          if (cap.exclusive_files.length) {
            const ex = el("div", "", "Tệp riêng (" + cap.exclusive_files.length + "): ");
            cap.exclusive_files.slice(0, 12).forEach((fp) => {
              ex.appendChild(el("span", "mono", fp));
              ex.appendChild(document.createTextNode(" "));
            });
            tb.appendChild(ex);
          }
          if (cap.overlapping_files.length) {
            const ov = el("div", "", "Tệp chồng chéo (" + cap.overlapping_files.length + "): ");
            ov.style.marginTop = "6px";
            cap.overlapping_files.slice(0, 12).forEach((fp) => {
              ov.appendChild(el("span", "mono", fp));
              ov.appendChild(document.createTextNode(" "));
            });
            tb.appendChild(ov);
          }
          box.appendChild(tb);
        }
      }

      function renderCapabilityFeatures(wrap, cap) {
        wrap.textContent = "";
        const items = featureFilter
          ? cap.features.filter((f) =>
              (f.title + " " + f.trigger_technical + " " + f.trigger_plain)
                .toLowerCase()
                .includes(featureFilter)
            )
          : cap.features;

        if (!items.length) {
          wrap.appendChild(el("p", "node-sub", "Không có luồng nào khớp bộ lọc."));
          return;
        }

        const grid = el("div", "feature-list");
        const frag = document.createDocumentFragment();
        const slice = items.slice(0, featureLimit);

        slice.forEach((feat) => {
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
              const pRow = el("div", "", "Chuỗi gọi: " + feat.linear_path.replace(/`/g, ""));
              pRow.style.marginTop = "5px";
              tb.appendChild(pRow);
            }
            if (feat.has_unresolved) {
              const dMsg = "⚠️ Có lời gọi động (DI/callback) cần kiểm tra trong code.";
              tb.appendChild(el("div", "banner-warn", dMsg));
            }
            fc.appendChild(tb);
          }
          frag.appendChild(fc);
        });
        grid.appendChild(frag);
        wrap.appendChild(grid);

        const rem = items.length - slice.length;
        if (rem > 0) {
          const bar = el("div", "load-more-bar");
          const btn = el("button", "btn", "Tải thêm luồng (còn " + rem + " luồng)");
          btn.type = "button";
          const loadMore = () => {
            featureLimit += 8;
            renderCapabilityFeatures(wrap, cap);
          };
          btn.addEventListener("click", loadMore);
          bar.appendChild(btn);
          wrap.appendChild(bar);
          attachAutoLoad(btn, loadMore);
        }
      }

      function renderHealthCards() {
        const grid = document.getElementById("health-grid");
        const bar = document.getElementById("health-more-bar");
        grid.textContent = "";
        bar.textContent = "";

        const frag = document.createDocumentFragment();
        const slice = DATA.health_cards.slice(0, healthLimit);
        slice.forEach((card) => {
          const div = el("div", "health-card " + card.level);
          div.appendChild(el("span", "pill " + card.level, card.badge));
          div.appendChild(el("h3", "", card.title));
          div.appendChild(el("p", "", card.plain_explanation));
          if (card.technical_detail) {
            const td = el("div", "tech-block tech-only");
            td.appendChild(el("span", "mono", card.technical_detail));
            div.appendChild(td);
          }
          frag.appendChild(div);
        });
        grid.appendChild(frag);

        const rem = DATA.health_cards.length - slice.length;
        if (rem > 0) {
          const btn = el("button", "btn", "Xem thêm cảnh báo (còn " + rem + ")");
          btn.type = "button";
          btn.addEventListener("click", () => {
            healthLimit += 8;
            renderHealthCards();
          });
          bar.appendChild(btn);
        }
      }

      function initTechAppendixOnce() {
        if (techInitialized) return;
        techInitialized = true;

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
          DATA.di_bindings.slice(0, 20).forEach((b) => {
            const row = el("div", "", "• " + b);
            row.style.marginTop = "4px";
            row.style.fontSize = "0.84rem";
            wrap.appendChild(row);
          });
          diBox.appendChild(wrap);
        }

        appendNextFilesBatch();
      }

      function appendNextFilesBatch() {
        const tbody = document.getElementById("files-tbody");
        const bar = document.getElementById("files-more-bar");
        bar.textContent = "";

        const nextRows = DATA.files_table.slice(filesRendered, filesRendered + FILES_BATCH);
        const frag = document.createDocumentFragment();
        nextRows.forEach((row) => {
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
          frag.appendChild(tr);
        });
        tbody.appendChild(frag);
        filesRendered += nextRows.length;

        const rem = DATA.files_table.length - filesRendered;
        if (rem > 0) {
          const lbl = "Tải thêm " + Math.min(FILES_BATCH, rem) + " tệp (còn " + rem + ")";
          const btn = el("button", "btn", lbl);
          btn.type = "button";
          btn.addEventListener("click", appendNextFilesBatch);
          bar.appendChild(btn);
          attachAutoLoad(btn, appendNextFilesBatch);
        }
      }

      function setPickerTab(tab) {
        pickerTab = tab;
        pickerLimit = 14;
        document.getElementById("tab-cap").setAttribute("aria-pressed", String(tab === "cap"));
        document.getElementById("tab-input").setAttribute("aria-pressed", String(tab === "input"));
        document.getElementById("tab-res").setAttribute("aria-pressed", String(tab === "res"));
        renderPicker();
      }

      function setMode(nextMode) {
        mode = nextMode;
        document.body.dataset.mode = nextMode;
        const isNonTech = String(mode === "nontech");
        document.getElementById("btn-nontech").setAttribute("aria-pressed", isNonTech);
        document.getElementById("btn-dev").setAttribute("aria-pressed", String(mode === "dev"));
        if (mode === "dev") initTechAppendixOnce();
        renderInspector();
        scheduleDrawWires();
      }

      document.getElementById("btn-nontech").addEventListener("click", () => setMode("nontech"));
      document.getElementById("btn-dev").addEventListener("click", () => setMode("dev"));
      document.getElementById("tab-cap").addEventListener("click", () => setPickerTab("cap"));
      document.getElementById("tab-input").addEventListener("click", () => setPickerTab("input"));
      document.getElementById("tab-res").addEventListener("click", () => setPickerTab("res"));
      document.getElementById("picker-search").addEventListener("input", (e) => {
        pickerQuery = e.target.value.trim().toLowerCase();
        pickerLimit = 14;
        renderPicker();
      });
      document.getElementById("btn-theme").addEventListener("click", () => {
        const next = document.body.dataset.theme === "dark" ? "light" : "dark";
        document.body.dataset.theme = next;
        document.getElementById("btn-theme").textContent = next === "dark" ? "☀️" : "🌙";
      });
      window.addEventListener("resize", scheduleDrawWires);

      initTheme();
      renderHeaderAndKpis();
      renderPicker();
      renderFocusedMap();
      renderInspector();
      renderHealthCards();
    })();
  </script>
</body>
</html>
"""
