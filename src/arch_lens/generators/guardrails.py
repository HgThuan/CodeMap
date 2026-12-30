"""Generator for `.ai-context/04-guardrails.md` preserving manual notes."""

from __future__ import annotations

from arch_lens.config import ArchLensConfig
from arch_lens.core.models import ArchitectureDocument, DomainOwnership, RiskLevel
from arch_lens.generators.manual_blocks import render_manual_section


def render_guardrails(
    doc: ArchitectureDocument,
    config: ArchLensConfig,
    existing_content: str | None = None,
) -> str:
    """Render `04-guardrails.md` with contracts, automated risks, and preserved manual block."""
    _ = config
    lines: list[str] = [
        "# 04. Architecture Contracts & Technical Guardrails",
        "",
        "## 1. Core Contracts (API, Ports & Data Schemas)",
        "",
    ]

    if doc.contracts.api_contracts:
        lines.extend(
            [
                "### API / Tool Entry Contracts",
                "",
                "| Method | Path / Endpoint | Handler | Request Models | Response |",
                "| :--- | :--- | :--- | :--- | :--- |",
            ]
        )
        for api in doc.contracts.api_contracts[:25]:
            reqs = ", ".join(f"`{m}`" for m in api.request_models) or "—"
            resp = f"`{api.response_model}`" if api.response_model else "—"
            handler_short = api.handler.split(".")[-1]
            lines.append(f"| `{api.method}` | `{api.path}` | `{handler_short}` | {reqs} | {resp} |")
        lines.append("")

    if doc.dependency_graph.virtual_di_edges:
        lines.extend(
            [
                "### Dependency Inversion Bindings (`Port --[IMPLEMENTED_BY]--> Adapter`)",
                "",
                "| Port / Contract | Adapter Implementation | Relation | Confidence |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for link in doc.dependency_graph.virtual_di_edges:
            lines.append(
                f"| `{link.port_symbol}` (`{link.port_file}`) | "
                f"`{link.adapter_symbol}` (`{link.adapter_file}`) | "
                f"`{link.relation}` | `{link.confidence}` |"
            )
        lines.append("")

    ports_and_entities = doc.contracts.data_contracts[:25]
    if ports_and_entities:
        lines.extend(
            [
                "### Key Ports, DTOs & Domain Entities",
                "",
                "| Name | Kind | File | Key Fields / Methods |",
                "| :--- | :--- | :--- | :--- |",
            ]
        )
        for dc in ports_and_entities:
            f_preview = ", ".join(f"`{f}`" for f in dc.fields[:5])
            if len(dc.fields) > 5:
                f_preview += f" (+{len(dc.fields) - 5} more)"
            lines.append(f"| `{dc.name}` | `{dc.kind}` | `{dc.file_path}` | {f_preview or '—'} |")
        lines.append("")

    if (
        not doc.contracts.api_contracts
        and not doc.dependency_graph.virtual_di_edges
        and not ports_and_entities
    ):
        lines.append("_No explicit API/Port/Entity contracts extracted._")
        lines.append("")

    # Section 2: Automated Technical Guardrails
    lines.extend(["## 2. Automated Technical Guardrails", ""])

    high_risk = [r for r in doc.dependency_graph.impact_matrix if r.risk_level == RiskLevel.HIGH]
    multi_dom = [m for m in doc.modules if m.domain_ownership == DomainOwnership.MULTI_DOMAIN]
    smelly_mods = [(m.file_path, sm) for m in doc.modules for sm in m.architectural_smells]

    if high_risk:
        lines.append("### High-Impact Blast Radius Files (`HIGH` Risk)")
        lines.append(
            "Changes to signatures or behavior in these modules require "
            "regression tests across all dependents:"
        )
        for rec in high_risk[:12]:
            lines.append(f"- 🔴 `{rec.file_path}` — {rec.rationale}")
        lines.append("")

    if multi_dom:
        lines.append("### Multi-Domain Coupling Warnings (`⚠️ MULTI_DOMAIN`)")
        lines.append(
            "Avoid leaking domain-specific branches into overlapping files; "
            "extract a dedicated Port or split by domain:"
        )
        for mod in multi_dom[:12]:
            lines.append(
                f"- ⚠️ `{mod.file_path}` (`[{mod.universal_role.value}]`) shared across "
                f"`{', '.join(mod.domains)}`"
            )
        lines.append("")

    if smelly_mods:
        lines.append("### Detected Architectural Smells")
        for fp, smell in smelly_mods:
            lines.append(f"- ⚠️ `{fp}` — {smell}")
        lines.append("")

    if doc.dependency_graph.cycles:
        lines.append("### Circular Dependency Alert")
        lines.append(
            f"- ⚠️ **{len(doc.dependency_graph.cycles)}** circular dependency cycle(s) detected. "
            "Do not add new imports reinforcing existing cycles (see `03-flows-and-deps.md`)."
        )
        lines.append("")

    if doc.concurrency_map.hotspots:
        lines.append("### Concurrency Safety Rules")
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
        lines.append(
            "- ✅ Clean baseline: zero circular dependencies, zero architectural smells, "
            "and zero unlocked concurrency hotspots detected."
        )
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
