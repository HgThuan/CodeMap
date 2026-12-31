# arch-lens

Zero-token static architecture analyzer (`tree-sitter` + `networkx`) built for **humans first** (Non-Tech / PM / BA / Onboarding Devs) with an interactive **3-Column Visual Map (`architecture-map.html`)**, 1-page **`00-overview.md`**, and optional **FastMCP Server (`stdio`)**.

## Key Features

- **Interactive Visual Map (`architecture-map.html`):** Single self-contained HTML file (no server, no Node.js, no CDN — double-click in Chrome/Edge) with:
  - **3-Column Interactive Flow:** `1. Nguồn gọi vào` → `2. Hệ thống làm gì?` → `3. Dữ liệu & Kết nối ngoài` with live SVG Bezier connectors (Click-to-Trace).
  - **2-Mode Toggle:** Switch seamlessly between **📖 Non-Tech** (plain Vietnamese, zero `.py` paths or code jargon) and **🛠️ Kỹ thuật** (exact file paths, call chains, DI bindings, and blast-radius table).
  - **Traffic-Light Health Cards (🟢🟡🔴):** Translates concurrency hotspots, circular dependencies, layer bypasses, and multi-domain overlaps into plain business risks.
- **1-Page Non-Tech Overview (`00-overview.md`):** Jargon-free summary ready for GitHub / Notion / Confluence, preserving manual team notes inside `<!-- MANUAL:START -->` ... `<!-- MANUAL:END -->`.
- **Optional Business Narrative Overrides (`business-notes.yaml`):** Customize friendly Vietnamese project/domain titles and summaries without touching code.
- **Deep Python Backend Static Analysis (0 LLM Tokens):** Supports FastAPI (`APIRouter(prefix=...)`, `Depends()`), Django/DRF (`APIView`, `ViewSet`, `@api_view`), Flask, Typer/Click CLI, Celery, Kafka/RabbitMQ/Redis, Threads/`asyncio`, Locks, and Clean/Hexagonal DI (`ABC` + `Protocol`).

## Quick Start

```bash
# Scan a project and generate .ai-context/architecture-map.html + 00-overview.md + technical docs
uvx --from git+https://github.com/HgThuan/CodeMap.git arch-lens sync

# Export standalone interactive HTML map for sharing via Slack / Email
uvx --from git+https://github.com/HgThuan/CodeMap.git arch-lens export --html -o architecture-map.html

# Export consolidated Markdown bundle
uvx --from git+https://github.com/HgThuan/CodeMap.git arch-lens export
```

## Optional MCP Server (`Claude Code` / `Antigravity` / `Cursor`)

```json
{
  "mcpServers": {
    "arch-lens": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/HgThuan/CodeMap.git",
        "arch-lens",
        "serve",
        "--root",
        "."
      ]
    }
  }
}
```
