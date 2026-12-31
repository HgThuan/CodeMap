# 02. Domain Map & Project Tree

> **Role Legend:** `(Entry)` API/CLI/Consumer · `(Logic)` Core orchestration · `(Interface)` Port/ABC/Protocol · `(Infra)` DB/IO/Parser · `(Data)` Schema/Model

## Part 1 — Business / Feature Domain Catalog

### `Export`
- **Entry Points:** `cli:export`
- **Core Files:** _Uses shared engine/adapter modules below_
- **Shared Foundation:** uses **20** shared file(s) (listed once in *Shared Foundation* below).

### `Init`
- **Entry Points:** `cli:init`
- **Core Files (1):**
  - `src/arch_lens/generators/templates.py` `(Logic)` — Bootstrap templates for `.arch-lens.yaml` and `CLAUDE.md` used by `arch-lens init`.
- **Shared Foundation:** uses **2** shared file(s) (listed once in *Shared Foundation* below).

### `McpServer`
- **Entry Points:** `mcp:get_domain_tree`, `mcp:get_execution_flows`, `mcp:get_feature_slice`, `mcp:get_file_impact`, `mcp:get_system_overview`
- **Core Files:** _Uses shared engine/adapter modules below_
- **Cross-Domain Overlaps (2):**
  - ⚠️ `src/arch_lens/adapters/mcp_server.py` `(Entry)` — shared by `McpServer, Serve`
  - ⚠️ `src/arch_lens/logging_config.py` `(Logic)` — shared by `McpServer, Serve`
- **Shared Foundation:** uses **19** shared file(s) (listed once in *Shared Foundation* below).

### `Serve`
- **Entry Points:** `cli:serve`
- **Core Files:** _Uses shared engine/adapter modules below_
- **Cross-Domain Overlaps (2):**
  - ⚠️ `src/arch_lens/adapters/mcp_server.py` `(Entry)` — shared by `McpServer, Serve`
  - ⚠️ `src/arch_lens/logging_config.py` `(Logic)` — shared by `McpServer, Serve`
- **Shared Foundation:** uses **8** shared file(s) (listed once in *Shared Foundation* below).

### `Sync`
- **Entry Points:** `cli:sync`
- **Core Files:** _Uses shared engine/adapter modules below_
- **Shared Foundation:** uses **20** shared file(s) (listed once in *Shared Foundation* below).

### Shared Foundation (20 files — used across 3+ flows)

- **`src/arch_lens/`**
  - `config.py` `(Data)` — Configuration schema and YAML loader for `.arch-lens.yaml`.
- **`src/arch_lens/adapters/`**
  - `cli.py` `(Entry)` — Typer CLI adapter (`init`, `sync`, `export`, `serve`).
- **`src/arch_lens/core/`**
  - `graph.py` `(Logic)` — NetworkX graph engine: DI virtual edges, Domain Inference, Flow Tracer, Impact & Slicing.
  - `models.py` `(Data)` — Pydantic v2 data schemas for `.ai-context/architecture.json` and vertical slices.
  - `parser.py` `(Infra)` — Pluggable tree-sitter parser facade and language extractor registry.
  - `pipeline.py` `(Logic)` — End-to-end orchestration pipeline for scanning, parsing, graphing, and context generation.
  - `scanner.py` `(Infra)` — Workspace file scanner respecting `.gitignore` and hard-ignore boundaries.
- **`src/arch_lens/core/languages/`**
  - `base.py` `(Interface)` — Base interface for language-specific tree-sitter AST extractors.
  - `java.py` `(Infra)` — Extensible tree-sitter extractor plugin for Java source files.
  - `python.py` `(Infra)` — Complete tree-sitter AST extractor for Python source files.
  - `typescript.py` `(Infra)` — Extensible tree-sitter extractor plugin for TypeScript / TSX source files.
- **`src/arch_lens/generators/`**
  - `domain_tree.py` `(Logic)` — Generator for `.ai-context/02-domain-tree.md` (Zero-repetition Domain Map + Clean Tree).
  - `executive_overview.py` `(Logic)` — Generator for `.ai-context/00-overview.md` (1-page jargon-free overview for Non-Tech & PM).
  - `exporter.py` `(Logic)` — Exporters for single-file Markdown (`llms-context.md`) and visual HTML map.
  - `flows_and_deps.py` `(Logic)` — Generator for `.ai-context/03-flows-and-deps.md` (Clean linear paths + concise diagrams).
  - `guardrails.py` `(Logic)` — Generator for `.ai-context/04-guardrails.md` (Focused contracts, top risks & manual notes).
  - `html_map.py` `(Logic)` — Self-contained interactive HTML visual architecture map (`architecture-map.html`).
  - `humanizer.py` `(Data)` — Humanizer layer: translates static AST/graph facts into jargon-free views for humans.
  - `manual_blocks.py` `(Logic)` — Lossless extraction and fail-safe preservation of `<!-- MANUAL:START -->` blocks.
  - `system_map.py` `(Logic)` — Generator for `.ai-context/01-system-map.md` (30-second architectural brief).

## Part 2 — Annotated Physical Tree

```text
Codemap/
└── src/
    └── arch_lens/
        ├── adapters/
        │   ├── cli.py  (Entry) — Typer CLI adapter (`init`, `sync`, `export`, `serve`).
        │   ├── mcp_server.py  ⚠️ [MULTI-DOMAIN: McpServer, Serve] (Entry) — FastMCP stdio server adapter (strictly zero non-JSON-RPC output on stdout).
        │   └── (+ 1 boilerplate: __init__.py)
        ├── core/
        │   ├── languages/
        │   │   ├── base.py  (Interface) — Base interface for language-specific tree-sitter AST extractors.
        │   │   ├── java.py  (Infra) — Extensible tree-sitter extractor plugin for Java source files.
        │   │   ├── python.py  (Infra) — Complete tree-sitter AST extractor for Python source files.
        │   │   ├── typescript.py  (Infra) — Extensible tree-sitter extractor plugin for TypeScript / TSX source files.
        │   │   └── (+ 1 boilerplate: __init__.py)
        │   ├── graph.py  (Logic) — NetworkX graph engine: DI virtual edges, Domain Inference, Flow Tracer, Impact & Slicing.
        │   ├── models.py  (Data) — Pydantic v2 data schemas for `.ai-context/architecture.json` and vertical slices.
        │   ├── parser.py  (Infra) — Pluggable tree-sitter parser facade and language extractor registry.
        │   ├── pipeline.py  (Logic) — End-to-end orchestration pipeline for scanning, parsing, graphing, and context generation.
        │   ├── scanner.py  (Infra) — Workspace file scanner respecting `.gitignore` and hard-ignore boundaries.
        │   └── (+ 1 boilerplate: __init__.py)
        ├── generators/
        │   ├── domain_tree.py  (Logic) — Generator for `.ai-context/02-domain-tree.md` (Zero-repetition Domain Map + Clean Tree).
        │   ├── executive_overview.py  (Logic) — Generator for `.ai-context/00-overview.md` (1-page jargon-free overview for Non-Tech & PM).
        │   ├── exporter.py  (Logic) — Exporters for single-file Markdown (`llms-context.md`) and visual HTML map.
        │   ├── flows_and_deps.py  (Logic) — Generator for `.ai-context/03-flows-and-deps.md` (Clean linear paths + concise diagrams).
        │   ├── guardrails.py  (Logic) — Generator for `.ai-context/04-guardrails.md` (Focused contracts, top risks & manual notes).
        │   ├── html_map.py  (Logic) — Self-contained interactive HTML visual architecture map (`architecture-map.html`).
        │   ├── humanizer.py  (Data) — Humanizer layer: translates static AST/graph facts into jargon-free views for humans.
        │   ├── manual_blocks.py  (Logic) — Lossless extraction and fail-safe preservation of `<!-- MANUAL:START -->` blocks.
        │   ├── system_map.py  (Logic) — Generator for `.ai-context/01-system-map.md` (30-second architectural brief).
        │   ├── templates.py  [Init] (Logic) — Bootstrap templates for `.arch-lens.yaml` and `CLAUDE.md` used by `arch-lens init`.
        │   └── (+ 1 boilerplate: __init__.py)
        ├── __main__.py  (Entry) — Entry point for `python -m arch_lens`.
        ├── config.py  (Data) — Configuration schema and YAML loader for `.arch-lens.yaml`.
        ├── logging_config.py  ⚠️ [MULTI-DOMAIN: McpServer, Serve] (Logic) — Centralized logging configuration that strictly writes to sys.stderr.
        └── (+ 1 boilerplate: __init__.py)
```
