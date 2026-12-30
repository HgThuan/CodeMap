"""Extensible tree-sitter extractor plugin for Java source files."""

from __future__ import annotations

import tree_sitter_java
from tree_sitter import Language as TSLanguage
from tree_sitter import Parser

from arch_lens.core.languages.base import BaseLanguageExtractor
from arch_lens.core.models import Language, ModuleInfo, UniversalRole

_JAVA_LANGUAGE = TSLanguage(tree_sitter_java.language())


class JavaExtractor(BaseLanguageExtractor):
    """Pluggable Java AST extractor backed by pre-built `tree-sitter-java` wheel."""

    language = Language.JAVA
    extensions = (".java",)

    def __init__(self) -> None:
        self._parser = Parser(_JAVA_LANGUAGE)

    def extract(self, rel_path: str, source_bytes: bytes) -> ModuleInfo:
        tree = self._parser.parse(source_bytes)
        line_count = source_bytes.count(b"\n") + (
            1 if source_bytes and not source_bytes.endswith(b"\n") else 0
        )
        module_name = rel_path.removesuffix(".java").replace("/", ".")
        role = (
            UniversalRole.PORT_CONTRACT
            if "interface_declaration" in {c.type for c in tree.root_node.named_children}
            else UniversalRole.UNKNOWN
        )

        return ModuleInfo(
            file_path=rel_path,
            module_name=module_name,
            language=Language.JAVA,
            universal_role=role,
            role_evidence=["java_ast_stub"],
            line_count=line_count,
            role_summary=f"Java module ({rel_path.rsplit('/', 1)[-1]})",
            is_key_file=True,
        )
