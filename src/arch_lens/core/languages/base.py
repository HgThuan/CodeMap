"""Base interface for language-specific tree-sitter AST extractors."""

from __future__ import annotations

from abc import ABC, abstractmethod

from arch_lens.core.models import Language, ModuleInfo


class BaseLanguageExtractor(ABC):
    """Contract implemented by every language plugin (Python, Java, TypeScript)."""

    language: Language
    extensions: tuple[str, ...]

    @abstractmethod
    def extract(self, rel_path: str, source_bytes: bytes) -> ModuleInfo:
        """Parse `source_bytes` via tree-sitter and return normalized `ModuleInfo`."""
