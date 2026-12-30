"""Generator for `.ai-context/02-domain-tree.md` (Domain Catalog + Annotated Physical Tree)."""

from __future__ import annotations

from dataclasses import dataclass, field

from arch_lens.config import ArchLensConfig
from arch_lens.core.models import ArchitectureDocument, DomainOwnership, ModuleInfo


@dataclass(slots=True)
class _TreeNode:
    dirs: dict[str, _TreeNode] = field(default_factory=dict)
    files: list[tuple[str, ModuleInfo]] = field(default_factory=list)


def _format_domain_badge(mod: ModuleInfo) -> str:
    if mod.domain_ownership == DomainOwnership.MULTI_DOMAIN:
        return f"⚠️ [MULTI-DOMAIN: {', '.join(mod.domains)}]"
    if mod.domain_ownership == DomainOwnership.SHARED:
        return "[SHARED]"
    if mod.domains:
        return f"[{', '.join(mod.domains)}]"
    return "[UNASSIGNED]"


def render_domain_tree(
    doc: ArchitectureDocument,
    config: ArchLensConfig,
    domain_filter: str | None = None,
) -> str:
    """Render two-dimensional `02-domain-tree.md`: Domain Catalog + Annotated Physical Tree."""
    _ = config
    mod_by_file = {m.file_path: m for m in doc.modules}
    needle = domain_filter.strip().lower() if domain_filter else None

    filtered_domains = [d for d in doc.domains if needle is None or needle in d.name.lower()]

    title_suffix = f" (Filtered: `{domain_filter}`)" if domain_filter else ""
    lines: list[str] = [
        f"# 02. Domain Catalog & Annotated Tree{title_suffix}",
        "",
        "## Part 1 — Business / Feature Domain Catalog",
        "",
    ]

    if not filtered_domains:
        lines.append("_No matching business domains found._")
    else:
        for dom in filtered_domains:
            lines.append(f"### Domain: `{dom.name}` (*{dom.source}*)")
            if dom.description:
                lines.append(f"> {dom.description}")
            if dom.seed_entry_points:
                eps = ", ".join(f"`{ep}`" for ep in dom.seed_entry_points)
                lines.append(f"- **Seed Entry Points:** {eps}")
            if dom.depends_on_domains:
                deps = ", ".join(f"`{d}`" for d in dom.depends_on_domains)
                lines.append(f"- **Depends On Domains:** {deps}")

            lines.append(f"- **Core Files (Exclusive — {len(dom.core_files)}):**")
            if not dom.core_files:
                lines.append("  - _None (shares entry/adapter modules with other domains)_")
            else:
                for fp in dom.core_files:
                    mod = mod_by_file.get(fp)
                    if mod and not mod.is_key_file:
                        continue
                    role_str = f"[{mod.universal_role.value}]" if mod else ""
                    summary = f" — {mod.role_summary}" if mod and mod.role_summary else ""
                    lines.append(f"  - `{fp}` `{role_str}`{summary}")

            lines.append(
                f"- **Shared / Overlapping Files ({len(dom.shared_or_overlapping_files)}):**"
            )
            if not dom.shared_or_overlapping_files:
                lines.append("  - _None_")
            else:
                for fp in dom.shared_or_overlapping_files:
                    mod = mod_by_file.get(fp)
                    if mod and not mod.is_key_file:
                        continue
                    badge = _format_domain_badge(mod) if mod else "[SHARED]"
                    role_str = f"[{mod.universal_role.value}]" if mod else ""
                    lines.append(f"  - `{fp}` {badge} `{role_str}`")
            lines.append("")

    # Part 2: Annotated Physical Directory Tree
    lines.extend(
        [
            "## Part 2 — Annotated Physical Tree",
            "",
            "Legend: `[Domain]` `[Universal Role]` — `⚠️` marks files overlapping 2+ domains.",
            "",
            "```text",
        ]
    )

    visible_modules: list[ModuleInfo] = []
    if needle is None:
        visible_modules = list(doc.modules)
    else:
        allowed_files = {
            fp for d in filtered_domains for fp in (*d.core_files, *d.shared_or_overlapping_files)
        }
        visible_modules = [m for m in doc.modules if m.file_path in allowed_files]

    root_tree = _TreeNode()
    for mod in visible_modules:
        parts = mod.file_path.split("/")
        curr = root_tree
        for dir_part in parts[:-1]:
            curr = curr.dirs.setdefault(dir_part, _TreeNode())
        curr.files.append((parts[-1], mod))

    lines.append(f"{doc.project.name}/")
    _render_tree_node(root_tree, prefix="", out_lines=lines)
    lines.extend(["```", ""])
    return "\n".join(lines)


def _render_tree_node(node: _TreeNode, prefix: str, out_lines: list[str]) -> None:
    dir_names = sorted(node.dirs.keys())
    key_files = [(fname, m) for fname, m in sorted(node.files) if m.is_key_file]
    minor_files = [fname for fname, m in sorted(node.files) if not m.is_key_file]

    entries: list[tuple[str, str, object]] = []
    for dname in dir_names:
        entries.append(("dir", dname, node.dirs[dname]))
    for fname, mod in key_files:
        entries.append(("file", fname, mod))
    if minor_files:
        entries.append(("minor", ", ".join(minor_files[:3]), len(minor_files)))

    total = len(entries)
    for idx, (kind, name, payload) in enumerate(entries):
        is_last = idx == total - 1
        connector = "└── " if is_last else "├── "
        child_prefix = prefix + ("    " if is_last else "│   ")

        if kind == "dir":
            assert isinstance(payload, _TreeNode)
            out_lines.append(f"{prefix}{connector}{name}/")
            _render_tree_node(payload, child_prefix, out_lines)
        elif kind == "file":
            assert isinstance(payload, ModuleInfo)
            dom_badge = _format_domain_badge(payload)
            role_badge = f"[{payload.universal_role.value}]"
            summary = f" — {payload.role_summary}" if payload.role_summary else ""
            out_lines.append(f"{prefix}{connector}{name}  {dom_badge} {role_badge}{summary}")
        else:
            count = int(payload)  # type: ignore[arg-type]
            out_lines.append(f"{prefix}{connector}(+ {count} boilerplate file(s): {name})")
