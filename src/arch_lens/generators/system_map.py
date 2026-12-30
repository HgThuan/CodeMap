"""Generator for `.ai-context/01-system-map.md`."""

from __future__ import annotations

import re

from arch_lens.config import ArchLensConfig
from arch_lens.core.models import ArchitectureDocument, UniversalRole


def _mermaid_id(prefix: str, name: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9_]", "_", name)
    return f"{prefix}_{cleaned}"


def _escape_mermaid_label(text: str) -> str:
    return text.replace('"', "'").replace("\n", " ")


def render_system_map(doc: ArchitectureDocument, config: ArchLensConfig) -> str:
    """Render `01-system-map.md` with tech stack, entry points, and Mermaid system map."""
    _ = config
    proj = doc.project
    lines: list[str] = [
        f"# 01. System Map — `{proj.name}`",
        "",
        "## 1. Tech Stack & Architecture Overview",
        "",
        f"- **Detected Architecture Style:** `{proj.architecture_style.value}` "
        f"(*{proj.architecture_source}*)",
    ]

    if proj.architecture_signals:
        lines.append(f"- **Architecture Signals:** {'; '.join(proj.architecture_signals)}")

    lang_summary = (
        ", ".join(f"`{lang.value}` ({cnt} files)" for lang, cnt in proj.languages.items())
        or "None detected"
    )
    fw_summary = ", ".join(f"`{fw}`" for fw in proj.frameworks) or "Standard Library"
    pm_summary = ", ".join(f"`{pm}`" for pm in proj.package_managers) or "Unknown"

    lines.extend(
        [
            f"- **Languages:** {lang_summary}",
            f"- **Frameworks & Libraries:** {fw_summary}",
            f"- **Package Managers:** {pm_summary}",
            f"- **Codebase Scale:** {proj.total_files} files / {proj.total_lines:,} lines",
            f"- **Source Fingerprint:** `{doc.source_fingerprint}`",
            "",
            "### Universal Role Distribution",
            "",
        ]
    )

    role_counts: dict[UniversalRole, int] = {}
    for mod in doc.modules:
        role_counts[mod.universal_role] = role_counts.get(mod.universal_role, 0) + 1
    for role in UniversalRole:
        cnt = role_counts.get(role, 0)
        if cnt > 0:
            lines.append(f"- `[{role.value}]`: **{cnt}** file(s)")

    # Entry Points Table
    all_eps = sorted(
        (ep for mod in doc.modules for ep in mod.entry_points),
        key=lambda e: (e.kind.value, e.id),
    )
    lines.extend(["", "## 2. System Entry Points", ""])
    if not all_eps:
        lines.append("_No explicit runtime entry points detected (library/package mode)._")
    else:
        lines.extend(
            [
                "| Entry Point ID | Kind | Trigger / Route | Handler | File |",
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

    # High-level Architecture Mermaid Flowchart (Domain + DI level, token-bounded)
    lines.extend(["", "## 3. High-Level Architecture Diagram", "", "```mermaid", "flowchart LR"])

    if doc.domains:
        lines.append('    subgraph Domains["Business / Feature Domains"]')
        for dom in doc.domains[:18]:
            nid = _mermaid_id("DOM", dom.name)
            ep_count = len(dom.seed_entry_points)
            core_count = len(dom.core_files)
            lbl = _escape_mermaid_label(f"{dom.name} ({core_count} core, {ep_count} entry)")
            lines.append(f'        {nid}["{lbl}"]')
        lines.append("    end")

        has_shared = any(
            e.source == "SHARED" or e.target == "SHARED" for e in doc.dependency_graph.domain_edges
        ) or any(m.domains == ["SHARED"] for m in doc.modules)
        if has_shared:
            shared_cnt = sum(1 for m in doc.modules if m.domains == ["SHARED"])
            lines.append(f'    DOM_SHARED[("[SHARED Foundation ({shared_cnt} files)]")]')

        for edge in doc.dependency_graph.domain_edges[:30]:
            src_id = _mermaid_id("DOM", edge.source)
            dst_id = _mermaid_id("DOM", edge.target)
            lines.append(f'    {src_id} -->|"{edge.weight}"| {dst_id}')

    if doc.dependency_graph.virtual_di_edges:
        lines.append('    subgraph DI["Dependency Inversion (Ports & Adapters)"]')
        for idx, link in enumerate(doc.dependency_graph.virtual_di_edges[:12]):
            p_short = link.port_symbol.split(".")[-1]
            a_short = link.adapter_symbol.split(".")[-1]
            pid = _mermaid_id(f"PORT{idx}", p_short)
            aid = _mermaid_id(f"ADAPT{idx}", a_short)
            lines.append(
                f'        {pid}["[PORT] {_escape_mermaid_label(p_short)}"] '
                f'-.->|"IMPLEMENTED_BY"| {aid}["[ADAPTER] {_escape_mermaid_label(a_short)}"]'
            )
        lines.append("    end")

    if not doc.domains and not doc.dependency_graph.virtual_di_edges:
        lines.append('    ROOT["Project Workspace"]')

    lines.extend(["```", ""])
    return "\n".join(lines)
