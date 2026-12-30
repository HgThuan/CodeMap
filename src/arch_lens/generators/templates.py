"""Bootstrap templates for `.arch-lens.yaml` and `CLAUDE.md` used by `arch-lens init`."""

from __future__ import annotations


def render_default_config_yaml() -> str:
    """Return commented `.arch-lens.yaml` template."""
    lines = [
        "version: 1",
        "",
        "architecture:",
        "  # auto | clean_hexagonal | layered | modular_monolith",
        "  # | event_driven | cli_library | hybrid | custom",
        "  style: auto",
        '  description: ""',
        "",
        "scan:",
        "  include_languages:",
        "    - python",
        "    - java",
        "    - typescript",
        "  exclude_patterns:",
        '    - "tests/**"',
        '    - "test/**"',
        '    - "**/migrations/**"',
        '    - "**/alembic/**"',
        '    - "**/*.min.js"',
        '    - "**/*_pb2.py"',
        '    - "**/*.generated.*"',
        "  respect_gitignore: true",
        "  max_file_size_kb: 512",
        "",
        "analysis:",
        "  flow_max_depth: 4            # Call-graph tracing depth (recommended: 3-5)",
        "  shared_domain_threshold: 3   # >=3 domains -> [SHARED]; 2 -> [MULTI-DOMAIN]",
        "  enable_di_virtual_edges: true",
        "  impact_high_dependents: 5",
        "  impact_medium_dependents: 2",
        "",
        "# Optional: override business domain inference for legacy / multi-phase modules",
        "domains: []",
        "#  - name: Order",
        '#    description: "Order lifecycle and checkout orchestration"',
        "#    entry_point_patterns:",
        '#      - "/api/v1/orders*"',
        "#    include_paths:",
        '#      - "src/orders/**"',
        "",
        "# Optional: override AST-classified Universal Roles by path globs",
        "roles:",
        "  ingress: []",
        "  core_use_case: []",
        "  port_contract: []",
        "  egress_infra: []",
        "  entity_model: []",
        "  shared_paths: []",
        "",
        "output:",
        '  context_dir: ".ai-context"',
        '  export_file: ".ai-context/llms-context.md"',
        "  max_flows_in_diagram: 10",
        "  max_impact_rows: 25",
        "",
    ]
    return "\n".join(lines)


def render_claude_md_template(context_dir: str = ".ai-context") -> str:
    """Return `CLAUDE.md` onboarding template guiding AI agents through `.ai-context/`."""
    lines = [
        "# AI Architecture Context Guide (`arch-lens`)",
        "",
        "Before planning or modifying business logic, read the generated layered architecture "
        f"context in `{context_dir}/` in order (or query the `arch-lens` MCP Server tools):",
        "",
        f"1. `{context_dir}/01-system-map.md` — Tech stack, detected architecture style, "
        "entry points, and system diagram.",
        f"2. `{context_dir}/02-domain-tree.md` — Business Domain Catalog (`Core` vs "
        "`Shared/Overlapping`) and Physical Tree with `[Universal Role]` tags.",
        f"3. `{context_dir}/03-flows-and-deps.md` — Synchronous execution sequences "
        "(`[VERIFIED]` vs `[DYNAMIC / UNRESOLVED]`), concurrent/async workers & hotspots, "
        "circular dependencies, and Impact Matrix.",
        f"4. `{context_dir}/04-guardrails.md` — API/Port/Data contracts, automated risk "
        "guardrails, and team phase notes inside "
        "`<!-- MANUAL:START -->` ... `<!-- MANUAL:END -->`.",
        "",
        "## Working Rules for AI Agents",
        "",
        "- **Check Impact First:** Before editing any `[SHARED]`, `⚠️ [MULTI-DOMAIN]`, or "
        f"`HIGH`-risk file, inspect its dependents in `{context_dir}/03-flows-and-deps.md` "
        "(or call `get_file_impact(file_path)`).",
        "- **Respect Port/Adapter Boundaries:** Do not introduce direct `[EGRESS / INFRA]` "
        "database or network calls inside `[INGRESS]` handlers (`LAYER_BYPASS`).",
        "- **Keep Context Fresh:** After structural changes (new routes, new modules, moved "
        "dependencies), run `uv run arch-lens sync` (or `uvx arch-lens sync`) to refresh "
        f"`{context_dir}/`. Manual notes inside `04-guardrails.md` are automatically preserved.",
        "",
    ]
    return "\n".join(lines)
