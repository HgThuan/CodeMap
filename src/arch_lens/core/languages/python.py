"""Complete tree-sitter AST extractor for Python source files."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import tree_sitter_python
from tree_sitter import Language as TSLanguage
from tree_sitter import Node, Parser

from arch_lens.core.languages.base import BaseLanguageExtractor
from arch_lens.core.models import (
    AccessMode,
    CallSite,
    ConcurrencyKind,
    ConcurrencyPrimitive,
    EntryPoint,
    EntryPointKind,
    ImportInfo,
    Language,
    ModuleInfo,
    ResourceAccess,
    SymbolSignature,
    UniversalRole,
)

_PY_LANGUAGE = TSLanguage(tree_sitter_python.language())

_HTTP_METHODS: frozenset[str] = frozenset(
    {"get", "post", "put", "patch", "delete", "options", "head"}
)
_CLI_DECORATOR_SUFFIXES: frozenset[str] = frozenset({"command"})
_TASK_DECORATOR_NAMES: frozenset[str] = frozenset({"task", "shared_task", "actor", "job"})
_CRON_DECORATOR_NAMES: frozenset[str] = frozenset(
    {"scheduled_job", "periodic_task", "cron", "crontab", "scheduled"}
)
_CONSUMER_DECORATOR_NAMES: frozenset[str] = frozenset(
    {"subscribe", "on", "listen", "consumer", "event_handler", "event"}
)

_PRODUCER_METHODS: frozenset[str] = frozenset(
    {"send", "produce", "basic_publish", "publish", "emit", "xadd"}
)
_CONSUMER_METHODS: frozenset[str] = frozenset({"subscribe", "basic_consume", "psubscribe"})
_LOCK_CONSTRUCTORS: frozenset[str] = frozenset(
    {"Lock", "RLock", "Semaphore", "BoundedSemaphore", "Redlock"}
)

_DB_DRIVER_MODULES: frozenset[str] = frozenset(
    {
        "sqlalchemy",
        "sqlmodel",
        "sqlite3",
        "psycopg",
        "psycopg2",
        "asyncpg",
        "pymongo",
        "motor",
        "peewee",
        "tortoise",
    }
)
_INFRA_MODULES: frozenset[str] = _DB_DRIVER_MODULES | frozenset(
    {
        "redis",
        "httpx",
        "requests",
        "aiohttp",
        "boto3",
        "botocore",
        "kafka",
        "aiokafka",
        "confluent_kafka",
        "pika",
        "aio_pika",
        "celery",
        "dramatiq",
        "grpc",
        "subprocess",
        "shutil",
        "pathspec",
        "tomllib",
        "tree_sitter",
        "tree_sitter_python",
        "tree_sitter_java",
        "tree_sitter_typescript",
    }
)
_INGRESS_MODULES: frozenset[str] = frozenset(
    {"fastapi", "flask", "starlette", "litestar", "typer", "click", "mcp"}
)
_MODEL_BASES: frozenset[str] = frozenset(
    {
        "BaseModel",
        "StrictModel",
        "SQLModel",
        "DeclarativeBase",
        "Base",
        "Model",
        "Document",
        "Enum",
        "StrEnum",
        "IntEnum",
        "TypedDict",
    }
)
_ORM_BASES: frozenset[str] = frozenset({"DeclarativeBase", "Base", "SQLModel", "Model", "Document"})
_CBV_VIEW_BASES: frozenset[str] = frozenset(
    {
        "APIView",
        "GenericAPIView",
        "ViewSet",
        "GenericViewSet",
        "ModelViewSet",
        "ReadOnlyModelViewSet",
        "View",
        "TemplateView",
        "ListView",
        "DetailView",
        "CreateView",
        "UpdateView",
        "DeleteView",
        "MethodView",
    }
)
_CBV_ACTION_TO_HTTP: dict[str, str] = {
    "get": "GET",
    "post": "POST",
    "put": "PUT",
    "patch": "PATCH",
    "delete": "DELETE",
    "list": "GET",
    "retrieve": "GET",
    "create": "POST",
    "update": "PUT",
    "partial_update": "PATCH",
    "destroy": "DELETE",
}

_SQL_WRITE_RE = re.compile(
    r"\b(?:INSERT\s+INTO|UPDATE|DELETE\s+FROM)\s+[`\"']?([a-zA-Z_][a-zA-Z0-9_]*)",
    re.IGNORECASE,
)
_SQL_READ_RE = re.compile(
    r"\bSELECT\b[\s\S]{1,200}?\bFROM\s+[`\"']?([a-zA-Z_][a-zA-Z0-9_]*)",
    re.IGNORECASE,
)


@dataclass(slots=True)
class _ExtractionContext:
    rel_path: str
    module_name: str
    imports: list[ImportInfo] = field(default_factory=list)
    symbols: list[SymbolSignature] = field(default_factory=list)
    entry_points: list[EntryPoint] = field(default_factory=list)
    call_sites: list[CallSite] = field(default_factory=list)
    concurrency: list[ConcurrencyPrimitive] = field(default_factory=list)
    resources: list[ResourceAccess] = field(default_factory=list)
    mutable_globals: set[str] = field(default_factory=set)
    imported_roots: set[str] = field(default_factory=set)
    router_prefixes: dict[str, str] = field(default_factory=dict)


def derive_python_module_name(rel_path: str) -> str:
    """Convert a relative POSIX path into a canonical dotted Python module name."""
    cleaned = rel_path.removesuffix(".py")
    parts = [p for p in cleaned.split("/") if p]
    if parts and parts[0] == "src" and len(parts) > 1:
        parts = parts[1:]
    if len(parts) > 1 and parts[-1] == "__init__":
        parts = parts[:-1]
    return ".".join(parts) if parts else "root"


def _node_text(node: Node | None) -> str:
    if node is None or node.text is None:
        return ""
    return node.text.decode("utf-8", errors="replace")


def _unquote_string(raw: str) -> str:
    stripped = raw.strip()
    for prefix in ("r", "u", "b", "f", "rf", "fr", "rb", "br"):
        if stripped.lower().startswith(prefix) and len(stripped) > len(prefix):
            rest = stripped[len(prefix) :]
            if rest.startswith(('"""', "'''", '"', "'")):
                stripped = rest
                break
    for quote in ('"""', "'''", '"', "'"):
        if (
            stripped.startswith(quote)
            and stripped.endswith(quote)
            and len(stripped) >= 2 * len(quote)
        ):
            return stripped[len(quote) : -len(quote)]
    return stripped


def _extract_docstring_summary(body_node: Node | None) -> str | None:
    if body_node is None:
        return None
    named = [c for c in body_node.named_children if c.type != "comment"]
    if not named:
        return None
    first = named[0]
    str_node: Node | None = None
    if first.type == "expression_statement" and first.named_children:
        candidate = first.named_children[0]
        if candidate.type == "string":
            str_node = candidate
    elif first.type == "string":
        str_node = first
    if str_node is None:
        return None

    content = _unquote_string(_node_text(str_node)).strip()
    if not content:
        return None
    first_line = next((line.strip() for line in content.splitlines() if line.strip()), "")
    return first_line[:140] if first_line else None


def _unwrap_type_annotation(raw_type: str) -> str:
    """Extract core class/protocol name from `Annotated[T, ...]`, `T | None`, `Optional[T]`."""
    cleaned = raw_type.strip()
    if not cleaned:
        return ""

    if cleaned.startswith(("Annotated[", "typing.Annotated[")):
        inner = cleaned[cleaned.find("[") + 1 : cleaned.rfind("]")]
        cleaned = inner.split(",", 1)[0].strip()

    for wrapper in ("Optional[", "typing.Optional[", "ClassVar["):
        if cleaned.startswith(wrapper) and cleaned.endswith("]"):
            cleaned = cleaned[len(wrapper) : -1].strip()

    if "|" in cleaned:
        parts = [p.strip() for p in cleaned.split("|") if p.strip() not in {"None", "NoneType"}]
        if parts:
            cleaned = parts[0]

    if "[" in cleaned:
        cleaned = cleaned.split("[", 1)[0].strip()

    return cleaned


class PythonExtractor(BaseLanguageExtractor):
    """Tree-sitter powered static analyzer for Python 3.12+ codebases."""

    language = Language.PYTHON
    extensions = (".py",)

    def __init__(self) -> None:
        self._parser = Parser(_PY_LANGUAGE)

    def extract(self, rel_path: str, source_bytes: bytes) -> ModuleInfo:
        tree = self._parser.parse(source_bytes)
        root = tree.root_node
        module_name = derive_python_module_name(rel_path)
        line_count = source_bytes.count(b"\n") + (
            1 if source_bytes and not source_bytes.endswith(b"\n") else 0
        )
        module_doc = _extract_docstring_summary(root)

        ctx = _ExtractionContext(rel_path=rel_path, module_name=module_name)
        self._collect_top_level_globals(root, ctx)
        self._walk_top_level(root, ctx)

        primary_role, secondary_roles, evidence, smells = self._classify_universal_role(
            rel_path=rel_path,
            line_count=line_count,
            ctx=ctx,
        )
        is_key_file = not (
            rel_path.endswith("__init__.py")
            and line_count <= 12
            and not ctx.symbols
            and not ctx.entry_points
        )
        role_summary = self._build_role_summary(
            rel_path=rel_path,
            module_doc=module_doc,
            primary_role=primary_role,
            ctx=ctx,
            is_key_file=is_key_file,
        )

        return ModuleInfo(
            file_path=rel_path,
            module_name=module_name,
            language=Language.PYTHON,
            universal_role=primary_role,
            secondary_roles=secondary_roles,
            role_evidence=evidence,
            architectural_smells=smells,
            line_count=line_count,
            role_summary=role_summary,
            is_key_file=is_key_file,
            imports=ctx.imports,
            symbols=ctx.symbols,
            entry_points=ctx.entry_points,
            call_sites=ctx.call_sites,
            concurrency_primitives=ctx.concurrency,
            resource_accesses=ctx.resources,
        )

    def _collect_top_level_globals(self, root: Node, ctx: _ExtractionContext) -> None:
        for child in root.named_children:
            assign = self._unwrap_assignment(child)
            if assign is None:
                continue
            left = assign.child_by_field_name("left")
            right = assign.child_by_field_name("right")
            if left is not None and left.type == "identifier":
                name = _node_text(left)
                if right is not None and right.type in {"dictionary", "list", "set", "call"}:
                    if name.isupper() or name.startswith("_"):
                        ctx.mutable_globals.add(name)
                    if right.type == "call":
                        self._check_lock_assignment(
                            var_name=name,
                            call_node=right,
                            enclosing_symbol=f"{ctx.module_name}.<module>",
                            ctx=ctx,
                        )
                        fn_leaf = _node_text(right.child_by_field_name("function")).split(".")[-1]
                        if fn_leaf in {"APIRouter", "Blueprint", "Router"}:
                            prefix = self._extract_kwarg_string(
                                right, "prefix"
                            ) or self._extract_kwarg_string(right, "url_prefix")
                            if prefix:
                                ctx.router_prefixes[name] = prefix.rstrip("/")

    def _walk_top_level(self, root: Node, ctx: _ExtractionContext) -> None:
        module_scope = f"{ctx.module_name}.<module>"
        for child in root.named_children:
            if child.type in {"import_statement", "import_from_statement"}:
                self._extract_import(child, ctx)
            elif child.type == "decorated_definition":
                decorators = [c for c in child.named_children if c.type == "decorator"]
                definition = child.child_by_field_name("definition")
                if definition is None:
                    for c in child.named_children:
                        if c.type in {"class_definition", "function_definition"}:
                            definition = c
                            break
                if definition is not None:
                    if definition.type == "class_definition":
                        self._extract_class(definition, decorators, ctx)
                    elif definition.type == "function_definition":
                        self._extract_function(definition, decorators, ctx, parent_class=None)
            elif child.type == "class_definition":
                self._extract_class(child, [], ctx)
            elif child.type == "function_definition":
                self._extract_function(child, [], ctx, parent_class=None)
            elif child.type == "if_statement":
                if self._is_main_guard(child):
                    main_qname = f"{ctx.module_name}.__main__"
                    ctx.entry_points.append(
                        EntryPoint(
                            id=f"main:{ctx.rel_path}",
                            kind=EntryPointKind.MAIN,
                            name="__main__",
                            qualified_name=main_qname,
                            file_path=ctx.rel_path,
                            line=child.start_point[0] + 1,
                            framework="python",
                        )
                    )
                    consequence = child.child_by_field_name("consequence")
                    if consequence is not None:
                        self._scan_statements_for_calls(consequence, main_qname, {}, ctx)
                else:
                    self._scan_statements_for_calls(child, module_scope, {}, ctx)
            else:
                self._scan_statements_for_calls(child, module_scope, {}, ctx)

    def _extract_import(self, node: Node, ctx: _ExtractionContext) -> None:
        line = node.start_point[0] + 1
        if node.type == "import_statement":
            for child in node.named_children:
                if child.type == "dotted_name":
                    raw_mod = _node_text(child)
                    ctx.imported_roots.add(raw_mod.split(".", 1)[0])
                    ctx.imports.append(ImportInfo(raw_module=raw_mod, line=line))
                elif child.type == "aliased_import":
                    name_node = child.child_by_field_name("name")
                    alias_node = child.child_by_field_name("alias")
                    raw_mod = _node_text(name_node)
                    ctx.imported_roots.add(raw_mod.split(".", 1)[0])
                    ctx.imports.append(
                        ImportInfo(
                            raw_module=raw_mod,
                            alias=_node_text(alias_node) or None,
                            line=line,
                        )
                    )
        elif node.type == "import_from_statement":
            mod_node = node.child_by_field_name("module_name")
            is_relative = False
            level = 0
            raw_mod = ""
            if mod_node is not None:
                if mod_node.type == "relative_import":
                    is_relative = True
                    for sub in mod_node.named_children:
                        if sub.type == "import_prefix":
                            level = _node_text(sub).count(".")
                        elif sub.type == "dotted_name":
                            raw_mod = _node_text(sub)
                else:
                    raw_mod = _node_text(mod_node)
                    if raw_mod:
                        ctx.imported_roots.add(raw_mod.split(".", 1)[0])

            plain_names: list[str] = []
            for name_child in node.children_by_field_name("name"):
                if name_child.type == "aliased_import":
                    orig = _node_text(name_child.child_by_field_name("name"))
                    alias = _node_text(name_child.child_by_field_name("alias"))
                    ctx.imports.append(
                        ImportInfo(
                            raw_module=raw_mod,
                            imported_names=[orig] if orig else [],
                            alias=alias or None,
                            is_relative=is_relative,
                            level=level,
                            line=line,
                        )
                    )
                else:
                    orig = _node_text(name_child)
                    if orig:
                        plain_names.append(orig)

            for child in node.named_children:
                if child.type == "wildcard_import":
                    plain_names.append("*")

            if plain_names or not node.children_by_field_name("name"):
                ctx.imports.append(
                    ImportInfo(
                        raw_module=raw_mod,
                        imported_names=plain_names,
                        is_relative=is_relative,
                        level=level,
                        line=line,
                    )
                )

    def _extract_class(self, node: Node, decorators: list[Node], ctx: _ExtractionContext) -> None:
        name_node = node.child_by_field_name("name")
        cls_name = _node_text(name_node)
        if not cls_name:
            return

        qname = f"{ctx.module_name}.{cls_name}"
        dec_texts = [_node_text(d).lstrip("@").strip() for d in decorators]

        bases: list[str] = []
        super_node = node.child_by_field_name("superclasses")
        if super_node is not None:
            for arg in super_node.named_children:
                if arg.type == "keyword_argument":
                    val = arg.child_by_field_name("value")
                    if val is not None and "ABCMeta" in _node_text(val):
                        bases.append("ABCMeta")
                else:
                    bases.append(_node_text(arg))

        body = node.child_by_field_name("body")
        doc_summary = _extract_docstring_summary(body)
        fields: list[str] = []
        attr_types: dict[str, str] = {}
        has_abstract_method = False

        if body is not None:
            for stmt in body.named_children:
                assign = self._unwrap_assignment(stmt)
                if assign is not None:
                    left = assign.child_by_field_name("left")
                    type_node = assign.child_by_field_name("type")
                    right = assign.child_by_field_name("right")
                    if left is not None and left.type == "identifier":
                        fname = _node_text(left)
                        if fname == "__tablename__" and right is not None:
                            tname = _unquote_string(_node_text(right))
                            fields.append(f"__tablename__={tname}")
                        elif not fname.startswith("__"):
                            raw_t = _node_text(type_node)
                            if raw_t:
                                fields.append(f"{fname}: {raw_t}")
                                core_t = _unwrap_type_annotation(raw_t)
                                if core_t:
                                    attr_types[f"self.{fname}"] = core_t
                            elif right is not None and any(
                                tok in _node_text(right)
                                for tok in ("Column(", "mapped_column(", "Field(")
                            ):
                                fields.append(fname)

        base_short_names = {b.split(".")[-1].split("[")[0] for b in bases}
        is_protocol = "Protocol" in base_short_names
        is_abstract = bool({"ABC", "ABCMeta"} & base_short_names)

        class_sig = SymbolSignature(
            name=cls_name,
            qualified_name=qname,
            kind="class",
            file_path=ctx.rel_path,
            line_start=node.start_point[0] + 1,
            line_end=node.end_point[0] + 1,
            decorators=dec_texts,
            bases=bases,
            fields=fields,
            attribute_types=attr_types,
            is_abstract=is_abstract,
            is_protocol=is_protocol,
            is_public=not cls_name.startswith("_"),
            docstring_summary=doc_summary,
        )
        ctx.symbols.append(class_sig)

        if body is not None:
            for stmt in body.named_children:
                if stmt.type == "decorated_definition":
                    m_decs = [c for c in stmt.named_children if c.type == "decorator"]
                    m_def = stmt.child_by_field_name("definition")
                    if m_def is None:
                        m_def = next(
                            (c for c in stmt.named_children if c.type == "function_definition"),
                            None,
                        )
                    if m_def is not None and m_def.type == "function_definition":
                        m_sig = self._extract_function(m_def, m_decs, ctx, parent_class=class_sig)
                        if m_sig and m_sig.is_abstract:
                            has_abstract_method = True
                elif stmt.type == "function_definition":
                    m_sig = self._extract_function(stmt, [], ctx, parent_class=class_sig)
                    if m_sig and m_sig.is_abstract:
                        has_abstract_method = True

        if has_abstract_method:
            class_sig.is_abstract = True

    def _extract_function(
        self,
        node: Node,
        decorators: list[Node],
        ctx: _ExtractionContext,
        parent_class: SymbolSignature | None,
    ) -> SymbolSignature | None:
        name_node = node.child_by_field_name("name")
        fn_name = _node_text(name_node)
        if not fn_name:
            return None

        is_async = any(
            c.type == "async" or _node_text(c) == "async" for c in node.children if not c.is_named
        )
        qname = (
            f"{parent_class.qualified_name}.{fn_name}"
            if parent_class is not None
            else f"{ctx.module_name}.{fn_name}"
        )
        dec_texts = [_node_text(d).lstrip("@").strip() for d in decorators]

        params_node = node.child_by_field_name("parameters")
        params_formatted, param_types, di_calls = self._parse_parameters(params_node)
        for dep_target, dep_line in di_calls:
            ctx.call_sites.append(
                CallSite(
                    caller=qname,
                    callee=dep_target,
                    file_path=ctx.rel_path,
                    line=dep_line,
                )
            )

        ret_node = node.child_by_field_name("return_type")
        return_type = _node_text(ret_node) or None
        body = node.child_by_field_name("body")
        doc_summary = _extract_docstring_summary(body)

        is_abstract_method = any(
            d.endswith("abstractmethod") for d in dec_texts
        ) or self._body_raises_not_implemented(body)

        local_attr_types = dict(param_types)
        if parent_class is not None:
            local_attr_types.update(parent_class.attribute_types)
            if fn_name == "__init__" and body is not None:
                self._extract_init_self_bindings(
                    body, param_types, parent_class.attribute_types, local_attr_types, qname, ctx
                )

        sig = SymbolSignature(
            name=fn_name,
            qualified_name=qname,
            kind="method" if parent_class is not None else "function",
            file_path=ctx.rel_path,
            line_start=node.start_point[0] + 1,
            line_end=node.end_point[0] + 1,
            parameters=params_formatted,
            return_type=return_type,
            decorators=dec_texts,
            attribute_types=local_attr_types,
            is_async=is_async,
            is_abstract=is_abstract_method,
            is_public=not fn_name.startswith("_") or fn_name == "__call__",
            docstring_summary=doc_summary,
        )
        ctx.symbols.append(sig)

        self._detect_decorator_entrypoints_and_concurrency(decorators, sig, ctx)
        if parent_class is not None:
            self._detect_cbv_entrypoint(parent_class, sig, ctx)
        if body is not None:
            self._scan_statements_for_calls(body, qname, local_attr_types, ctx)
            sig.attribute_types.update(local_attr_types)

        return sig

    def _parse_parameters(
        self, params_node: Node | None
    ) -> tuple[list[str], dict[str, str], list[tuple[str, int]]]:
        formatted: list[str] = []
        param_types: dict[str, str] = {}
        di_calls: list[tuple[str, int]] = []
        if params_node is None:
            return formatted, param_types, di_calls

        for child in params_node.named_children:
            raw = _node_text(child).strip()
            if not raw:
                continue
            formatted.append(raw)

            pname = ""
            ptype_raw = ""
            if child.type == "identifier":
                pname = raw
            elif child.type == "default_parameter":
                first_id = next((c for c in child.named_children if c.type == "identifier"), None)
                if first_id is not None:
                    pname = _node_text(first_id)
            elif child.type in {"typed_parameter", "typed_default_parameter"}:
                first_id = next((c for c in child.named_children if c.type == "identifier"), None)
                t_node = child.child_by_field_name("type")
                if first_id is not None:
                    pname = _node_text(first_id)
                if t_node is not None:
                    ptype_raw = _node_text(t_node)

            if pname and pname not in {"self", "cls"} and ptype_raw:
                core_t = _unwrap_type_annotation(ptype_raw)
                if core_t:
                    param_types[pname] = core_t

            dep_match = re.search(r"\bDepends\(\s*([a-zA-Z_][a-zA-Z0-9_.]*)\s*\)", raw)
            if dep_match:
                dep_fn = dep_match.group(1)
                di_calls.append((dep_fn, child.start_point[0] + 1))
                if pname and pname not in param_types:
                    param_types[pname] = f"@return_of:{dep_fn}"

        return formatted, param_types, di_calls

    def _extract_init_self_bindings(
        self,
        body: Node,
        param_types: dict[str, str],
        class_attrs: dict[str, str],
        local_attrs: dict[str, str],
        enclosing_symbol: str,
        ctx: _ExtractionContext,
    ) -> None:
        for stmt in body.named_children:
            assign = self._unwrap_assignment(stmt)
            if assign is None:
                continue
            left = assign.child_by_field_name("left")
            type_node = assign.child_by_field_name("type")
            right = assign.child_by_field_name("right")
            if left is None or left.type != "attribute":
                continue
            lhs_text = _node_text(left)
            if not lhs_text.startswith("self."):
                continue

            if type_node is not None:
                core_t = _unwrap_type_annotation(_node_text(type_node))
                if core_t:
                    class_attrs[lhs_text] = core_t
                    local_attrs[lhs_text] = core_t

            if right is not None:
                if right.type == "identifier":
                    rhs_name = _node_text(right)
                    if rhs_name in param_types:
                        class_attrs[lhs_text] = param_types[rhs_name]
                        local_attrs[lhs_text] = param_types[rhs_name]
                elif right.type == "call":
                    fn_node = right.child_by_field_name("function")
                    callee_name = _node_text(fn_node)
                    short_callee = callee_name.split(".")[-1]
                    if short_callee and short_callee[0].isupper():
                        class_attrs[lhs_text] = short_callee
                        local_attrs[lhs_text] = short_callee
                    self._check_lock_assignment(lhs_text, right, enclosing_symbol, ctx)

    def _detect_decorator_entrypoints_and_concurrency(
        self,
        decorators: list[Node],
        sig: SymbolSignature,
        ctx: _ExtractionContext,
    ) -> None:
        for dec_node in decorators:
            expr = dec_node.named_children[0] if dec_node.named_children else None
            if expr is None:
                continue
            line = dec_node.start_point[0] + 1

            call_node = expr if expr.type == "call" else None
            target_node = (
                call_node.child_by_field_name("function") if call_node is not None else expr
            )
            target_text = _node_text(target_node)
            parts = target_text.split(".")
            leaf = parts[-1].lower()
            first_str_arg = self._first_string_arg(call_node)

            # 1. HTTP Routes (@app.get("/orders"), @router.post("/pay"), @bp.route("/x"))
            if leaf in _HTTP_METHODS:
                raw_route = first_str_arg if first_str_arg is not None else f"/{sig.name}"
                prefix = ctx.router_prefixes.get(parts[0], "") if parts else ""
                route_path = self._join_route_prefix(prefix, raw_route)
                method = leaf.upper()
                fw = self._infer_http_framework(ctx)
                ep_id = self._unique_http_ep_id(method, route_path, sig.name, ctx)
                ctx.entry_points.append(
                    EntryPoint(
                        id=ep_id,
                        kind=EntryPointKind.HTTP_ROUTE,
                        name=sig.name,
                        qualified_name=sig.qualified_name,
                        file_path=ctx.rel_path,
                        line=line,
                        http_method=method,
                        route_path=route_path,
                        framework=fw,
                    )
                )
                continue

            if leaf in {"route", "api_route", "api_view"}:
                raw_route = first_str_arg if first_str_arg is not None else f"/{sig.name}"
                prefix = ctx.router_prefixes.get(parts[0], "") if parts else ""
                route_path = self._join_route_prefix(prefix, raw_route)
                method = (
                    self._extract_methods_kwarg(call_node)
                    or (self._extract_first_list_string(call_node) if leaf == "api_view" else None)
                    or "GET"
                )
                fw = "django" if leaf == "api_view" else self._infer_http_framework(ctx)
                ep_id = self._unique_http_ep_id(method, route_path, sig.name, ctx)
                ctx.entry_points.append(
                    EntryPoint(
                        id=ep_id,
                        kind=EntryPointKind.HTTP_ROUTE,
                        name=sig.name,
                        qualified_name=sig.qualified_name,
                        file_path=ctx.rel_path,
                        line=line,
                        http_method=method,
                        route_path=route_path,
                        framework=fw,
                    )
                )
                continue

            # 2. CLI Commands (@app.command(), @click.command()) or MCP Tools (@mcp.tool())
            if leaf in _CLI_DECORATOR_SUFFIXES:
                cmd_name = first_str_arg or sig.name.replace("_", "-")
                fw = (
                    "click"
                    if "click" in ctx.imported_roots and "typer" not in ctx.imported_roots
                    else "typer"
                )
                ctx.entry_points.append(
                    EntryPoint(
                        id=f"cli:{cmd_name}",
                        kind=EntryPointKind.CLI_COMMAND,
                        name=sig.name,
                        qualified_name=sig.qualified_name,
                        file_path=ctx.rel_path,
                        line=line,
                        command_name=cmd_name,
                        framework=fw,
                    )
                )
                continue

            if leaf == "tool" and ("mcp" in ctx.imported_roots or len(parts) >= 2):
                tool_name = first_str_arg or sig.name
                ctx.entry_points.append(
                    EntryPoint(
                        id=f"mcp:{tool_name}",
                        kind=EntryPointKind.HTTP_ROUTE,
                        name=sig.name,
                        qualified_name=sig.qualified_name,
                        file_path=ctx.rel_path,
                        line=line,
                        http_method="MCP_TOOL",
                        route_path=f"mcp://{tool_name}",
                        framework="fastmcp",
                    )
                )
                continue

            # 3. Background Tasks (@celery.task, @shared_task, @dramatiq.actor)
            if leaf in _TASK_DECORATOR_NAMES:
                lib = "celery" if "celery" in ctx.imported_roots or "task" in leaf else leaf
                channel = f"task:{sig.name}"
                ctx.entry_points.append(
                    EntryPoint(
                        id=f"task:{sig.qualified_name}",
                        kind=EntryPointKind.BACKGROUND_TASK,
                        name=sig.name,
                        qualified_name=sig.qualified_name,
                        file_path=ctx.rel_path,
                        line=line,
                        channel=channel,
                        framework=lib,
                    )
                )
                ctx.concurrency.append(
                    ConcurrencyPrimitive(
                        id=f"bg:{ctx.rel_path}:{line}",
                        kind=ConcurrencyKind.BACKGROUND_TASK,
                        symbol=sig.qualified_name,
                        file_path=ctx.rel_path,
                        line=line,
                        library=lib,
                        channel_or_topic=channel,
                        target_callable=sig.qualified_name,
                        detail=f"@{target_text}",
                    )
                )
                continue

            # 4. Cron / Scheduled Jobs
            if leaf in _CRON_DECORATOR_NAMES:
                sched = first_str_arg or "scheduled"
                ctx.entry_points.append(
                    EntryPoint(
                        id=f"cron:{sig.qualified_name}",
                        kind=EntryPointKind.CRON_JOB,
                        name=sig.name,
                        qualified_name=sig.qualified_name,
                        file_path=ctx.rel_path,
                        line=line,
                        schedule=sched,
                        framework="scheduler",
                    )
                )
                ctx.concurrency.append(
                    ConcurrencyPrimitive(
                        id=f"cron:{ctx.rel_path}:{line}",
                        kind=ConcurrencyKind.CRON_JOB,
                        symbol=sig.qualified_name,
                        file_path=ctx.rel_path,
                        line=line,
                        library="scheduler",
                        detail=f"@{target_text}({sched})",
                    )
                )
                continue

            # 5. Event Consumers (@bus.subscribe("order.created"))
            if leaf in _CONSUMER_DECORATOR_NAMES:
                topic = first_str_arg or sig.name
                ctx.entry_points.append(
                    EntryPoint(
                        id=f"event:{topic}:{sig.name}",
                        kind=EntryPointKind.EVENT_CONSUMER,
                        name=sig.name,
                        qualified_name=sig.qualified_name,
                        file_path=ctx.rel_path,
                        line=line,
                        channel=topic,
                        framework=parts[0] if parts else "events",
                    )
                )
                ctx.concurrency.append(
                    ConcurrencyPrimitive(
                        id=f"consumer:{ctx.rel_path}:{line}",
                        kind=ConcurrencyKind.EVENT_CONSUMER,
                        symbol=sig.qualified_name,
                        file_path=ctx.rel_path,
                        line=line,
                        library=parts[0] if parts else "events",
                        channel_or_topic=topic,
                        target_callable=sig.qualified_name,
                    )
                )

    def _scan_statements_for_calls(
        self,
        node: Node,
        enclosing_symbol: str,
        local_attr_types: dict[str, str],
        ctx: _ExtractionContext,
    ) -> None:
        stack: list[Node] = [node]
        while stack:
            current = stack.pop()
            if current is not node and current.type == "decorated_definition":
                decs = [c for c in current.named_children if c.type == "decorator"]
                defn = current.child_by_field_name("definition")
                if defn is not None and defn.type == "function_definition":
                    self._extract_function(defn, decs, ctx, parent_class=None)
                continue

            if current is not node and current.type in {
                "function_definition",
                "class_definition",
            }:
                continue

            if current.type in {"import_statement", "import_from_statement"}:
                self._extract_import(current, ctx)
                continue

            if current.type == "global_statement":
                for id_child in current.named_children:
                    gname = _node_text(id_child)
                    if gname:
                        ctx.resources.append(
                            ResourceAccess(
                                resource_name=f"global:{gname}",
                                resource_type="shared_state",
                                access_mode=AccessMode.WRITE,
                                symbol=enclosing_symbol,
                                file_path=ctx.rel_path,
                                line=current.start_point[0] + 1,
                            )
                        )

            assign = self._unwrap_assignment(current)
            if assign is not None:
                left = assign.child_by_field_name("left")
                type_node = assign.child_by_field_name("type")
                right = assign.child_by_field_name("right")
                if left is not None and left.type == "identifier" and type_node is not None:
                    core_t = _unwrap_type_annotation(_node_text(type_node))
                    if core_t:
                        local_attr_types[_node_text(left)] = core_t
                if left is not None and left.type == "subscript":
                    base_obj = _node_text(left.child_by_field_name("value"))
                    if base_obj in ctx.mutable_globals:
                        ctx.resources.append(
                            ResourceAccess(
                                resource_name=f"global:{base_obj}",
                                resource_type="shared_state",
                                access_mode=AccessMode.WRITE,
                                symbol=enclosing_symbol,
                                file_path=ctx.rel_path,
                                line=assign.start_point[0] + 1,
                            )
                        )
                if (
                    left is not None
                    and left.type == "identifier"
                    and right is not None
                    and right.type == "call"
                ):
                    lhs_var = _node_text(left)
                    ctor_text = _node_text(right.child_by_field_name("function"))
                    ctor_short = ctor_text.split(".")[-1]
                    if ctor_short and ctor_short[0].isupper():
                        local_attr_types.setdefault(lhs_var, ctor_short)
                    elif ctor_text and not ctor_short.startswith("_") and "(" not in ctor_text:
                        local_attr_types.setdefault(lhs_var, f"@return_of:{ctor_text}")
                    self._check_lock_assignment(lhs_var, right, enclosing_symbol, ctx)

            if current.type == "call":
                self._process_call_node(current, enclosing_symbol, local_attr_types, ctx)

            stack.extend(reversed(current.named_children))

    def _process_call_node(
        self,
        call_node: Node,
        enclosing_symbol: str,
        local_attr_types: dict[str, str],
        ctx: _ExtractionContext,
    ) -> None:
        fn_node = call_node.child_by_field_name("function")
        callee = _node_text(fn_node).strip()
        if not callee:
            return

        line = call_node.start_point[0] + 1
        is_awaited = call_node.parent is not None and call_node.parent.type == "await"

        ctx.call_sites.append(
            CallSite(
                caller=enclosing_symbol,
                callee=callee,
                file_path=ctx.rel_path,
                line=line,
                is_awaited=is_awaited,
            )
        )

        self._detect_call_concurrency(call_node, callee, enclosing_symbol, line, ctx)
        self._detect_call_resources(
            call_node, callee, enclosing_symbol, local_attr_types, line, ctx
        )

    def _detect_call_concurrency(
        self,
        call_node: Node,
        callee: str,
        enclosing_symbol: str,
        line: int,
        ctx: _ExtractionContext,
    ) -> None:
        parts = callee.split(".")
        leaf = parts[-1]
        prefix = ".".join(parts[:-1])
        first_str = self._first_string_arg(call_node)

        # Thread / Process pool spawns
        if leaf in {"Thread", "Process"}:
            target = self._extract_kwarg_expr(call_node, "target")
            if target:
                ctx.call_sites.append(
                    CallSite(
                        caller=enclosing_symbol,
                        callee=target,
                        file_path=ctx.rel_path,
                        line=line,
                    )
                )
            ctx.concurrency.append(
                ConcurrencyPrimitive(
                    id=f"thread:{ctx.rel_path}:{line}",
                    kind=ConcurrencyKind.THREAD_SPAWN,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                    library="threading" if leaf == "Thread" else "multiprocessing",
                    target_callable=target,
                    detail=f"{callee}(target={target or '?'})",
                )
            )
            return

        if leaf in {"ThreadPoolExecutor", "ProcessPoolExecutor"}:
            ctx.concurrency.append(
                ConcurrencyPrimitive(
                    id=f"pool:{ctx.rel_path}:{line}",
                    kind=ConcurrencyKind.THREAD_SPAWN,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                    library="concurrent.futures",
                    detail=callee,
                )
            )
            return

        if leaf == "submit":
            first_arg = self._first_positional_expr(call_node)
            if first_arg:
                ctx.call_sites.append(
                    CallSite(
                        caller=enclosing_symbol,
                        callee=first_arg,
                        file_path=ctx.rel_path,
                        line=line,
                    )
                )
            ctx.concurrency.append(
                ConcurrencyPrimitive(
                    id=f"submit:{ctx.rel_path}:{line}",
                    kind=ConcurrencyKind.THREAD_SPAWN,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                    library="concurrent.futures",
                    target_callable=first_arg,
                    detail=f"{callee}({first_arg or '?'})",
                )
            )
            return

        # Asyncio spawns
        if leaf in {"create_task", "gather", "TaskGroup", "create_task_group"}:
            first_arg = self._first_positional_expr(call_node)
            target_fn = first_arg.split("(", 1)[0].strip() if first_arg else None
            ctx.concurrency.append(
                ConcurrencyPrimitive(
                    id=f"async:{ctx.rel_path}:{line}",
                    kind=ConcurrencyKind.ASYNC_SPAWN,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                    library="asyncio",
                    target_callable=target_fn,
                    detail=f"{callee}({target_fn or ''})",
                )
            )
            return

        # FastAPI BackgroundTasks.add_task(fn, ...)
        if leaf == "add_task":
            target_fn = self._first_positional_expr(call_node)
            if target_fn:
                ctx.call_sites.append(
                    CallSite(
                        caller=enclosing_symbol,
                        callee=target_fn,
                        file_path=ctx.rel_path,
                        line=line,
                    )
                )
            ctx.concurrency.append(
                ConcurrencyPrimitive(
                    id=f"bgtask:{ctx.rel_path}:{line}",
                    kind=ConcurrencyKind.BACKGROUND_TASK,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                    library="fastapi",
                    channel_or_topic=f"task:{target_fn}" if target_fn else None,
                    target_callable=target_fn,
                    detail=f"{callee}({target_fn or '?'})",
                )
            )
            return

        # Celery .delay() / .apply_async()
        if leaf in {"delay", "apply_async"} and prefix:
            task_short = prefix.split(".")[-1]
            ctx.call_sites.append(
                CallSite(
                    caller=enclosing_symbol,
                    callee=prefix,
                    file_path=ctx.rel_path,
                    line=line,
                )
            )
            ctx.concurrency.append(
                ConcurrencyPrimitive(
                    id=f"celery_pub:{ctx.rel_path}:{line}",
                    kind=ConcurrencyKind.EVENT_PRODUCER,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                    library="celery",
                    channel_or_topic=f"task:{task_short}",
                    target_callable=prefix,
                    detail=f"{callee}()",
                )
            )
            return

        # Event Producers (Kafka, RabbitMQ, Redis Pub/Sub, EventBus)
        if leaf in _PRODUCER_METHODS and prefix:
            topic = (
                first_str
                or self._extract_kwarg_string(call_node, "routing_key")
                or self._extract_kwarg_string(call_node, "topic")
            )
            if topic:
                ctx.concurrency.append(
                    ConcurrencyPrimitive(
                        id=f"pub:{ctx.rel_path}:{line}",
                        kind=ConcurrencyKind.EVENT_PRODUCER,
                        symbol=enclosing_symbol,
                        file_path=ctx.rel_path,
                        line=line,
                        library=prefix.split(".")[0],
                        channel_or_topic=topic,
                        detail=f"{callee}('{topic}')",
                    )
                )
            return

        # Event Consumers (imperative)
        if leaf == "KafkaConsumer" or (leaf in _CONSUMER_METHODS and prefix):
            topic = first_str or self._extract_kwarg_string(call_node, "queue")
            if topic:
                ctx.concurrency.append(
                    ConcurrencyPrimitive(
                        id=f"sub:{ctx.rel_path}:{line}",
                        kind=ConcurrencyKind.EVENT_CONSUMER,
                        symbol=enclosing_symbol,
                        file_path=ctx.rel_path,
                        line=line,
                        library="kafka" if leaf == "KafkaConsumer" else prefix.split(".")[0],
                        channel_or_topic=topic,
                        detail=f"{callee}('{topic}')",
                    )
                )
            return

        # Distributed / DB Locks
        if (leaf == "lock" and prefix) or leaf in {"with_for_update", "select_for_update"}:
            lock_key = first_str or leaf
            ctx.concurrency.append(
                ConcurrencyPrimitive(
                    id=f"lock:{ctx.rel_path}:{line}",
                    kind=ConcurrencyKind.LOCK,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                    library=prefix.split(".")[0] if prefix else "db",
                    lock_name=lock_key,
                    detail=f"{callee}('{lock_key}')",
                )
            )

    def _check_lock_assignment(
        self,
        var_name: str,
        call_node: Node,
        enclosing_symbol: str,
        ctx: _ExtractionContext,
    ) -> None:
        fn_node = call_node.child_by_field_name("function")
        callee = _node_text(fn_node)
        leaf = callee.split(".")[-1]
        if leaf in _LOCK_CONSTRUCTORS:
            line = call_node.start_point[0] + 1
            ctx.concurrency.append(
                ConcurrencyPrimitive(
                    id=f"lock:{ctx.rel_path}:{line}",
                    kind=ConcurrencyKind.LOCK,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                    library=callee.split(".")[0] if "." in callee else "threading",
                    lock_name=var_name,
                    detail=f"{var_name} = {callee}()",
                )
            )

    def _detect_call_resources(
        self,
        call_node: Node,
        callee: str,
        enclosing_symbol: str,
        local_attr_types: dict[str, str],
        line: int,
        ctx: _ExtractionContext,
    ) -> None:
        args_node = call_node.child_by_field_name("arguments")
        args_text = _node_text(args_node)

        # 1. Raw SQL inside call arguments
        for match in _SQL_WRITE_RE.finditer(args_text):
            ctx.resources.append(
                ResourceAccess(
                    resource_name=f"db:{match.group(1).lower()}",
                    resource_type="database",
                    access_mode=AccessMode.WRITE,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                )
            )
        for match in _SQL_READ_RE.finditer(args_text):
            ctx.resources.append(
                ResourceAccess(
                    resource_name=f"db:{match.group(1).lower()}",
                    resource_type="database",
                    access_mode=AccessMode.READ,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                )
            )

        parts = callee.split(".")
        leaf = parts[-1]
        receiver = ".".join(parts[:-1])

        # 2. ORM / Session / Django / SQLAlchemy patterns
        if len(parts) >= 3 and parts[-2] == "objects":
            model_name = parts[-3]
            mode = (
                AccessMode.WRITE
                if leaf
                in {
                    "create",
                    "update",
                    "delete",
                    "bulk_create",
                    "bulk_update",
                    "get_or_create",
                    "update_or_create",
                }
                else AccessMode.READ
            )
            ctx.resources.append(
                ResourceAccess(
                    resource_name=f"db:{model_name}",
                    resource_type="database",
                    access_mode=mode,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                )
            )
            return

        receiver_lower = receiver.lower()
        receiver_type = local_attr_types.get(receiver, "").lower()
        is_db_session = any(
            tok in receiver_lower or tok in receiver_type
            for tok in ("session", "db", "conn", "cursor")
        )
        if is_db_session and leaf in {"add", "add_all", "delete", "merge", "commit", "execute"}:
            first_arg = self._first_positional_expr(call_node) or "session"
            target_model = local_attr_types.get(first_arg, first_arg.split("(")[0])
            res_name = (
                f"db:{target_model}" if target_model and target_model[0].isupper() else "db:session"
            )
            ctx.resources.append(
                ResourceAccess(
                    resource_name=res_name,
                    resource_type="database",
                    access_mode=AccessMode.WRITE,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                )
            )
            return

        if is_db_session and leaf in {"query", "get", "scalars", "scalar"}:
            first_arg = self._first_positional_expr(call_node) or "query"
            res_name = f"db:{first_arg}" if first_arg and first_arg[0].isupper() else "db:session"
            ctx.resources.append(
                ResourceAccess(
                    resource_name=res_name,
                    resource_type="database",
                    access_mode=AccessMode.READ,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                )
            )
            return

        # 3. Redis / Cache patterns
        is_cache = any(tok in receiver_lower or tok in receiver_type for tok in ("redis", "cache"))
        if is_cache and leaf in {
            "set",
            "setex",
            "hset",
            "delete",
            "incr",
            "decr",
            "lpush",
            "rpush",
        }:
            key = self._first_string_arg(call_node) or "cache"
            ctx.resources.append(
                ResourceAccess(
                    resource_name=f"cache:{key.split(':')[0]}",
                    resource_type="cache",
                    access_mode=AccessMode.WRITE,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                )
            )
            return

        if is_cache and leaf in {"get", "hget", "mget", "smembers"}:
            key = self._first_string_arg(call_node) or "cache"
            ctx.resources.append(
                ResourceAccess(
                    resource_name=f"cache:{key.split(':')[0]}",
                    resource_type="cache",
                    access_mode=AccessMode.READ,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                )
            )
            return

        # 4. Mutable module-level global state (only track actual mutations, not constant lookups)
        if receiver in ctx.mutable_globals and leaf in {
            "append",
            "extend",
            "add",
            "update",
            "pop",
            "clear",
            "setdefault",
            "remove",
        }:
            ctx.resources.append(
                ResourceAccess(
                    resource_name=f"global:{receiver}",
                    resource_type="shared_state",
                    access_mode=AccessMode.WRITE,
                    symbol=enclosing_symbol,
                    file_path=ctx.rel_path,
                    line=line,
                )
            )

    def _classify_universal_role(
        self,
        rel_path: str,
        line_count: int,
        ctx: _ExtractionContext,
    ) -> tuple[UniversalRole, list[UniversalRole], list[str], list[str]]:
        scores: dict[UniversalRole, int] = {
            UniversalRole.INGRESS: 0,
            UniversalRole.CORE_USE_CASE: 0,
            UniversalRole.PORT_CONTRACT: 0,
            UniversalRole.EGRESS_INFRA: 0,
            UniversalRole.ENTITY_MODEL: 0,
        }
        evidence: list[str] = []

        classes = [s for s in ctx.symbols if s.kind == "class"]
        functions = [s for s in ctx.symbols if s.kind in {"function", "method"}]

        # INGRESS signals
        if ctx.entry_points:
            non_main = [ep for ep in ctx.entry_points if ep.kind != EntryPointKind.MAIN]
            if non_main:
                scores[UniversalRole.INGRESS] += 10
                evidence.append(f"entry_points:{len(non_main)}")
            else:
                scores[UniversalRole.INGRESS] += 6
                evidence.append("entry_point:__main__")

        ingress_imps = sorted(ctx.imported_roots & _INGRESS_MODULES)
        if ingress_imps:
            scores[UniversalRole.INGRESS] += 4
            evidence.append(f"imports:{','.join(ingress_imps)}")

        # PORT / CONTRACT signals
        abstract_or_proto = [c for c in classes if c.is_abstract or c.is_protocol]
        if abstract_or_proto:
            scores[UniversalRole.PORT_CONTRACT] += 9
            evidence.append(f"contracts:{','.join(c.name for c in abstract_or_proto[:3])}")

        # ENTITY / MODEL signals
        model_classes = [
            c
            for c in classes
            if any(b.split(".")[-1].split("[")[0] in _MODEL_BASES for b in c.bases)
            or any(d.endswith("dataclass") or "dataclass(" in d for d in c.decorators)
        ]
        orm_classes = [
            c
            for c in classes
            if any(b.split(".")[-1] in _ORM_BASES for b in c.bases)
            or any(f.startswith("__tablename__=") for f in c.fields)
        ]
        if orm_classes:
            scores[UniversalRole.ENTITY_MODEL] += 10
            evidence.append(f"orm_entities:{len(orm_classes)}")
        elif model_classes:
            top_funcs = [s for s in ctx.symbols if s.kind == "function"]
            service_classes = [
                c
                for c in classes
                if c not in model_classes and not c.is_abstract and not c.is_protocol
            ]
            behavioral_methods = [
                s for s in ctx.symbols if s.kind == "method" and not s.name.startswith("__")
            ]
            if (
                len(model_classes) >= len(top_funcs)
                and not service_classes
                and len(behavioral_methods) <= 2
            ):
                scores[UniversalRole.ENTITY_MODEL] += 8
                evidence.append(f"data_models:{len(model_classes)}")
            else:
                scores[UniversalRole.ENTITY_MODEL] += 3

        # EGRESS / INFRA signals
        infra_imps = sorted(ctx.imported_roots & _INFRA_MODULES)
        if infra_imps:
            scores[UniversalRole.EGRESS_INFRA] += 6 + min(len(infra_imps), 3)
            evidence.append(f"infra_imports:{','.join(infra_imps[:3])}")

        if any(r.resource_type in {"database", "cache", "external_api"} for r in ctx.resources):
            scores[UniversalRole.EGRESS_INFRA] += 5
            evidence.append("external_resource_io")

        if any(
            p.kind in {ConcurrencyKind.EVENT_PRODUCER, ConcurrencyKind.LOCK}
            for p in ctx.concurrency
        ):
            scores[UniversalRole.EGRESS_INFRA] += 3

        if (
            {"os", "logging", "yaml"} & ctx.imported_roots
            and not abstract_or_proto
            and not ctx.entry_points
        ):
            scores[UniversalRole.EGRESS_INFRA] += 3

        # CORE / USE-CASE signals
        internal_or_logic_calls = len(ctx.call_sites)
        if functions and not abstract_or_proto:
            scores[UniversalRole.CORE_USE_CASE] += 4
            if internal_or_logic_calls >= 3:
                scores[UniversalRole.CORE_USE_CASE] += 3
                evidence.append(f"orchestration_calls:{internal_or_logic_calls}")
            if "networkx" in ctx.imported_roots:
                scores[UniversalRole.CORE_USE_CASE] += 5
                evidence.append("graph_analysis:networkx")

        ranked = sorted(
            ((role, sc) for role, sc in scores.items() if sc > 0),
            key=lambda item: (-item[1], item[0].value),
        )

        if not ranked:
            if rel_path.endswith("__init__.py"):
                return UniversalRole.UNKNOWN, [], ["package_init"], []
            return UniversalRole.CORE_USE_CASE, [], ["default_logic"], []

        primary_role = ranked[0][0]
        secondary_roles = [role for role, sc in ranked[1:] if sc >= 5]

        # Architectural smell checks for legacy codebases
        smells: list[str] = []
        has_direct_db = bool(ctx.imported_roots & _DB_DRIVER_MODULES) or any(
            r.resource_type == "database" for r in ctx.resources
        )
        if primary_role == UniversalRole.INGRESS and has_direct_db:
            smells.append(
                "LAYER_BYPASS: [INGRESS] module accesses database/ORM directly "
                "without Port/Use-Case boundary."
            )
        if line_count > 500 and (1 + len(secondary_roles)) >= 3:
            role_total = 1 + len(secondary_roles)
            smells.append(
                f"GOD_MODULE: {line_count} lines mixing {role_total} architectural roles."
            )

        return primary_role, secondary_roles, evidence, smells

    @staticmethod
    def _build_role_summary(
        rel_path: str,
        module_doc: str | None,
        primary_role: UniversalRole,
        ctx: _ExtractionContext,
        is_key_file: bool,
    ) -> str:
        if not is_key_file:
            return "Package initializer"
        if module_doc:
            return module_doc
        if ctx.entry_points:
            ep_labels = [ep.id for ep in ctx.entry_points[:3]]
            return f"Entry points: {', '.join(ep_labels)}"
        top_names = [s.name for s in ctx.symbols if s.kind in {"class", "function"} and s.is_public]
        if top_names:
            return f"{primary_role.value}: {', '.join(top_names[:4])}"
        return f"{primary_role.value} ({rel_path.rsplit('/', 1)[-1]})"

    @staticmethod
    def _unwrap_assignment(node: Node) -> Node | None:
        if node.type == "assignment":
            return node
        if (
            node.type == "expression_statement"
            and node.named_children
            and node.named_children[0].type == "assignment"
        ):
            return node.named_children[0]
        return None

    @staticmethod
    def _is_main_guard(if_node: Node) -> bool:
        cond = if_node.child_by_field_name("condition")
        if cond is None:
            return False
        compact = _node_text(cond).replace(" ", "").replace("'", '"')
        return '__name__=="__main__"' in compact

    @staticmethod
    def _body_raises_not_implemented(body: Node | None) -> bool:
        if body is None:
            return False
        stmts = [
            c
            for c in body.named_children
            if c.type != "comment"
            and not (
                c.type == "expression_statement"
                and c.named_children
                and c.named_children[0].type == "string"
            )
        ]
        if len(stmts) != 1:
            return False
        only = stmts[0]
        if only.type == "raise_statement" and "NotImplementedError" in _node_text(only):
            return True
        return only.type == "expression_statement" and _node_text(only).strip() == "..."

    @staticmethod
    def _first_string_arg(call_node: Node | None) -> str | None:
        if call_node is None:
            return None
        args = call_node.child_by_field_name("arguments")
        if args is None:
            return None
        for child in args.named_children:
            if child.type == "string":
                return _unquote_string(_node_text(child))
        return None

    @staticmethod
    def _first_positional_expr(call_node: Node | None) -> str | None:
        if call_node is None:
            return None
        args = call_node.child_by_field_name("arguments")
        if args is None:
            return None
        for child in args.named_children:
            if child.type not in {"keyword_argument", "comment"}:
                return _node_text(child).strip()
        return None

    @staticmethod
    def _extract_kwarg_expr(call_node: Node | None, key: str) -> str | None:
        if call_node is None:
            return None
        args = call_node.child_by_field_name("arguments")
        if args is None:
            return None
        for child in args.named_children:
            if child.type == "keyword_argument":
                k_node = child.child_by_field_name("name")
                v_node = child.child_by_field_name("value")
                if _node_text(k_node) == key and v_node is not None:
                    return _node_text(v_node).strip()
        return None

    def _extract_kwarg_string(self, call_node: Node | None, key: str) -> str | None:
        raw = self._extract_kwarg_expr(call_node, key)
        if raw and raw[:1] in {'"', "'"}:
            return _unquote_string(raw)
        return None

    def _extract_methods_kwarg(self, call_node: Node | None) -> str | None:
        raw = self._extract_kwarg_expr(call_node, "methods")
        if not raw:
            return None
        match = re.search(r"['\"]([A-Za-z]+)['\"]", raw)
        return match.group(1).upper() if match else None

    @staticmethod
    def _infer_http_framework(ctx: _ExtractionContext) -> str:
        for fw in ("fastapi", "flask", "django", "rest_framework", "litestar", "starlette"):
            if fw in ctx.imported_roots:
                return "django" if fw == "rest_framework" else fw
        return "http"

    @staticmethod
    def _join_route_prefix(prefix: str, route: str) -> str:
        if not prefix:
            return route if route.startswith("/") else f"/{route}"
        clean_prefix = prefix if prefix.startswith("/") else f"/{prefix}"
        clean_route = route.strip("/")
        if not clean_route:
            return clean_prefix
        return f"{clean_prefix.rstrip('/')}/{clean_route}"

    @staticmethod
    def _unique_http_ep_id(
        method: str, route_path: str, func_name: str, ctx: _ExtractionContext
    ) -> str:
        base_id = f"http:{method}:{route_path}"
        existing_ids = {ep.id for ep in ctx.entry_points}
        if base_id in existing_ids or route_path == "/":
            return f"{base_id}#{func_name}"
        return base_id

    @staticmethod
    def _extract_first_list_string(call_node: Node | None) -> str | None:
        if call_node is None:
            return None
        args = call_node.child_by_field_name("arguments")
        if args is None:
            return None
        match = re.search(r"['\"](GET|POST|PUT|PATCH|DELETE)['\"]", _node_text(args), re.IGNORECASE)
        return match.group(1).upper() if match else None

    def _detect_cbv_entrypoint(
        self,
        parent_class: SymbolSignature,
        sig: SymbolSignature,
        ctx: _ExtractionContext,
    ) -> None:
        base_shorts = {b.split(".")[-1].split("[")[0] for b in parent_class.bases}
        if not (base_shorts & _CBV_VIEW_BASES):
            return
        http_method = _CBV_ACTION_TO_HTTP.get(sig.name)
        if http_method is None:
            return
        cls_stem = re.sub(r"(APIView|ViewSet|View)$", "", parent_class.name) or parent_class.name
        route_path = f"/{cls_stem.lower()}/{sig.name}"
        ep_id = self._unique_http_ep_id(http_method, route_path, sig.name, ctx)
        ctx.entry_points.append(
            EntryPoint(
                id=ep_id,
                kind=EntryPointKind.HTTP_ROUTE,
                name=f"{parent_class.name}.{sig.name}",
                qualified_name=sig.qualified_name,
                file_path=ctx.rel_path,
                line=sig.line_start,
                http_method=http_method,
                route_path=route_path,
                framework="django"
                if "django" in ctx.imported_roots or "rest_framework" in ctx.imported_roots
                else "http",
            )
        )
