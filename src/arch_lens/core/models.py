"""Pydantic v2 data schemas for `.ai-context/architecture.json` and vertical slices."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class StrictModel(BaseModel):
    """Base Pydantic model rejecting unknown fields for strict schema enforcement."""

    model_config = ConfigDict(extra="forbid")


# --- Enums ---


class Language(StrEnum):
    PYTHON = "python"
    JAVA = "java"
    TYPESCRIPT = "typescript"
    JAVASCRIPT = "javascript"
    UNKNOWN = "unknown"


class RiskLevel(StrEnum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


class UniversalRole(StrEnum):
    INGRESS = "INGRESS"
    CORE_USE_CASE = "CORE / USE-CASE"
    PORT_CONTRACT = "PORT / CONTRACT"
    EGRESS_INFRA = "EGRESS / INFRA"
    ENTITY_MODEL = "ENTITY / MODEL"
    UNKNOWN = "UNKNOWN"


class DomainOwnership(StrEnum):
    EXCLUSIVE = "EXCLUSIVE"
    MULTI_DOMAIN = "MULTI_DOMAIN"
    SHARED = "SHARED"
    UNASSIGNED = "UNASSIGNED"


class ResolutionStatus(StrEnum):
    VERIFIED = "VERIFIED"
    DYNAMIC_UNRESOLVED = "DYNAMIC / UNRESOLVED"


class EdgeKind(StrEnum):
    IMPORT = "IMPORT"
    IMPLEMENTED_BY = "IMPLEMENTED_BY"


class ArchitectureStyle(StrEnum):
    CLEAN_HEXAGONAL = "clean_hexagonal"
    LAYERED = "layered"
    MODULAR_MONOLITH = "modular_monolith"
    EVENT_DRIVEN = "event_driven"
    CLI_LIBRARY = "cli_library"
    HYBRID = "hybrid"
    CUSTOM = "custom"
    UNKNOWN = "unknown"


class EntryPointKind(StrEnum):
    HTTP_ROUTE = "http_route"
    CLI_COMMAND = "cli_command"
    MAIN = "main"
    CRON_JOB = "cron_job"
    BACKGROUND_TASK = "background_task"
    EVENT_CONSUMER = "event_consumer"


class ConcurrencyKind(StrEnum):
    BACKGROUND_TASK = "background_task"
    CRON_JOB = "cron_job"
    EVENT_PRODUCER = "event_producer"
    EVENT_CONSUMER = "event_consumer"
    THREAD_SPAWN = "thread_spawn"
    ASYNC_SPAWN = "async_spawn"
    LOCK = "lock"


class AccessMode(StrEnum):
    READ = "read"
    WRITE = "write"
    READ_WRITE = "read_write"
    UNKNOWN = "unknown"


class FlowType(StrEnum):
    SYNC = "sync"
    ASYNC = "async"
    SCHEDULED = "scheduled"
    EVENT_DRIVEN = "event_driven"


# --- Project Metadata ---


class ProjectMetadata(StrictModel):
    name: str
    architecture_style: ArchitectureStyle = ArchitectureStyle.UNKNOWN
    architecture_source: Literal["auto_detected", "config_override"] = "auto_detected"
    architecture_signals: list[str] = Field(default_factory=list)
    languages: dict[Language, int] = Field(default_factory=dict)
    frameworks: list[str] = Field(default_factory=list)
    package_managers: list[str] = Field(default_factory=list)
    total_files: int = 0
    total_lines: int = 0


# --- AST-Extracted Elements (per Module/File) ---


class ImportInfo(StrictModel):
    raw_module: str
    imported_names: list[str] = Field(default_factory=list)
    alias: str | None = None
    is_relative: bool = False
    level: int = 0
    resolved_file: str | None = None
    is_internal: bool = False
    line: int


class SymbolSignature(StrictModel):
    name: str
    qualified_name: str
    kind: Literal["class", "function", "method"]
    file_path: str
    line_start: int
    line_end: int
    parameters: list[str] = Field(default_factory=list)
    return_type: str | None = None
    decorators: list[str] = Field(default_factory=list)
    bases: list[str] = Field(default_factory=list)
    fields: list[str] = Field(default_factory=list)
    attribute_types: dict[str, str] = Field(default_factory=dict)
    is_async: bool = False
    is_abstract: bool = False
    is_protocol: bool = False
    is_public: bool = True
    docstring_summary: str | None = None


class CallSite(StrictModel):
    caller: str
    callee: str
    resolved_callee: str | None = None
    file_path: str
    line: int
    is_awaited: bool = False


class EntryPoint(StrictModel):
    id: str
    kind: EntryPointKind
    name: str
    qualified_name: str
    file_path: str
    line: int
    http_method: str | None = None
    route_path: str | None = None
    command_name: str | None = None
    schedule: str | None = None
    channel: str | None = None
    framework: str | None = None


class ConcurrencyPrimitive(StrictModel):
    id: str
    kind: ConcurrencyKind
    symbol: str
    file_path: str
    line: int
    library: str | None = None
    channel_or_topic: str | None = None
    target_callable: str | None = None
    lock_name: str | None = None
    detail: str | None = None


class ResourceAccess(StrictModel):
    resource_name: str
    resource_type: Literal["database", "cache", "file", "shared_state", "external_api"]
    access_mode: AccessMode = AccessMode.UNKNOWN
    symbol: str
    file_path: str
    line: int


class ModuleInfo(StrictModel):
    file_path: str
    module_name: str
    language: Language
    universal_role: UniversalRole = UniversalRole.UNKNOWN
    secondary_roles: list[UniversalRole] = Field(default_factory=list)
    role_evidence: list[str] = Field(default_factory=list)
    architectural_smells: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)
    domain_ownership: DomainOwnership = DomainOwnership.UNASSIGNED
    domain_source: Literal["inferred", "config_override"] = "inferred"
    line_count: int = 0
    role_summary: str = ""
    is_key_file: bool = True
    imports: list[ImportInfo] = Field(default_factory=list)
    symbols: list[SymbolSignature] = Field(default_factory=list)
    entry_points: list[EntryPoint] = Field(default_factory=list)
    call_sites: list[CallSite] = Field(default_factory=list)
    concurrency_primitives: list[ConcurrencyPrimitive] = Field(default_factory=list)
    resource_accesses: list[ResourceAccess] = Field(default_factory=list)


# --- Domain Catalog ---


class DomainInfo(StrictModel):
    name: str
    description: str = ""
    source: Literal["inferred", "config_override"] = "inferred"
    seed_entry_points: list[str] = Field(default_factory=list)
    core_files: list[str] = Field(default_factory=list)
    shared_or_overlapping_files: list[str] = Field(default_factory=list)
    depends_on_domains: list[str] = Field(default_factory=list)


# --- Dependency Graph, Dependency Inversion & Impact/Overlap Matrix ---


class DependencyEdge(StrictModel):
    source: str
    target: str
    kind: EdgeKind = EdgeKind.IMPORT
    imported_symbols: list[str] = Field(default_factory=list)


class ImplementationLink(StrictModel):
    """Virtual Dependency Inversion edge: Port --[IMPLEMENTED_BY]--> Adapter."""

    port_symbol: str
    port_file: str
    adapter_symbol: str
    adapter_file: str
    relation: Literal["inherits", "implements", "structural_protocol"] = "inherits"
    confidence: Literal["high", "medium"] = "high"


class DomainEdge(StrictModel):
    source: str
    target: str
    weight: int = 1


class DomainOverlapRecord(StrictModel):
    file_path: str
    universal_role: UniversalRole
    domains: list[str] = Field(default_factory=list)
    ownership: DomainOwnership
    risk_level: RiskLevel
    reason: str = ""


class ImpactRecord(StrictModel):
    file_path: str
    universal_role: UniversalRole
    domains: list[str] = Field(default_factory=list)
    domain_ownership: DomainOwnership = DomainOwnership.UNASSIGNED
    risk_level: RiskLevel
    direct_dependents: list[str] = Field(default_factory=list)
    indirect_dependents: list[str] = Field(default_factory=list)
    direct_dependencies: list[str] = Field(default_factory=list)
    in_degree: int = 0
    out_degree: int = 0
    centrality_score: float = 0.0
    in_cycle: bool = False
    rationale: str = ""


class DependencyGraphData(StrictModel):
    edges: list[DependencyEdge] = Field(default_factory=list)
    virtual_di_edges: list[ImplementationLink] = Field(default_factory=list)
    domain_edges: list[DomainEdge] = Field(default_factory=list)
    cycles: list[list[str]] = Field(default_factory=list)
    overlap_matrix: list[DomainOverlapRecord] = Field(default_factory=list)
    impact_matrix: list[ImpactRecord] = Field(default_factory=list)


# --- Execution Flows & Concurrency Map ---


class FlowStep(StrictModel):
    depth: int
    caller: str
    callee: str
    caller_file: str
    callee_file: str | None = None
    callee_role: UniversalRole = UniversalRole.UNKNOWN
    resolution_status: ResolutionStatus = ResolutionStatus.VERIFIED
    via_di_edge: bool = False
    is_async_boundary: bool = False
    note: str | None = None
    line: int | None = None


class ExecutionFlow(StrictModel):
    id: str
    name: str
    domain: str | None = None
    flow_type: FlowType
    entry_point_id: str
    entry_symbol: str
    entry_file: str
    max_depth: int = 4
    steps: list[FlowStep] = Field(default_factory=list)
    touched_files: list[str] = Field(default_factory=list)
    touched_resources: list[str] = Field(default_factory=list)
    triggered_async_primitives: list[str] = Field(default_factory=list)
    has_unresolved_hops: bool = False


class EventChannelLink(StrictModel):
    channel_name: str
    broker_or_library: str | None = None
    producers: list[str] = Field(default_factory=list)
    consumers: list[str] = Field(default_factory=list)


class ConcurrencyHotspot(StrictModel):
    resource_name: str
    resource_type: Literal["database", "cache", "file", "shared_state", "external_api"]
    risk_level: RiskLevel
    accessing_flows: list[str] = Field(default_factory=list)
    writers: list[str] = Field(default_factory=list)
    readers: list[str] = Field(default_factory=list)
    locks_detected: list[str] = Field(default_factory=list)
    warning: str


class ConcurrencyMap(StrictModel):
    channel_links: list[EventChannelLink] = Field(default_factory=list)
    background_workers: list[ConcurrencyPrimitive] = Field(default_factory=list)
    thread_and_async_spawns: list[ConcurrencyPrimitive] = Field(default_factory=list)
    locks: list[ConcurrencyPrimitive] = Field(default_factory=list)
    hotspots: list[ConcurrencyHotspot] = Field(default_factory=list)


# --- Basic API & Data Contracts ---


class ApiContract(StrictModel):
    method: str
    path: str
    handler: str
    file_path: str
    request_models: list[str] = Field(default_factory=list)
    response_model: str | None = None


class DataContract(StrictModel):
    name: str
    kind: Literal["entity", "port", "dto"]
    file_path: str
    fields: list[str] = Field(default_factory=list)
    domains: list[str] = Field(default_factory=list)


class ContractsSummary(StrictModel):
    api_contracts: list[ApiContract] = Field(default_factory=list)
    data_contracts: list[DataContract] = Field(default_factory=list)


# --- Vertical Slice Model ---


class FeatureSlice(StrictModel):
    query: str
    matched_entry_points: list[EntryPoint] = Field(default_factory=list)
    inferred_domains: list[str] = Field(default_factory=list)
    exclusive_files: list[str] = Field(default_factory=list)
    shared_or_overlapping_files: list[str] = Field(default_factory=list)
    di_bindings: list[ImplementationLink] = Field(default_factory=list)
    flows: list[ExecutionFlow] = Field(default_factory=list)
    related_hotspots: list[ConcurrencyHotspot] = Field(default_factory=list)


# --- Root Schema (`architecture.json`) ---


class ArchitectureDocument(StrictModel):
    schema_version: str = "1.0.0"
    generated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    arch_lens_version: str = "0.1.0"
    source_fingerprint: str = ""
    project: ProjectMetadata
    domains: list[DomainInfo] = Field(default_factory=list)
    modules: list[ModuleInfo] = Field(default_factory=list)
    dependency_graph: DependencyGraphData = Field(default_factory=DependencyGraphData)
    execution_flows: list[ExecutionFlow] = Field(default_factory=list)
    concurrency_map: ConcurrencyMap = Field(default_factory=ConcurrencyMap)
    contracts: ContractsSummary = Field(default_factory=ContractsSummary)
