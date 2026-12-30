"""Unit tests for configuration loading, strict Pydantic schemas, and stderr logging."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from pydantic import ValidationError

from arch_lens.config import ArchLensConfig, load_config
from arch_lens.core.models import (
    ArchitectureDocument,
    Language,
    ProjectMetadata,
    UniversalRole,
)
from arch_lens.logging_config import configure_stderr_logging


def test_load_default_config_when_missing(tmp_repo: Path) -> None:
    cfg = load_config(tmp_repo)
    assert isinstance(cfg, ArchLensConfig)
    assert cfg.analysis.flow_max_depth == 4
    assert cfg.output.max_impact_rows == 25
    assert Language.PYTHON in cfg.scan.include_languages


def test_load_custom_yaml_config(tmp_repo: Path) -> None:
    (tmp_repo / ".arch-lens.yaml").write_text(
        "version: 1\nanalysis:\n  flow_max_depth: 5\noutput:\n  max_impact_rows: 15\n",
        encoding="utf-8",
    )
    cfg = load_config(tmp_repo)
    assert cfg.analysis.flow_max_depth == 5
    assert cfg.output.max_impact_rows == 15


def test_strict_schema_rejects_unknown_fields(tmp_repo: Path) -> None:
    (tmp_repo / ".arch-lens.yaml").write_text(
        "version: 1\nunknown_key: true\n",
        encoding="utf-8",
    )
    with pytest.raises(ValidationError):
        load_config(tmp_repo)


def test_architecture_document_roundtrip() -> None:
    doc = ArchitectureDocument(
        source_fingerprint="sha256:abc123",
        project=ProjectMetadata(
            name="demo",
            languages={Language.PYTHON: 3},
            total_files=3,
            total_lines=120,
        ),
    )
    raw_json = doc.model_dump_json()
    reloaded = ArchitectureDocument.model_validate_json(raw_json)
    assert reloaded.project.name == "demo"
    assert reloaded.source_fingerprint == "sha256:abc123"
    assert UniversalRole.INGRESS.value == "INGRESS"


def test_stderr_logging_never_touches_stdout(capsys: pytest.CaptureFixture[str]) -> None:
    logger = configure_stderr_logging(level=logging.INFO)
    logger.handlers.clear()
    logger = configure_stderr_logging(level=logging.INFO)
    logger.info("diagnostic check")

    captured = capsys.readouterr()
    assert captured.out == ""
    assert "diagnostic check" in captured.err
