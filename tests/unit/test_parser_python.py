"""Unit tests for tree-sitter pre-built wheels and Python AST parser."""

from __future__ import annotations

import tree_sitter_java
import tree_sitter_python
import tree_sitter_typescript
from tree_sitter import Language, Parser

from arch_lens.core.languages.python import PythonExtractor
from arch_lens.core.models import ConcurrencyKind, EntryPointKind, UniversalRole


def test_prebuilt_treesitter_wheels_load_cleanly() -> None:
    """Verify pre-built binary grammars load without C compilation or ABI mismatch."""
    py_lang = Language(tree_sitter_python.language())
    java_lang = Language(tree_sitter_java.language())
    ts_lang = Language(tree_sitter_typescript.language_typescript())
    tsx_lang = Language(tree_sitter_typescript.language_tsx())

    parser = Parser(py_lang)
    tree = parser.parse(b"def hello() -> str:\n    return 'ok'\n")
    assert tree.root_node.type == "module"
    assert java_lang is not None
    assert ts_lang is not None
    assert tsx_lang is not None


def test_python_extractor_roles_entrypoints_di_and_concurrency() -> None:
    extractor = PythonExtractor()
    code = b'''"""Order API controller."""
import asyncio
import threading
from fastapi import APIRouter, Depends

router = APIRouter()
GLOBAL_LOCK = threading.Lock()

@router.post("/api/v1/orders")
async def create_order(svc: OrderService = Depends(get_service), producer=None) -> dict:
    asyncio.create_task(notify_admin())
    producer.send("orders.topic", {"ok": True})
    return svc.execute()

if __name__ == "__main__":
    run_server()
'''
    mod = extractor.extract("src/app/api.py", code)
    assert mod.module_name == "app.api"
    assert mod.universal_role == UniversalRole.INGRESS

    ep_kinds = {ep.kind for ep in mod.entry_points}
    assert EntryPointKind.HTTP_ROUTE in ep_kinds
    assert EntryPointKind.MAIN in ep_kinds

    http_ep = next(ep for ep in mod.entry_points if ep.kind == EntryPointKind.HTTP_ROUTE)
    assert http_ep.http_method == "POST"
    assert http_ep.route_path == "/api/v1/orders"

    fn_sig = next(s for s in mod.symbols if s.name == "create_order")
    assert fn_sig.is_async is True
    assert fn_sig.attribute_types.get("svc") == "OrderService"

    callees = {c.callee for c in mod.call_sites}
    assert "get_service" in callees
    assert "svc.execute" in callees
    assert "run_server" in callees

    prim_kinds = {p.kind for p in mod.concurrency_primitives}
    assert ConcurrencyKind.LOCK in prim_kinds
    assert ConcurrencyKind.ASYNC_SPAWN in prim_kinds
    assert ConcurrencyKind.EVENT_PRODUCER in prim_kinds


def test_python_extractor_flags_layer_bypass_smell() -> None:
    extractor = PythonExtractor()
    legacy_code = b"""
import sqlite3
from fastapi import FastAPI

app = FastAPI()

@app.get("/users")
def list_users(conn):
    return conn.execute("SELECT id FROM users")
"""
    mod = extractor.extract("legacy/views.py", legacy_code)
    assert mod.universal_role == UniversalRole.INGRESS
    assert any("LAYER_BYPASS" in smell for smell in mod.architectural_smells)
