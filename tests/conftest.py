"""Shared pytest fixtures for arch-lens unit and integration suites."""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture
def tmp_repo(tmp_path: Path) -> Path:
    """Provide an isolated temporary project directory with basic `.gitignore`."""
    repo = tmp_path / "sample_repo"
    repo.mkdir(parents=True, exist_ok=True)
    (repo / ".gitignore").write_text("__pycache__/\n*.pyc\n.env\nignored_dir/\n", encoding="utf-8")
    return repo


@pytest.fixture
def hexagonal_repo(tmp_path: Path) -> Path:
    """Realistic multi-domain Hexagonal + Async + Overlap Python project fixture."""
    repo = tmp_path / "commerce_app"
    src = repo / "src" / "commerce"
    (src / "ports").mkdir(parents=True)
    (src / "adapters").mkdir(parents=True)
    (src / "services").mkdir(parents=True)
    (src / "entrypoints").mkdir(parents=True)

    (repo / "pyproject.toml").write_text(
        '[project]\nname = "commerce"\nversion = "0.1.0"\n'
        'dependencies = ["fastapi>=0.115", "celery>=5.4", "sqlalchemy>=2.0"]\n',
        encoding="utf-8",
    )
    (repo / "uv.lock").write_text("# lock\n", encoding="utf-8")

    for pkg_dir in (src, src / "ports", src / "adapters", src / "services", src / "entrypoints"):
        (pkg_dir / "__init__.py").write_text("", encoding="utf-8")

    (src / "models.py").write_text(
        '"""Domain entities."""\n'
        "from pydantic import BaseModel\n\n"
        "class OrderEntity(BaseModel):\n"
        "    order_id: str\n"
        "    amount: float\n",
        encoding="utf-8",
    )

    (src / "ports" / "order_port.py").write_text(
        '"""Abstract repository and payment gateway contracts."""\n'
        "from abc import ABC, abstractmethod\n"
        "from typing import Protocol\n"
        "from commerce.models import OrderEntity\n\n"
        "class OrderRepoPort(ABC):\n"
        "    @abstractmethod\n"
        "    def save_order(self, order: OrderEntity) -> None:\n"
        "        raise NotImplementedError\n\n"
        "class PaymentGatewayProtocol(Protocol):\n"
        "    def charge_card(self, amount: float) -> bool:\n"
        "        ...\n",
        encoding="utf-8",
    )

    (src / "adapters" / "postgres_repo.py").write_text(
        '"""Concrete SQL repository implementing OrderRepoPort."""\n'
        "import sqlalchemy\n"
        "from commerce.models import OrderEntity\n"
        "from commerce.ports.order_port import OrderRepoPort\n\n"
        "class PostgresOrderRepo(OrderRepoPort):\n"
        "    def __init__(self, db_conn: object) -> None:\n"
        "        self.db_conn = db_conn\n\n"
        "    def save_order(self, order: OrderEntity) -> None:\n"
        '        self.db_conn.execute("INSERT INTO orders VALUES (:id)", order.order_id)\n',
        encoding="utf-8",
    )

    (src / "adapters" / "stripe_gateway.py").write_text(
        '"""Duck-typed Stripe adapter structurally matching PaymentGatewayProtocol."""\n'
        "import httpx\n\n"
        "class StripeGateway:\n"
        "    def charge_card(self, amount: float) -> bool:\n"
        "        _ = httpx\n"
        "        return amount > 0\n",
        encoding="utf-8",
    )

    (src / "services" / "audit_helper.py").write_text(
        '"""Overlapping helper shared between Orders and Billing."""\n'
        "def record_audit_entry(db_session: object, actor: str) -> None:\n"
        '    db_session.execute("UPDATE orders SET audited = 1")\n',
        encoding="utf-8",
    )

    (src / "services" / "order_service.py").write_text(
        '"""Order business orchestration."""\n'
        "from commerce.models import OrderEntity\n"
        "from commerce.ports.order_port import OrderRepoPort, PaymentGatewayProtocol\n"
        "from commerce.services.audit_helper import record_audit_entry\n\n"
        "class OrderUseCase:\n"
        "    def __init__(self, repo: OrderRepoPort, gateway: PaymentGatewayProtocol) -> None:\n"
        "        self.repo = repo\n"
        "        self.gateway = gateway\n\n"
        "    def place_order(self, order: OrderEntity, custom_hook) -> bool:\n"
        "        ok = self.gateway.charge_card(order.amount)\n"
        "        self.repo.save_order(order)\n"
        "        record_audit_entry(None, order.order_id)\n"
        "        custom_hook(order)\n"
        "        return ok\n",
        encoding="utf-8",
    )

    (src / "entrypoints" / "api.py").write_text(
        '"""FastAPI HTTP ingress and async event producer."""\n'
        "from fastapi import APIRouter\n"
        "from commerce.models import OrderEntity\n"
        "from commerce.services.audit_helper import record_audit_entry\n"
        "from commerce.services.order_service import OrderUseCase\n\n"
        "router = APIRouter()\n\n"
        '@router.post("/api/v1/orders")\n'
        "async def create_order(payload: OrderEntity, use_case: OrderUseCase, bus) -> dict:\n"
        "    use_case.place_order(payload, lambda x: x)\n"
        '    bus.publish("order.created", payload)\n'
        '    return {"status": "ok"}\n\n'
        '@router.post("/api/v1/billing/reconcile")\n'
        "async def reconcile_billing(db_session) -> dict:\n"
        "    record_audit_entry(db_session, 'billing')\n"
        '    return {"reconciled": True}\n',
        encoding="utf-8",
    )

    (src / "entrypoints" / "workers.py").write_text(
        '"""Background event consumer routing through OrderRepoPort."""\n'
        "import threading\n"
        "from commerce.models import OrderEntity\n"
        "from commerce.ports.order_port import OrderRepoPort\n\n"
        "ORDER_LOCK = threading.Lock()\n\n"
        '@bus.subscribe("order.created")\n'
        "def on_order_created(event: OrderEntity, repo: OrderRepoPort) -> None:\n"
        "    repo.save_order(event)\n",
        encoding="utf-8",
    )

    return repo
