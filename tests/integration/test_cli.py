"""Integration tests for the Typer CLI (`init`, `sync`, `export`, `serve`)."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from arch_lens import __version__
from arch_lens.adapters.cli import app

runner = CliRunner()


def test_cli_help_lists_all_four_commands() -> None:
    result = runner.invoke(app, ["--help"])
    assert result.exit_code == 0
    for cmd in ("init", "sync", "export", "serve"):
        assert cmd in result.output


def test_cli_version() -> None:
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert __version__ in (result.output + (result.stderr if hasattr(result, "stderr") else ""))


def test_cli_init_sync_preserves_manual_and_exports(hexagonal_repo: Path) -> None:
    # 1. init
    res_init = runner.invoke(app, ["init", "--root", str(hexagonal_repo)])
    assert res_init.exit_code == 0
    assert (hexagonal_repo / ".arch-lens.yaml").is_file()
    assert (hexagonal_repo / "CLAUDE.md").is_file()

    # 2. sync #1
    res_sync1 = runner.invoke(app, ["sync", "--root", str(hexagonal_repo)])
    assert res_sync1.exit_code == 0

    guardrails_path = hexagonal_repo / ".ai-context" / "04-guardrails.md"
    original_guardrails = guardrails_path.read_text(encoding="utf-8")
    edited_guardrails = original_guardrails.replace(
        "<!-- MANUAL:START -->",
        "<!-- MANUAL:START -->\n- CUSTOM_RULE_777: Preserve this manual team rule!",
    )
    guardrails_path.write_text(edited_guardrails, encoding="utf-8")

    # 3. sync #2 must preserve CUSTOM_RULE_777
    res_sync2 = runner.invoke(app, ["sync", "--root", str(hexagonal_repo)])
    assert res_sync2.exit_code == 0
    resynced_guardrails = guardrails_path.read_text(encoding="utf-8")
    assert "CUSTOM_RULE_777: Preserve this manual team rule!" in resynced_guardrails

    # 4. export
    res_export = runner.invoke(app, ["export", "--root", str(hexagonal_repo)])
    assert res_export.exit_code == 0
    export_path = hexagonal_repo / ".ai-context" / "llms-context.md"
    assert export_path.is_file()
    assert "CUSTOM_RULE_777" in export_path.read_text(encoding="utf-8")
