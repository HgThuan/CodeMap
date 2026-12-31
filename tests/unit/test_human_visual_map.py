"""Unit and integration tests for Humanizer, 00-overview.md, and interactive HTML map."""

from __future__ import annotations

import json
import re
from pathlib import Path

from typer.testing import CliRunner

from arch_lens.adapters.cli import app
from arch_lens.config import ArchLensConfig
from arch_lens.core.pipeline import AnalysisPipeline
from arch_lens.generators.html_map import render_interactive_html_map
from arch_lens.generators.humanizer import build_human_view, load_business_notes

runner = CliRunner()


def test_human_view_and_overview_md_on_backend_repo(hexagonal_repo: Path) -> None:
    (hexagonal_repo / "business-notes.yaml").write_text(
        'project_title: "Hệ thống Thương mại Điện tử"\n'
        'project_summary: "Quản lý đặt hàng, thu tiền và xử lý thông báo nền."\n'
        "domains:\n"
        "  Order:\n"
        '    title: "Quản lý Đơn hàng"\n'
        '    summary: "Tiếp nhận đơn đặt hàng từ khách và phát sự kiện xử lý."\n',
        encoding="utf-8",
    )

    pipeline = AnalysisPipeline(hexagonal_repo, config=ArchLensConfig())
    report = pipeline.sync()

    assert report.overview_md_path is not None and report.overview_md_path.is_file()
    assert report.html_map_path is not None and report.html_map_path.is_file()

    notes = load_business_notes(hexagonal_repo)
    view = build_human_view(report.document, business_notes=notes)

    assert view.project_title == "Hệ thống Thương mại Điện tử"
    assert any(c.title == "Quản lý Đơn hàng" for c in view.capabilities)
    assert any(i.kind == "http" for i in view.inputs)
    assert any(i.kind == "event" for i in view.inputs)
    assert any(r.category == "database" and "orders" in r.title for r in view.resources)
    assert any(r.category == "queue" and "order.created" in r.title for r in view.resources)
    assert any(r.has_risk for r in view.resources)
    assert any(h.level in {"danger", "warning"} for h in view.health_cards)

    overview_md = report.overview_md_path.read_text(encoding="utf-8")
    assert "Hệ thống Thương mại Điện tử" in overview_md
    assert "Quản lý Đơn hàng" in overview_md
    assert "Bảng dữ liệu: orders" in overview_md
    # Non-tech overview must NOT leak raw `.py` source paths
    assert ".py" not in overview_md

    # Preserve manual business notes inside 00-overview.md across re-sync
    edited = overview_md.replace(
        "<!-- MANUAL:START -->",
        "<!-- MANUAL:START -->\n- Ghi chú riêng của PM: Ra mắt giai đoạn 1 vào Q2.",
    )
    report.overview_md_path.write_text(edited, encoding="utf-8")
    pipeline.sync(force=True)
    resynced = report.overview_md_path.read_text(encoding="utf-8")
    assert "Ghi chú riêng của PM: Ra mắt giai đoạn 1 vào Q2." in resynced


def test_interactive_html_map_is_self_contained_and_xss_safe(hexagonal_repo: Path) -> None:
    # Inject a malicious-looking string into business-notes.yaml to confirm safe JSON embedding
    (hexagonal_repo / "business-notes.yaml").write_text(
        'project_title: "Demo </script><script>alert(1)</script>"\n',
        encoding="utf-8",
    )

    pipeline = AnalysisPipeline(hexagonal_repo, config=ArchLensConfig())
    report = pipeline.sync()
    html_text = report.html_map_path.read_text(encoding="utf-8")  # type: ignore[union-attr]

    assert "<!DOCTYPE html>" in html_text
    assert "📖 Non-Tech" in html_text
    assert "🛠️ Kỹ thuật" in html_text
    assert "Chọn Node Khởi Đầu" in html_text
    assert "IntersectionObserver" in html_text
    assert "getFocusedSubgraph" in html_text
    # Self-contained: zero external CDN stylesheet/script URLs
    assert "https://" not in html_text
    assert 'src="http' not in html_text
    assert 'href="http' not in html_text

    # Verify embedded JSON script parses cleanly and escapes `</script>`
    match = re.search(
        r'<script id="arch-lens-data" type="application/json">(.*?)</script>',
        html_text,
        re.DOTALL,
    )
    assert match is not None
    parsed = json.loads(match.group(1))
    assert parsed["project_title"] == "Demo </script><script>alert(1)</script>"
    assert "</script><script>alert(1)</script>" not in match.group(1)

    # Also test `arch-lens export --html -o ...`
    custom_out = hexagonal_repo / "docs" / "visual.html"
    res = runner.invoke(
        app, ["export", "--root", str(hexagonal_repo), "--html", "--output", str(custom_out)]
    )
    assert res.exit_code == 0
    assert custom_out.is_file()
    assert render_interactive_html_map(
        build_human_view(report.document, load_business_notes(hexagonal_repo))
    )
