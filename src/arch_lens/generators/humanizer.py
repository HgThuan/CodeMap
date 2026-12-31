"""Humanizer layer: translates static AST/graph facts into jargon-free views for humans.

Produces a unified `HumanArchitectureView` powering both:
- `.ai-context/00-overview.md` (1-page non-tech Markdown brief)
- `.ai-context/architecture-map.html` (interactive 3-column visual map with Non-Tech / Dev toggle)
"""

from __future__ import annotations

import re
from collections import defaultdict
from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field

from arch_lens.core.models import (
    ArchitectureDocument,
    DomainOwnership,
    EntryPoint,
    EntryPointKind,
    ExecutionFlow,
    ModuleInfo,
    ResolutionStatus,
    RiskLevel,
    StrictModel,
)
from arch_lens.generators.flows_and_deps import format_linear_flow_path
from arch_lens.generators.system_map import SHORT_ROLE_LABELS

BUSINESS_NOTES_FILENAME = "business-notes.yaml"


class BusinessNotesDomain(StrictModel):
    title: str = ""
    summary: str = ""


class BusinessNotes(StrictModel):
    """Optional human/PM-edited friendly descriptions merged into the visual map."""

    project_title: str = ""
    project_summary: str = ""
    domains: dict[str, BusinessNotesDomain] = Field(default_factory=dict)


class HumanInputNode(StrictModel):
    id: str
    title: str
    subtitle: str
    icon: str
    kind: Literal["http", "cron", "event", "cli", "mcp", "main"]
    count: int
    connected_capabilities: list[str] = Field(default_factory=list)


class HumanFeatureStep(StrictModel):
    plain: str
    technical: str
    file_path: str | None = None
    via_di: bool = False
    is_dynamic: bool = False


class HumanFeatureItem(StrictModel):
    id: str
    title: str
    trigger_plain: str
    trigger_technical: str
    flow_type: str
    summary: str
    plain_steps: list[str] = Field(default_factory=list)
    steps: list[HumanFeatureStep] = Field(default_factory=list)
    linear_path: str = ""
    entry_file: str = ""
    touched_files: list[str] = Field(default_factory=list)
    touched_resource_ids: list[str] = Field(default_factory=list)
    has_unresolved: bool = False


class HumanCapabilityNode(StrictModel):
    id: str
    raw_name: str
    title: str
    icon: str
    summary: str
    feature_count: int
    input_ids: list[str] = Field(default_factory=list)
    resource_ids: list[str] = Field(default_factory=list)
    features: list[HumanFeatureItem] = Field(default_factory=list)
    exclusive_files: list[str] = Field(default_factory=list)
    overlapping_files: list[str] = Field(default_factory=list)
    shared_file_count: int = 0
    overlaps_with: list[str] = Field(default_factory=list)


class HumanResourceNode(StrictModel):
    id: str
    title: str
    subtitle: str
    icon: str
    category: Literal["database", "cache", "queue", "external", "storage"]
    connected_capabilities: list[str] = Field(default_factory=list)
    has_risk: bool = False
    risk_note: str = ""


class HumanHealthCard(StrictModel):
    level: Literal["danger", "warning", "ok"]
    badge: str
    title: str
    plain_explanation: str
    technical_detail: str = ""
    related_files: list[str] = Field(default_factory=list)


class HumanFileRow(StrictModel):
    file_path: str
    role: str
    domains: list[str] = Field(default_factory=list)
    ownership: str
    risk: str
    direct_dependents: int = 0
    indirect_dependents: int = 0
    summary: str = ""


class HumanArchitectureView(StrictModel):
    project_name: str
    project_title: str
    project_summary: str
    architecture_label: str
    architecture_style_raw: str
    languages: list[str] = Field(default_factory=list)
    frameworks: list[str] = Field(default_factory=list)
    total_files: int = 0
    total_lines: int = 0
    overall_health: Literal["ok", "warning", "danger"] = "ok"
    inputs: list[HumanInputNode] = Field(default_factory=list)
    capabilities: list[HumanCapabilityNode] = Field(default_factory=list)
    resources: list[HumanResourceNode] = Field(default_factory=list)
    health_cards: list[HumanHealthCard] = Field(default_factory=list)
    files_table: list[HumanFileRow] = Field(default_factory=list)
    di_bindings: list[str] = Field(default_factory=list)
    cycles: list[list[str]] = Field(default_factory=list)


_DOMAIN_ICONS: tuple[tuple[tuple[str, ...], str], ...] = (
    (("order", "cart", "checkout", "shop", "shipment", "delivery"), "📦"),
    (("bill", "pay", "invoice", "wallet", "finance", "tx", "charge"), "💳"),
    (("user", "auth", "account", "login", "profile", "member", "role"), "👤"),
    (("notif", "mail", "email", "sms", "alert", "message", "webhook"), "🔔"),
    (("product", "catalog", "inventory", "stock", "item"), "🏷️"),
    (("report", "analytic", "metric", "stat", "export", "dashboard"), "📊"),
    (("search", "query", "index", "scan", "sync"), "🔍"),
    (("serve", "mcp", "api", "gateway", "proxy"), "🔌"),
    (("init", "setup", "config", "admin"), "⚙️"),
)

_EXTERNAL_FRAMEWORK_DESCRIPTIONS: dict[str, tuple[str, str, str]] = {
    "SQLAlchemy": ("Cơ sở dữ liệu (SQLAlchemy)", "Kết nối & truy vấn dữ liệu quan hệ", "database"),
    "SQLModel": ("Cơ sở dữ liệu (SQLModel)", "Kết nối & truy vấn dữ liệu quan hệ", "database"),
    "Redis": ("Bộ nhớ đệm Redis", "Lưu tạm tốc độ cao / Pub-Sub", "cache"),
    "Kafka": ("Hàng đợi Kafka", "Truyền nhận sự kiện bất đồng bộ", "queue"),
    "RabbitMQ": ("Hàng đợi RabbitMQ", "Điều phối hàng đợi tác vụ nền", "queue"),
    "Celery": ("Hệ thống Worker Celery", "Xử lý tác vụ chạy nền", "queue"),
    "HTTPX": ("Dịch vụ ngoài (HTTP Client)", "Gọi API đối tác / dịch vụ bên thứ 3", "external"),
    "aiohttp": ("Dịch vụ ngoài (HTTP Async)", "Gọi API đối tác bất đồng bộ", "external"),
    "gRPC": ("Dịch vụ nội bộ (gRPC)", "Giao tiếp tốc độ cao giữa các service", "external"),
    "Tree-sitter": (
        "Bộ phân tích cú pháp mã nguồn",
        "Đọc cấu trúc mã nguồn đa ngôn ngữ",
        "external",
    ),
    "NetworkX": ("Bộ tính toán đồ thị phụ thuộc", "Phân tích mối liên kết & tác động", "external"),
}

_ARCH_STYLE_LABELS: dict[str, str] = {
    "clean_hexagonal": (
        "Kiến trúc tách lớp chuẩn (Tách biệt Giao diện tiếp nhận, Logic lõi & Hạ tầng)"
    ),
    "layered": "Kiến trúc phân tầng truyền thống (Tiếp nhận → Xử lý → Lưu trữ)",
    "modular_monolith": "Kiến trúc nguyên khối chia module theo từng nghiệp vụ",
    "event_driven": "Kiến trúc hướng sự kiện (Giao tiếp qua hàng đợi / tác vụ nền)",
    "cli_library": "Công cụ dòng lệnh & thư viện xử lý tự động",
    "hybrid": "Kiến trúc lai (Kết hợp nhiều phong cách / có phần kế thừa legacy)",
    "custom": "Kiến trúc tùy chỉnh theo cấu hình dự án",
    "unknown": "Hệ thống phần mềm đa thành phần",
}


def load_business_notes(project_root: Path) -> BusinessNotes:
    """Load optional `business-notes.yaml` from project root or `.ai-context/`."""
    for candidate in (
        project_root / BUSINESS_NOTES_FILENAME,
        project_root / ".ai-context" / BUSINESS_NOTES_FILENAME,
    ):
        if candidate.is_file():
            try:
                raw = yaml.safe_load(candidate.read_text(encoding="utf-8"))
                if isinstance(raw, dict):
                    return BusinessNotes.model_validate(raw)
            except (OSError, ValueError, yaml.YAMLError):
                return BusinessNotes()
    return BusinessNotes()


def _pick_domain_icon(name: str) -> str:
    lower = name.lower()
    for tokens, icon in _DOMAIN_ICONS:
        if any(tok in lower for tok in tokens):
            return icon
    return "🧩"


def _humanize_identifier(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", " ", raw).strip()
    if not cleaned:
        return raw
    # Split camelCase
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", cleaned)
    return spaced.strip().capitalize()


def _humanize_http_action(ep: EntryPoint, doc_summary: str | None) -> str:
    if doc_summary and len(doc_summary) <= 85:
        return doc_summary.rstrip(".")

    method = (ep.http_method or "GET").upper()
    route = ep.route_path or f"/{ep.name}"
    if ep.framework == "fastmcp":
        return f"Cung cấp thông tin: {_humanize_identifier(ep.name)}"

    has_param = "{" in route
    verb_map = {
        "GET": "Xem chi tiết" if has_param else "Tra cứu danh sách",
        "POST": "Tạo mới / Thực thi",
        "PUT": "Cập nhật toàn bộ",
        "PATCH": "Cập nhật thông tin",
        "DELETE": "Xóa",
    }
    verb = verb_map.get(method, "Xử lý")
    fn_label = _humanize_identifier(ep.name)
    return f"{verb}: {fn_label}"


def _humanize_entry_point_title(ep: EntryPoint, doc_summary: str | None) -> tuple[str, str]:
    """Return `(friendly_title, plain_trigger_description)`."""
    if ep.kind == EntryPointKind.HTTP_ROUTE:
        title = _humanize_http_action(ep, doc_summary)
        if ep.framework == "fastmcp":
            return title, f"Công cụ AI: {ep.name}"
        return title, f"API {ep.http_method or 'GET'} {ep.route_path or '/'}"

    if ep.kind == EntryPointKind.CLI_COMMAND:
        title = (
            doc_summary.rstrip(".")
            if doc_summary and len(doc_summary) <= 85
            else f"Chạy lệnh `{ep.command_name or ep.name}`"
        )
        return title, f"Lệnh dòng lệnh `{ep.command_name or ep.name}`"

    if ep.kind == EntryPointKind.EVENT_CONSUMER:
        title = (
            doc_summary.rstrip(".")
            if doc_summary and len(doc_summary) <= 85
            else f"Tự động xử lý khi có sự kiện `{ep.channel or ep.name}`"
        )
        return title, f"Sự kiện nền `{ep.channel or ep.name}`"

    if ep.kind == EntryPointKind.CRON_JOB:
        title = (
            doc_summary.rstrip(".")
            if doc_summary and len(doc_summary) <= 85
            else f"Tác vụ định kỳ: {_humanize_identifier(ep.name)}"
        )
        return title, f"Chạy theo lịch ({ep.schedule or 'định kỳ'})"

    if ep.kind == EntryPointKind.BACKGROUND_TASK:
        title = (
            doc_summary.rstrip(".")
            if doc_summary and len(doc_summary) <= 85
            else f"Tác vụ chạy nền: {_humanize_identifier(ep.name)}"
        )
        return title, f"Xử lý ngầm ({ep.framework or 'worker'})"

    return f"Khởi chạy chương trình ({ep.name})", "Điểm khởi chạy chính"


def _input_bucket_for_ep(
    ep: EntryPoint,
) -> tuple[str, str, str, str, Literal["http", "cron", "event", "cli", "mcp", "main"]]:
    if ep.kind == EntryPointKind.HTTP_ROUTE and ep.framework == "fastmcp":
        return (
            "in_mcp",
            "Trợ lý AI (MCP)",
            "Cổng kết nối cho Claude / Antigravity / Cursor",
            "🤖",
            "mcp",
        )
    if ep.kind == EntryPointKind.HTTP_ROUTE:
        return (
            "in_http",
            "Web / Mobile / REST API",
            "Người dùng hoặc hệ thống ngoài gọi qua HTTP",
            "🌐",
            "http",
        )
    if ep.kind == EntryPointKind.CRON_JOB:
        return (
            "in_cron",
            "Lịch chạy tự động (Cron)",
            "Hệ thống tự kích hoạt theo khung giờ định kỳ",
            "⏰",
            "cron",
        )
    if ep.kind in {EntryPointKind.EVENT_CONSUMER, EntryPointKind.BACKGROUND_TASK}:
        return (
            "in_event",
            "Sự kiện & Tác vụ chạy nền",
            "Kích hoạt bất đồng bộ từ hàng đợi / worker",
            "📨",
            "event",
        )
    if ep.kind == EntryPointKind.CLI_COMMAND:
        return (
            "in_cli",
            "Lệnh vận hành (CLI)",
            "Kỹ sư hoặc CI/CD chạy trực tiếp từ dòng lệnh",
            "⌨️",
            "cli",
        )
    return (
        "in_main",
        "Điểm khởi chạy trực tiếp",
        "Chạy script / ứng dụng chính",
        "▶️",
        "main",
    )


def _slug(raw: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", raw.lower()).strip("_") or "item"


def build_human_view(
    doc: ArchitectureDocument,
    business_notes: BusinessNotes | None = None,
) -> HumanArchitectureView:
    """Transform `ArchitectureDocument` into a clean, non-tech-first view model."""
    notes = business_notes or BusinessNotes()
    mod_by_file: dict[str, ModuleInfo] = {m.file_path: m for m in doc.modules}
    sym_by_qname = {s.qualified_name: s for m in doc.modules for s in m.symbols}
    ep_by_id = {ep.id: ep for m in doc.modules for ep in m.entry_points}
    hotspot_by_res = {hs.resource_name: hs for hs in doc.concurrency_map.hotspots}

    # --- 1. Build Column 3: Resources (DB tables, caches, queues, external services) ---
    resources_map: dict[str, HumanResourceNode] = {}
    res_raw_to_id: dict[str, str] = {}

    # 1a. Explicit resource accesses (DB tables, caches, mutated globals)
    for mod in doc.modules:
        for ra in mod.resource_accesses:
            if ra.resource_type == "database":
                tname = ra.resource_name.removeprefix("db:")
                rid = f"res_db_{_slug(tname)}"
                res_raw_to_id[ra.resource_name] = rid
                if rid not in resources_map:
                    hs = hotspot_by_res.get(ra.resource_name)
                    resources_map[rid] = HumanResourceNode(
                        id=rid,
                        title=f"Bảng dữ liệu: {tname}",
                        subtitle="Cơ sở dữ liệu (Đọc / Ghi)",
                        icon="🗄️",
                        category="database",
                        has_risk=hs is not None,
                        risk_note=(
                            "Nhiều luồng cùng cập nhật dữ liệu này mà thiếu khóa bảo vệ"
                            if hs is not None
                            else ""
                        ),
                    )
            elif ra.resource_type == "cache":
                cname = ra.resource_name.removeprefix("cache:")
                rid = f"res_cache_{_slug(cname)}"
                res_raw_to_id[ra.resource_name] = rid
                if rid not in resources_map:
                    hs = hotspot_by_res.get(ra.resource_name)
                    resources_map[rid] = HumanResourceNode(
                        id=rid,
                        title=f"Bộ nhớ đệm: {cname}",
                        subtitle="Cache / Redis",
                        icon="⚡",
                        category="cache",
                        has_risk=hs is not None,
                        risk_note=hs.warning if hs else "",
                    )

    # 1b. ORM database tables discovered in DataContracts (__tablename__=...)
    for dc in doc.contracts.data_contracts:
        for fld in dc.fields:
            if fld.startswith("__tablename__="):
                tname = fld.split("=", 1)[1]
                rid = f"res_db_{_slug(tname)}"
                res_raw_to_id[f"db:{tname}"] = rid
                if rid not in resources_map:
                    resources_map[rid] = HumanResourceNode(
                        id=rid,
                        title=f"Bảng dữ liệu: {tname}",
                        subtitle=f"Thực thể dữ liệu ({dc.name})",
                        icon="🗄️",
                        category="database",
                    )

    # 1c. Event / Queue channels
    for ch in doc.concurrency_map.channel_links:
        rid = f"res_queue_{_slug(ch.channel_name)}"
        res_raw_to_id[f"channel:{ch.channel_name}"] = rid
        if rid not in resources_map:
            broker = ch.broker_or_library or "Hàng đợi sự kiện"
            resources_map[rid] = HumanResourceNode(
                id=rid,
                title=f"Kênh sự kiện: {ch.channel_name}",
                subtitle=f"Giao tiếp bất đồng bộ ({broker})",
                icon="📨",
                category="queue",
            )

    # 1d. External services & infrastructure libraries detected from imports/manifests
    file_to_ext_resources: dict[str, set[str]] = defaultdict(set)
    for mod in doc.modules:
        imported_roots = {
            imp.raw_module.split(".", 1)[0].lower() for imp in mod.imports if not imp.is_internal
        }
        for fw_name, (r_title, r_sub, r_cat) in _EXTERNAL_FRAMEWORK_DESCRIPTIONS.items():
            tok = fw_name.lower().replace("-", "_")
            if tok in imported_roots or (
                fw_name == "Tree-sitter" and "tree_sitter" in imported_roots
            ):
                rid = f"res_ext_{_slug(fw_name)}"
                file_to_ext_resources[mod.file_path].add(rid)
                if rid not in resources_map:
                    icon_map = {"database": "🗄️", "cache": "⚡", "queue": "📨", "external": "☁️"}
                    resources_map[rid] = HumanResourceNode(
                        id=rid,
                        title=r_title,
                        subtitle=r_sub,
                        icon=icon_map.get(r_cat, "☁️"),
                        category=r_cat,  # type: ignore[arg-type]
                    )

    # Fallback local storage node for pure CLI / generator tools without DB
    if not any(r.category == "database" for r in resources_map.values()):
        has_file_writes = any(
            any(tok in cs.callee for tok in ("write_text", "mkdir", "open"))
            for m in doc.modules
            for cs in m.call_sites
        )
        if has_file_writes:
            rid = "res_storage_files"
            resources_map[rid] = HumanResourceNode(
                id=rid,
                title="Hệ thống tệp & Tài liệu đầu ra",
                subtitle="Đọc mã nguồn & xuất tệp cấu hình/tài liệu",
                icon="📁",
                category="storage",
            )
            for mod in doc.modules:
                if any(
                    tok in cs.callee
                    for tok in ("write_text", "read_text", "read_bytes")
                    for cs in mod.call_sites
                ):
                    file_to_ext_resources[mod.file_path].add(rid)

    # --- 2. Build Column 1 (Inputs) & Column 2 (Capabilities / Business Domains) ---
    inputs_map: dict[str, HumanInputNode] = {}
    input_counts: dict[str, int] = defaultdict(int)
    input_to_caps: dict[str, set[str]] = defaultdict(set)
    cap_to_inputs: dict[str, set[str]] = defaultdict(set)
    cap_to_resources: dict[str, set[str]] = defaultdict(set)
    res_to_caps: dict[str, set[str]] = defaultdict(set)

    flows_by_domain: dict[str, list[ExecutionFlow]] = defaultdict(list)
    for fl in doc.execution_flows:
        dname = fl.domain or "Core"
        flows_by_domain[dname].append(fl)

    # Map channel producers/consumers to domains so queue connections light up accurately
    channel_by_symbol: dict[str, set[str]] = defaultdict(set)
    for ch in doc.concurrency_map.channel_links:
        ch_rid = res_raw_to_id.get(f"channel:{ch.channel_name}")
        if not ch_rid:
            continue
        for sym_name in (*ch.producers, *ch.consumers):
            channel_by_symbol[sym_name].add(ch_rid)

    capabilities: list[HumanCapabilityNode] = []
    domain_list = list(doc.domains)
    if not domain_list and doc.modules:
        # Fallback single capability for pure libraries
        from arch_lens.core.models import DomainInfo

        domain_list = [
            DomainInfo(
                name=doc.project.name,
                core_files=[m.file_path for m in doc.modules if m.is_key_file],
            )
        ]

    for dom in domain_list:
        cap_id = f"cap_{_slug(dom.name)}"
        dom_flows = flows_by_domain.get(dom.name, [])
        note_override = notes.domains.get(dom.name)

        feature_items: list[HumanFeatureItem] = []
        for fl in dom_flows:
            ep = ep_by_id.get(fl.entry_point_id)
            entry_sig = sym_by_qname.get(fl.entry_symbol)
            doc_line = entry_sig.docstring_summary if entry_sig else None

            if ep is not None:
                in_id, in_title, in_sub, in_icon, in_kind = _input_bucket_for_ep(ep)
                input_counts[in_id] += 1
                input_to_caps[in_id].add(cap_id)
                cap_to_inputs[cap_id].add(in_id)
                if in_id not in inputs_map:
                    inputs_map[in_id] = HumanInputNode(
                        id=in_id,
                        title=in_title,
                        subtitle=in_sub,
                        icon=in_icon,
                        kind=in_kind,
                        count=0,
                    )
                f_title, trigger_plain = _humanize_entry_point_title(ep, doc_line)
                trigger_tech = ep.id
            else:
                f_title = fl.name
                trigger_plain = fl.name
                trigger_tech = fl.entry_point_id

            # Build plain-language steps & technical steps
            plain_steps: list[str] = [f"Tiếp nhận yêu cầu ({trigger_plain})"]
            tech_steps: list[HumanFeatureStep] = []
            seen_plain: set[str] = {plain_steps[0]}

            for st in fl.steps[:12]:
                callee_sig = sym_by_qname.get(st.callee)
                callee_mod = mod_by_file.get(st.callee_file) if st.callee_file else None
                if st.resolution_status == ResolutionStatus.DYNAMIC_UNRESOLVED:
                    p_desc = f"Gọi thành phần động `{st.callee}` (cần kiểm tra khi sửa)"
                elif callee_sig and callee_sig.docstring_summary:
                    p_desc = callee_sig.docstring_summary.rstrip(".")
                elif callee_mod and callee_mod.role_summary:
                    fn_human = _humanize_identifier(st.callee.split(".")[-1])
                    p_desc = f"{callee_mod.role_summary.rstrip('.')} ({fn_human})"
                else:
                    p_desc = f"Thực hiện bước: {_humanize_identifier(st.callee.split('.')[-1])}"

                if p_desc not in seen_plain and len(plain_steps) < 6:
                    seen_plain.add(p_desc)
                    plain_steps.append(p_desc)

                tech_steps.append(
                    HumanFeatureStep(
                        plain=p_desc,
                        technical=f"{st.caller.split('.')[-1]} → {st.callee}",
                        file_path=st.callee_file or st.caller_file,
                        via_di=st.via_di_edge,
                        is_dynamic=st.resolution_status == ResolutionStatus.DYNAMIC_UNRESOLVED,
                    )
                )

            # Link resources touched by this flow
            flow_res_ids: set[str] = set()
            for r_raw in fl.touched_resources:
                rid = res_raw_to_id.get(r_raw)
                if rid:
                    flow_res_ids.add(rid)
            for sym_q in (fl.entry_symbol, *(st.callee for st in fl.steps)):
                flow_res_ids.update(channel_by_symbol.get(sym_q, set()))
            for tf in fl.touched_files:
                flow_res_ids.update(file_to_ext_resources.get(tf, set()))

            for rid in flow_res_ids:
                if rid in resources_map:
                    cap_to_resources[cap_id].add(rid)
                    res_to_caps[rid].add(cap_id)

            if flow_res_ids:
                res_names = ", ".join(
                    resources_map[r].title for r in sorted(flow_res_ids) if r in resources_map
                )
                if res_names:
                    plain_steps.append(f"Tương tác dữ liệu / dịch vụ: {res_names}")

            feature_items.append(
                HumanFeatureItem(
                    id=fl.id,
                    title=f_title,
                    trigger_plain=trigger_plain,
                    trigger_technical=trigger_tech,
                    flow_type=fl.flow_type.value,
                    summary=doc_line or f_title,
                    plain_steps=plain_steps,
                    steps=tech_steps,
                    linear_path=format_linear_flow_path(fl),
                    entry_file=fl.entry_file,
                    touched_files=fl.touched_files,
                    touched_resource_ids=sorted(flow_res_ids),
                    has_unresolved=fl.has_unresolved_hops,
                )
            )

        # Also link external resources from domain core files even if no flows
        for fp in dom.core_files:
            for rid in file_to_ext_resources.get(fp, set()):
                if rid in resources_map:
                    cap_to_resources[cap_id].add(rid)
                    res_to_caps[rid].add(cap_id)

        exclusive_key = [
            fp for fp in dom.core_files if fp in mod_by_file and mod_by_file[fp].is_key_file
        ]
        overlapping_key = [
            fp
            for fp in dom.shared_or_overlapping_files
            if fp in mod_by_file
            and mod_by_file[fp].is_key_file
            and mod_by_file[fp].domain_ownership == DomainOwnership.MULTI_DOMAIN
        ]
        shared_cnt = sum(
            1
            for fp in dom.shared_or_overlapping_files
            if fp in mod_by_file
            and mod_by_file[fp].is_key_file
            and mod_by_file[fp].domain_ownership == DomainOwnership.SHARED
        )
        overlap_partners = sorted(
            {
                other
                for fp in overlapping_key
                for other in mod_by_file[fp].domains
                if other != dom.name
            }
        )

        # Friendly capability summary
        if note_override and note_override.summary:
            cap_summary = note_override.summary
        elif dom.description:
            cap_summary = dom.description
        elif feature_items:
            sample_titles = "; ".join(f.title for f in feature_items[:2])
            cap_summary = sample_titles
        else:
            cap_summary = f"Nhóm xử lý nghiệp vụ {dom.name} ({len(exclusive_key)} thành phần chính)"

        cap_title = note_override.title if note_override and note_override.title else dom.name

        capabilities.append(
            HumanCapabilityNode(
                id=cap_id,
                raw_name=dom.name,
                title=cap_title,
                icon=_pick_domain_icon(dom.name),
                summary=cap_summary,
                feature_count=len(feature_items),
                input_ids=sorted(cap_to_inputs.get(cap_id, set())),
                resource_ids=sorted(cap_to_resources.get(cap_id, set())),
                features=feature_items,
                exclusive_files=exclusive_key,
                overlapping_files=overlapping_key,
                shared_file_count=shared_cnt,
                overlaps_with=overlap_partners,
            )
        )

    # Finalize Column 1 & Column 3 connection lists
    final_inputs: list[HumanInputNode] = []
    for in_id in sorted(inputs_map.keys()):
        node = inputs_map[in_id]
        node.count = input_counts[in_id]
        node.connected_capabilities = sorted(input_to_caps.get(in_id, set()))
        final_inputs.append(node)

    cat_order = {"database": 0, "queue": 1, "cache": 2, "external": 3, "storage": 4}
    final_resources: list[HumanResourceNode] = []
    for rid, rnode in sorted(
        resources_map.items(), key=lambda kv: (cat_order.get(kv[1].category, 9), kv[1].title)
    ):
        rnode.connected_capabilities = sorted(res_to_caps.get(rid, set()))
        final_resources.append(rnode)

    # --- 3. Build Traffic-Light Health Cards (Plain Vietnamese for Non-Tech + Tech detail) ---
    health_cards = _build_health_cards(doc)
    if any(c.level == "danger" for c in health_cards):
        overall_health: Literal["ok", "warning", "danger"] = "danger"
    elif any(c.level == "warning" for c in health_cards):
        overall_health = "warning"
    else:
        overall_health = "ok"

    # --- 4. Technical File Table (only revealed in Dev mode) ---
    files_table: list[HumanFileRow] = []
    for rec in doc.dependency_graph.impact_matrix:
        mod = mod_by_file.get(rec.file_path)
        if mod is None or not mod.is_key_file:
            continue
        files_table.append(
            HumanFileRow(
                file_path=rec.file_path,
                role=SHORT_ROLE_LABELS.get(rec.universal_role, "Helper"),
                domains=rec.domains,
                ownership=rec.domain_ownership.value,
                risk=rec.risk_level.value,
                direct_dependents=len(rec.direct_dependents),
                indirect_dependents=len(rec.indirect_dependents),
                summary=mod.role_summary,
            )
        )

    di_bindings = [
        f"{lk.port_symbol.split('.')[-1]} → {lk.adapter_symbol.split('.')[-1]} ({lk.relation})"
        for lk in doc.dependency_graph.virtual_di_edges
    ]

    # Auto-synthesized executive summary if no custom business notes
    total_feats = sum(c.feature_count for c in capabilities)
    db_count = sum(1 for r in final_resources if r.category == "database")
    ext_count = len(final_resources) - db_count
    default_summary = (
        f"Hệ thống gồm {len(capabilities)} nhóm chức năng với {total_feats} luồng xử lý chính"
        + (f", tương tác với {db_count} bảng dữ liệu" if db_count else "")
        + (f" và {ext_count} dịch vụ/kết nối hỗ trợ." if ext_count else ".")
    )

    arch_label = _ARCH_STYLE_LABELS.get(
        doc.project.architecture_style.value, _ARCH_STYLE_LABELS["unknown"]
    )

    return HumanArchitectureView(
        project_name=doc.project.name,
        project_title=notes.project_title or doc.project.name,
        project_summary=notes.project_summary or default_summary,
        architecture_label=arch_label,
        architecture_style_raw=doc.project.architecture_style.value,
        languages=[lang.value for lang in doc.project.languages],
        frameworks=doc.project.frameworks,
        total_files=doc.project.total_files,
        total_lines=doc.project.total_lines,
        overall_health=overall_health,
        inputs=final_inputs,
        capabilities=capabilities,
        resources=final_resources,
        health_cards=health_cards,
        files_table=files_table,
        di_bindings=di_bindings,
        cycles=doc.dependency_graph.cycles,
    )


def _build_health_cards(doc: ArchitectureDocument) -> list[HumanHealthCard]:
    cards: list[HumanHealthCard] = []

    # 1. Concurrency Hotspots -> Plain risk
    for hs in doc.concurrency_map.hotspots:
        r_clean = hs.resource_name.removeprefix("db:").removeprefix("cache:")
        if not hs.locks_detected:
            cards.append(
                HumanHealthCard(
                    level="danger",
                    badge="Rủi ro cao",
                    title=f"Nguy cơ lệch dữ liệu tại `{r_clean}`",
                    plain_explanation=(
                        f"Có {len(hs.writers)} luồng xử lý cùng ghi vào `{r_clean}` "
                        "nhưng chưa thấy cơ chế khóa bảo vệ. Khi nhiều người dùng thao tác "
                        "cùng lúc có thể xảy ra sai lệch hoặc ghi đè dữ liệu."
                    ),
                    technical_detail=hs.warning,
                )
            )
        else:
            cards.append(
                HumanHealthCard(
                    level="warning",
                    badge="Cần lưu ý",
                    title=f"Dữ liệu `{r_clean}` có nhiều luồng truy cập đồng thời",
                    plain_explanation=(
                        f"Nhiều luồng cùng thao tác trên `{r_clean}` (đã phát hiện khóa "
                        f"`{', '.join(hs.locks_detected)}`). Cần đảm bảo giữ khóa khi sửa logic."
                    ),
                    technical_detail=hs.warning,
                )
            )

    # 2. Circular dependencies
    if doc.dependency_graph.cycles:
        cyc_files = sorted({fp for cyc in doc.dependency_graph.cycles for fp in cyc})
        cards.append(
            HumanHealthCard(
                level="danger",
                badge="Rủi ro cao",
                title=f"Có {len(doc.dependency_graph.cycles)} vòng phụ thuộc chéo giữa các bộ phận",
                plain_explanation=(
                    "Một số thành phần đang gọi vòng lẫn nhau. Khi chỉnh sửa ở một bên rất dễ "
                    "gây lỗi dây chuyền khó lường ở bên còn lại."
                ),
                technical_detail="; ".join(" → ".join(c) for c in doc.dependency_graph.cycles[:3]),
                related_files=cyc_files[:8],
            )
        )

    # 3. Architectural smells (LAYER_BYPASS / GOD_MODULE)
    smelly = [(m.file_path, sm) for m in doc.modules for sm in m.architectural_smells]
    if smelly:
        cards.append(
            HumanHealthCard(
                level="danger",
                badge="Rủi ro cao",
                title=f"Có {len(smelly)} điểm xử lý vượt tầng kiểm soát",
                plain_explanation=(
                    "Một số cổng tiếp nhận đang ghi thẳng vào cơ sở dữ liệu mà bỏ qua lớp "
                    "nghiệp vụ trung gian, khiến việc kiểm soát quy tắc và nâng cấp sau này "
                    "khó hơn."
                ),
                technical_detail="; ".join(f"{fp}: {sm}" for fp, sm in smelly[:3]),
                related_files=[fp for fp, _ in smelly[:6]],
            )
        )

    # 4. Multi-domain overlaps
    multi_overlaps = [
        ov
        for ov in doc.dependency_graph.overlap_matrix
        if ov.ownership == DomainOwnership.MULTI_DOMAIN
    ]
    if multi_overlaps:
        pairs = sorted({" & ".join(ov.domains) for ov in multi_overlaps})
        cards.append(
            HumanHealthCard(
                level="warning",
                badge="Cần lưu ý",
                title=f"Có {len(multi_overlaps)} thành phần dùng chung giữa các nghiệp vụ",
                plain_explanation=(
                    f"Các nhóm ({', '.join(pairs[:3])}) đang chia sẻ chung một số phần xử lý. "
                    "Khi sửa một nghiệp vụ cần kiểm tra chéo để tránh ảnh hưởng nghiệp vụ còn lại."
                ),
                technical_detail=", ".join(ov.file_path for ov in multi_overlaps[:5]),
                related_files=[ov.file_path for ov in multi_overlaps[:8]],
            )
        )

    # 5. Core high-impact hubs
    high_hubs = [r for r in doc.dependency_graph.impact_matrix if r.risk_level == RiskLevel.HIGH]
    if high_hubs:
        cards.append(
            HumanHealthCard(
                level="warning",
                badge="Điểm nhạy cảm",
                title=f"{len(high_hubs)} thành phần nền tảng có sức ảnh hưởng lớn",
                plain_explanation=(
                    "Đây là các thành phần lõi được rất nhiều chức năng khác phụ thuộc vào. "
                    "Bất kỳ thay đổi nào ở đây đều cần kiểm thử rộng toàn hệ thống."
                ),
                technical_detail=", ".join(
                    f"{r.file_path} ({len(r.direct_dependents)} direct)" for r in high_hubs[:4]
                ),
                related_files=[r.file_path for r in high_hubs[:6]],
            )
        )

    # 6. Positive / Healthy baselines
    if not doc.dependency_graph.cycles:
        cards.append(
            HumanHealthCard(
                level="ok",
                badge="Ổn định",
                title="Cấu trúc tách bạch, không có vòng phụ thuộc rối",
                plain_explanation=(
                    "Các bộ phận trong hệ thống liên kết theo một chiều rõ ràng, "
                    "thuận lợi cho việc bảo trì và mở rộng tính năng mới."
                ),
            )
        )
    if not doc.concurrency_map.hotspots:
        cards.append(
            HumanHealthCard(
                level="ok",
                badge="Ổn định",
                title="Chưa phát hiện xung đột ghi dữ liệu đồng thời",
                plain_explanation=(
                    "Không có bảng dữ liệu nào bị nhiều luồng chạy song song "
                    "tranh chấp ghi thiếu kiểm soát."
                ),
            )
        )

    return cards
