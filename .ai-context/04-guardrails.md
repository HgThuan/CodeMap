# 04. Architecture Contracts & Guardrails

## 1. Boundary Contracts

### API / Tool Endpoints

| Method | Endpoint | Handler | Request / Response |
| :--- | :--- | :--- | :--- |
| `MCP_TOOL` | `mcp://get_domain_tree` | `get_domain_tree` | `—` → `str` |
| `MCP_TOOL` | `mcp://get_execution_flows` | `get_execution_flows` | `—` → `str` |
| `MCP_TOOL` | `mcp://get_feature_slice` | `get_feature_slice` | `—` → `str` |
| `MCP_TOOL` | `mcp://get_file_impact` | `get_file_impact` | `—` → `str` |
| `MCP_TOOL` | `mcp://get_system_overview` | `get_system_overview` | `—` → `str` |

### Port → Adapter Interfaces (DI)

| Interface (Port) | Implementation (Adapter) | Binding |
| :--- | :--- | :--- |
| `BaseLanguageExtractor` (`src/arch_lens/core/languages/base.py`) | `JavaExtractor` (`src/arch_lens/core/languages/java.py`) | `inherits` |
| `BaseLanguageExtractor` (`src/arch_lens/core/languages/base.py`) | `PythonExtractor` (`src/arch_lens/core/languages/python.py`) | `inherits` |
| `BaseLanguageExtractor` (`src/arch_lens/core/languages/base.py`) | `TypeScriptExtractor` (`src/arch_lens/core/languages/typescript.py`) | `inherits` |

### Core Interfaces & Database Entities

| Name | Type | File | Key Methods / Columns |
| :--- | :--- | :--- | :--- |
| `BaseLanguageExtractor` | `port` | `src/arch_lens/core/languages/base.py` | `extract()` |

### Data Schema Modules (Compact Summary)

- `src/arch_lens/config.py` (**7** schemas): `AnalysisConfig`, `ArchLensConfig`, `ArchitectureConfig`, `DomainRuleConfig`, `OutputConfig`, `RoleOverrideConfig` (+1 more)
- `src/arch_lens/core/models.py` (**25** schemas): `ApiContract`, `ContractsSummary`, `DataContract`, `ArchitectureDocument`, `CallSite`, `ConcurrencyHotspot` (+19 more)
- `src/arch_lens/generators/humanizer.py` (**10** schemas): `BusinessNotes`, `BusinessNotesDomain`, `HumanArchitectureView`, `HumanCapabilityNode`, `HumanFeatureItem`, `HumanFeatureStep` (+4 more)

## 2. Key Technical Guardrails

### High-Blast-Radius Core Files (Test Thoroughly Before Editing)
- 🔴 `src/arch_lens/core/models.py` — **16** direct / **4** indirect dependent(s)
- 🔴 `src/arch_lens/config.py` — **11** direct / **4** indirect dependent(s)
- 🔴 `src/arch_lens/generators/system_map.py` — **6** direct / **4** indirect dependent(s)
- 🔴 `src/arch_lens/core/languages/base.py` — **4** direct / **5** indirect dependent(s)
- 🔴 `src/arch_lens/generators/flows_and_deps.py` — **3** direct / **4** indirect dependent(s)
- 🔴 `src/arch_lens/generators/humanizer.py` — **3** direct / **3** indirect dependent(s)
- 🔴 `src/arch_lens/core/scanner.py` — **3** direct / **3** indirect dependent(s)
- 🔴 `src/arch_lens/core/languages/python.py` — **2** direct / **4** indirect dependent(s)

### Cross-Domain Coupling (`⚠️` Overlapping Files)
- ⚠️ `src/arch_lens/adapters/mcp_server.py` (`Entry`) shared across `McpServer, Serve`
- ⚠️ `src/arch_lens/logging_config.py` (`Logic`) shared across `McpServer, Serve`

## 3. Team Manual Guardrails & Next-Phase Notes

<!-- MANUAL:START -->
- Ghi chú các quyết định kiến trúc (ADR), quy ước nghiệp vụ đặc thù, hoặc ràng buộc cho Phase tiếp theo tại đây.
- Mọi nội dung nằm giữa hai thẻ MANUAL sẽ được giữ nguyên tuyệt đối khi chạy `arch-lens sync`.
<!-- MANUAL:END -->
