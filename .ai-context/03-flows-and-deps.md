# 03. Execution Flows, Concurrency & Impact Matrix

## 1. Synchronous Execution Flows

### Flow: CLI `init` (`[Init]`)
- **Entry Point:** `cli:init` (`src/arch_lens/adapters/cli.py`)
- **Touched Files (3):** `adapters/cli.py`, `arch_lens/config.py`, `generators/templates.py`

```mermaid
sequenceDiagram
    participant P0 as adapters/cli.py
    participant P1 as generators/templates.py
    participant P2 as arch_lens/config.py
    P0->>P1: render_default_config_yaml() [VERIFIED]
    P0->>P2: load_config() [VERIFIED]
    P0->>P1: render_claude_md_template() [VERIFIED]
```

### Flow: CLI `sync` (`[Sync]`)
- **Entry Point:** `cli:sync` (`src/arch_lens/adapters/cli.py`)
- **Touched Files (17):** `adapters/cli.py`, `arch_lens/config.py`, `core/graph.py`, `languages/base.py`, `languages/java.py`, `languages/python.py`, `languages/typescript.py`, `core/models.py` ...

```mermaid
sequenceDiagram
    participant P0 as adapters/cli.py
    participant P1 as arch_lens/config.py
    participant P2 as core/pipeline.py
    participant P3 as core/scanner.py
    participant P4 as core/parser.py
    participant P5 as core/graph.py
    participant P6 as generators/system_map.py
    participant P7 as generators/domain_tree.py
    participant P8 as generators/flows_and_deps.py
    participant P9 as generators/guardrails.py
    participant P10 as generators/exporter.py
    participant P11 as core/models.py
    P0->>P1: load_config() [VERIFIED]
    P0->>P2: AnalysisPipeline.__init__() [VERIFIED]
    P0->>P2: AnalysisPipeline.sync() [VERIFIED]
    P2->>P1: load_config() [VERIFIED]
    P2->>P3: ProjectScanner.__init__() [VERIFIED]
    P2->>P3: ProjectScanner.scan() [VERIFIED]
    P2->>P4: CodeParser.__init__() [VERIFIED]
    P2->>P4: CodeParser.parse_all() [VERIFIED]
    P2->>P5: ArchitectureGraphAnalyzer.__init__() [VERIFIED]
    P2->>P5: ArchitectureGraphAnalyzer.analyze() [VERIFIED]
    P2->>P6: render_system_map() [VERIFIED]
    P2->>P7: render_domain_tree() [VERIFIED]
    P2->>P8: render_flows_and_deps() [VERIFIED]
    P2->>P9: render_guardrails() [VERIFIED]
    P2->>P10: estimate_tokens() [VERIFIED]
    P5->>P11: ProjectMetadata() [VERIFIED]
    P5->>P11: DependencyGraphData() [VERIFIED]
    P5->>P11: ArchitectureDocument() [VERIFIED]
```

### Flow: CLI `export` (`[Export]`)
- **Entry Point:** `cli:export` (`src/arch_lens/adapters/cli.py`)
- **Touched Files (13):** `adapters/cli.py`, `arch_lens/config.py`, `core/graph.py`, `core/models.py`, `core/parser.py`, `core/pipeline.py`, `core/scanner.py`, `generators/domain_tree.py` ...

```mermaid
sequenceDiagram
    participant P0 as adapters/cli.py
    participant P1 as arch_lens/config.py
    participant P2 as core/pipeline.py
    participant P3 as generators/exporter.py
    participant P4 as core/scanner.py
    participant P5 as core/parser.py
    participant P6 as core/graph.py
    participant P7 as generators/system_map.py
    participant P8 as generators/domain_tree.py
    participant P9 as generators/flows_and_deps.py
    participant P10 as generators/guardrails.py
    P0->>P1: load_config() [VERIFIED]
    P0->>P2: AnalysisPipeline.__init__() [VERIFIED]
    P0->>P2: AnalysisPipeline.load_or_sync() [VERIFIED]
    P0->>P3: export_llms_context() [VERIFIED]
    P0->>P3: estimate_tokens() [VERIFIED]
    P2->>P1: load_config() [VERIFIED]
    P2->>P4: ProjectScanner.__init__() [VERIFIED]
    P2->>P4: ProjectScanner.scan() [VERIFIED]
    P2->>P4: ProjectScanner.__init__() [VERIFIED]
    P2->>P4: ProjectScanner.scan() [VERIFIED]
    P2->>P5: CodeParser.__init__() [VERIFIED]
    P2->>P5: CodeParser.parse_all() [VERIFIED]
    P2->>P6: ArchitectureGraphAnalyzer.__init__() [VERIFIED]
    P2->>P6: ArchitectureGraphAnalyzer.analyze() [VERIFIED]
    P2->>P7: render_system_map() [VERIFIED]
    P2->>P8: render_domain_tree() [VERIFIED]
    P2->>P9: render_flows_and_deps() [VERIFIED]
    P2->>P10: render_guardrails() [VERIFIED]
```

### Flow: CLI `serve` (`[Serve]`)
- **Entry Point:** `cli:serve` (`src/arch_lens/adapters/cli.py`)
- **Touched Files (3):** `adapters/cli.py`, `adapters/mcp_server.py`, `arch_lens/logging_config.py`

```mermaid
sequenceDiagram
    participant P0 as adapters/cli.py
    participant P1 as adapters/mcp_server.py
    participant P2 as arch_lens/logging_config.py
    P0->>P1: run_stdio_server() [VERIFIED]
    P1->>P2: configure_stderr_logging() [VERIFIED]
    P1->>P2: configure_stderr_logging() [VERIFIED]
```

### Flow: MCP_TOOL mcp://get_system_overview (`[McpServer]`)
- **Entry Point:** `mcp:get_system_overview` (`src/arch_lens/adapters/mcp_server.py`)
- **Touched Files (5):** `adapters/mcp_server.py`, `arch_lens/config.py`, `core/pipeline.py`, `core/scanner.py`, `generators/system_map.py`

```mermaid
sequenceDiagram
    participant P0 as adapters/mcp_server.py
    participant P1 as generators/system_map.py
    participant P2 as arch_lens/config.py
    participant P3 as core/pipeline.py
    participant P4 as core/scanner.py
    P0->>P1: render_system_map() [VERIFIED]
    P0->>P2: load_config() [VERIFIED]
    P0->>P3: AnalysisPipeline.__init__() [VERIFIED]
    P0->>P3: AnalysisPipeline.load_or_sync() [VERIFIED]
    P3->>P2: load_config() [VERIFIED]
    P3->>P4: ProjectScanner.__init__() [VERIFIED]
    P3->>P4: ProjectScanner.scan() [VERIFIED]
```

### Flow: MCP_TOOL mcp://get_domain_tree (`[McpServer]`)
- **Entry Point:** `mcp:get_domain_tree` (`src/arch_lens/adapters/mcp_server.py`)
- **Touched Files (5):** `adapters/mcp_server.py`, `arch_lens/config.py`, `core/pipeline.py`, `core/scanner.py`, `generators/domain_tree.py`

```mermaid
sequenceDiagram
    participant P0 as adapters/mcp_server.py
    participant P1 as generators/domain_tree.py
    participant P2 as arch_lens/config.py
    participant P3 as core/pipeline.py
    participant P4 as core/scanner.py
    P0->>P1: render_domain_tree() [VERIFIED]
    P0->>P2: load_config() [VERIFIED]
    P0->>P3: AnalysisPipeline.__init__() [VERIFIED]
    P0->>P3: AnalysisPipeline.load_or_sync() [VERIFIED]
    P3->>P2: load_config() [VERIFIED]
    P3->>P4: ProjectScanner.__init__() [VERIFIED]
    P3->>P4: ProjectScanner.scan() [VERIFIED]
```

### Flow: MCP_TOOL mcp://get_file_impact (`[McpServer]`)
- **Entry Point:** `mcp:get_file_impact` (`src/arch_lens/adapters/mcp_server.py`)
- **Touched Files (4):** `adapters/mcp_server.py`, `arch_lens/config.py`, `core/pipeline.py`, `core/scanner.py`

```mermaid
sequenceDiagram
    participant P0 as adapters/mcp_server.py
    participant P1 as arch_lens/config.py
    participant P2 as core/pipeline.py
    participant P3 as core/scanner.py
    P0->>P1: load_config() [VERIFIED]
    P0->>P2: AnalysisPipeline.__init__() [VERIFIED]
    P0->>P2: AnalysisPipeline.load_or_sync() [VERIFIED]
    P2->>P1: load_config() [VERIFIED]
    P2->>P3: ProjectScanner.__init__() [VERIFIED]
    P2->>P3: ProjectScanner.scan() [VERIFIED]
```

### Flow: MCP_TOOL mcp://get_execution_flows (`[McpServer]`)
- **Entry Point:** `mcp:get_execution_flows` (`src/arch_lens/adapters/mcp_server.py`)
- **Touched Files (4):** `adapters/mcp_server.py`, `arch_lens/config.py`, `core/pipeline.py`, `core/scanner.py`

```mermaid
sequenceDiagram
    participant P0 as adapters/mcp_server.py
    participant P1 as arch_lens/config.py
    participant P2 as core/pipeline.py
    participant P3 as core/scanner.py
    P0->>P1: load_config() [VERIFIED]
    P0->>P2: AnalysisPipeline.__init__() [VERIFIED]
    P0->>P2: AnalysisPipeline.load_or_sync() [VERIFIED]
    P2->>P1: load_config() [VERIFIED]
    P2->>P3: ProjectScanner.__init__() [VERIFIED]
    P2->>P3: ProjectScanner.scan() [VERIFIED]
```

### Flow: MCP_TOOL mcp://get_feature_slice (`[McpServer]`)
- **Entry Point:** `mcp:get_feature_slice` (`src/arch_lens/adapters/mcp_server.py`)
- **Touched Files (6):** `adapters/mcp_server.py`, `arch_lens/config.py`, `core/graph.py`, `core/models.py`, `core/pipeline.py`, `core/scanner.py`

```mermaid
sequenceDiagram
    participant P0 as adapters/mcp_server.py
    participant P1 as core/graph.py
    participant P2 as arch_lens/config.py
    participant P3 as core/pipeline.py
    participant P4 as core/models.py
    participant P5 as core/scanner.py
    P0->>P1: extract_feature_slice() [VERIFIED]
    P0->>P2: load_config() [VERIFIED]
    P0->>P3: AnalysisPipeline.__init__() [VERIFIED]
    P0->>P3: AnalysisPipeline.load_or_sync() [VERIFIED]
    P1->>P4: FeatureSlice() [VERIFIED]
    P3->>P2: load_config() [VERIFIED]
    P3->>P5: ProjectScanner.__init__() [VERIFIED]
    P3->>P5: ProjectScanner.scan() [VERIFIED]
```

## 2. Concurrent & Async Flows

_No background workers, async brokers, or thread pools detected._

### Concurrency Hotspots (Shared Resource Contention)

✅ _No high-contention shared resource race hotspots detected._

## 3. Cross-Domain Overlap & Impact Matrix

### Cross-Domain Overlap Matrix

| File | Ownership | Universal Role | Touching Domains | Risk |
| :--- | :--- | :--- | :--- | :--- |
| `src/arch_lens/adapters/mcp_server.py` | ⚠️ `MULTI_DOMAIN` | `[INGRESS]` | `McpServer`, `Serve` | 🔴 HIGH |
| `src/arch_lens/logging_config.py` | ⚠️ `MULTI_DOMAIN` | `[CORE / USE-CASE]` | `McpServer`, `Serve` | 🔴 HIGH |
| `src/arch_lens/config.py` | `SHARED` | `[ENTITY / MODEL]` | `Export`, `Init`, `McpServer`, `Serve`, `Sync` | 🔴 HIGH |
| `src/arch_lens/core/models.py` | `SHARED` | `[ENTITY / MODEL]` | `Export`, `McpServer`, `Serve`, `Sync` | 🔴 HIGH |
| `src/arch_lens/__init__.py` | `SHARED` | `[UNKNOWN]` | `Export`, `McpServer`, `Sync` | 🔴 HIGH |
| `src/arch_lens/core/languages/base.py` | `SHARED` | `[PORT / CONTRACT]` | `Export`, `McpServer`, `Sync` | 🔴 HIGH |
| `src/arch_lens/core/languages/java.py` | `SHARED` | `[EGRESS / INFRA]` | `Export`, `McpServer`, `Sync` | 🔴 HIGH |
| `src/arch_lens/core/languages/python.py` | `SHARED` | `[EGRESS / INFRA]` | `Export`, `McpServer`, `Sync` | 🔴 HIGH |
| `src/arch_lens/core/languages/typescript.py` | `SHARED` | `[EGRESS / INFRA]` | `Export`, `McpServer`, `Sync` | 🔴 HIGH |
| `src/arch_lens/core/scanner.py` | `SHARED` | `[EGRESS / INFRA]` | `Export`, `McpServer`, `Sync` | 🔴 HIGH |
| `src/arch_lens/generators/manual_blocks.py` | `SHARED` | `[CORE / USE-CASE]` | `Export`, `McpServer`, `Sync` | 🔴 HIGH |
| `src/arch_lens/adapters/cli.py` | `SHARED` | `[INGRESS]` | `Export`, `Init`, `Serve`, `Sync` | 🟡 MEDIUM |
| `src/arch_lens/core/graph.py` | `SHARED` | `[CORE / USE-CASE]` | `Export`, `McpServer`, `Serve`, `Sync` | 🟡 MEDIUM |
| `src/arch_lens/core/pipeline.py` | `SHARED` | `[CORE / USE-CASE]` | `Export`, `McpServer`, `Serve`, `Sync` | 🟡 MEDIUM |
| `src/arch_lens/generators/domain_tree.py` | `SHARED` | `[CORE / USE-CASE]` | `Export`, `McpServer`, `Serve`, `Sync` | 🟡 MEDIUM |
| `src/arch_lens/generators/system_map.py` | `SHARED` | `[CORE / USE-CASE]` | `Export`, `McpServer`, `Serve`, `Sync` | 🟡 MEDIUM |
| `src/arch_lens/core/parser.py` | `SHARED` | `[EGRESS / INFRA]` | `Export`, `McpServer`, `Sync` | 🟡 MEDIUM |
| `src/arch_lens/generators/exporter.py` | `SHARED` | `[CORE / USE-CASE]` | `Export`, `McpServer`, `Sync` | 🟡 MEDIUM |
| `src/arch_lens/generators/flows_and_deps.py` | `SHARED` | `[CORE / USE-CASE]` | `Export`, `McpServer`, `Sync` | 🟡 MEDIUM |
| `src/arch_lens/generators/guardrails.py` | `SHARED` | `[CORE / USE-CASE]` | `Export`, `McpServer`, `Sync` | 🟡 MEDIUM |

### Circular Dependencies (`simple_cycles`)

✅ _No circular module dependencies detected._

### File Impact Matrix

| File | Universal Role | Domains | Risk | Dependents (Direct / Indirect) | Rationale |
| :--- | :--- | :--- | :--- | :---: | :--- |
| `src/arch_lens/core/models.py` | `[ENTITY / MODEL]` | `SHARED` | 🔴 HIGH | **15** / 2 | 17 dependent(s) (15 direct, 2 indirect); shared cross-cutting module |
| `src/arch_lens/config.py` | `[ENTITY / MODEL]` | `SHARED` | 🔴 HIGH | **11** / 1 | 12 dependent(s) (11 direct, 1 indirect); shared cross-cutting module |
| `src/arch_lens/core/languages/base.py` | `[PORT / CONTRACT]` | `SHARED` | 🔴 HIGH | **4** / 4 | 8 dependent(s) (4 direct, 4 indirect); shared cross-cutting module |
| `src/arch_lens/core/scanner.py` | `[EGRESS / INFRA]` | `SHARED` | 🔴 HIGH | **3** / 3 | 6 dependent(s) (3 direct, 3 indirect); shared cross-cutting module |
| `src/arch_lens/__init__.py` | `[UNKNOWN]` | `SHARED` | 🔴 HIGH | **2** / 3 | 5 dependent(s) (2 direct, 3 indirect); shared cross-cutting module |
| `src/arch_lens/core/languages/java.py` | `[EGRESS / INFRA]` | `SHARED` | 🔴 HIGH | **1** / 4 | 5 dependent(s) (1 direct, 4 indirect); shared cross-cutting module |
| `src/arch_lens/core/languages/python.py` | `[EGRESS / INFRA]` | `SHARED` | 🔴 HIGH | **1** / 4 | 5 dependent(s) (1 direct, 4 indirect); shared cross-cutting module |
| `src/arch_lens/core/languages/typescript.py` | `[EGRESS / INFRA]` | `SHARED` | 🔴 HIGH | **1** / 4 | 5 dependent(s) (1 direct, 4 indirect); shared cross-cutting module |
| `src/arch_lens/generators/manual_blocks.py` | `[CORE / USE-CASE]` | `SHARED` | 🔴 HIGH | **1** / 4 | 5 dependent(s) (1 direct, 4 indirect); shared cross-cutting module |
| `src/arch_lens/logging_config.py` | `[CORE / USE-CASE]` | `⚠️ McpServer, Serve` | 🔴 HIGH | **2** / 1 | 3 dependent(s) (2 direct, 1 indirect); multi-domain overlap [McpServer, Serve] |
| `src/arch_lens/adapters/mcp_server.py` | `[INGRESS]` | `⚠️ McpServer, Serve` | 🔴 HIGH | **1** / 1 | 2 dependent(s) (1 direct, 1 indirect); multi-domain overlap [McpServer, Serve] |
| `src/arch_lens/core/graph.py` | `[CORE / USE-CASE]` | `SHARED` | 🟡 MEDIUM | **2** / 2 | 4 dependent(s) (2 direct, 2 indirect); shared cross-cutting module |
| `src/arch_lens/generators/domain_tree.py` | `[CORE / USE-CASE]` | `SHARED` | 🟡 MEDIUM | **2** / 2 | 4 dependent(s) (2 direct, 2 indirect); shared cross-cutting module |
| `src/arch_lens/generators/exporter.py` | `[CORE / USE-CASE]` | `SHARED` | 🟡 MEDIUM | **2** / 2 | 4 dependent(s) (2 direct, 2 indirect); shared cross-cutting module |
| `src/arch_lens/generators/system_map.py` | `[CORE / USE-CASE]` | `SHARED` | 🟡 MEDIUM | **2** / 2 | 4 dependent(s) (2 direct, 2 indirect); shared cross-cutting module |
| `src/arch_lens/core/parser.py` | `[EGRESS / INFRA]` | `SHARED` | 🟡 MEDIUM | **1** / 3 | 4 dependent(s) (1 direct, 3 indirect); shared cross-cutting module |
| `src/arch_lens/generators/guardrails.py` | `[CORE / USE-CASE]` | `SHARED` | 🟡 MEDIUM | **1** / 3 | 4 dependent(s) (1 direct, 3 indirect); shared cross-cutting module |
| `src/arch_lens/generators/flows_and_deps.py` | `[CORE / USE-CASE]` | `SHARED` | 🟡 MEDIUM | **1** / 3 | 4 dependent(s) (1 direct, 3 indirect); shared cross-cutting module |
| `src/arch_lens/core/pipeline.py` | `[CORE / USE-CASE]` | `SHARED` | 🟡 MEDIUM | **2** / 1 | 3 dependent(s) (2 direct, 1 indirect); shared cross-cutting module |
| `src/arch_lens/generators/templates.py` | `[CORE / USE-CASE]` | `Init` | 🟡 MEDIUM | **1** / 1 | 2 dependent(s) (1 direct, 1 indirect) |
| `src/arch_lens/adapters/cli.py` | `[INGRESS]` | `SHARED` | 🟡 MEDIUM | **1** / 0 | 1 dependent(s) (1 direct, 0 indirect); shared cross-cutting module |
| `src/arch_lens/__main__.py` | `[INGRESS]` | `UNASSIGNED` | 🟢 LOW | **0** / 0 | 0 dependent(s) (0 direct, 0 indirect) |
| `src/arch_lens/adapters/__init__.py` | `[UNKNOWN]` | `UNASSIGNED` | 🟢 LOW | **0** / 0 | 0 dependent(s) (0 direct, 0 indirect) |
| `src/arch_lens/core/__init__.py` | `[UNKNOWN]` | `UNASSIGNED` | 🟢 LOW | **0** / 0 | 0 dependent(s) (0 direct, 0 indirect) |
| `src/arch_lens/core/languages/__init__.py` | `[UNKNOWN]` | `UNASSIGNED` | 🟢 LOW | **0** / 0 | 0 dependent(s) (0 direct, 0 indirect) |

_Showing top 25 of 26 files by risk. Query `get_file_impact(file_path)` or `.ai-context/architecture.json` for full records._

### Core Module Dependency Graph

```mermaid
flowchart LR
    M_src_arch_lens___main___py["arch_lens/__main__.py"] --> M_src_arch_lens_adapters_cli_py["adapters/cli.py"]
    M_src_arch_lens_adapters_cli_py["adapters/cli.py"] --> M_src_arch_lens___init___py["arch_lens/__init__.py"]
    M_src_arch_lens_adapters_cli_py["adapters/cli.py"] --> M_src_arch_lens_adapters_mcp_server_py["adapters/mcp_server.py"]
    M_src_arch_lens_adapters_cli_py["adapters/cli.py"] --> M_src_arch_lens_config_py["arch_lens/config.py"]
    M_src_arch_lens_adapters_cli_py["adapters/cli.py"] --> M_src_arch_lens_core_models_py["core/models.py"]
    M_src_arch_lens_adapters_cli_py["adapters/cli.py"] --> M_src_arch_lens_core_pipeline_py["core/pipeline.py"]
    M_src_arch_lens_adapters_cli_py["adapters/cli.py"] --> M_src_arch_lens_generators_exporter_py["generators/exporter.py"]
    M_src_arch_lens_adapters_cli_py["adapters/cli.py"] --> M_src_arch_lens_generators_templates_py["generators/templates.py"]
    M_src_arch_lens_adapters_cli_py["adapters/cli.py"] --> M_src_arch_lens_logging_config_py["arch_lens/logging_config.py"]
    M_src_arch_lens_adapters_mcp_server_py["adapters/mcp_server.py"] --> M_src_arch_lens_config_py["arch_lens/config.py"]
    M_src_arch_lens_adapters_mcp_server_py["adapters/mcp_server.py"] --> M_src_arch_lens_core_graph_py["core/graph.py"]
    M_src_arch_lens_adapters_mcp_server_py["adapters/mcp_server.py"] --> M_src_arch_lens_core_models_py["core/models.py"]
    M_src_arch_lens_adapters_mcp_server_py["adapters/mcp_server.py"] --> M_src_arch_lens_core_pipeline_py["core/pipeline.py"]
    M_src_arch_lens_adapters_mcp_server_py["adapters/mcp_server.py"] --> M_src_arch_lens_generators_domain_tree_py["generators/domain_tree.py"]
    M_src_arch_lens_adapters_mcp_server_py["adapters/mcp_server.py"] --> M_src_arch_lens_generators_system_map_py["generators/system_map.py"]
    M_src_arch_lens_adapters_mcp_server_py["adapters/mcp_server.py"] --> M_src_arch_lens_logging_config_py["arch_lens/logging_config.py"]
    M_src_arch_lens_config_py["arch_lens/config.py"] --> M_src_arch_lens_core_models_py["core/models.py"]
    M_src_arch_lens_core_graph_py["core/graph.py"] --> M_src_arch_lens___init___py["arch_lens/__init__.py"]
    M_src_arch_lens_core_graph_py["core/graph.py"] --> M_src_arch_lens_config_py["arch_lens/config.py"]
    M_src_arch_lens_core_graph_py["core/graph.py"] --> M_src_arch_lens_core_models_py["core/models.py"]
    M_src_arch_lens_core_graph_py["core/graph.py"] --> M_src_arch_lens_core_scanner_py["core/scanner.py"]
    M_src_arch_lens_core_languages_base_py["languages/base.py"] --> M_src_arch_lens_core_models_py["core/models.py"]
    M_src_arch_lens_core_languages_java_py["languages/java.py"] --> M_src_arch_lens_core_languages_base_py["languages/base.py"]
    M_src_arch_lens_core_languages_java_py["languages/java.py"] --> M_src_arch_lens_core_models_py["core/models.py"]
    M_src_arch_lens_core_languages_python_py["languages/python.py"] --> M_src_arch_lens_core_languages_base_py["languages/base.py"]
    M_src_arch_lens_core_languages_python_py["languages/python.py"] --> M_src_arch_lens_core_models_py["core/models.py"]
    M_src_arch_lens_core_languages_typescript_py["languages/typescript.py"] --> M_src_arch_lens_core_languages_base_py["languages/base.py"]
    M_src_arch_lens_core_languages_typescript_py["languages/typescript.py"] --> M_src_arch_lens_core_models_py["core/models.py"]
    M_src_arch_lens_core_parser_py["core/parser.py"] --> M_src_arch_lens_config_py["arch_lens/config.py"]
    M_src_arch_lens_core_parser_py["core/parser.py"] --> M_src_arch_lens_core_languages_base_py["languages/base.py"]
```
