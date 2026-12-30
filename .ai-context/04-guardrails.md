# 04. Architecture Contracts & Technical Guardrails

## 1. Core Contracts (API, Ports & Data Schemas)

### API / Tool Entry Contracts

| Method | Path / Endpoint | Handler | Request Models | Response |
| :--- | :--- | :--- | :--- | :--- |
| `MCP_TOOL` | `mcp://get_domain_tree` | `get_domain_tree` | — | `str` |
| `MCP_TOOL` | `mcp://get_execution_flows` | `get_execution_flows` | — | `str` |
| `MCP_TOOL` | `mcp://get_feature_slice` | `get_feature_slice` | — | `str` |
| `MCP_TOOL` | `mcp://get_file_impact` | `get_file_impact` | — | `str` |
| `MCP_TOOL` | `mcp://get_system_overview` | `get_system_overview` | — | `str` |

### Dependency Inversion Bindings (`Port --[IMPLEMENTED_BY]--> Adapter`)

| Port / Contract | Adapter Implementation | Relation | Confidence |
| :--- | :--- | :--- | :--- |
| `arch_lens.core.languages.base.BaseLanguageExtractor` (`src/arch_lens/core/languages/base.py`) | `arch_lens.core.languages.java.JavaExtractor` (`src/arch_lens/core/languages/java.py`) | `inherits` | `high` |
| `arch_lens.core.languages.base.BaseLanguageExtractor` (`src/arch_lens/core/languages/base.py`) | `arch_lens.core.languages.python.PythonExtractor` (`src/arch_lens/core/languages/python.py`) | `inherits` | `high` |
| `arch_lens.core.languages.base.BaseLanguageExtractor` (`src/arch_lens/core/languages/base.py`) | `arch_lens.core.languages.typescript.TypeScriptExtractor` (`src/arch_lens/core/languages/typescript.py`) | `inherits` | `high` |

### Key Ports, DTOs & Domain Entities

| Name | Kind | File | Key Fields / Methods |
| :--- | :--- | :--- | :--- |
| `ApiContract` | `dto` | `src/arch_lens/core/models.py` | `method: str`, `path: str`, `handler: str`, `file_path: str`, `request_models: list[str]` (+1 more) |
| `ContractsSummary` | `dto` | `src/arch_lens/core/models.py` | `api_contracts: list[ApiContract]`, `data_contracts: list[DataContract]` |
| `DataContract` | `dto` | `src/arch_lens/core/models.py` | `name: str`, `kind: Literal["entity", "port", "dto"]`, `file_path: str`, `fields: list[str]`, `domains: list[str]` |
| `AnalysisConfig` | `entity` | `src/arch_lens/config.py` | `flow_max_depth: int`, `shared_domain_threshold: int`, `enable_di_virtual_edges: bool`, `impact_high_dependents: int`, `impact_medium_dependents: int` |
| `ArchLensConfig` | `entity` | `src/arch_lens/config.py` | `version: int`, `architecture: ArchitectureConfig`, `scan: ScanConfig`, `analysis: AnalysisConfig`, `domains: list[DomainRuleConfig]` (+2 more) |
| `ArchitectureConfig` | `entity` | `src/arch_lens/config.py` | `style: ArchitectureStyle | Literal["auto"]`, `description: str` |
| `DomainRuleConfig` | `entity` | `src/arch_lens/config.py` | `name: str`, `description: str`, `entry_point_patterns: list[str]`, `include_paths: list[str]`, `exclude_paths: list[str]` |
| `OutputConfig` | `entity` | `src/arch_lens/config.py` | `context_dir: str`, `export_file: str`, `max_flows_in_diagram: int`, `max_impact_rows: int` |
| `RoleOverrideConfig` | `entity` | `src/arch_lens/config.py` | `ingress: list[str]`, `core_use_case: list[str]`, `port_contract: list[str]`, `egress_infra: list[str]`, `entity_model: list[str]` (+1 more) |
| `ScanConfig` | `entity` | `src/arch_lens/config.py` | `include_languages: list[Language]`, `exclude_patterns: list[str]`, `respect_gitignore: bool`, `max_file_size_kb: int` |
| `ArchitectureDocument` | `entity` | `src/arch_lens/core/models.py` | `schema_version: str`, `generated_at: datetime`, `arch_lens_version: str`, `source_fingerprint: str`, `project: ProjectMetadata` (+6 more) |
| `CallSite` | `entity` | `src/arch_lens/core/models.py` | `caller: str`, `callee: str`, `resolved_callee: str | None`, `file_path: str`, `line: int` (+1 more) |
| `ConcurrencyHotspot` | `entity` | `src/arch_lens/core/models.py` | `resource_name: str`, `resource_type: Literal["database", "cache", "file", "shared_state", "external_api"]`, `risk_level: RiskLevel`, `accessing_flows: list[str]`, `writers: list[str]` (+3 more) |
| `ConcurrencyMap` | `entity` | `src/arch_lens/core/models.py` | `channel_links: list[EventChannelLink]`, `background_workers: list[ConcurrencyPrimitive]`, `thread_and_async_spawns: list[ConcurrencyPrimitive]`, `locks: list[ConcurrencyPrimitive]`, `hotspots: list[ConcurrencyHotspot]` |
| `ConcurrencyPrimitive` | `entity` | `src/arch_lens/core/models.py` | `id: str`, `kind: ConcurrencyKind`, `symbol: str`, `file_path: str`, `line: int` (+5 more) |
| `DependencyEdge` | `entity` | `src/arch_lens/core/models.py` | `source: str`, `target: str`, `kind: EdgeKind`, `imported_symbols: list[str]` |
| `DependencyGraphData` | `entity` | `src/arch_lens/core/models.py` | `edges: list[DependencyEdge]`, `virtual_di_edges: list[ImplementationLink]`, `domain_edges: list[DomainEdge]`, `cycles: list[list[str]]`, `overlap_matrix: list[DomainOverlapRecord]` (+1 more) |
| `DomainEdge` | `entity` | `src/arch_lens/core/models.py` | `source: str`, `target: str`, `weight: int` |
| `DomainInfo` | `entity` | `src/arch_lens/core/models.py` | `name: str`, `description: str`, `source: Literal["inferred", "config_override"]`, `seed_entry_points: list[str]`, `core_files: list[str]` (+2 more) |
| `DomainOverlapRecord` | `entity` | `src/arch_lens/core/models.py` | `file_path: str`, `universal_role: UniversalRole`, `domains: list[str]`, `ownership: DomainOwnership`, `risk_level: RiskLevel` (+1 more) |
| `EntryPoint` | `entity` | `src/arch_lens/core/models.py` | `id: str`, `kind: EntryPointKind`, `name: str`, `qualified_name: str`, `file_path: str` (+7 more) |
| `EventChannelLink` | `entity` | `src/arch_lens/core/models.py` | `channel_name: str`, `broker_or_library: str | None`, `producers: list[str]`, `consumers: list[str]` |
| `ExecutionFlow` | `entity` | `src/arch_lens/core/models.py` | `id: str`, `name: str`, `domain: str | None`, `flow_type: FlowType`, `entry_point_id: str` (+7 more) |
| `FeatureSlice` | `entity` | `src/arch_lens/core/models.py` | `query: str`, `matched_entry_points: list[EntryPoint]`, `inferred_domains: list[str]`, `exclusive_files: list[str]`, `shared_or_overlapping_files: list[str]` (+3 more) |
| `FlowStep` | `entity` | `src/arch_lens/core/models.py` | `depth: int`, `caller: str`, `callee: str`, `caller_file: str`, `callee_file: str | None` (+6 more) |

## 2. Automated Technical Guardrails

### High-Impact Blast Radius Files (`HIGH` Risk)
Changes to signatures or behavior in these modules require regression tests across all dependents:
- 🔴 `src/arch_lens/core/models.py` — 17 dependent(s) (15 direct, 2 indirect); shared cross-cutting module
- 🔴 `src/arch_lens/config.py` — 12 dependent(s) (11 direct, 1 indirect); shared cross-cutting module
- 🔴 `src/arch_lens/core/languages/base.py` — 8 dependent(s) (4 direct, 4 indirect); shared cross-cutting module
- 🔴 `src/arch_lens/core/scanner.py` — 6 dependent(s) (3 direct, 3 indirect); shared cross-cutting module
- 🔴 `src/arch_lens/__init__.py` — 5 dependent(s) (2 direct, 3 indirect); shared cross-cutting module
- 🔴 `src/arch_lens/core/languages/java.py` — 5 dependent(s) (1 direct, 4 indirect); shared cross-cutting module
- 🔴 `src/arch_lens/core/languages/python.py` — 5 dependent(s) (1 direct, 4 indirect); shared cross-cutting module
- 🔴 `src/arch_lens/core/languages/typescript.py` — 5 dependent(s) (1 direct, 4 indirect); shared cross-cutting module
- 🔴 `src/arch_lens/generators/manual_blocks.py` — 5 dependent(s) (1 direct, 4 indirect); shared cross-cutting module
- 🔴 `src/arch_lens/logging_config.py` — 3 dependent(s) (2 direct, 1 indirect); multi-domain overlap [McpServer, Serve]
- 🔴 `src/arch_lens/adapters/mcp_server.py` — 2 dependent(s) (1 direct, 1 indirect); multi-domain overlap [McpServer, Serve]

### Multi-Domain Coupling Warnings (`⚠️ MULTI_DOMAIN`)
Avoid leaking domain-specific branches into overlapping files; extract a dedicated Port or split by domain:
- ⚠️ `src/arch_lens/adapters/mcp_server.py` (`[INGRESS]`) shared across `McpServer, Serve`
- ⚠️ `src/arch_lens/logging_config.py` (`[CORE / USE-CASE]`) shared across `McpServer, Serve`

## 3. Team Manual Guardrails & Next-Phase Notes

<!-- MANUAL:START -->
- Ghi chú các quyết định kiến trúc (ADR), quy ước nghiệp vụ đặc thù, hoặc ràng buộc cho Phase tiếp theo tại đây.
- Mọi nội dung nằm giữa hai thẻ MANUAL sẽ được giữ nguyên tuyệt đối khi chạy `arch-lens sync`.
<!-- MANUAL:END -->
