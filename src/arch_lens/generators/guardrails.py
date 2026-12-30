"""Generator for `.ai-context/04-guardrails.md` (Focused contracts, top risks & manual notes)."""

from __future__ import annotations

from collections import defaultdict

from arch_lens.config import ArchLensConfig
from arch_lens.core.models import ArchitectureDocument, DataContract, DomainOwnership, RiskLevel
from arch_lens.generators.manual_blocks import render_manual_section
from arch_lens.generators.system_map import SHORT_ROLE_LABELS


def render_guardrails(
    doc: ArchitectureDocument,
    config: ArchLensConfig,
    existing_content: str | None = None,
) -> str:
    """Render concise `04-guardrails.md` while strictly preserving manual blocks."""
    _ = config
    lines: list[str] = [
        "# 04. Architecture Contracts & Guardrails",
        "",
        "## 1. Boundary Contracts",
        "",
    ]

    if doc.contracts.api_contracts:
        lines.extend(
            [
                "### API / Tool Endpoints",
                "",
                "| Method | Endpoint | Handler | Request / Response |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for api in doc.contracts.api_contracts[:20]:
            reqs = ", ".join(api.request_models) or "—"
            resp = api.response_model or "—"
            handler_short = api.handler.split(".")[-1]
            lines.append(
                f"| `{api.method}` | `{api.path}` | `{handler_short}` | `{reqs}` → `{resp}` |"
            )
        lines.append("")

    if doc.dependency_graph.virtual_di_edges:
        lines.extend(
            [
                "### Port → Adapter Interfaces (DI)",
                "",
                "| Interface (Port) | Implementation (Adapter) | Binding |",
                "| :--- | :--- | :--- |",
            ]
        )
        for link in doc.dependency_graph.virtual_di_edges:
            p_short = link.port_symbol.split(".")[-1]
            a_short = link.adapter_symbol.split(".")[-1]
            lines.append(
                f"| `{p_short}` (`{link.port_file}`) | "
                f"`{a_short}` (`{link.adapter_file}`) | `{link.relation}` |"
            )
        lines.append("")

    # Separate real Ports & ORM DB Tables from bulk internal DTO/Pydantic schema files
    port_contracts = [c for c in doc.contracts.data_contracts if c.kind == "port"]
    db_entities = [
        c
        for c in doc.contracts.data_contracts
        if c.kind == "entity" and any(f.startswith("__tablename__=") for f in c.fields)
    ]
    schema_contracts = [
        c for c in doc.contracts.data_contracts if c not in port_contracts and c not in db_entities
    ]

    if port_contracts or db_entities:
        lines.extend(
            [
                "### Core Interfaces & Database Entities",
                "",
                "| Name | Type | File | Key Methods / Columns |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for dc in [*port_contracts, *db_entities][:20]:
            preview = ", ".join(f"`{f}`" for f in dc.fields[:5])
            if len(dc.fields) > 5:
                preview += f" (+{len(dc.fields) - 5})"
            lines.append(f"| `{dc.name}` | `{dc.kind}` | `{dc.file_path}` | {preview or '—'} |")
        lines.append("")

    if schema_contracts:
        lines.append("### Data Schema Modules (Compact Summary)")
        lines.append("")
        by_file: dict[str, list[DataContract]] = defaultdict(list)
        for sc in schema_contracts:
            by_file[sc.file_path].append(sc)
        for fp in sorted(by_file.keys()):
            items = by_file[fp]
            names_preview = ", ".join(f"`{c.name}`" for c in items[:6])
            extra = f" (+{len(items) - 6} more)" if len(items) > 6 else ""
            lines.append(f"- `{fp}` (**{len(items)}** schemas): {names_preview}{extra}")
        lines.append("")

    if (
        not doc.contracts.api_contracts
        and not doc.dependency_graph.virtual_di_edges
        and not doc.contracts.data_contracts
    ):
        lines.append("_No explicit API, Port, or Entity contracts extracted._")
        lines.append("")

    # Section 2: Focused Technical Guardrails (Only real top risks!)
    lines.extend(["## 2. Key Technical Guardrails", ""])

    high_risk = [r for r in doc.dependency_graph.impact_matrix if r.risk_level == RiskLevel.HIGH]
    multi_dom = [m for m in doc.modules if m.domain_ownership == DomainOwnership.MULTI_DOMAIN]
    smelly_mods = [(m.file_path, sm) for m in doc.modules for sm in m.architectural_smells]

    if high_risk:
        lines.append("### High-Blast-Radius Core Files (Test Thoroughly Before Editing)")
        for rec in high_risk[:8]:
            lines.append(
                f"- 🔴 `{rec.file_path}` — **{len(rec.direct_dependents)}** direct / "
                f"**{len(rec.indirect_dependents)}** indirect dependent(s)"
            )
        lines.append("")

    if multi_dom:
        lines.append("### Cross-Domain Coupling (`⚠️` Overlapping Files)")
        for mod in multi_dom[:8]:
            role_lbl = SHORT_ROLE_LABELS.get(mod.universal_role, "Helper")
            lines.append(
                f"- ⚠️ `{mod.file_path}` (`{role_lbl}`) shared across `{', '.join(mod.domains)}`"
            )
        lines.append("")

    if smelly_mods:
        lines.append("### Architectural Smells")
        for fp, smell in smelly_mods:
            lines.append(f"- ⚠️ `{fp}` — {smell}")
        lines.append("")

    if doc.dependency_graph.cycles:
        lines.append("### Circular Dependencies")
        lines.append(
            f"- ⚠️ **{len(doc.dependency_graph.cycles)}** cycle(s) found — "
            "avoid adding new cross-imports into existing cycles."
        )
        lines.append("")

    if doc.concurrency_map.hotspots:
        lines.append("### Concurrency Safety Warnings")
        for hs in doc.concurrency_map.hotspots:
            lines.append(f"- ⚠️ `{hs.resource_name}`: {hs.warning}")
        lines.append("")

    if (
        not high_risk
        and not multi_dom
        and not smelly_mods
        and not doc.dependency_graph.cycles
        and not doc.concurrency_map.hotspots
    ):
        lines.append("- ✅ Clean baseline: zero cycles, smells, or unlocked contention hotspots.")
        lines.append("")

    # Section 3: Preserved Manual Notes
    lines.extend(
        [
            "## 3. Team Manual Guardrails & Next-Phase Notes",
            "",
            render_manual_section(existing_content),
            "",
        ]
    )
    return "\n".join(lines)
