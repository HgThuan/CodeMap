"""Integration tests for FastMCP 5 tools and strict stdio JSON-RPC stdout isolation."""

from __future__ import annotations

import asyncio
import json
import subprocess
import sys
from pathlib import Path

from arch_lens.adapters.mcp_server import (
    create_mcp_server,
    tool_get_domain_tree,
    tool_get_execution_flows,
    tool_get_feature_slice,
    tool_get_file_impact,
    tool_get_system_overview,
)

EXPECTED_TOOLS = {
    "get_system_overview",
    "get_domain_tree",
    "get_file_impact",
    "get_execution_flows",
    "get_feature_slice",
}


def test_mcp_registers_all_five_tools(hexagonal_repo: Path) -> None:
    server = create_mcp_server(hexagonal_repo)
    tools = asyncio.run(server.list_tools())
    tool_names = {t.name for t in tools}
    assert tool_names == EXPECTED_TOOLS


def test_all_five_mcp_tools_and_auto_refresh_on_stale_source(hexagonal_repo: Path) -> None:
    # Cold-start: `.ai-context/` does not exist yet
    assert not (hexagonal_repo / ".ai-context").exists()

    overview = tool_get_system_overview(hexagonal_repo)
    assert (hexagonal_repo / ".ai-context" / "architecture.json").is_file()
    assert "clean_hexagonal" in overview
    assert "Quick Risk Snapshot" in overview

    # Domain tree (filtered + invalid domain hint)
    orders_tree = tool_get_domain_tree(hexagonal_repo, domain="Orders")
    assert "Domain: `Orders`" in orders_tree
    missing_dom = tool_get_domain_tree(hexagonal_repo, domain="NonExistentDomain")
    assert "Available domains" in missing_dom

    # Smart suffix resolution + path traversal block in get_file_impact
    impact = tool_get_file_impact(hexagonal_repo, file_path="audit_helper.py")
    assert "File Impact Report — `src/commerce/services/audit_helper.py`" in impact
    assert "MULTI_DOMAIN" in impact

    traversal = tool_get_file_impact(hexagonal_repo, file_path="../../etc/passwd")
    assert "Error:" in traversal

    # Execution flows (sync + async vs sync-only)
    flows_all = tool_get_execution_flows(
        hexagonal_repo, entry_point="/api/v1/orders", include_async=True
    )
    assert "IMPLEMENTED_BY" in flows_all
    assert "DYNAMIC / UNRESOLVED" in flows_all
    assert "order.created" in flows_all

    flows_sync_only = tool_get_execution_flows(hexagonal_repo, include_async=False)
    assert "on_order_created" not in flows_sync_only

    # Vertical feature slice
    fslice = tool_get_feature_slice(hexagonal_repo, entry_point_or_keyword="/api/v1/orders")
    assert "Vertical Feature Slice" in fslice
    assert "src/commerce/services/order_service.py" in fslice
    assert "src/commerce/services/audit_helper.py" in fslice

    # Modify source without manual `sync` -> MCP must detect stale fingerprint and auto-refresh
    api_file = hexagonal_repo / "src" / "commerce" / "entrypoints" / "api.py"
    api_file.write_text(
        api_file.read_text(encoding="utf-8")
        + '\n@router.get("/api/v1/catalog")\ndef list_catalog() -> list:\n    return []\n',
        encoding="utf-8",
    )
    refreshed_overview = tool_get_system_overview(hexagonal_repo)
    assert "/api/v1/catalog" in refreshed_overview


def test_subprocess_stdio_zero_stdout_leakage(hexagonal_repo: Path) -> None:
    """Spawn real `arch-lens serve` subprocess and verify 100% pure JSON-RPC on stdout."""
    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2024-11-05",
                "capabilities": {},
                "clientInfo": {"name": "arch-lens-test", "version": "0.1.0"},
            },
        },
        {
            "jsonrpc": "2.0",
            "method": "notifications/initialized",
        },
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/list",
            "params": {},
        },
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {"name": "get_system_overview", "arguments": {}},
        },
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {
                "name": "get_feature_slice",
                "arguments": {"entry_point_or_keyword": "orders"},
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "get_file_impact",
                "arguments": {"file_path": "order_port.py"},
            },
        },
    ]
    with subprocess.Popen(
        [sys.executable, "-m", "arch_lens", "serve", "--root", str(hexagonal_repo)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
    ) as proc:
        assert proc.stdin is not None
        assert proc.stdout is not None
        assert proc.stderr is not None

        stdout_lines: list[str] = []
        responses_by_id: dict[int, dict[str, object]] = {}

        for req in requests:
            proc.stdin.write(json.dumps(req) + "\n")
            proc.stdin.flush()
            if "id" not in req:
                continue

            expected_id = req["id"]
            while expected_id not in responses_by_id:
                raw_line = proc.stdout.readline()
                assert raw_line != "", (
                    f"Premature EOF waiting for id={expected_id}. stderr={proc.stderr.read()}"
                )
                stripped = raw_line.strip()
                if not stripped:
                    continue
                stdout_lines.append(stripped)
                parsed = json.loads(stripped)
                assert isinstance(parsed, dict), f"Non-object frame on stdout: {stripped!r}"
                assert parsed.get("jsonrpc") == "2.0", f"Non-JSON-RPC frame: {stripped!r}"
                if "id" in parsed and isinstance(parsed["id"], int):
                    responses_by_id[parsed["id"]] = parsed

        proc.stdin.close()
        trailing_stdout = proc.stdout.read()
        proc.wait(timeout=10)

    for extra_line in trailing_stdout.splitlines():
        if extra_line.strip():
            stdout_lines.append(extra_line.strip())
            parsed_extra = json.loads(extra_line.strip())
            assert isinstance(parsed_extra, dict)
            assert parsed_extra.get("jsonrpc") == "2.0"

    assert len(stdout_lines) >= 5
    assert {1, 2, 3, 4, 5}.issubset(responses_by_id.keys())

    # Verify tools/list
    tools_result = responses_by_id[2]["result"]
    assert isinstance(tools_result, dict)
    listed_names = {t["name"] for t in tools_result["tools"]}  # type: ignore[index]
    assert listed_names == EXPECTED_TOOLS

    # Verify tool call payloads
    for req_id, expected_snippet in (
        (3, "clean_hexagonal"),
        (4, "Vertical Feature Slice"),
        (5, "OrderRepoPort"),
    ):
        call_res = responses_by_id[req_id]["result"]
        assert isinstance(call_res, dict)
        assert not call_res.get("isError", False)
        text_blocks = call_res["content"]  # type: ignore[index]
        combined_text = "\n".join(b["text"] for b in text_blocks)
        assert expected_snippet in combined_text
