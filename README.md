# arch-lens

Zero-token static architecture analyzer (`tree-sitter` + `networkx`) generating layered AI context (`.ai-context/`) via **CLI** and **FastMCP Server (`stdio`)**.

## Features

- **0-Token AST Analysis:** Pre-built `tree-sitter` wheels extract imports, signatures, call sites, HTTP/CLI/Event entry points, concurrency primitives (Celery, Kafka/RabbitMQ/Redis, Threads, `asyncio`, Locks), and shared DB/state accesses.
- **5 Universal Roles:** Behavioral AST classification (`[INGRESS]`, `[CORE / USE-CASE]`, `[PORT / CONTRACT]`, `[EGRESS / INFRA]`, `[ENTITY / MODEL]`) + legacy architectural smell detection (`LAYER_BYPASS`, `GOD_MODULE`).
- **Clean/Hexagonal DI Graph:** Automatically synthesizes `Port --[IMPLEMENTED_BY]--> Adapter` virtual edges across `ABC` inheritance and Python `typing.Protocol` duck-typing.
- **Domain Inference & Overlap Detection:** Seeds from entry points with boundary stoppers to separate `EXCLUSIVE` domain files from `⚠️ MULTI-DOMAIN` overlaps and `[SHARED]` foundations.
- **Manual Guardrail Preservation:** Content inside `<!-- MANUAL:START -->` ... `<!-- MANUAL:END -->` in `.ai-context/04-guardrails.md` is strictly preserved (with fail-safe unclosed-tag recovery) on every `sync`.

## CLI Usage

```bash
# Bootstrap .arch-lens.yaml and CLAUDE.md
uvx --from . arch-lens init

# Scan repository and generate .ai-context/ (architecture.json + 01..04 Markdown/Mermaid)
uvx --from . arch-lens sync

# Bundle into a single file for ChatGPT drag-and-drop
uvx --from . arch-lens export

# Start FastMCP server over stdio (100% pure JSON-RPC on stdout)
uvx --from . arch-lens serve --root /path/to/target-repo
```

## MCP Server Configuration (`Claude Code` / `Antigravity` / `Cursor`)

### When published to PyPI / Private Index

```json
{
  "mcpServers": {
    "arch-lens": {
      "command": "uvx",
      "args": ["arch-lens", "serve", "--root", "."]
    }
  }
}
```

### Directly from GitHub via `uvx --from`

```json
{
  "mcpServers": {
    "arch-lens": {
      "command": "uvx",
      "args": [
        "--from",
        "git+https://github.com/HgThuan/CodeMap.git",
        "arch-lens",
        "serve",
        "--root",
        "."
      ]
    }
  }
}
```
