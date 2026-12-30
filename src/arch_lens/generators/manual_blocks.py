"""Lossless extraction and fail-safe preservation of `<!-- MANUAL:START -->` blocks."""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass, field

logger = logging.getLogger("arch_lens.generators.manual_blocks")

MANUAL_START_TAG = "<!-- MANUAL:START -->"
MANUAL_END_TAG = "<!-- MANUAL:END -->"

DEFAULT_MANUAL_PLACEHOLDER = (
    "- Ghi chú các quyết định kiến trúc (ADR), quy ước nghiệp vụ đặc thù, "
    "hoặc ràng buộc cho Phase tiếp theo tại đây.\n"
    "- Mọi nội dung nằm giữa hai thẻ MANUAL sẽ được giữ nguyên tuyệt đối khi chạy `arch-lens sync`."
)

_START_TAG_RE = re.compile(r"<!--\s*MANUAL:START(?::([a-zA-Z0-9_-]+))?\s*-->")


@dataclass(slots=True)
class ManualBlock:
    name: str | None
    content: str


@dataclass(slots=True)
class ManualExtractionResult:
    blocks: list[ManualBlock] = field(default_factory=list)
    had_unclosed_tag: bool = False


def extract_manual_blocks(existing_markdown: str | None) -> ManualExtractionResult:
    """Extract all manual blocks (default and named), recovering unclosed blocks safely."""
    if not existing_markdown:
        return ManualExtractionResult()

    blocks: list[ManualBlock] = []
    had_unclosed = False
    cursor = 0

    while True:
        match = _START_TAG_RE.search(existing_markdown, cursor)
        if match is None:
            break

        block_name = match.group(1)
        body_start = match.end()
        if block_name:
            end_re = re.compile(rf"<!--\s*MANUAL:END:{re.escape(block_name)}\s*-->")
        else:
            end_re = re.compile(r"<!--\s*MANUAL:END\s*-->")

        end_match = end_re.search(existing_markdown, body_start)
        if end_match is None:
            had_unclosed = True
            logger.warning(
                "Detected unclosed <!-- MANUAL:START%s --> tag in 04-guardrails.md; "
                "auto-recovering trailing content to prevent data loss.",
                f":{block_name}" if block_name else "",
            )
            recovered = existing_markdown[body_start:]
            blocks.append(ManualBlock(name=block_name, content=recovered))
            break

        raw_inner = existing_markdown[body_start : end_match.start()]
        blocks.append(ManualBlock(name=block_name, content=raw_inner))
        cursor = end_match.end()

    return ManualExtractionResult(blocks=blocks, had_unclosed_tag=had_unclosed)


def extract_manual_content(existing_markdown: str) -> str | None:
    """Return the first unnamed manual block's content if present."""
    res = extract_manual_blocks(existing_markdown)
    for blk in res.blocks:
        if blk.name is None:
            return blk.content
    return None


def render_manual_section(existing_markdown: str | None) -> str:
    """Render the manual guardrails section, preserving all user blocks verbatim."""
    extraction = extract_manual_blocks(existing_markdown)
    if not extraction.blocks:
        return f"{MANUAL_START_TAG}\n{DEFAULT_MANUAL_PLACEHOLDER}\n{MANUAL_END_TAG}"

    rendered_parts: list[str] = []
    has_default = any(b.name is None for b in extraction.blocks)
    if not has_default:
        rendered_parts.append(f"{MANUAL_START_TAG}\n{DEFAULT_MANUAL_PLACEHOLDER}\n{MANUAL_END_TAG}")

    for blk in extraction.blocks:
        start_tag = f"<!-- MANUAL:START:{blk.name} -->" if blk.name else MANUAL_START_TAG
        end_tag = f"<!-- MANUAL:END:{blk.name} -->" if blk.name else MANUAL_END_TAG
        body = blk.content
        if not body.startswith("\n"):
            body = "\n" + body
        if not body.endswith("\n"):
            body = body + "\n"
        rendered_parts.append(f"{start_tag}{body}{end_tag}")

    return "\n\n".join(rendered_parts)
