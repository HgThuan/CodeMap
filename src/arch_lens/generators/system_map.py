"""Generator for `.ai-context/01-system-map.md` (30-second architectural brief)."""

from __future__ import annotations

import re
from collections import defaultdict

from arch_lens.config import ArchLensConfig
from arch_lens.core.models import ArchitectureDocument, RiskLevel, UniversalRole

SHORT_ROLE_LABELS: dict[UniversalRole, str] = {
    UniversalRole.INGRESS: "Entry",
    UniversalRole.CORE_USE_CASE: "Logic",
    UniversalRole.PORT_CONTRACT: "Interface",
    UniversalRole.EGRESS_INFRA: "Infra",
    UniversalRole.ENTITY_MODEL: "Data",
    UniversalRole.UNKNOWN: "Helper",
}


def _mermaid_id(prefix: str, name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", name)
    return f"{prefix}_{cleaned}"


def _escape_mermaid_label(text: str) -> str:
    return text.replace('"', "'").replace("\n", " ")


def _top_package_group(file_path: str) -> str:
    parts = [p for p in file_path.split("/") if p]
    if parts and parts[0] == "src" and len(parts) > 2:
        parts = parts[1:]
    if len(parts) >= 3:
        return parts[1]
    if len(parts) == 2:
        return parts[0]
    return "root"


def render_system_map(doc: ArchitectureDocument, config: ArchLensConfig) -> str:
    """Render concise, human-first `01-system-map.md`."""
    _ = config
    proj = doc.project
    lang_summary = (
        ", ".join(f"`{lang.value}` ({cnt})" for lang, cnt in proj.languages.items()) or "None"
    )
    fw_summary = ", ".join(f"`{fw}`" for fw in proj.frameworks) or "Standard Library"
    pm_summary = ", ".join(f"`{pm}`" for pm in proj.package_managers) or "Unknown"

    high_risk = [r for r in doc.dependency_graph.impact_matrix if r.risk_level == RiskLevel.HIGH]
    top_hubs = ", ".join(f"`{r.file_path}`" for r in high_risk[:4]) or "None"

    lines: list[str] = [
        f"# 01. System Map — `{proj.name}`",
        "",
        "## 1. Quick Brief",
        "",
        f"- **Architecture:** `{proj.architecture_style.value}` "
        f"(*{proj.architecture_source}*)"
        + (f" — {'; '.join(proj.architecture_signals[:3])}" if proj.architecture_signals else ""),
        f"- **Stack:** {lang_summary} | Frameworks: {fw_summary} | Package: {pm_summary}",
        f"- **Scale:** {proj.total_files} files ({proj.total_lines:,} lines) | "
        f"Cycles: **{len(doc.dependency_graph.cycles)}** | "
        f"Concurrency Hotspots: **{len(doc.concurrency_map.hotspots)}**",
        f"- **Core Bottlenecks (`HIGH` impact):** {top_hubs}",
        "",
    ]

    # Architecture Diagram (Domain view vs Package Layer view)
    lines.extend(["## 2. Architecture Diagram", "", "```mermaid", "flowchart LR"])

    domains_with_core = sum(1 for d in doc.domains if len(d.core_files) > 0)
    use_domain_view = bool(doc.domains) and (domains_with_core >= max(1, len(doc.domains) // 2))

    if use_domain_view:
        lines.append('    subgraph Domains["Business Domains"]')
        for dom in doc.domains[:15]:
            nid = _mermaid_id("DOM", dom.name)
            lbl = _escape_mermaid_label(f"{dom.name} ({len(dom.core_files)} core)")
            lines.append(f'        {nid}["{lbl}"]')
        lines.append("    end")

        has_shared = any(m.domains == ["SHARED"] for m in doc.modules)
        if has_shared:
            shared_cnt = sum(1 for m in doc.modules if m.domains == ["SHARED"] and m.is_key_file)
            lines.append(f'    DOM_SHARED[("Shared Foundation ({shared_cnt} files)")]')

        for edge in doc.dependency_graph.domain_edges[:25]:
            src_id = _mermaid_id("DOM", edge.source)
            dst_id = _mermaid_id("DOM", edge.target)
            lines.append(f'    {src_id} -->|"{edge.weight}"| {dst_id}')
    else:
        # Layered / Package view: far clearer when multiple entry points share one central engine
        pkg_files: dict[str, int] = defaultdict(int)
        for mod in doc.modules:
            if mod.is_key_file:
                pkg_files[_top_package_group(mod.file_path)] += 1

        pkg_edges: dict[tuple[str, str], int] = defaultdict(int)
        for edge in doc.dependency_graph.edges:
            sg = _top_package_group(edge.source)
            dg = _top_package_group(edge.target)
            if sg != dg:
                pkg_edges[(sg, dg)] += 1

        lines.append('    subgraph Modules["System Modules"]')
        for pkg, cnt in sorted(pkg_files.items()):
            pid = _mermaid_id("PKG", pkg)
            lines.append(f'        {pid}["{pkg}/ ({cnt} files)"]')
        lines.append("    end")
        for (sg, dg), weight in sorted(pkg_edges.items()):
            lines.append(f'    {_mermaid_id("PKG", sg)} -->|"{weight}"| {_mermaid_id("PKG", dg)}')

    # Deduplicated DI Port -> Adapters subgraph
    if doc.dependency_graph.virtual_di_edges:
        lines.append('    subgraph DI["Interfaces & Implementations (DI)"]')
        ports_seen: set[str] = set()
        for link in doc.dependency_graph.virtual_di_edges[:12]:
            p_short = link.port_symbol.split(".")[-1]
            a_short = link.adapter_symbol.split(".")[-1]
            pid = _mermaid_id("PORT", link.port_symbol)
            aid = _mermaid_id("ADAPT", link.adapter_symbol)
            if pid not in ports_seen:
                ports_seen.add(pid)
                lines.append(f'        {pid}["Interface: {_escape_mermaid_label(p_short)}"]')
            lines.append(
                f'        {pid} -.->|"implemented by"| {aid}["{_escape_mermaid_label(a_short)}"]'
            )
        lines.append("    end")

    lines.extend(["```", ""])

    # Entry Points Table
    all_eps = sorted(
        (ep for mod in doc.modules for ep in mod.entry_points),
        key=lambda e: (e.kind.value, e.id),
    )
    lines.extend(["## 3. Entry Points", ""])
    if not all_eps:
        lines.append("_No explicit runtime entry points detected (library mode)._")
    else:
        lines.extend(
            [
                "| Entry Point | Type | Trigger / Route | Handler | Location |",
                "| :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for ep in all_eps:
            trigger = (
                f"`{ep.http_method} {ep.route_path}`"
                if ep.route_path
                else (
                    f"`{ep.command_name}`"
                    if ep.command_name
                    else (
                        f"`{ep.channel or ep.schedule}`"
                        if (ep.channel or ep.schedule)
                        else "`__main__`"
                    )
                )
            )
            lines.append(
                f"| `{ep.id}` | `{ep.kind.value}` | {trigger} | "
                f"`{ep.name}` | `{ep.file_path}:{ep.line}` |"
            )

    lines.append("")
    return "\n".join(lines)
