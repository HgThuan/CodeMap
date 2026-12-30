"""Generator for `.ai-context/03-flows-and-deps.md` (Clean linear paths + concise diagrams)."""

from __future__ import annotations

import re

from arch_lens.config import ArchLensConfig
from arch_lens.core.models import (
    ArchitectureDocument,
    DomainOwnership,
    ExecutionFlow,
    FlowStep,
    FlowType,
    ResolutionStatus,
    RiskLevel,
)
from arch_lens.generators.system_map import SHORT_ROLE_LABELS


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


def format_linear_flow_path(flow: ExecutionFlow) -> str:
    """Build a crisp 1-line human-readable execution path (`Entry -> Step 1 -> Step 2`)."""
    entry_label = flow.entry_symbol.split(".")[-1]
    chain: list[str] = [f"`{entry_label}`"]
    seen_labels: set[str] = {entry_label}

    boundary_steps = _select_key_steps(flow, limit=8)
    for st in boundary_steps:
        if st.resolution_status == ResolutionStatus.DYNAMIC_UNRESOLVED:
            lbl = f"`{st.callee}()` *(⚠️ dynamic)*"
            key = f"dyn:{st.callee}"
        else:
            short = _short_symbol_call(st.callee).removesuffix("()")
            lbl = f"`{short}` *(DI)*" if st.via_di_edge else f"`{short}`"
            key = short
        if key not in seen_labels:
            seen_labels.add(key)
            chain.append(lbl)

    for res in flow.touched_resources[:3]:
        chain.append(f"`{res}`")

    return " → ".join(chain)


def _select_key_steps(flow: ExecutionFlow, limit: int = 14) -> list[FlowStep]:
    boundary_steps = [
        s
        for s in flow.steps
        if s.caller_file != s.callee_file
        or s.via_di_edge
        or s.resolution_status == ResolutionStatus.DYNAMIC_UNRESOLVED
    ]
    candidates = boundary_steps if len(boundary_steps) >= 2 else flow.steps

    deduped: list[FlowStep] = []
    seen: set[tuple[str, str, str]] = set()
    for st in candidates:
        sig_key = (
            st.caller_file,
            st.callee_file or "__DYNAMIC__",
            _short_symbol_call(st.callee),
        )
        if sig_key in seen:
            continue
        seen.add(sig_key)
        deduped.append(st)
        if len(deduped) >= limit:
            break
    return deduped


def render_flows_and_deps(doc: ArchitectureDocument, config: ArchLensConfig) -> str:
    """Render readable `03-flows-and-deps.md` with 1-line flow summaries + de-noised diagrams."""
    lines: list[str] = [
        "# 03. Execution Flows, Concurrency & Impact Matrix",
        "",
        "## 1. Synchronous Execution Flows",
        "",
        "> **Diagram Legend:** Solid arrow (`->>`) = verified AST call · "
        "Dotted arrow (`-->>`) = DI interface dispatch (`[IMPLEMENTED_BY]`) "
        "or unresolved dynamic call (`⚠️ [DYNAMIC / UNRESOLVED]`).",
        "",
    ]

    sync_flows = [f for f in doc.execution_flows if f.flow_type == FlowType.SYNC]
    if not sync_flows:
        lines.append("_No synchronous entry point flows detected._")
        lines.append("")
    else:
        shown_flows = sync_flows[: config.output.max_flows_in_diagram]
        # Quick 1-line overview table of all flows first
        lines.append("### Flow Summary (Read in 10 Seconds)")
        lines.append("")
        for fl in shown_flows:
            dom = f" `[{fl.domain}]`" if fl.domain else ""
            lines.append(f"- **{fl.name}**{dom}: {format_linear_flow_path(fl)}")
        lines.append("")

        # Detailed Mermaid diagrams only for substantive multi-step flows
        substantive = [fl for fl in shown_flows if len(_select_key_steps(fl)) >= 2]
        if not substantive:
            substantive = [fl for fl in shown_flows if fl.steps]

        for fl in substantive[:6]:
            lines.extend(_render_single_sync_flow(fl))

        if len(sync_flows) > len(shown_flows):
            rem = len(sync_flows) - len(shown_flows)
            lines.append(f"_({rem} additional flow(s) available via MCP `get_execution_flows`.)_")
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
        if async_flows:
            lines.append("### Async / Scheduled Entry Flows")
            lines.append("")
            for fl in async_flows[:10]:
                lines.append(f"- **{fl.name}**: {format_linear_flow_path(fl)}")
            lines.append("")

        if cmap.background_workers:
            lines.append("### Background Workers & Scheduled Jobs")
            lines.append("")
            for wk in cmap.background_workers:
                lines.append(
                    f"- `{wk.kind.value}` `{wk.symbol.split('.')[-1]}` "
                    f"(`{wk.file_path}:{wk.line}`) — {wk.detail or wk.library or 'worker'}"
                )
            lines.append("")

        if cmap.thread_and_async_spawns:
            lines.append("### Threading & Async Spawns")
            lines.append("")
            for sp in cmap.thread_and_async_spawns:
                lines.append(
                    f"- `{sp.kind.value}` in `{sp.file_path}:{sp.line}` → "
                    f"`{sp.detail or sp.target_callable or 'spawn'}`"
                )
            lines.append("")

        if cmap.locks:
            lines.append("### Synchronization Locks")
            lines.append("")
            for lk in cmap.locks:
                lines.append(f"- `LOCK` `{lk.lock_name or 'unnamed'}` (`{lk.file_path}:{lk.line}`)")
            lines.append("")

        if cmap.channel_links:
            lines.extend(
                [
                    "### Event & Task Channels (`Producer → Queue/Topic → Consumer`)",
                    "",
                    "```mermaid",
                    "flowchart LR",
                ]
            )
            for idx, link in enumerate(cmap.channel_links[:15]):
                ch_id = _mermaid_node_id(f"CH{idx}", link.channel_name)
                broker_lbl = f" ({link.broker_or_library})" if link.broker_or_library else ""
                ch_label = link.channel_name.replace('"', "'") + broker_lbl
                lines.append(f'    {ch_id}[["{ch_label}"]]')
                for p_idx, prod in enumerate(link.producers[:5]):
                    pid = _mermaid_node_id(f"P{idx}_{p_idx}", prod)
                    lines.append(f'    {pid}["{prod.split(".")[-1]}"] --> {ch_id}')
                for c_idx, cons in enumerate(link.consumers[:5]):
                    cid = _mermaid_node_id(f"C{idx}_{c_idx}", cons)
                    lines.append(f'    {ch_id} --> {cid}["{cons.split(".")[-1]}"]')
            lines.extend(["```", ""])

    if cmap.hotspots:
        lines.extend(
            [
                "### Concurrency Hotspots (Shared Resource Contention)",
                "",
                "| Resource | Risk | Writers | Readers | Locks |",
                "| :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for hs in cmap.hotspots:
            writers_str = ", ".join(f"`{w.split('.')[-1]}`" for w in hs.writers[:3]) or "—"
            readers_str = ", ".join(f"`{r.split('.')[-1]}`" for r in hs.readers[:3]) or "—"
            locks_str = ", ".join(f"`{lk}`" for lk in hs.locks_detected) or "⚠️ None"
            lines.append(
                f"| `{hs.resource_name}` | {_risk_badge(hs.risk_level)} | "
                f"{writers_str} | {readers_str} | {locks_str} |"
            )
        lines.append("")
    else:
        lines.append("✅ _No concurrent shared-resource contention hotspots detected._")
        lines.append("")

    # Section 3: Cross-Domain Overlap & Impact Matrix
    lines.extend(["## 3. Cross-Domain Overlap & Impact Matrix", ""])
    dgraph = doc.dependency_graph

    multi_overlaps = [
        ov for ov in dgraph.overlap_matrix if ov.ownership == DomainOwnership.MULTI_DOMAIN
    ]
    if multi_overlaps:
        lines.extend(
            [
                "### Multi-Domain Overlap Warnings (`⚠️`)",
                "",
                "| File | Role | Overlapping Domains | Risk |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for ov in multi_overlaps[: config.output.max_impact_rows]:
            role_lbl = SHORT_ROLE_LABELS.get(ov.universal_role, "Helper")
            doms = ", ".join(f"`{d}`" for d in ov.domains)
            lines.append(
                f"| `{ov.file_path}` | `{role_lbl}` | {doms} | {_risk_badge(ov.risk_level)} |"
            )
        lines.append("")

    lines.append("### Circular Dependencies")
    lines.append("")
    if not dgraph.cycles:
        lines.append("✅ _No circular module dependencies detected._")
        lines.append("")
    else:
        for cyc in dgraph.cycles[:15]:
            chain = " → ".join(f"`{node}`" for node in [*cyc, cyc[0]])
            lines.append(f"- ⚠️ {chain}")
        lines.append("")

    lines.append("### Impact Matrix (Top Blast-Radius Files)")
    lines.append("")
    meaningful_impact = [
        r
        for r in dgraph.impact_matrix
        if r.risk_level in {RiskLevel.HIGH, RiskLevel.MEDIUM} or r.in_degree > 0
    ]
    if not meaningful_impact:
        lines.append("_No inter-module dependencies recorded._")
        lines.append("")
    else:
        max_rows = config.output.max_impact_rows
        shown_impact = meaningful_impact[:max_rows]
        lines.extend(
            [
                "| File | Role | Risk | Dependents (Direct / Indirect) | Why |",
                "| :--- | :--- | :--- | :---: | :--- |",
            ]
        )
        for rec in shown_impact:
            role_lbl = SHORT_ROLE_LABELS.get(rec.universal_role, "Helper")
            dep_counts = f"**{len(rec.direct_dependents)}** / {len(rec.indirect_dependents)}"
            why_parts: list[str] = []
            if rec.in_cycle:
                why_parts.append("in cycle")
            if rec.domain_ownership == DomainOwnership.MULTI_DOMAIN:
                why_parts.append(f"⚠️ overlap: {', '.join(rec.domains)}")
            elif rec.domain_ownership == DomainOwnership.SHARED:
                why_parts.append("shared core")
            elif rec.domains:
                why_parts.append(rec.domains[0])
            lines.append(
                f"| `{rec.file_path}` | `{role_lbl}` | {_risk_badge(rec.risk_level)} | "
                f"{dep_counts} | {'; '.join(why_parts) or '—'} |"
            )
        if len(dgraph.impact_matrix) > len(shown_impact):
            lines.append("")
            lines.append(
                f"_Showing {len(shown_impact)} of {len(dgraph.impact_matrix)} files "
                "(query `get_file_impact(file_path)` for any specific file)._"
            )
        lines.append("")

    return "\n".join(lines)


def _render_single_sync_flow(flow: ExecutionFlow) -> list[str]:
    dom_tag = f" (`{flow.domain}`)" if flow.domain else ""
    out: list[str] = [
        f"### Detail: {flow.name}{dom_tag}",
        f"- **Path:** {format_linear_flow_path(flow)}",
    ]
    if flow.has_unresolved_hops:
        out.append("- ⚠️ Contains `[DYNAMIC / UNRESOLVED]` call hop(s) needing manual check.")
    out.append("")

    diagram_steps = _select_key_steps(flow, limit=14)
    if not diagram_steps:
        return out

    participants: dict[str, str] = {}

    def get_pid(file_key: str, display: str) -> str:
        if file_key not in participants:
            pid = f"P{len(participants)}"
            participants[file_key] = f"participant {pid} as {display}"
        return participants[file_key].split()[1]

    seq_edges: list[str] = []
    get_pid(flow.entry_file, _short_file_label(flow.entry_file))

    for step in diagram_steps:
        src_pid = get_pid(step.caller_file, _short_file_label(step.caller_file))
        if step.resolution_status == ResolutionStatus.DYNAMIC_UNRESOLVED:
            dyn_pid = get_pid("__DYNAMIC__", "Dynamic_Target")
            msg = _clean_seq_msg(f"{step.callee}() [DYNAMIC / UNRESOLVED]")
            seq_edges.append(f"    {src_pid}-->>{dyn_pid}: {msg}")
        else:
            dst_file = step.callee_file or step.caller_file
            dst_pid = get_pid(dst_file, _short_file_label(dst_file))
            call_lbl = _short_symbol_call(step.callee)
            if step.via_di_edge:
                msg = _clean_seq_msg(f"{call_lbl} [IMPLEMENTED_BY]")
                seq_edges.append(f"    {src_pid}-->>{dst_pid}: {msg}")
            else:
                msg = _clean_seq_msg(call_lbl)
                seq_edges.append(f"    {src_pid}->>{dst_pid}: {msg}")

    out.append("```mermaid")
    out.append("sequenceDiagram")
    for decl in participants.values():
        out.append(f"    {decl}")
    out.extend(seq_edges)
    out.append("```")
    out.append("")
    return out
