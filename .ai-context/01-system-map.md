# 01. System Map — `Codemap`

## 1. Tech Stack & Architecture Overview

- **Detected Architecture Style:** `clean_hexagonal` (*auto_detected*)
- **Architecture Signals:** 3 Port -> Adapter DI binding(s) detected; 1 [PORT / CONTRACT] module(s); 5 inferred business/feature domain(s)
- **Languages:** `python` (26 files)
- **Frameworks & Libraries:** `MCP (FastMCP)`, `NetworkX`, `Pydantic`, `Rich`, `Tree-sitter`, `Typer`
- **Package Managers:** `uv`
- **Codebase Scale:** 26 files / 6,202 lines
- **Source Fingerprint:** `sha256:3461d645efa4e7e1`

### Universal Role Distribution

- `[INGRESS]`: **3** file(s)
- `[CORE / USE-CASE]`: **10** file(s)
- `[PORT / CONTRACT]`: **1** file(s)
- `[EGRESS / INFRA]`: **5** file(s)
- `[ENTITY / MODEL]`: **2** file(s)
- `[UNKNOWN]`: **5** file(s)

## 2. System Entry Points

| Entry Point ID | Kind | Trigger / Route | Handler | File |
| :--- | :--- | :--- | :--- | :--- |
| `cli:export` | `cli_command` | `export` | `export` | `src/arch_lens/adapters/cli.py:157` |
| `cli:init` | `cli_command` | `init` | `init` | `src/arch_lens/adapters/cli.py:58` |
| `cli:serve` | `cli_command` | `serve` | `serve` | `src/arch_lens/adapters/cli.py:190` |
| `cli:sync` | `cli_command` | `sync` | `sync` | `src/arch_lens/adapters/cli.py:102` |
| `mcp:get_domain_tree` | `http_route` | `MCP_TOOL mcp://get_domain_tree` | `get_domain_tree` | `src/arch_lens/adapters/mcp_server.py:457` |
| `mcp:get_execution_flows` | `http_route` | `MCP_TOOL mcp://get_execution_flows` | `get_execution_flows` | `src/arch_lens/adapters/mcp_server.py:467` |
| `mcp:get_feature_slice` | `http_route` | `MCP_TOOL mcp://get_feature_slice` | `get_feature_slice` | `src/arch_lens/adapters/mcp_server.py:479` |
| `mcp:get_file_impact` | `http_route` | `MCP_TOOL mcp://get_file_impact` | `get_file_impact` | `src/arch_lens/adapters/mcp_server.py:462` |
| `mcp:get_system_overview` | `http_route` | `MCP_TOOL mcp://get_system_overview` | `get_system_overview` | `src/arch_lens/adapters/mcp_server.py:452` |
| `main:src/arch_lens/__main__.py` | `main` | `__main__` | `__main__` | `src/arch_lens/__main__.py:7` |

## 3. High-Level Architecture Diagram

```mermaid
flowchart LR
    subgraph Domains["Business / Feature Domains"]
        DOM_Export["Export (0 core, 1 entry)"]
        DOM_Init["Init (1 core, 1 entry)"]
        DOM_McpServer["McpServer (0 core, 5 entry)"]
        DOM_Serve["Serve (0 core, 1 entry)"]
        DOM_Sync["Sync (0 core, 1 entry)"]
    end
    DOM_SHARED[("[SHARED Foundation (18 files)]")]
    DOM_McpServer -->|"6"| DOM_SHARED
    DOM_McpServer -->|"1"| DOM_Serve
    DOM_SHARED -->|"1"| DOM_Init
    DOM_SHARED -->|"2"| DOM_McpServer
    DOM_SHARED -->|"2"| DOM_Serve
    DOM_Serve -->|"1"| DOM_McpServer
    DOM_Serve -->|"6"| DOM_SHARED
    subgraph DI["Dependency Inversion (Ports & Adapters)"]
        PORT0_BaseLanguageExtractor["[PORT] BaseLanguageExtractor"] -.->|"IMPLEMENTED_BY"| ADAPT0_JavaExtractor["[ADAPTER] JavaExtractor"]
        PORT1_BaseLanguageExtractor["[PORT] BaseLanguageExtractor"] -.->|"IMPLEMENTED_BY"| ADAPT1_PythonExtractor["[ADAPTER] PythonExtractor"]
        PORT2_BaseLanguageExtractor["[PORT] BaseLanguageExtractor"] -.->|"IMPLEMENTED_BY"| ADAPT2_TypeScriptExtractor["[ADAPTER] TypeScriptExtractor"]
    end
```
