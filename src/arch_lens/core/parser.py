"""Pluggable tree-sitter parser facade and language extractor registry."""

from __future__ import annotations

import logging

import pathspec

from arch_lens.config import ArchLensConfig
from arch_lens.core.languages.base import BaseLanguageExtractor
from arch_lens.core.languages.java import JavaExtractor
from arch_lens.core.languages.python import PythonExtractor
from arch_lens.core.languages.typescript import TypeScriptExtractor
from arch_lens.core.models import Language, ModuleInfo, UniversalRole
from arch_lens.core.scanner import ScannedFile

logger = logging.getLogger("arch_lens.parser")


class CodeParser:
    """Dispatches scanned files to registered language-specific AST extractors."""

    def __init__(self, config: ArchLensConfig) -> None:
        self.config = config
        self._extractors_by_lang: dict[Language, BaseLanguageExtractor] = {}
        self._extractors_by_ext: dict[str, BaseLanguageExtractor] = {}
        self._role_specs = self._compile_role_override_specs()
        self._register_defaults()

    def _register_defaults(self) -> None:
        self.register(PythonExtractor())
        self.register(JavaExtractor())
        self.register(TypeScriptExtractor())

    def register(self, extractor: BaseLanguageExtractor) -> None:
        """Register a language extractor plugin for its language and file extensions."""
        self._extractors_by_lang[extractor.language] = extractor
        for ext in extractor.extensions:
            self._extractors_by_ext[ext.lower()] = extractor

    def parse_all(self, scanned_files: list[ScannedFile]) -> list[ModuleInfo]:
        """Parse all scanned files in deterministic path order."""
        modules: list[ModuleInfo] = []
        for item in sorted(scanned_files, key=lambda f: f.rel_path):
            parsed = self.parse_file(item)
            if parsed is not None:
                modules.append(parsed)
        return modules

    def parse_file(self, scanned_file: ScannedFile) -> ModuleInfo | None:
        """Parse a single source file into a `ModuleInfo` model."""
        ext = scanned_file.abs_path.suffix.lower()
        extractor: BaseLanguageExtractor | None = self._extractors_by_ext.get(
            ext
        ) or self._extractors_by_lang.get(scanned_file.language)
        if extractor is None:
            return None

        try:
            source_bytes = scanned_file.abs_path.read_bytes()
        except OSError as exc:
            logger.warning("Failed to read %s: %s", scanned_file.rel_path, exc)
            return None

        module = extractor.extract(scanned_file.rel_path, source_bytes)
        self._apply_role_override(module)
        return module

    def _compile_role_override_specs(
        self,
    ) -> list[tuple[UniversalRole, pathspec.PathSpec]]:
        mapping = (
            (UniversalRole.INGRESS, self.config.roles.ingress),
            (UniversalRole.CORE_USE_CASE, self.config.roles.core_use_case),
            (UniversalRole.PORT_CONTRACT, self.config.roles.port_contract),
            (UniversalRole.EGRESS_INFRA, self.config.roles.egress_infra),
            (UniversalRole.ENTITY_MODEL, self.config.roles.entity_model),
        )
        compiled: list[tuple[UniversalRole, pathspec.PathSpec]] = []
        for role, patterns in mapping:
            if patterns:
                compiled.append((role, pathspec.PathSpec.from_lines("gitignore", patterns)))
        return compiled

    def _apply_role_override(self, module: ModuleInfo) -> None:
        for role, spec in self._role_specs:
            if spec.match_file(module.file_path):
                if module.universal_role != role:
                    if (
                        module.universal_role != UniversalRole.UNKNOWN
                        and module.universal_role not in module.secondary_roles
                    ):
                        module.secondary_roles.append(module.universal_role)
                    module.universal_role = role
                if "config_role_override" not in module.role_evidence:
                    module.role_evidence.append("config_role_override")
                break
