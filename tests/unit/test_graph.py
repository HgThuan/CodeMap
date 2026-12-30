"""Unit tests for NetworkX dependency/call graph engine, DI, domains, flows, and slicing."""

from __future__ import annotations

from pathlib import Path

from arch_lens.config import ArchLensConfig
from arch_lens.core.graph import ArchitectureGraphAnalyzer, extract_feature_slice
from arch_lens.core.models import ArchitectureStyle, DomainOwnership, ResolutionStatus
from arch_lens.core.parser import CodeParser
from arch_lens.core.scanner import ProjectScanner


def test_hexagonal_di_domains_flows_concurrency_and_slice(hexagonal_repo: Path) -> None:
    cfg = ArchLensConfig()
    scan = ProjectScanner(hexagonal_repo, cfg).scan()
    modules = CodeParser(cfg).parse_all(scan.files)
    doc = ArchitectureGraphAnalyzer(cfg).analyze(scan, modules)

    # 1. Architecture Style & DI Virtual Edges (explicit ABC + structural Protocol!)
    assert doc.project.architecture_style == ArchitectureStyle.CLEAN_HEXAGONAL
    di_pairs = {
        (link.port_symbol.split(".")[-1], link.adapter_symbol.split(".")[-1], link.relation)
        for link in doc.dependency_graph.virtual_di_edges
    }
    assert ("OrderRepoPort", "PostgresOrderRepo", "inherits") in di_pairs
    assert ("PaymentGatewayProtocol", "StripeGateway", "structural_protocol") in di_pairs

    # 2. Domain Inference & Multi-Domain Overlap
    domain_names = {d.name for d in doc.domains}
    assert "Orders" in domain_names
    assert "Billing" in domain_names

    mod_by_path = {m.file_path: m for m in doc.modules}
    audit_mod = mod_by_path["src/commerce/services/audit_helper.py"]
    assert audit_mod.domain_ownership in {DomainOwnership.MULTI_DOMAIN, DomainOwnership.SHARED}
    assert any(
        ov.file_path == "src/commerce/services/audit_helper.py"
        for ov in doc.dependency_graph.overlap_matrix
    )

    # 3. Execution Flow Tracer: traverses Port -> Adapter AND flags untyped `custom_hook`
    order_flow = next(
        f for f in doc.execution_flows if f.entry_point_id == "http:POST:/api/v1/orders"
    )
    assert "src/commerce/adapters/postgres_repo.py" in order_flow.touched_files
    assert "src/commerce/adapters/stripe_gateway.py" in order_flow.touched_files
    assert any(step.via_di_edge for step in order_flow.steps)
    assert any(
        step.resolution_status == ResolutionStatus.DYNAMIC_UNRESOLVED
        and step.callee == "custom_hook"
        for step in order_flow.steps
    )

    # 4. Concurrency Map: pairs producer -> `order.created` -> consumer & spots `db:orders` hotspot
    channels = {ch.channel_name: ch for ch in doc.concurrency_map.channel_links}
    assert "order.created" in channels
    assert channels["order.created"].producers
    assert channels["order.created"].consumers
    assert any(hs.resource_name == "db:orders" for hs in doc.concurrency_map.hotspots)

    # 5. Vertical Feature Slice
    fslice = extract_feature_slice(doc, "/api/v1/orders")
    assert fslice.matched_entry_points
    assert "src/commerce/services/order_service.py" in fslice.exclusive_files
    assert "src/commerce/services/audit_helper.py" in fslice.shared_or_overlapping_files
    assert len(fslice.di_bindings) >= 2


def test_circular_dependency_detection(tmp_repo: Path) -> None:
    pkg = tmp_repo / "src" / "cyc"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("", encoding="utf-8")
    (pkg / "a.py").write_text(
        "from cyc.b import fn_b\ndef fn_a(): return fn_b()\n", encoding="utf-8"
    )
    (pkg / "b.py").write_text(
        "from cyc.a import fn_a\ndef fn_b(): return fn_a()\n", encoding="utf-8"
    )

    cfg = ArchLensConfig()
    scan = ProjectScanner(tmp_repo, cfg).scan()
    modules = CodeParser(cfg).parse_all(scan.files)
    doc = ArchitectureGraphAnalyzer(cfg).analyze(scan, modules)

    assert len(doc.dependency_graph.cycles) == 1
    cycle_set = set(doc.dependency_graph.cycles[0])
    assert cycle_set == {"src/cyc/a.py", "src/cyc/b.py"}
