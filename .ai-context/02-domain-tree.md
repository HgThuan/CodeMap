# 02. Domain Catalog & Annotated Tree

## Part 1 — Business / Feature Domain Catalog

### Domain: `Export` (*inferred*)
- **Seed Entry Points:** `cli:export`
- **Core Files (Exclusive — 0):**
  - _None (shares entry/adapter modules with other domains)_
- **Shared / Overlapping Files (18):**
  - `src/arch_lens/adapters/cli.py` [SHARED] `[INGRESS]`
  - `src/arch_lens/config.py` [SHARED] `[ENTITY / MODEL]`
  - `src/arch_lens/core/graph.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/core/languages/base.py` [SHARED] `[PORT / CONTRACT]`
  - `src/arch_lens/core/languages/java.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/languages/python.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/languages/typescript.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/models.py` [SHARED] `[ENTITY / MODEL]`
  - `src/arch_lens/core/parser.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/pipeline.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/core/scanner.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/generators/domain_tree.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/exporter.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/flows_and_deps.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/guardrails.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/manual_blocks.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/system_map.py` [SHARED] `[CORE / USE-CASE]`

### Domain: `Init` (*inferred*)
- **Seed Entry Points:** `cli:init`
- **Core Files (Exclusive — 1):**
  - `src/arch_lens/generators/templates.py` `[CORE / USE-CASE]` — Bootstrap templates for `.arch-lens.yaml` and `CLAUDE.md` used by `arch-lens init`.
- **Shared / Overlapping Files (2):**
  - `src/arch_lens/adapters/cli.py` [SHARED] `[INGRESS]`
  - `src/arch_lens/config.py` [SHARED] `[ENTITY / MODEL]`

### Domain: `McpServer` (*inferred*)
- **Seed Entry Points:** `mcp:get_domain_tree`, `mcp:get_execution_flows`, `mcp:get_feature_slice`, `mcp:get_file_impact`, `mcp:get_system_overview`
- **Depends On Domains:** `SHARED`, `Serve`
- **Core Files (Exclusive — 0):**
  - _None (shares entry/adapter modules with other domains)_
- **Shared / Overlapping Files (19):**
  - `src/arch_lens/adapters/mcp_server.py` ⚠️ [MULTI-DOMAIN: McpServer, Serve] `[INGRESS]`
  - `src/arch_lens/config.py` [SHARED] `[ENTITY / MODEL]`
  - `src/arch_lens/core/graph.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/core/languages/base.py` [SHARED] `[PORT / CONTRACT]`
  - `src/arch_lens/core/languages/java.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/languages/python.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/languages/typescript.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/models.py` [SHARED] `[ENTITY / MODEL]`
  - `src/arch_lens/core/parser.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/pipeline.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/core/scanner.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/generators/domain_tree.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/exporter.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/flows_and_deps.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/guardrails.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/manual_blocks.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/system_map.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/logging_config.py` ⚠️ [MULTI-DOMAIN: McpServer, Serve] `[CORE / USE-CASE]`

### Domain: `Serve` (*inferred*)
- **Seed Entry Points:** `cli:serve`
- **Depends On Domains:** `McpServer`, `SHARED`
- **Core Files (Exclusive — 0):**
  - _None (shares entry/adapter modules with other domains)_
- **Shared / Overlapping Files (9):**
  - `src/arch_lens/adapters/cli.py` [SHARED] `[INGRESS]`
  - `src/arch_lens/adapters/mcp_server.py` ⚠️ [MULTI-DOMAIN: McpServer, Serve] `[INGRESS]`
  - `src/arch_lens/config.py` [SHARED] `[ENTITY / MODEL]`
  - `src/arch_lens/core/graph.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/core/models.py` [SHARED] `[ENTITY / MODEL]`
  - `src/arch_lens/core/pipeline.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/domain_tree.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/system_map.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/logging_config.py` ⚠️ [MULTI-DOMAIN: McpServer, Serve] `[CORE / USE-CASE]`

### Domain: `Sync` (*inferred*)
- **Seed Entry Points:** `cli:sync`
- **Core Files (Exclusive — 0):**
  - _None (shares entry/adapter modules with other domains)_
- **Shared / Overlapping Files (18):**
  - `src/arch_lens/adapters/cli.py` [SHARED] `[INGRESS]`
  - `src/arch_lens/config.py` [SHARED] `[ENTITY / MODEL]`
  - `src/arch_lens/core/graph.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/core/languages/base.py` [SHARED] `[PORT / CONTRACT]`
  - `src/arch_lens/core/languages/java.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/languages/python.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/languages/typescript.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/models.py` [SHARED] `[ENTITY / MODEL]`
  - `src/arch_lens/core/parser.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/core/pipeline.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/core/scanner.py` [SHARED] `[EGRESS / INFRA]`
  - `src/arch_lens/generators/domain_tree.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/exporter.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/flows_and_deps.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/guardrails.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/manual_blocks.py` [SHARED] `[CORE / USE-CASE]`
  - `src/arch_lens/generators/system_map.py` [SHARED] `[CORE / USE-CASE]`

## Part 2 — Annotated Physical Tree

Legend: `[Domain]` `[Universal Role]` — `⚠️` marks files overlapping 2+ domains.

```text
Codemap/
└── src/
    └── arch_lens/
        ├── adapters/
        │   ├── cli.py  [SHARED] [INGRESS] — Typer CLI adapter (`init`, `sync`, `export`, `serve`).
        │   ├── mcp_server.py  ⚠️ [MULTI-DOMAIN: McpServer, Serve] [INGRESS] — FastMCP stdio server adapter (strictly zero non-JSON-RPC output on stdout).
        │   └── (+ 1 boilerplate file(s): __init__.py)
        ├── core/
        │   ├── languages/
        │   │   ├── base.py  [SHARED] [PORT / CONTRACT] — Base interface for language-specific tree-sitter AST extractors.
        │   │   ├── java.py  [SHARED] [EGRESS / INFRA] — Extensible tree-sitter extractor plugin for Java source files.
        │   │   ├── python.py  [SHARED] [EGRESS / INFRA] — Complete tree-sitter AST extractor for Python source files.
        │   │   ├── typescript.py  [SHARED] [EGRESS / INFRA] — Extensible tree-sitter extractor plugin for TypeScript / TSX source files.
        │   │   └── (+ 1 boilerplate file(s): __init__.py)
        │   ├── graph.py  [SHARED] [CORE / USE-CASE] — NetworkX graph engine: DI virtual edges, Domain Inference, Flow Tracer, Impact & Slicing.
        │   ├── models.py  [SHARED] [ENTITY / MODEL] — Pydantic v2 data schemas for `.ai-context/architecture.json` and vertical slices.
        │   ├── parser.py  [SHARED] [EGRESS / INFRA] — Pluggable tree-sitter parser facade and language extractor registry.
        │   ├── pipeline.py  [SHARED] [CORE / USE-CASE] — End-to-end orchestration pipeline for scanning, parsing, graphing, and context generation.
        │   ├── scanner.py  [SHARED] [EGRESS / INFRA] — Workspace file scanner respecting `.gitignore` and hard-ignore boundaries.
        │   └── (+ 1 boilerplate file(s): __init__.py)
        ├── generators/
        │   ├── domain_tree.py  [SHARED] [CORE / USE-CASE] — Generator for `.ai-context/02-domain-tree.md` (Domain Catalog + Annotated Physical Tree).
        │   ├── exporter.py  [SHARED] [CORE / USE-CASE] — Exporter combining `.ai-context/` artifacts into a single `llms-context.md` file.
        │   ├── flows_and_deps.py  [SHARED] [CORE / USE-CASE] — Generator for `.ai-context/03-flows-and-deps.md`.
        │   ├── guardrails.py  [SHARED] [CORE / USE-CASE] — Generator for `.ai-context/04-guardrails.md` preserving manual notes.
        │   ├── manual_blocks.py  [SHARED] [CORE / USE-CASE] — Lossless extraction and fail-safe preservation of `<!-- MANUAL:START -->` blocks.
        │   ├── system_map.py  [SHARED] [CORE / USE-CASE] — Generator for `.ai-context/01-system-map.md`.
        │   ├── templates.py  [Init] [CORE / USE-CASE] — Bootstrap templates for `.arch-lens.yaml` and `CLAUDE.md` used by `arch-lens init`.
        │   └── (+ 1 boilerplate file(s): __init__.py)
        ├── __main__.py  [UNASSIGNED] [INGRESS] — Entry point for `python -m arch_lens`.
        ├── config.py  [SHARED] [ENTITY / MODEL] — Configuration schema and YAML loader for `.arch-lens.yaml`.
        ├── logging_config.py  ⚠️ [MULTI-DOMAIN: McpServer, Serve] [CORE / USE-CASE] — Centralized logging configuration that strictly writes to sys.stderr.
        └── (+ 1 boilerplate file(s): __init__.py)
```
