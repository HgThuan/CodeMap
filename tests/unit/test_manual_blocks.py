"""Unit tests for manual block preservation and fail-safe recovery in 04-guardrails.md."""

from __future__ import annotations

from arch_lens.generators.manual_blocks import (
    MANUAL_END_TAG,
    MANUAL_START_TAG,
    extract_manual_blocks,
    render_manual_section,
)


def test_preserves_custom_manual_edits_verbatim() -> None:
    user_notes = (
        "\n## Phase 2 Freeze Rules\n- Do NOT touch `legacy_billing.py` without DBA sign-off!\n"
    )
    existing = f"# Header\n{MANUAL_START_TAG}{user_notes}{MANUAL_END_TAG}\n"

    rendered = render_manual_section(existing)
    assert "## Phase 2 Freeze Rules" in rendered
    assert "Do NOT touch `legacy_billing.py` without DBA sign-off!" in rendered
    assert rendered.startswith(MANUAL_START_TAG)
    assert rendered.endswith(MANUAL_END_TAG)


def test_failsafe_recovery_when_end_tag_deleted() -> None:
    corrupted = (
        "# 04 Guardrails\n"
        "<!-- MANUAL:START -->\n"
        "Critical production migration note that user forgot to close!\n"
    )
    extraction = extract_manual_blocks(corrupted)
    assert extraction.had_unclosed_tag is True
    assert len(extraction.blocks) == 1

    repaired = render_manual_section(corrupted)
    assert "Critical production migration note that user forgot to close!" in repaired
    assert repaired.endswith(MANUAL_END_TAG)


def test_named_manual_blocks_preserved() -> None:
    existing = (
        f"{MANUAL_START_TAG}\nMain manual note\n{MANUAL_END_TAG}\n\n"
        "<!-- MANUAL:START:security -->\nCheck JWT audience\n<!-- MANUAL:END:security -->\n"
    )
    rendered = render_manual_section(existing)
    assert "Main manual note" in rendered
    assert "<!-- MANUAL:START:security -->" in rendered
    assert "Check JWT audience" in rendered
    assert "<!-- MANUAL:END:security -->" in rendered
