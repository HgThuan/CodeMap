"""FastMCP stdio server adapter (strictly zero non-JSON-RPC output on stdout).

Exposes 5 token-efficient architectural intelligence tools for Claude Code,
Antigravity, and Cursor over MCP `stdio`:
- `get_system_overview()`
- `get_domain_tree(domain=None)`
- `get_file_impact(file_path)`
- `get_execution_flows(entry_point=None, include_async=True)`
- `get_feature_slice(entry_point_or_keyword)`
"""

from __future__ import annotations

from pathlib import Path

from mcp.server.fastmcp import FastMCP

from arch_lens.config import ArchLensConfig, load_config
from arch_lens.core.graph import extract_feature_slice
from arch_lens.core.models import (
    ArchitectureDocument,
    DomainOwnership,
    ExecutionFlow,
    FlowType,
    ModuleInfo,
    ResolutionStatus,
    RiskLevel,
)
from arch_lens.core.pipeline import AnalysisPipeline
from arch_lens.generators.domain_tree import render_domain_tree
from arch_lens.generators.flows_and_deps import format_linear_flow_path
from arch_lens.generators.system_map import render_system_map
from arch_lens.logging_config import configure_stderr_logging

_SERVER_INSTRUCTIONS = (
    "Zero-token static architecture intelligence server powered by arch-lens. "
    "Call `get_system_overview` first to understand the codebase topology, "
    "`get_feature_slice` or `get_domain_tree` to locate business files, "
    "`get_execution_flows` to trace sync/async call paths, and "
    "`get_file_impact` before modifying any shared or high-risk file."
)


def _load_fresh_context(project_root: Path) -> tuple[ArchLensConfig, ArchitectureDocument]:
    resolved_root = project_root.resolve()
    cfg = load_config(resolved_root)
    pipeline = AnalysisPipeline(resolved_root, config=cfg)
    doc = pipeline.load_or_sync(auto_refresh_stale=True)
    return cfg, doc


def _normalize_query_path(project_root: Path, raw_path: str) -> tuple[str | None, str | None]:
    """Normalize input file path and block path traversal outside `project_root`."""
    cleaned = raw_path.strip().strip("\"'").replace("\\", "/")
    if not cleaned:
        return None, "Empty `file_path` provided."

    root_resolved = project_root.resolve()
    candidate = Path(cleaned)

    if candidate.is_absolute():
        try:
            rel = candidate.resolve().relative_to(root_resolved)
            return rel.as_posix(), None
        except ValueError:
            return None, f"Path '{raw_path}' is outside workspace root '{root_resolved.name}'."

    if ".." in cleaned.split("/"):
        joined = (root_resolved / cleaned).resolve()
        if not joined.is_relative_to(root_resolved):
            return None, f"Path traversal blocked: '{raw_path}' escapes workspace root."
        return joined.relative_to(root_resolved).as_posix(), None

    return cleaned.lstrip("./"), None


def _resolve_module(
    doc: ArchitectureDocument, project_root: Path, raw_path: str
) -> tuple[ModuleInfo | None, list[str], str | None]:
    """Resolve exact, suffix, or fuzzy module path safely within `project_root`."""
    norm_path, err = _normalize_query_path(project_root, raw_path)
    if err is not None or norm_path is None:
        return None, [], err

    mod_by_path = {m.file_path: m for m in doc.modules}
    if norm_path in mod_by_path:
        return mod_by_path[norm_path], [], None

    lower_needle = norm_path.lower()
    exact_ci = [m for m in doc.modules if m.file_path.lower() == lower_needle]
    if len(exact_ci) == 1:
        return exact_ci[0], [], None

    suffix_matches = [m for m in doc.modules if m.file_path.lower().endswith(f"/{lower_needle}")]
    if len(suffix_matches) == 1:
        return suffix_matches[0], [], None
    if len(suffix_matches) > 1:
        return None, sorted(m.file_path for m in suffix_matches), None

    substring_matches = [m for m in doc.modules if lower_needle in m.file_path.lower()]
    if len(substring_matches) == 1:
        return substring_matches[0], [], None
    return None, sorted(m.file_path for m in substring_matches[:10]), None


def _risk_badge(risk: RiskLevel) -> str:
    if risk == RiskLevel.HIGH:
        return "🔴 HIGH"
    if risk == RiskLevel.MEDIUM:
        return "🟡 MEDIUM"
    return "🟢 LOW"


def tool_get_system_overview(project_root: Path) -> str:
    """Render system overview + critical guardrail counts."""
    cfg, doc = _load_fresh_context(project_root)
    overview_md = render_system_map(doc, cfg).rstrip()

    high_risk = [
        r.file_path for r in doc.dependency_graph.impact_matrix if r.risk_level == RiskLevel.HIGH
    ]
    multi_dom = [
        m.file_path for m in doc.modules if m.domain_ownership == DomainOwnership.MULTI_DOMAIN
    ]

    footer: list[str] = [
        "",
        "## 4. Quick Risk Snapshot",
        "",
        f"- **HIGH-Risk Files:** {len(high_risk)}"
        + (f" (top: {', '.join(f'`{p}`' for p in high_risk[:5])})" if high_risk else ""),
        f"- **Multi-Domain Overlap Files (`⚠️`):** {len(multi_dom)}",
        f"- **Circular Dependency Cycles:** {len(doc.dependency_graph.cycles)}",
        f"- **Concurrency Hotspots:** {len(doc.concurrency_map.hotspots)}",
    ]
    return overview_md + "\n" + "\n".join(footer) + "\n"


def tool_get_domain_tree(project_root: Path, domain: str | None = None) -> str:
    """Render two-dimensional Domain Catalog + Annotated Physical Tree."""
    cfg, doc = _load_fresh_context(project_root)
    if domain:
        needle = domain.strip().lower()
        has_match = any(needle in d.name.lower() for d in doc.domains)
        if not has_match:
            available = ", ".join(f"`{d.name}`" for d in doc.domains) or "None"
            return (
                f"No domain matching `{domain}` found.\n"
                f"Available domains in `{doc.project.name}`: {available}\n"
            )
    return render_domain_tree(doc, cfg, domain_filter=domain)


def tool_get_file_impact(project_root: Path, file_path: str) -> str:
    """Render full blast-radius, DI bindings, flows, and smells for a target file."""
    _, doc = _load_fresh_context(project_root)
    mod, candidates, err = _resolve_module(doc, project_root, file_path)
    if err is not None:
        return f"Error: {err}"
    if mod is None:
        if candidates:
            cand_list = "\n".join(f"- `{c}`" for c in candidates)
            return (
                f"Ambiguous or partial `file_path` `{file_path}`. "
                f"Did you mean one of:\n{cand_list}\n"
            )
        return f"File `{file_path}` was not found in scanned modules of `{doc.project.name}`."

    impact = next(
        (r for r in doc.dependency_graph.impact_matrix if r.file_path == mod.file_path),
        None,
    )
    dom_label = (
        f"⚠️ MULTI_DOMAIN ({', '.join(mod.domains)})"
        if mod.domain_ownership == DomainOwnership.MULTI_DOMAIN
        else (", ".join(mod.domains) if mod.domains else mod.domain_ownership.value)
    )

    lines: list[str] = [
        f"# File Impact Report — `{mod.file_path}`",
        "",
        f"- **Module:** `{mod.module_name}` ({mod.line_count} lines)",
        f"- **Primary Universal Role:** `[{mod.universal_role.value}]`",
    ]
    if mod.secondary_roles:
        sec = ", ".join(f"`[{r.value}]`" for r in mod.secondary_roles)
        lines.append(f"- **Secondary Roles:** {sec}")
    lines.append(f"- **Domain Ownership:** `{dom_label}` (*{mod.domain_source}*)")
    if mod.role_summary:
        lines.append(f"- **Role Summary:** {mod.role_summary}")

    if impact is not None:
        lines.extend(
            [
                f"- **Blast Radius Risk:** {_risk_badge(impact.risk_level)} ({impact.rationale})",
                f"- **Centrality Score:** `{impact.centrality_score}` | "
                f"**In Cycle:** `{impact.in_cycle}`",
                "",
                f"## Direct Dependents ({len(impact.direct_dependents)})",
            ]
        )
        if impact.direct_dependents:
            lines.extend(f"- `{p}`" for p in impact.direct_dependents)
        else:
            lines.append("- _None (no internal files directly import this module)_")

        lines.extend(
            ["", f"## Indirect / Transitive Dependents ({len(impact.indirect_dependents)})"]
        )
        if impact.indirect_dependents:
            lines.extend(f"- `{p}`" for p in impact.indirect_dependents[:25])
            if len(impact.indirect_dependents) > 25:
                lines.append(f"- _(+{len(impact.indirect_dependents) - 25} more)_")
        else:
            lines.append("- _None_")

        lines.extend(["", f"## Direct Internal Dependencies ({len(impact.direct_dependencies)})"])
        if impact.direct_dependencies:
            lines.extend(f"- `{p}`" for p in impact.direct_dependencies)
        else:
            lines.append("- _None (leaf module)_")

    di_links = [
        lk
        for lk in doc.dependency_graph.virtual_di_edges
        if lk.port_file == mod.file_path or lk.adapter_file == mod.file_path
    ]
    if di_links:
        lines.extend(["", "## Dependency Inversion (`IMPLEMENTED_BY`) Bindings"])
        for lk in di_links:
            lines.append(
                f"- `{lk.port_symbol}` (`{lk.port_file}`) "
                f"--[IMPLEMENTED_BY ({lk.relation})]--> "
                f"`{lk.adapter_symbol}` (`{lk.adapter_file}`)"
            )

    touching_flows = [fl for fl in doc.execution_flows if mod.file_path in fl.touched_files]
    if touching_flows:
        lines.extend(["", f"## Touching Execution Flows ({len(touching_flows)})"])
        for fl in touching_flows[:15]:
            lines.append(f"- `{fl.entry_point_id}` — {fl.name} (`{fl.flow_type.value}`)")

    if mod.architectural_smells:
        lines.extend(["", "## Architectural Smells"])
        for sm in mod.architectural_smells:
            lines.append(f"- ⚠️ {sm}")

    pub_symbols = [s for s in mod.symbols if s.is_public and s.kind in {"class", "function"}]
    if pub_symbols:
        lines.extend(["", "## Public Symbols"])
        for sym in pub_symbols[:20]:
            ret = f" -> {sym.return_type}" if sym.return_type else ""
            params = ", ".join(sym.parameters[:5])
            sig_str = f"({params}){ret}" if sym.kind == "function" else ""
            lines.append(f"- `{sym.kind}` `{sym.name}{sig_str}` (L{sym.line_start})")

    return "\n".join(lines) + "\n"


def tool_get_execution_flows(
    project_root: Path,
    entry_point: str | None = None,
    include_async: bool = True,
) -> str:
    """Render detailed execution call traces and related async/concurrency channels."""
    _, doc = _load_fresh_context(project_root)

    flows: list[ExecutionFlow] = list(doc.execution_flows)
    if not include_async:
        flows = [f for f in flows if f.flow_type == FlowType.SYNC]

    if entry_point:
        needle = entry_point.strip().lower()
        flows = [
            f
            for f in flows
            if needle in f.entry_point_id.lower()
            or needle in f.name.lower()
            or (f.domain and needle in f.domain.lower())
            or needle in f.entry_file.lower()
            or needle in f.entry_symbol.lower()
        ]

    if not flows:
        all_ep_ids = ", ".join(f"`{f.entry_point_id}`" for f in doc.execution_flows[:20]) or "None"
        return (
            f"No execution flows matched `entry_point={entry_point!r}` "
            f"(include_async={include_async}).\n"
            f"Available entry points: {all_ep_ids}\n"
        )

    lines: list[str] = [
        f"# Execution Flows ({len(flows)} matched)",
        "",
    ]

    matched_flow_ids = {f.id for f in flows}
    for fl in flows:
        dom_tag = f" | Domain: `{fl.domain}`" if fl.domain else ""
        lines.extend(
            [
                f"## {fl.name} (`{fl.flow_type.value}`{dom_tag})",
                f"- **Path:** {format_linear_flow_path(fl)}",
                f"- **Entry Point:** `{fl.entry_point_id}` (`{fl.entry_file}`)",
                f"- **Touched Files ({len(fl.touched_files)}):** "
                + (", ".join(f"`{p}`" for p in fl.touched_files) or "—"),
            ]
        )
        if fl.touched_resources:
            res_list = ", ".join(f"`{r}`" for r in fl.touched_resources)
            lines.append(f"- **Touched Resources:** {res_list}")
        lines.append("")

        if not fl.steps:
            lines.append("_Leaf handler (no downstream internal calls)._")
        else:
            lines.append("### Call Trace")
            for st in fl.steps:
                indent = "  " * max(st.depth - 1, 0)
                if st.resolution_status == ResolutionStatus.DYNAMIC_UNRESOLVED:
                    tag = " ⚠️ [DYNAMIC / UNRESOLVED]"
                    loc = st.caller_file
                elif st.via_di_edge:
                    tag = " 🔌 [IMPLEMENTED_BY]"
                    loc = st.callee_file or st.caller_file
                else:
                    tag = ""
                    loc = st.callee_file or st.caller_file
                async_flag = " ⚡async" if st.is_async_boundary else ""
                callee_short = ".".join(st.callee.split(".")[-2:])
                lines.append(
                    f"{indent}- `{st.caller.split('.')[-1]}` → "
                    f"`{callee_short}` (`{loc}`){tag}{async_flag}"
                )
        lines.append("")

    if include_async:
        cmap = doc.concurrency_map
        if cmap.channel_links:
            lines.append("## Event & Task Channels (`Producer → Topic/Queue → Consumer`)")
            for link in cmap.channel_links:
                prods = ", ".join(f"`{p}`" for p in link.producers) or "_external_"
                cons = ", ".join(f"`{c}`" for c in link.consumers) or "_external_"
                lines.append(f"- **`{link.channel_name}`**: {prods} → {cons}")
            lines.append("")

        rel_hotspots = [
            hs
            for hs in cmap.hotspots
            if not entry_point or (matched_flow_ids & set(hs.accessing_flows))
        ]
        if rel_hotspots:
            lines.append("## Related Concurrency Hotspots")
            for hs in rel_hotspots:
                lines.append(f"- {_risk_badge(hs.risk_level)} `{hs.resource_name}`: {hs.warning}")
            lines.append("")

    return "\n".join(lines).rstrip() + "\n"


def tool_get_feature_slice(project_root: Path, entry_point_or_keyword: str) -> str:
    """Extract a complete vertical business slice regardless of folder layout."""
    _, doc = _load_fresh_context(project_root)
    fslice = extract_feature_slice(doc, entry_point_or_keyword)

    if not fslice.exclusive_files and not fslice.shared_or_overlapping_files:
        available_doms = ", ".join(f"`{d.name}`" for d in doc.domains) or "None"
        available_eps = (
            ", ".join(f"`{f.entry_point_id}`" for f in doc.execution_flows[:15]) or "None"
        )
        return (
            f"No feature slice matched `{entry_point_or_keyword}`.\n"
            f"- Available Domains: {available_doms}\n"
            f"- Available Entry Points: {available_eps}\n"
        )

    mod_by_file = {m.file_path: m for m in doc.modules}
    impact_by_file = {r.file_path: r for r in doc.dependency_graph.impact_matrix}

    lines: list[str] = [
        f"# Vertical Feature Slice — `{entry_point_or_keyword}`",
        "",
        "- **Inferred Domains:** "
        + (", ".join(f"`{d}`" for d in fslice.inferred_domains) or "_keyword match_"),
        "- **Matched Entry Points:** "
        + (", ".join(f"`{ep.id}`" for ep in fslice.matched_entry_points) or "_none_"),
        "",
        f"## 1. Exclusive Feature Files ({len(fslice.exclusive_files)})",
        "_Safe to evolve within this feature's scope:_",
    ]

    if not fslice.exclusive_files:
        lines.append("- _None (all files in this slice are shared across multiple entry points)_")
    else:
        for fp in fslice.exclusive_files:
            mod = mod_by_file.get(fp)
            role = f"[{mod.universal_role.value}]" if mod else ""
            summary = f" — {mod.role_summary}" if mod and mod.role_summary else ""
            lines.append(f"- `{fp}` `{role}`{summary}")

    shared_cnt = len(fslice.shared_or_overlapping_files)
    lines.extend(
        [
            "",
            f"## 2. Shared & Multi-Domain Overlapping Files ({shared_cnt})",
            "_⚠️ Modifying these files impacts other domains/features — verify blast radius:_",
        ]
    )
    if not fslice.shared_or_overlapping_files:
        lines.append("- _None_")
    else:
        for fp in fslice.shared_or_overlapping_files:
            mod = mod_by_file.get(fp)
            imp = impact_by_file.get(fp)
            own = (
                f"⚠️ MULTI-DOMAIN ({', '.join(mod.domains)})"
                if mod and mod.domain_ownership == DomainOwnership.MULTI_DOMAIN
                else "SHARED"
            )
            role = f"[{mod.universal_role.value}]" if mod else ""
            risk = f" | {_risk_badge(imp.risk_level)}" if imp else ""
            lines.append(f"- `{fp}` `{own}` `{role}`{risk}")

    if fslice.di_bindings:
        lines.extend(["", "## 3. Active Port → Adapter DI Bindings"])
        for lk in fslice.di_bindings:
            lines.append(
                f"- `{lk.port_symbol.split('.')[-1]}` (`{lk.port_file}`) "
                f"→ `{lk.adapter_symbol.split('.')[-1]}` (`{lk.adapter_file}`)"
            )

    if fslice.flows:
        lines.extend(["", "## 4. Slice Execution Flows"])
        for fl in fslice.flows:
            lines.append(
                f"- `{fl.entry_point_id}` ({fl.name}): {len(fl.steps)} traced call step(s) "
                f"across {len(fl.touched_files)} file(s)"
            )

    if fslice.related_hotspots:
        lines.extend(["", "## 5. Concurrency Hotspots in Slice"])
        for hs in fslice.related_hotspots:
            lines.append(f"- {_risk_badge(hs.risk_level)} `{hs.resource_name}`: {hs.warning}")

    return "\n".join(lines) + "\n"


def create_mcp_server(project_root: Path) -> FastMCP:
    """Create and configure the `arch-lens` FastMCP server with 5 architectural tools."""
    configure_stderr_logging()
    resolved_root = project_root.resolve()
    server = FastMCP("arch-lens", instructions=_SERVER_INSTRUCTIONS)

    @server.tool()
    def get_system_overview() -> str:
        """Get architecture style, tech stack, entry points, Mermaid system map, and risk counts."""
        return tool_get_system_overview(resolved_root)

    @server.tool()
    def get_domain_tree(domain: str | None = None) -> str:
        """Get Business Domain Catalog (Core vs Shared files) and Annotated Physical Tree."""
        return tool_get_domain_tree(resolved_root, domain=domain)

    @server.tool()
    def get_file_impact(file_path: str) -> str:
        """Analyze blast radius (dependents, risk, DI bindings, flows, smells) before editing."""
        return tool_get_file_impact(resolved_root, file_path=file_path)

    @server.tool()
    def get_execution_flows(
        entry_point: str | None = None,
        include_async: bool = True,
    ) -> str:
        """Trace sync call sequences ([VERIFIED], [IMPLEMENTED_BY], [DYNAMIC]) and async workers."""
        return tool_get_execution_flows(
            resolved_root,
            entry_point=entry_point,
            include_async=include_async,
        )

    @server.tool()
    def get_feature_slice(entry_point_or_keyword: str) -> str:
        """Extract a vertical feature slice (exclusive & shared files, DI, flows, hotspots)."""
        return tool_get_feature_slice(resolved_root, entry_point_or_keyword=entry_point_or_keyword)

    return server


def run_stdio_server(project_root: Path) -> None:
    """Run the FastMCP server over `stdio` transport (stdout strictly reserved for JSON-RPC)."""
    configure_stderr_logging()
    server = create_mcp_server(project_root.resolve())
    server.run(transport="stdio")
