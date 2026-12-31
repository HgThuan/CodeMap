"""End-to-end orchestration pipeline for scanning, parsing, graphing, and context generation."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from pydantic import ValidationError

from arch_lens.config import ArchLensConfig, load_config
from arch_lens.core.graph import ArchitectureGraphAnalyzer
from arch_lens.core.models import ArchitectureDocument
from arch_lens.core.parser import CodeParser
from arch_lens.core.scanner import ProjectScanner
from arch_lens.generators.domain_tree import render_domain_tree
from arch_lens.generators.executive_overview import render_executive_overview
from arch_lens.generators.exporter import CONTEXT_MARKDOWN_FILES, estimate_tokens
from arch_lens.generators.flows_and_deps import render_flows_and_deps
from arch_lens.generators.guardrails import render_guardrails
from arch_lens.generators.html_map import render_interactive_html_map
from arch_lens.generators.humanizer import build_human_view, load_business_notes
from arch_lens.generators.system_map import render_system_map

logger = logging.getLogger("arch_lens.pipeline")

ARCHITECTURE_JSON_FILENAME = "architecture.json"
HTML_MAP_FILENAME = "architecture-map.html"


@dataclass(slots=True)
class SyncReport:
    """Summary of an `arch-lens sync` execution."""

    document: ArchitectureDocument
    context_dir: Path
    written_files: list[Path] = field(default_factory=list)
    html_map_path: Path | None = None
    overview_md_path: Path | None = None
    estimated_markdown_tokens: int = 0
    fingerprint_unchanged: bool = False


class AnalysisPipeline:
    """Coordinates Core Engine and Human/Technical Context Generators."""

    def __init__(self, project_root: Path, config: ArchLensConfig | None = None) -> None:
        self.project_root = project_root.resolve()
        self.config = config or load_config(self.project_root)

    @property
    def context_dir(self) -> Path:
        return self.project_root / self.config.output.context_dir

    @property
    def architecture_json_path(self) -> Path:
        return self.context_dir / ARCHITECTURE_JSON_FILENAME

    @property
    def html_map_path(self) -> Path:
        return self.context_dir / HTML_MAP_FILENAME

    def sync(self, force: bool = False) -> SyncReport:
        """Scan workspace, persist `architecture.json`, and regenerate `.ai-context/`."""
        scanner = ProjectScanner(self.project_root, self.config)
        scan_result = scanner.scan()

        existing_doc = self._try_load_existing_document()
        fingerprint_unchanged = bool(
            existing_doc is not None
            and existing_doc.source_fingerprint
            and existing_doc.source_fingerprint == scan_result.source_fingerprint
        )

        parser = CodeParser(self.config)
        modules = parser.parse_all(scan_result.files)

        analyzer = ArchitectureGraphAnalyzer(self.config)
        doc = analyzer.analyze(scan_result, modules)

        if fingerprint_unchanged and existing_doc is not None and not force:
            doc.generated_at = existing_doc.generated_at

        self.context_dir.mkdir(parents=True, exist_ok=True)
        written: list[Path] = []

        # 1. Persist validated architecture.json
        validated_doc = ArchitectureDocument.model_validate(doc.model_dump())
        json_path = self.architecture_json_path
        json_path.write_text(
            validated_doc.model_dump_json(indent=2) + "\n",
            encoding="utf-8",
        )
        written.append(json_path)

        # 2. Build Human-First View (Non-Tech + Dev toggle)
        business_notes = load_business_notes(self.project_root)
        human_view = build_human_view(validated_doc, business_notes=business_notes)

        overview_path = self.context_dir / "00-overview.md"
        existing_overview = (
            overview_path.read_text(encoding="utf-8") if overview_path.is_file() else None
        )
        guardrails_path = self.context_dir / "04-guardrails.md"
        existing_guardrails = (
            guardrails_path.read_text(encoding="utf-8") if guardrails_path.is_file() else None
        )

        # 3. Render Markdown artifacts (00 Non-Tech overview + 01..04 technical docs)
        rendered_docs: dict[str, str] = {
            "00-overview.md": render_executive_overview(
                human_view, existing_content=existing_overview
            ),
            "01-system-map.md": render_system_map(validated_doc, self.config),
            "02-domain-tree.md": render_domain_tree(validated_doc, self.config),
            "03-flows-and-deps.md": render_flows_and_deps(validated_doc, self.config),
            "04-guardrails.md": render_guardrails(
                validated_doc, self.config, existing_content=existing_guardrails
            ),
        }

        total_md_chars = ""
        for fname, content in rendered_docs.items():
            out_file = self.context_dir / fname
            out_file.write_text(content, encoding="utf-8")
            written.append(out_file)
            total_md_chars += content

        # 4. Render self-contained interactive visual map (`architecture-map.html`)
        html_out = self.html_map_path
        html_out.write_text(render_interactive_html_map(human_view), encoding="utf-8")
        written.append(html_out)

        return SyncReport(
            document=validated_doc,
            context_dir=self.context_dir,
            written_files=written,
            html_map_path=html_out,
            overview_md_path=overview_path,
            estimated_markdown_tokens=estimate_tokens(total_md_chars),
            fingerprint_unchanged=fingerprint_unchanged,
        )

    def load_or_sync(self, auto_refresh_stale: bool = True) -> ArchitectureDocument:
        """Load `architecture.json`, automatically syncing on cold-start or stale source."""
        existing = self._try_load_existing_document()
        md_complete = all((self.context_dir / fname).is_file() for fname in CONTEXT_MARKDOWN_FILES)
        html_exists = self.html_map_path.is_file()
        if existing is None or not md_complete or not html_exists:
            logger.info(
                "Context missing or incomplete; running initial sync for %s", self.project_root
            )
            return self.sync().document

        if auto_refresh_stale:
            scanner = ProjectScanner(self.project_root, self.config)
            current_scan = scanner.scan()
            if current_scan.source_fingerprint != existing.source_fingerprint:
                logger.info(
                    "Source fingerprint changed (%s -> %s); refreshing .ai-context/",
                    existing.source_fingerprint,
                    current_scan.source_fingerprint,
                )
                return self.sync().document

        return existing

    def _try_load_existing_document(self) -> ArchitectureDocument | None:
        if not self.architecture_json_path.is_file():
            return None
        try:
            raw = self.architecture_json_path.read_text(encoding="utf-8")
            return ArchitectureDocument.model_validate_json(raw)
        except (OSError, ValidationError) as exc:
            logger.warning("Could not load existing architecture.json: %s", exc)
            return None
