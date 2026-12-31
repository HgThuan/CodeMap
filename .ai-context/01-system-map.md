# 01. System Map — `Codemap`

## 1. Quick Brief

- **Architecture:** `clean_hexagonal` (*auto_detected*) — 3 Port -> Adapter DI binding(s) detected; 1 [PORT / CONTRACT] module(s); 5 inferred business/feature domain(s)
- **Stack:** `python` (29) | Frameworks: `MCP (FastMCP)`, `NetworkX`, `Pydantic`, `Rich`, `Tree-sitter`, `Typer` | Package: `uv`
- **Scale:** 29 files (9,179 lines) | Cycles: **0** | Concurrency Hotspots: **0**
- **Core Bottlenecks (`HIGH` impact):** `src/arch_lens/core/models.py`, `src/arch_lens/config.py`, `src/arch_lens/generators/system_map.py`, `src/arch_lens/core/languages/base.py`

## 2. Architecture Diagram

```mermaid
flowchart LR
    subgraph Modules["System Modules"]
        PKG_adapters["adapters/ (2 files)"]
        PKG_arch_lens["arch_lens/ (3 files)"]
        PKG_core["core/ (9 files)"]
        PKG_generators["generators/ (10 files)"]
    end
    PKG_adapters -->|"5"| PKG_arch_lens
    PKG_adapters -->|"5"| PKG_core
    PKG_adapters -->|"5"| PKG_generators
    PKG_arch_lens -->|"1"| PKG_adapters
    PKG_arch_lens -->|"1"| PKG_core
    PKG_core -->|"5"| PKG_arch_lens
    PKG_core -->|"8"| PKG_generators
    PKG_generators -->|"5"| PKG_arch_lens
    PKG_generators -->|"5"| PKG_core
    subgraph DI["Interfaces & Implementations (DI)"]
        PORT_arch_lens_core_languages_base_BaseLanguageExtractor["Interface: BaseLanguageExtractor"]
        PORT_arch_lens_core_languages_base_BaseLanguageExtractor -.->|"implemented by"| ADAPT_arch_lens_core_languages_java_JavaExtractor["JavaExtractor"]
        PORT_arch_lens_core_languages_base_BaseLanguageExtractor -.->|"implemented by"| ADAPT_arch_lens_core_languages_python_PythonExtractor["PythonExtractor"]
        PORT_arch_lens_core_languages_base_BaseLanguageExtractor -.->|"implemented by"| ADAPT_arch_lens_core_languages_typescript_TypeScriptExtractor["TypeScriptExtractor"]
    end
```

## 3. Entry Points

| Entry Point | Type | Trigger / Route | Handler | Location |
| :--- | :--- | :--- | :--- | :--- |
| `cli:export` | `cli_command` | `export` | `export` | `src/arch_lens/adapters/cli.py:165` |
| `cli:init` | `cli_command` | `init` | `init` | `src/arch_lens/adapters/cli.py:58` |
| `cli:serve` | `cli_command` | `serve` | `serve` | `src/arch_lens/adapters/cli.py:215` |
| `cli:sync` | `cli_command` | `sync` | `sync` | `src/arch_lens/adapters/cli.py:102` |
| `mcp:get_domain_tree` | `http_route` | `MCP_TOOL mcp://get_domain_tree` | `get_domain_tree` | `src/arch_lens/adapters/mcp_server.py:459` |
| `mcp:get_execution_flows` | `http_route` | `MCP_TOOL mcp://get_execution_flows` | `get_execution_flows` | `src/arch_lens/adapters/mcp_server.py:469` |
| `mcp:get_feature_slice` | `http_route` | `MCP_TOOL mcp://get_feature_slice` | `get_feature_slice` | `src/arch_lens/adapters/mcp_server.py:481` |
| `mcp:get_file_impact` | `http_route` | `MCP_TOOL mcp://get_file_impact` | `get_file_impact` | `src/arch_lens/adapters/mcp_server.py:464` |
| `mcp:get_system_overview` | `http_route` | `MCP_TOOL mcp://get_system_overview` | `get_system_overview` | `src/arch_lens/adapters/mcp_server.py:454` |
| `main:src/arch_lens/__main__.py` | `main` | `__main__` | `__main__` | `src/arch_lens/__main__.py:7` |
