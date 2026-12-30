"""Extensible tree-sitter extractor plugin for TypeScript / TSX source files."""

from __future__ import annotations

import tree_sitter_typescript
from tree_sitter import Language as TSLanguage
from tree_sitter import Parser

from arch_lens.core.languages.base import BaseLanguageExtractor
from arch_lens.core.models import Language, ModuleInfo, UniversalRole

_TS_LANGUAGE = TSLanguage(tree_sitter_typescript.language_typescript())
_TSX_LANGUAGE = TSLanguage(tree_sitter_typescript.language_tsx())


class TypeScriptExtractor(BaseLanguageExtractor):
    """Pluggable TypeScript/TSX AST extractor backed by `tree-sitter-typescript` wheel."""

    language = Language.TYPESCRIPT
    extensions = (".ts", ".tsx")

    def __init__(self) -> None:
        self._ts_parser = Parser(_TS_LANGUAGE)
        self._tsx_parser = Parser(_TSX_LANGUAGE)

    def extract(self, rel_path: str, source_bytes: bytes) -> ModuleInfo:
        parser = self._tsx_parser if rel_path.endswith(".tsx") else self._ts_parser
        tree = parser.parse(source_bytes)
        line_count = source_bytes.count(b"\n") + (
            1 if source_bytes and not source_bytes.endswith(b"\n") else 0
        )
        stem = rel_path.removesuffix(".tsx").removesuffix(".ts")
        module_name = stem.replace("/", ".")
        is_contract = rel_path.endswith(".d.ts") or "interface_declaration" in {
            c.type for c in tree.root_node.named_children
        }
        role = UniversalRole.PORT_CONTRACT if is_contract else UniversalRole.UNKNOWN

        return ModuleInfo(
            file_path=rel_path,
            module_name=module_name,
            language=Language.TYPESCRIPT,
            universal_role=role,
            role_evidence=["typescript_ast_stub"],
            line_count=line_count,
            role_summary=f"TypeScript module ({rel_path.rsplit('/', 1)[-1]})",
            is_key_file=not rel_path.endswith(".d.ts"),
        )
