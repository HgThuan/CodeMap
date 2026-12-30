"""Generator for `.ai-context/02-domain-tree.md` (Zero-repetition Domain Map + Clean Tree)."""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from arch_lens.config import ArchLensConfig
from arch_lens.core.models import ArchitectureDocument, DomainOwnership, ModuleInfo
from arch_lens.generators.system_map import SHORT_ROLE_LABELS


@dataclass(slots=True)
class _TreeNode:
    dirs: dict[str, _TreeNode] = field(default_factory=dict)
    files: list[tuple[str, ModuleInfo]] = field(default_factory=list)


def _short_role(mod: ModuleInfo) -> str:
    return SHORT_ROLE_LABELS.get(mod.universal_role, "Helper")


def _tree_annotation(mod: ModuleInfo) -> str:
    role_tag = f"({_short_role(mod)})"
    if mod.domain_ownership == DomainOwnership.MULTI_DOMAIN:
        return f"⚠️ [MULTI-DOMAIN: {', '.join(mod.domains)}] {role_tag}"
    if mod.domain_ownership == DomainOwnership.EXCLUSIVE and mod.domains:
        return f"[{mod.domains[0]}] {role_tag}"
    return role_tag


def render_domain_tree(
    doc: ArchitectureDocument,
    config: ArchLensConfig,
    domain_filter: str | None = None,
) -> str:
    """Render de-duplicated `02-domain-tree.md`: Domain Catalog + Shared Core + Physical Tree."""
    _ = config
    mod_by_file = {m.file_path: m for m in doc.modules}
    needle = domain_filter.strip().lower() if domain_filter else None

    filtered_domains = [d for d in doc.domains if needle is None or needle in d.name.lower()]

    title_suffix = f" (Filtered: `{domain_filter}`)" if domain_filter else ""
    lines: list[str] = [
        f"# 02. Domain Map & Project Tree{title_suffix}",
        "",
        "> **Role Legend:** `(Entry)` API/CLI/Consumer · `(Logic)` Core orchestration · "
        "`(Interface)` Port/ABC/Protocol · `(Infra)` DB/IO/Parser · `(Data)` Schema/Model",
        "",
        "## Part 1 — Business / Feature Domain Catalog",
        "",
    ]

    if not filtered_domains:
        lines.append("_No matching business domains found._")
        lines.append("")
    else:
        for dom in filtered_domains:
            lines.append(f"### `{dom.name}`")
            if dom.description:
                lines.append(f"> {dom.description}")
            if dom.seed_entry_points:
                eps = ", ".join(f"`{ep}`" for ep in dom.seed_entry_points)
                lines.append(f"- **Entry Points:** {eps}")

            core_key = [
                fp for fp in dom.core_files if fp in mod_by_file and mod_by_file[fp].is_key_file
            ]
            multi_dom_files = [
                fp
                for fp in dom.shared_or_overlapping_files
                if fp in mod_by_file
                and mod_by_file[fp].is_key_file
                and mod_by_file[fp].domain_ownership == DomainOwnership.MULTI_DOMAIN
            ]
            shared_count = sum(
                1
                for fp in dom.shared_or_overlapping_files
                if fp in mod_by_file
                and mod_by_file[fp].is_key_file
                and mod_by_file[fp].domain_ownership == DomainOwnership.SHARED
            )

            if core_key:
                lines.append(f"- **Core Files ({len(core_key)}):**")
                for fp in core_key:
                    mod = mod_by_file[fp]
                    summary = f" — {mod.role_summary}" if mod.role_summary else ""
                    lines.append(f"  - `{fp}` `({_short_role(mod)})`{summary}")
            else:
                lines.append("- **Core Files:** _Uses shared engine/adapter modules below_")

            if multi_dom_files:
                lines.append(f"- **Cross-Domain Overlaps ({len(multi_dom_files)}):**")
                for fp in multi_dom_files:
                    mod = mod_by_file[fp]
                    others = ", ".join(mod.domains)
                    lines.append(f"  - ⚠️ `{fp}` `({_short_role(mod)})` — shared by `{others}`")

            if shared_count > 0:
                lines.append(
                    f"- **Shared Foundation:** uses **{shared_count}** shared file(s) "
                    "(listed once in *Shared Foundation* below)."
                )
            lines.append("")

    # List Shared Foundation ONCE (grouped cleanly by folder — zero copy-paste!)
    shared_mods = [
        m for m in doc.modules if m.is_key_file and m.domain_ownership == DomainOwnership.SHARED
    ]
    if shared_mods and needle is None:
        lines.extend(
            [
                f"### Shared Foundation ({len(shared_mods)} files — used across 3+ flows)",
                "",
            ]
        )
        by_folder: dict[str, list[ModuleInfo]] = defaultdict(list)
        for mod in shared_mods:
            folder = mod.file_path.rsplit("/", 1)[0] if "/" in mod.file_path else "."
            by_folder[folder].append(mod)

        for folder in sorted(by_folder.keys()):
            lines.append(f"- **`{folder}/`**")
            for mod in by_folder[folder]:
                fname = mod.file_path.rsplit("/", 1)[-1]
                summary = f" — {mod.role_summary}" if mod.role_summary else ""
                lines.append(f"  - `{fname}` `({_short_role(mod)})`{summary}")
        lines.append("")

    # Part 2: Clean Annotated Physical Tree
    lines.extend(
        [
            "## Part 2 — Annotated Physical Tree",
            "",
            "```text",
        ]
    )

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
            tag = _tree_annotation(payload)
            summary = f" — {payload.role_summary}" if payload.role_summary else ""
            out_lines.append(f"{prefix}{connector}{name}  {tag}{summary}")
        else:
            count = int(payload)  # type: ignore[arg-type]
            out_lines.append(f"{prefix}{connector}(+ {count} boilerplate: {name})")
