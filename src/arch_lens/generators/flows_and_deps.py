"""Generator for `.ai-context/03-flows-and-deps.md`."""

from __future__ import annotations

import re

from arch_lens.config import ArchLensConfig
from arch_lens.core.models import (
    ArchitectureDocument,
    DomainOwnership,
    ExecutionFlow,
    FlowType,
    ResolutionStatus,
    RiskLevel,
)


def _mermaid_node_id(prefix: str, raw: str) -> str:
    return f"{prefix}_{re.sub(r'[^a-zA-Z0-9_]', '_', raw)}"


def _clean_seq_msg(text: str) -> str:
    return text.replace(";", ",").replace("#", "").replace("\n", " ").strip()


def _short_file_label(file_path: str) -> str:
    parts = [p for p in file_path.split("/") if p != "src"]
    if len(parts) >= 2:
        return "/".join(parts[-2:])
    return file_path


def _short_symbol_call(qname: str) -> str:
    parts = qname.split(".")
    if len(parts) >= 2 and parts[-2][:1].isupper():
        return f"{parts[-2]}.{parts[-1]}()"
    return f"{parts[-1]}()"


def _risk_badge(risk: RiskLevel) -> str:
    if risk == RiskLevel.HIGH:
        return "🔴 HIGH"
    if risk == RiskLevel.MEDIUM:
        return "🟡 MEDIUM"
    return "🟢 LOW"


def render_flows_and_deps(doc: ArchitectureDocument, config: ArchLensConfig) -> str:
    """Render `03-flows-and-deps.md` covering Sync Flows, Async/Concurrency, and Impact/Overlap."""
    lines: list[str] = [
        "# 03. Execution Flows, Concurrency & Impact Matrix",
        "",
        "## 1. Synchronous Execution Flows",
        "",
    ]

    sync_flows = [f for f in doc.execution_flows if f.flow_type == FlowType.SYNC]
    if not sync_flows:
        lines.append("_No synchronous entry point flows detected._")
    else:
        shown_flows = sync_flows[: config.output.max_flows_in_diagram]
        for fl in shown_flows:
            lines.extend(_render_single_sync_flow(fl))
        if len(sync_flows) > len(shown_flows):
            rem = len(sync_flows) - len(shown_flows)
            lines.append(
                f"_({rem} additional synchronous flow(s) available in `architecture.json` "
                f"and via MCP `get_execution_flows`.)_"
            )
            lines.append("")

    # Section 2: Concurrent & Async Flows
    lines.extend(["## 2. Concurrent & Async Flows", ""])
    cmap = doc.concurrency_map
    async_flows = [f for f in doc.execution_flows if f.flow_type != FlowType.SYNC]

    if (
        not async_flows
        and not cmap.background_workers
        and not cmap.thread_and_async_spawns
        and not cmap.channel_links
        and not cmap.locks
    ):
        lines.append("_No background workers, async brokers, or thread pools detected._")
        lines.append("")
    else:
        if cmap.background_workers:
            lines.append("### Background Workers & Scheduled Jobs")
            lines.append("")
            for wk in cmap.background_workers:
                lines.append(
                    f"- `{wk.kind.value}` in `{wk.file_path}:{wk.line}` — "
                    f"`{wk.symbol}` ({wk.detail or wk.library or 'worker'})"
                )
            lines.append("")

        if cmap.thread_and_async_spawns:
            lines.append("### Threading & Async Parallel Spawns")
            lines.append("")
            for sp in cmap.thread_and_async_spawns:
                lines.append(
                    f"- `{sp.kind.value}` in `{sp.file_path}:{sp.line}` — "
                    f"`{sp.symbol}` → `{sp.detail or sp.target_callable or 'spawn'}`"
                )
            lines.append("")

        if cmap.locks:
            lines.append("### Synchronization Primitives & Locks")
            lines.append("")
            for lk in cmap.locks:
                lines.append(
                    f"- `LOCK` `{lk.lock_name or 'unnamed'}` in `{lk.file_path}:{lk.line}` "
                    f"(`{lk.detail or lk.library or 'lock'}`)"
                )
            lines.append("")

        if cmap.channel_links:
            lines.extend(
                [
                    "### Producer → Topic / Queue → Consumer Topology",
                    "",
                    "```mermaid",
                    "flowchart LR",
                ]
            )
            for idx, link in enumerate(cmap.channel_links[:20]):
                ch_id = _mermaid_node_id(f"CH{idx}", link.channel_name)
                broker_lbl = f" ({link.broker_or_library})" if link.broker_or_library else ""
                ch_label = link.channel_name.replace('"', "'") + broker_lbl
                lines.append(f'    {ch_id}[["Queue/Topic: {ch_label}"]]')
                for p_idx, prod in enumerate(link.producers[:6]):
                    pid = _mermaid_node_id(f"P{idx}_{p_idx}", prod)
                    p_short = prod.split(".")[-1]
                    lines.append(f'    {pid}["{p_short}"] -->|"publish"| {ch_id}')
                for c_idx, cons in enumerate(link.consumers[:6]):
                    cid = _mermaid_node_id(f"C{idx}_{c_idx}", cons)
                    c_short = cons.split(".")[-1]
                    lines.append(f'    {ch_id} -->|"consume"| {cid}["{c_short}"]')
            lines.extend(["```", ""])

    lines.append("### Concurrency Hotspots (Shared Resource Contention)")
    lines.append("")
    if not cmap.hotspots:
        lines.append("✅ _No high-contention shared resource race hotspots detected._")
        lines.append("")
    else:
        lines.extend(
            [
                "| Resource | Type | Risk | Writers | Readers | Locks | Warning |",
                "| :--- | :--- | :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for hs in cmap.hotspots:
            writers_str = ", ".join(f"`{w.split('.')[-1]}`" for w in hs.writers[:3]) or "—"
            readers_str = ", ".join(f"`{r.split('.')[-1]}`" for r in hs.readers[:3]) or "—"
            locks_str = ", ".join(f"`{lk}`" for lk in hs.locks_detected) or "⚠️ None"
            lines.append(
                f"| `{hs.resource_name}` | `{hs.resource_type}` | {_risk_badge(hs.risk_level)} | "
                f"{writers_str} | {readers_str} | {locks_str} | {hs.warning} |"
            )
        lines.append("")

    # Section 3: Cross-Domain Overlap & Impact Matrix
    lines.extend(["## 3. Cross-Domain Overlap & Impact Matrix", ""])
    dgraph = doc.dependency_graph

    lines.append("### Cross-Domain Overlap Matrix")
    lines.append("")
    if not dgraph.overlap_matrix:
        lines.append("_No multi-domain overlapping files detected._")
        lines.append("")
    else:
        lines.extend(
            [
                "| File | Ownership | Universal Role | Touching Domains | Risk |",
                "| :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for ov in dgraph.overlap_matrix[: config.output.max_impact_rows]:
            own_lbl = (
                "⚠️ `MULTI_DOMAIN`" if ov.ownership == DomainOwnership.MULTI_DOMAIN else "`SHARED`"
            )
            doms = ", ".join(f"`{d}`" for d in ov.domains)
            lines.append(
                f"| `{ov.file_path}` | {own_lbl} | `[{ov.universal_role.value}]` | "
                f"{doms} | {_risk_badge(ov.risk_level)} |"
            )
        lines.append("")

    lines.append("### Circular Dependencies (`simple_cycles`)")
    lines.append("")
    if not dgraph.cycles:
        lines.append("✅ _No circular module dependencies detected._")
        lines.append("")
    else:
        for cyc in dgraph.cycles[:15]:
            chain = " → ".join(f"`{node}`" for node in [*cyc, cyc[0]])
            lines.append(f"- ⚠️ Cycle: {chain}")
        lines.append("")

    lines.append("### File Impact Matrix")
    lines.append("")
    if not dgraph.impact_matrix:
        lines.append("_No module dependencies recorded._")
        lines.append("")
    else:
        max_rows = config.output.max_impact_rows
        shown_impact = dgraph.impact_matrix[:max_rows]
        lines.extend(
            [
                "| File | Universal Role | Domains | Risk "
                "| Dependents (Direct / Indirect) | Rationale |",
                "| :--- | :--- | :--- | :--- | :---: | :--- |",
            ]
        )
        for rec in shown_impact:
            dom_str = ", ".join(rec.domains) if rec.domains else "UNASSIGNED"
            if rec.domain_ownership == DomainOwnership.MULTI_DOMAIN:
                dom_str = f"⚠️ {dom_str}"
            dep_counts = f"**{len(rec.direct_dependents)}** / {len(rec.indirect_dependents)}"
            lines.append(
                f"| `{rec.file_path}` | `[{rec.universal_role.value}]` | `{dom_str}` | "
                f"{_risk_badge(rec.risk_level)} | {dep_counts} | {rec.rationale} |"
            )
        if len(dgraph.impact_matrix) > len(shown_impact):
            lines.append("")
            lines.append(
                f"_Showing top {len(shown_impact)} of {len(dgraph.impact_matrix)} files by risk. "
                "Query `get_file_impact(file_path)` or `.ai-context/architecture.json` "
                "for full records._"
            )
        lines.append("")

    if dgraph.edges:
        lines.extend(
            [
                "### Core Module Dependency Graph",
                "",
                "```mermaid",
                "flowchart LR",
            ]
        )
        for edge in dgraph.edges[:30]:
            sid = _mermaid_node_id("M", edge.source)
            tid = _mermaid_node_id("M", edge.target)
            s_lbl = _short_file_label(edge.source)
            t_lbl = _short_file_label(edge.target)
            lines.append(f'    {sid}["{s_lbl}"] --> {tid}["{t_lbl}"]')
        lines.extend(["```", ""])

    return "\n".join(lines)


def _render_single_sync_flow(flow: ExecutionFlow) -> list[str]:
    dom_tag = f" (`[{flow.domain}]`)" if flow.domain else ""
    out: list[str] = [
        f"### Flow: {flow.name}{dom_tag}",
        f"- **Entry Point:** `{flow.entry_point_id}` (`{flow.entry_file}`)",
        f"- **Touched Files ({len(flow.touched_files)}):** "
        + ", ".join(f"`{_short_file_label(f)}`" for f in flow.touched_files[:8])
        + (" ..." if len(flow.touched_files) > 8 else ""),
    ]
    if flow.has_unresolved_hops:
        out.append("- **Resolution Note:** ⚠️ Contains `[DYNAMIC / UNRESOLVED]` call hop(s).")

    out.append("")
    if not flow.steps:
        out.append("_Single-handler leaf entry point (no downstream internal calls)._")
        out.append("")
        return out

    participants: dict[str, str] = {}

    def get_pid(file_key: str, display: str) -> str:
        if file_key not in participants:
            pid = f"P{len(participants)}"
            participants[file_key] = f"participant {pid} as {display}"
        decl = participants[file_key]
        return decl.split()[1]

    seq_edges: list[str] = []
    get_pid(flow.entry_file, _short_file_label(flow.entry_file))

    boundary_steps = [
        s
        for s in flow.steps
        if s.caller_file != s.callee_file
        or s.via_di_edge
        or s.resolution_status == ResolutionStatus.DYNAMIC_UNRESOLVED
    ]
    diagram_steps = boundary_steps[:18] if len(boundary_steps) >= 3 else flow.steps[:18]

    for step in diagram_steps:
        src_pid = get_pid(step.caller_file, _short_file_label(step.caller_file))
        if step.resolution_status == ResolutionStatus.DYNAMIC_UNRESOLVED:
            dyn_pid = get_pid("__DYNAMIC__", "Dynamic_DI_Target")
            msg = _clean_seq_msg(f"{step.callee}() [DYNAMIC / UNRESOLVED]")
            seq_edges.append(f"    {src_pid}-->>{dyn_pid}: {msg}")
        else:
            dst_file = step.callee_file or step.caller_file
            dst_pid = get_pid(dst_file, _short_file_label(dst_file))
            tag = "[IMPLEMENTED_BY]" if step.via_di_edge else "[VERIFIED]"
            arrow = "-->>" if step.via_di_edge else "->>"
            msg = _clean_seq_msg(f"{_short_symbol_call(step.callee)} {tag}")
            seq_edges.append(f"    {src_pid}{arrow}{dst_pid}: {msg}")

    out.append("```mermaid")
    out.append("sequenceDiagram")
    for decl in participants.values():
        out.append(f"    {decl}")
    out.extend(seq_edges)
    out.append("```")
    out.append("")
    return out
