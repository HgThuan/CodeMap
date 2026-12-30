# 03. Execution Flows, Concurrency & Impact Matrix

## 1. Synchronous Execution Flows

> **Diagram Legend:** Solid arrow (`->>`) = verified AST call · Dotted arrow (`-->>`) = DI interface dispatch (`[IMPLEMENTED_BY]`) or unresolved dynamic call (`⚠️ [DYNAMIC / UNRESOLVED]`).

### Flow Summary (Read in 10 Seconds)

- **CLI `init`** `[Init]`: `init` → `render_default_config_yaml` → `render_claude_md_template`
- **CLI `sync`** `[Sync]`: `sync` → `AnalysisPipeline.sync` → `load_config` → `ProjectScanner.scan` → `CodeParser.parse_all` → `ArchitectureGraphAnalyzer.analyze` → `render_system_map` → `render_domain_tree` → `render_flows_and_deps`
- **CLI `export`** `[Export]`: `export` → `AnalysisPipeline.load_or_sync` → `export_llms_context` → `load_config` → `ProjectScanner.scan` → `CodeParser.parse_all` → `ArchitectureGraphAnalyzer.analyze` → `render_system_map` → `render_domain_tree`
- **CLI `serve`** `[Serve]`: `serve` → `run_stdio_server` → `configure_stderr_logging`
- **MCP_TOOL mcp://get_system_overview** `[McpServer]`: `get_system_overview` → `render_system_map` → `AnalysisPipeline.load_or_sync` → `load_config` → `ProjectScanner.scan`
- **MCP_TOOL mcp://get_domain_tree** `[McpServer]`: `get_domain_tree` → `render_domain_tree` → `AnalysisPipeline.load_or_sync` → `load_config` → `ProjectScanner.scan`
- **MCP_TOOL mcp://get_file_impact** `[McpServer]`: `get_file_impact` → `AnalysisPipeline.load_or_sync` → `load_config` → `ProjectScanner.scan`
- **MCP_TOOL mcp://get_execution_flows** `[McpServer]`: `get_execution_flows` → `format_linear_flow_path` → `AnalysisPipeline.load_or_sync` → `load_config` → `ProjectScanner.scan`
- **MCP_TOOL mcp://get_feature_slice** `[McpServer]`: `get_feature_slice` → `extract_feature_slice` → `AnalysisPipeline.load_or_sync` → `load_config` → `ProjectScanner.scan`

### Detail: CLI `init` (`Init`)
- **Path:** `init` → `render_default_config_yaml` → `render_claude_md_template`

```mermaid
sequenceDiagram
    participant P0 as adapters/cli.py
    participant P1 as generators/templates.py
    P0->>P1: render_default_config_yaml()
    P0->>P1: render_claude_md_template()
```

### Detail: CLI `sync` (`Sync`)
- **Path:** `sync` → `AnalysisPipeline.sync` → `load_config` → `ProjectScanner.scan` → `CodeParser.parse_all` → `ArchitectureGraphAnalyzer.analyze` → `render_system_map` → `render_domain_tree` → `render_flows_and_deps`

```mermaid
sequenceDiagram
    participant P0 as adapters/cli.py
    participant P1 as core/pipeline.py
    participant P2 as arch_lens/config.py
    participant P3 as core/scanner.py
    participant P4 as core/parser.py
    participant P5 as core/graph.py
    participant P6 as generators/system_map.py
    participant P7 as generators/domain_tree.py
    participant P8 as generators/flows_and_deps.py
    participant P9 as generators/guardrails.py
    participant P10 as generators/manual_blocks.py
    participant P11 as languages/python.py
    participant P12 as languages/java.py
    participant P13 as languages/typescript.py
    participant P14 as languages/base.py
    P0->>P1: AnalysisPipeline.sync()
    P1->>P2: load_config()
    P1->>P3: ProjectScanner.scan()
    P1->>P4: CodeParser.parse_all()
    P1->>P5: ArchitectureGraphAnalyzer.analyze()
    P1->>P6: render_system_map()
    P1->>P7: render_domain_tree()
    P1->>P8: render_flows_and_deps()
    P1->>P9: render_guardrails()
    P9->>P10: render_manual_section()
    P4->>P11: PythonExtractor.__init__()
    P4->>P12: JavaExtractor.__init__()
    P4->>P13: TypeScriptExtractor.__init__()
    P4->>P14: BaseLanguageExtractor.extract()
```

### Detail: CLI `export` (`Export`)
- **Path:** `export` → `AnalysisPipeline.load_or_sync` → `export_llms_context` → `load_config` → `ProjectScanner.scan` → `CodeParser.parse_all` → `ArchitectureGraphAnalyzer.analyze` → `render_system_map` → `render_domain_tree`

```mermaid
sequenceDiagram
    participant P0 as adapters/cli.py
    participant P1 as core/pipeline.py
    participant P2 as generators/exporter.py
    participant P3 as arch_lens/config.py
    participant P4 as core/scanner.py
    participant P5 as core/parser.py
    participant P6 as core/graph.py
    participant P7 as generators/system_map.py
    participant P8 as generators/domain_tree.py
    participant P9 as generators/flows_and_deps.py
    participant P10 as generators/guardrails.py
    participant P11 as generators/manual_blocks.py
    P0->>P1: AnalysisPipeline.load_or_sync()
    P0->>P2: export_llms_context()
    P1->>P3: load_config()
    P1->>P4: ProjectScanner.scan()
    P1->>P5: CodeParser.parse_all()
    P1->>P6: ArchitectureGraphAnalyzer.analyze()
    P1->>P7: render_system_map()
    P1->>P8: render_domain_tree()
    P1->>P9: render_flows_and_deps()
    P1->>P10: render_guardrails()
    P10->>P11: render_manual_section()
```

### Detail: CLI `serve` (`Serve`)
- **Path:** `serve` → `run_stdio_server` → `configure_stderr_logging`

```mermaid
sequenceDiagram
    participant P0 as adapters/cli.py
    participant P1 as adapters/mcp_server.py
    participant P2 as arch_lens/logging_config.py
    P0->>P1: run_stdio_server()
    P1->>P2: configure_stderr_logging()
```

### Detail: MCP_TOOL mcp://get_system_overview (`McpServer`)
- **Path:** `get_system_overview` → `render_system_map` → `AnalysisPipeline.load_or_sync` → `load_config` → `ProjectScanner.scan`

```mermaid
sequenceDiagram
    participant P0 as adapters/mcp_server.py
    participant P1 as generators/system_map.py
    participant P2 as core/pipeline.py
    participant P3 as arch_lens/config.py
    participant P4 as core/scanner.py
    P0->>P1: render_system_map()
    P0->>P2: AnalysisPipeline.load_or_sync()
    P2->>P3: load_config()
    P2->>P4: ProjectScanner.scan()
```

### Detail: MCP_TOOL mcp://get_domain_tree (`McpServer`)
- **Path:** `get_domain_tree` → `render_domain_tree` → `AnalysisPipeline.load_or_sync` → `load_config` → `ProjectScanner.scan`

```mermaid
sequenceDiagram
    participant P0 as adapters/mcp_server.py
    participant P1 as generators/domain_tree.py
    participant P2 as core/pipeline.py
    participant P3 as arch_lens/config.py
    participant P4 as core/scanner.py
    P0->>P1: render_domain_tree()
    P0->>P2: AnalysisPipeline.load_or_sync()
    P2->>P3: load_config()
    P2->>P4: ProjectScanner.scan()
```

## 2. Concurrent & Async Flows

_No background workers, async brokers, or thread pools detected._

✅ _No concurrent shared-resource contention hotspots detected._

## 3. Cross-Domain Overlap & Impact Matrix

### Multi-Domain Overlap Warnings (`⚠️`)

| File | Role | Overlapping Domains | Risk |
| :--- | :--- | :--- | :--- |
| `src/arch_lens/logging_config.py` | `Logic` | `McpServer`, `Serve` | 🔴 HIGH |
| `src/arch_lens/adapters/mcp_server.py` | `Entry` | `McpServer`, `Serve` | 🟡 MEDIUM |

### Circular Dependencies

✅ _No circular module dependencies detected._

### Impact Matrix (Top Blast-Radius Files)

| File | Role | Risk | Dependents (Direct / Indirect) | Why |
| :--- | :--- | :--- | :---: | :--- |
| `src/arch_lens/core/models.py` | `Data` | 🔴 HIGH | **15** / 2 | shared core |
| `src/arch_lens/config.py` | `Data` | 🔴 HIGH | **11** / 1 | shared core |
| `src/arch_lens/core/languages/base.py` | `Interface` | 🔴 HIGH | **4** / 5 | shared core |
| `src/arch_lens/generators/system_map.py` | `Logic` | 🔴 HIGH | **5** / 2 | shared core |
| `src/arch_lens/core/scanner.py` | `Infra` | 🔴 HIGH | **3** / 3 | shared core |
| `src/arch_lens/core/languages/python.py` | `Infra` | 🔴 HIGH | **2** / 4 | shared core |
| `src/arch_lens/logging_config.py` | `Logic` | 🔴 HIGH | **2** / 1 | ⚠️ overlap: McpServer, Serve |
| `src/arch_lens/__init__.py` | `Helper` | 🟡 MEDIUM | **2** / 3 | shared core |
| `src/arch_lens/core/languages/java.py` | `Infra` | 🟡 MEDIUM | **1** / 4 | shared core |
| `src/arch_lens/core/languages/typescript.py` | `Infra` | 🟡 MEDIUM | **1** / 4 | shared core |
| `src/arch_lens/generators/manual_blocks.py` | `Logic` | 🟡 MEDIUM | **1** / 4 | shared core |
| `src/arch_lens/core/graph.py` | `Logic` | 🟡 MEDIUM | **2** / 2 | shared core |
| `src/arch_lens/generators/domain_tree.py` | `Logic` | 🟡 MEDIUM | **2** / 2 | shared core |
| `src/arch_lens/generators/exporter.py` | `Logic` | 🟡 MEDIUM | **2** / 2 | shared core |
| `src/arch_lens/generators/flows_and_deps.py` | `Logic` | 🟡 MEDIUM | **2** / 2 | shared core |
| `src/arch_lens/core/parser.py` | `Infra` | 🟡 MEDIUM | **1** / 3 | shared core |
| `src/arch_lens/generators/guardrails.py` | `Logic` | 🟡 MEDIUM | **1** / 3 | shared core |
| `src/arch_lens/core/pipeline.py` | `Logic` | 🟡 MEDIUM | **2** / 1 | shared core |
| `src/arch_lens/adapters/mcp_server.py` | `Entry` | 🟡 MEDIUM | **1** / 1 | ⚠️ overlap: McpServer, Serve |
| `src/arch_lens/generators/templates.py` | `Logic` | 🟡 MEDIUM | **1** / 1 | Init |
| `src/arch_lens/adapters/cli.py` | `Entry` | 🟡 MEDIUM | **1** / 0 | shared core |

_Showing 21 of 26 files (query `get_file_impact(file_path)` for any specific file)._
