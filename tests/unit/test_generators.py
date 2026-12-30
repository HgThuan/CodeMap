"""Unit tests for Markdown + Mermaid context generators and ChatGPT exporter."""

from __future__ import annotations

from pathlib import Path

from arch_lens.config import ArchLensConfig
from arch_lens.core.pipeline import AnalysisPipeline
from arch_lens.generators.exporter import export_llms_context


def test_pipeline_generates_all_four_context_files_and_exports(hexagonal_repo: Path) -> None:
    cfg = ArchLensConfig()
    pipeline = AnalysisPipeline(hexagonal_repo, config=cfg)
    report = pipeline.sync()

    ctx_dir = report.context_dir
    assert (ctx_dir / "architecture.json").is_file()
    smap = (ctx_dir / "01-system-map.md").read_text(encoding="utf-8")
    dtree = (ctx_dir / "02-domain-tree.md").read_text(encoding="utf-8")
    flows = (ctx_dir / "03-flows-and-deps.md").read_text(encoding="utf-8")
    guards = (ctx_dir / "04-guardrails.md").read_text(encoding="utf-8")

    assert "clean_hexagonal" in smap
    assert "```mermaid" in smap
    assert "Part 1 — Business / Feature Domain Catalog" in dtree
    assert "Part 2 — Annotated Physical Tree" in dtree
    assert "⚠️ [MULTI-DOMAIN:" in dtree
    assert "sequenceDiagram" in flows
    assert "[IMPLEMENTED_BY]" in flows
    assert "[DYNAMIC / UNRESOLVED]" in flows
    assert "order.created" in flows
    assert "<!-- MANUAL:START -->" in guards

    exported = export_llms_context(hexagonal_repo, cfg)
    merged = exported.read_text(encoding="utf-8")
    assert "01. System Map" in merged
    assert "04. Architecture Contracts" in merged
