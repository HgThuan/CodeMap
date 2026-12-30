"""Unit tests for workspace scanner."""

from __future__ import annotations

from pathlib import Path

from arch_lens.config import ArchLensConfig
from arch_lens.core.models import Language
from arch_lens.core.scanner import BUILTIN_HARD_IGNORES, ProjectScanner


def test_builtin_hard_ignores_include_critical_dirs() -> None:
    for required in (".git", ".ai-context", "node_modules", ".venv", "dist", "build"):
        assert required in BUILTIN_HARD_IGNORES


def test_scanner_respects_gitignore_hard_ignores_and_binary_filter(tmp_repo: Path) -> None:
    (tmp_repo / "src").mkdir()
    (tmp_repo / "src" / "main.py").write_text("def run() -> int:\n    return 1\n", encoding="utf-8")
    (tmp_repo / "ignored_dir").mkdir()
    (tmp_repo / "ignored_dir" / "secret.py").write_text("X = 1\n", encoding="utf-8")
    (tmp_repo / "node_modules").mkdir()
    (tmp_repo / "node_modules" / "pkg.ts").write_text("export const x = 1;\n", encoding="utf-8")
    (tmp_repo / "src" / "fake_binary.py").write_bytes(b"def x():\x00\x01\x02\n")
    (tmp_repo / "tests").mkdir()
    (tmp_repo / "tests" / "test_main.py").write_text("def test_x(): pass\n", encoding="utf-8")

    cfg = ArchLensConfig()
    scanner = ProjectScanner(tmp_repo, cfg)
    res1 = scanner.scan()
    res2 = scanner.scan()

    rel_paths = [f.rel_path for f in res1.files]
    assert rel_paths == ["src/main.py"]
    assert res1.language_counts == {Language.PYTHON: 1}
    assert res1.source_fingerprint == res2.source_fingerprint
    assert res1.source_fingerprint.startswith("sha256:")


def test_scanner_detects_manifests(hexagonal_repo: Path) -> None:
    scanner = ProjectScanner(hexagonal_repo, ArchLensConfig())
    result = scanner.scan()
    assert "uv" in result.package_managers
    assert "FastAPI" in result.frameworks
    assert "Celery" in result.frameworks
    assert "SQLAlchemy" in result.frameworks
