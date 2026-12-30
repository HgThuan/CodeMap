"""NetworkX graph engine: DI virtual edges, Domain Inference, Flow Tracer, Impact & Slicing."""

from __future__ import annotations

import builtins
import fnmatch
import math
import re
from collections import defaultdict, deque
from typing import Literal

import networkx as nx
import pathspec

from arch_lens import __version__
from arch_lens.config import ArchLensConfig
from arch_lens.core.models import (
    AccessMode,
    ApiContract,
    ArchitectureDocument,
    ArchitectureStyle,
    ConcurrencyHotspot,
    ConcurrencyKind,
    ConcurrencyMap,
    ConcurrencyPrimitive,
    ContractsSummary,
    DataContract,
    DependencyEdge,
    DependencyGraphData,
    DomainEdge,
    DomainInfo,
    DomainOverlapRecord,
    DomainOwnership,
    EdgeKind,
    EntryPoint,
    EntryPointKind,
    EventChannelLink,
    ExecutionFlow,
    FeatureSlice,
    FlowStep,
    FlowType,
    ImpactRecord,
    ImplementationLink,
    ModuleInfo,
    ProjectMetadata,
    ResolutionStatus,
    ResourceAccess,
    RiskLevel,
    SymbolSignature,
    UniversalRole,
)
from arch_lens.core.scanner import KNOWN_FRAMEWORK_MAP, ScanResult

_PYTHON_BUILTINS: frozenset[str] = frozenset(dir(builtins)) | frozenset(
    {
        "self",
        "cls",
        "super",
        "append",
        "extend",
        "insert",
        "pop",
        "remove",
        "clear",
        "update",
        "get",
        "items",
        "keys",
        "values",
        "setdefault",
        "strip",
        "lstrip",
        "rstrip",
        "split",
        "rsplit",
        "splitlines",
        "join",
        "replace",
        " lower",
        "lower",
        "upper",
        "startswith",
        "endswith",
        "removeprefix",
        "removesuffix",
        "format",
        "encode",
        "decode",
        "sort",
        "copy",
        "add",
        "discard",
        "find",
        "rfind",
        "count",
        "isdigit",
        "isalpha",
        "isalnum",
    }
)

_ROUTE_STOP_SEGMENTS: frozenset[str] = frozenset(
    {"api", "v1", "v2", "v3", "v4", "internal", "public", "private", "rest", "rpc", "mcp"}
)

_STOPPER_NAME_TOKENS: frozenset[str] = frozenset(
    {
        "logging_config",
        "logger",
        "logging",
        "telemetry",
        "metrics",
        "tracing",
        "settings",
        "constants",
        "exceptions",
        "errors",
    }
)

_PLUMBING_CALL_NAMES: frozenset[str] = frozenset(
    {
        "configure_stderr_logging",
        "get_logger",
        "setup_logging",
        "get_settings",
        "load_config",
        "estimate_tokens",
    }
)


def _canonicalize_cycle(cycle: list[str]) -> list[str]:
    if not cycle:
        return []
    min_idx = min(range(len(cycle)), key=lambda idx: cycle[idx])
    return cycle[min_idx:] + cycle[:min_idx]


def _singularize_token(word: str) -> str:
    lower = word.lower()
    if len(lower) <= 3:
        return lower
    if lower.endswith(("ss", "us", "is", "os", "ics")):
        return lower
    if lower.endswith("ies") and len(lower) > 4:
        return lower[:-3] + "y"
    if lower.endswith(("ches", "shes", "xes", "zes")):
        return lower[:-2]
    if lower.endswith("s"):
        return lower[:-1]
    return lower


def _title_domain_name(raw: str) -> str:
    cleaned = re.sub(r"[^a-zA-Z0-9]+", " ", raw).strip()
    if not cleaned:
        return "Core"
    parts = cleaned.split()
    parts[-1] = _singularize_token(parts[-1])
    return "".join(part.capitalize() for part in parts)


class _SymbolIndex:
    """Lookup index across all parsed modules and symbols."""

    def __init__(self, modules: list[ModuleInfo]) -> None:
        self.modules = modules
        self.module_by_file: dict[str, ModuleInfo] = {m.file_path: m for m in modules}
        self.module_by_name: dict[str, ModuleInfo] = {m.module_name: m for m in modules}
        self.symbols_by_qname: dict[str, SymbolSignature] = {}
        self.classes_by_qname: dict[str, SymbolSignature] = {}
        self.classes_by_short: dict[str, list[SymbolSignature]] = defaultdict(list)
        self.functions_by_short: dict[str, list[SymbolSignature]] = defaultdict(list)
        self.class_methods: dict[str, dict[str, SymbolSignature]] = defaultdict(dict)
        self.file_internal_bindings: dict[str, dict[str, str]] = defaultdict(dict)
        self.file_external_roots: dict[str, set[str]] = defaultdict(set)

        for mod in modules:
            for sym in mod.symbols:
                self.symbols_by_qname[sym.qualified_name] = sym
                if sym.kind == "class":
                    self.classes_by_qname[sym.qualified_name] = sym
                    self.classes_by_short[sym.name].append(sym)
                    self.file_internal_bindings[mod.file_path][sym.name] = sym.qualified_name
                elif sym.kind == "function":
                    self.functions_by_short[sym.name].append(sym)
                    self.file_internal_bindings[mod.file_path][sym.name] = sym.qualified_name
                elif sym.kind == "method":
                    parent_qname = sym.qualified_name.rsplit(".", 1)[0]
                    self.class_methods[parent_qname][sym.name] = sym


class ArchitectureGraphAnalyzer:
    """Builds dependency/call graphs and infers domains, flows, concurrency & impact."""

    def __init__(self, config: ArchLensConfig) -> None:
        self.config = config

    def analyze(self, scan_result: ScanResult, modules: list[ModuleInfo]) -> ArchitectureDocument:
        sorted_modules = sorted(modules, key=lambda m: m.file_path)
        index = _SymbolIndex(sorted_modules)

        file_graph, dep_edges = self._resolve_imports_and_file_graph(sorted_modules, index)
        self._resolve_deferred_return_types(sorted_modules, index)
        di_links = self._build_di_virtual_edges(sorted_modules, index)
        call_graph, unresolved_by_caller = self._build_call_graph(sorted_modules, index, di_links)

        raw_touching_domains = self._infer_domains(sorted_modules, index, file_graph, call_graph)
        domains_catalog, domain_edges = self._build_domain_catalog(
            sorted_modules, file_graph, raw_touching_domains
        )

        flows = self._trace_execution_flows(sorted_modules, index, call_graph, unresolved_by_caller)
        concurrency_map = self._build_concurrency_map(sorted_modules, flows)
        cycles, overlap_matrix, impact_matrix = self._compute_impact_and_overlap(
            sorted_modules, file_graph, raw_touching_domains
        )
        contracts = self._extract_contracts(sorted_modules, index)

        frameworks = self._merge_detected_frameworks(scan_result.frameworks, sorted_modules)
        arch_style, arch_source, arch_signals = self._detect_architecture_style(
            sorted_modules, di_links, concurrency_map, domains_catalog
        )
        total_lines = sum(m.line_count for m in sorted_modules)

        project_meta = ProjectMetadata(
            name=scan_result.root_path.name,
            architecture_style=arch_style,
            architecture_source=arch_source,
            architecture_signals=arch_signals,
            languages=scan_result.language_counts,
            frameworks=frameworks,
            package_managers=scan_result.package_managers,
            total_files=len(sorted_modules),
            total_lines=total_lines,
        )

        dep_graph_data = DependencyGraphData(
            edges=dep_edges,
            virtual_di_edges=di_links,
            domain_edges=domain_edges,
            cycles=cycles,
            overlap_matrix=overlap_matrix,
            impact_matrix=impact_matrix,
        )

        return ArchitectureDocument(
            arch_lens_version=__version__,
            source_fingerprint=scan_result.source_fingerprint,
            project=project_meta,
            domains=domains_catalog,
            modules=sorted_modules,
            dependency_graph=dep_graph_data,
            execution_flows=flows,
            concurrency_map=concurrency_map,
            contracts=contracts,
        )

    def _resolve_imports_and_file_graph(
        self, modules: list[ModuleInfo], index: _SymbolIndex
    ) -> tuple[nx.DiGraph[str], list[DependencyEdge]]:
        graph: nx.DiGraph[str] = nx.DiGraph()
        for mod in modules:
            graph.add_node(mod.file_path)

        edge_symbols: dict[tuple[str, str], set[str]] = defaultdict(set)

        for mod in modules:
            pkg_parts = (
                mod.module_name.split(".")
                if mod.file_path.endswith("__init__.py")
                else mod.module_name.split(".")[:-1]
            )

            for imp in mod.imports:
                base_mod_name = self._compute_import_module_name(
                    pkg_parts, imp.raw_module, imp.is_relative, imp.level
                )
                matched_targets: list[tuple[ModuleInfo, list[str]]] = []

                target_mod = index.module_by_name.get(base_mod_name)
                if target_mod is not None:
                    matched_targets.append((target_mod, list(imp.imported_names)))

                for imported_name in imp.imported_names:
                    if imported_name == "*":
                        continue
                    sub_candidate = (
                        f"{base_mod_name}.{imported_name}" if base_mod_name else imported_name
                    )
                    sub_mod = index.module_by_name.get(sub_candidate)
                    if sub_mod is not None:
                        matched_targets.append((sub_mod, [imported_name]))

                if matched_targets:
                    primary_target = matched_targets[0][0]
                    imp.is_internal = True
                    imp.resolved_file = primary_target.file_path

                    for t_mod, sym_names in matched_targets:
                        if t_mod.file_path != mod.file_path:
                            edge_symbols[(mod.file_path, t_mod.file_path)].update(
                                s for s in sym_names if s and s != "*"
                            )

                        if not imp.imported_names:
                            local_alias = imp.alias or base_mod_name
                            index.file_internal_bindings[mod.file_path][local_alias] = (
                                t_mod.module_name
                            )
                        else:
                            for s_name in imp.imported_names:
                                if s_name == "*":
                                    for pub_sym in t_mod.symbols:
                                        if (
                                            pub_sym.kind in {"class", "function"}
                                            and pub_sym.is_public
                                        ):
                                            index.file_internal_bindings[mod.file_path][
                                                pub_sym.name
                                            ] = pub_sym.qualified_name
                                    continue
                                local_name = imp.alias or s_name
                                cand_qname = f"{t_mod.module_name}.{s_name}"
                                if cand_qname in index.symbols_by_qname:
                                    index.file_internal_bindings[mod.file_path][local_name] = (
                                        cand_qname
                                    )
                                elif f"{base_mod_name}.{s_name}" in index.module_by_name:
                                    index.file_internal_bindings[mod.file_path][local_name] = (
                                        f"{base_mod_name}.{s_name}"
                                    )
                                else:
                                    index.file_internal_bindings[mod.file_path][local_name] = (
                                        cand_qname
                                    )
                else:
                    if imp.alias:
                        index.file_external_roots[mod.file_path].add(imp.alias)
                    if imp.raw_module:
                        index.file_external_roots[mod.file_path].add(
                            imp.raw_module.split(".", 1)[0]
                        )
                    for s_name in imp.imported_names:
                        if s_name and s_name != "*":
                            index.file_external_roots[mod.file_path].add(imp.alias or s_name)

        dep_edges: list[DependencyEdge] = []
        for (src, dst), syms in sorted(edge_symbols.items()):
            sorted_syms = sorted(syms)
            graph.add_edge(src, dst, kind=EdgeKind.IMPORT, imported_symbols=sorted_syms)
            dep_edges.append(
                DependencyEdge(
                    source=src,
                    target=dst,
                    kind=EdgeKind.IMPORT,
                    imported_symbols=sorted_syms,
                )
            )

        return graph, dep_edges

    @staticmethod
    def _compute_import_module_name(
        pkg_parts: list[str], raw_module: str, is_relative: bool, level: int
    ) -> str:
        if not is_relative:
            return raw_module
        up_count = max(level - 1, 0)
        anchor = pkg_parts[: max(len(pkg_parts) - up_count, 0)]
        suffix = [p for p in raw_module.split(".") if p]
        return ".".join([*anchor, *suffix])

    def _resolve_deferred_return_types(
        self, modules: list[ModuleInfo], index: _SymbolIndex
    ) -> None:
        """Resolve `@return_of:fn` hints from FastAPI Depends() and factory calls."""
        from arch_lens.core.languages.python import _unwrap_type_annotation

        for mod in modules:
            bindings = index.file_internal_bindings.get(mod.file_path, {})
            for sym in mod.symbols:
                if not sym.attribute_types:
                    continue
                resolved_map: dict[str, str] = {}
                for attr_name, raw_hint in sym.attribute_types.items():
                    if not raw_hint.startswith("@return_of:"):
                        resolved_map[attr_name] = raw_hint
                        continue
                    fn_expr = raw_hint.removeprefix("@return_of:")
                    target_sig = self._lookup_function_signature(fn_expr, mod, bindings, index)
                    if target_sig and target_sig.return_type:
                        core_ret = _unwrap_type_annotation(target_sig.return_type)
                        if core_ret:
                            resolved_map[attr_name] = core_ret
                sym.attribute_types = resolved_map

    @staticmethod
    def _lookup_function_signature(
        fn_expr: str,
        mod: ModuleInfo,
        bindings: dict[str, str],
        index: _SymbolIndex,
    ) -> SymbolSignature | None:
        if fn_expr in bindings:
            sig = index.symbols_by_qname.get(bindings[fn_expr])
            if sig is not None:
                return sig
        same_q = f"{mod.module_name}.{fn_expr}"
        if same_q in index.symbols_by_qname:
            return index.symbols_by_qname[same_q]
        if "." in fn_expr:
            prefix, leaf = fn_expr.rsplit(".", 1)
            if prefix in bindings:
                cand = f"{bindings[prefix]}.{leaf}"
                if cand in index.symbols_by_qname:
                    return index.symbols_by_qname[cand]
        short = fn_expr.split(".")[-1]
        cands = index.functions_by_short.get(short, [])
        if len(cands) == 1:
            return cands[0]
        return None

    def _build_di_virtual_edges(
        self, modules: list[ModuleInfo], index: _SymbolIndex
    ) -> list[ImplementationLink]:
        links: dict[tuple[str, str], ImplementationLink] = {}

        # 1. Explicit Inheritance (Adapter inherits Port/ABC/Protocol)
        for mod in modules:
            for sym in mod.symbols:
                if sym.kind != "class":
                    continue
                for raw_base in sym.bases:
                    clean_base = raw_base.split("[", 1)[0].strip()
                    if not clean_base or clean_base in {"ABC", "ABCMeta", "Protocol", "object"}:
                        continue
                    base_cls = self._resolve_class_reference(clean_base, mod.file_path, index)
                    if base_cls is None or base_cls.qualified_name == sym.qualified_name:
                        continue

                    base_mod = index.module_by_file[base_cls.file_path]
                    base_methods = index.class_methods.get(base_cls.qualified_name, {})
                    is_behavioral_port = (
                        base_cls.is_abstract
                        or base_cls.is_protocol
                        or (
                            base_mod.universal_role == UniversalRole.PORT_CONTRACT
                            and len(base_methods) > 0
                        )
                    )
                    if is_behavioral_port:
                        key = (base_cls.qualified_name, sym.qualified_name)
                        links[key] = ImplementationLink(
                            port_symbol=base_cls.qualified_name,
                            port_file=base_cls.file_path,
                            adapter_symbol=sym.qualified_name,
                            adapter_file=sym.file_path,
                            relation="inherits",
                            confidence="high",
                        )

        # 2. Structural Protocol Matching (Duck-typed Python typing.Protocol)
        protocol_classes = [
            cls_sig for cls_sig in index.classes_by_qname.values() if cls_sig.is_protocol
        ]
        concrete_classes = [
            cls_sig
            for cls_sig in index.classes_by_qname.values()
            if not cls_sig.is_abstract and not cls_sig.is_protocol
        ]
        for proto in protocol_classes:
            proto_methods = {
                m_name
                for m_name in index.class_methods.get(proto.qualified_name, {})
                if not m_name.startswith("_")
            }
            if not proto_methods:
                continue
            for cand in concrete_classes:
                if cand.qualified_name == proto.qualified_name:
                    continue
                if (proto.qualified_name, cand.qualified_name) in links:
                    continue
                cand_methods = {
                    m_name
                    for m_name in index.class_methods.get(cand.qualified_name, {})
                    if not m_name.startswith("_")
                }
                if proto_methods.issubset(cand_methods):
                    links[(proto.qualified_name, cand.qualified_name)] = ImplementationLink(
                        port_symbol=proto.qualified_name,
                        port_file=proto.file_path,
                        adapter_symbol=cand.qualified_name,
                        adapter_file=cand.file_path,
                        relation="structural_protocol",
                        confidence="medium",
                    )

        return sorted(links.values(), key=lambda item: (item.port_symbol, item.adapter_symbol))

    def _resolve_class_reference(
        self, ref: str, file_path: str, index: _SymbolIndex
    ) -> SymbolSignature | None:
        bindings = index.file_internal_bindings.get(file_path, {})
        if ref in bindings:
            bound = bindings[ref]
            if bound in index.classes_by_qname:
                return index.classes_by_qname[bound]

        if "." in ref:
            prefix, leaf = ref.rsplit(".", 1)
            if prefix in bindings:
                cand_q = f"{bindings[prefix]}.{leaf}"
                if cand_q in index.classes_by_qname:
                    return index.classes_by_qname[cand_q]

        short = ref.split(".")[-1]
        candidates = index.classes_by_short.get(short, [])
        if len(candidates) == 1:
            return candidates[0]
        return None

    def _build_call_graph(
        self,
        modules: list[ModuleInfo],
        index: _SymbolIndex,
        di_links: list[ImplementationLink],
    ) -> tuple[nx.DiGraph[str], dict[str, list[FlowStep]]]:
        call_graph: nx.DiGraph[str] = nx.DiGraph()
        unresolved_by_caller: dict[str, list[FlowStep]] = defaultdict(list)

        adapters_by_port: dict[str, list[ImplementationLink]] = defaultdict(list)
        for link in di_links:
            adapters_by_port[link.port_symbol].append(link)

        # Register virtual DI method edges: Port.method --[IMPLEMENTED_BY]--> Adapter.method
        if self.config.analysis.enable_di_virtual_edges:
            for link in di_links:
                port_methods = index.class_methods.get(link.port_symbol, {})
                adapter_methods = index.class_methods.get(link.adapter_symbol, {})
                for m_name, p_sig in port_methods.items():
                    if m_name.startswith("__") and m_name != "__call__":
                        continue
                    a_sig = adapter_methods.get(m_name)
                    if a_sig is not None:
                        call_graph.add_edge(
                            p_sig.qualified_name,
                            a_sig.qualified_name,
                            caller_file=link.port_file,
                            callee_file=link.adapter_file,
                            resolution_status=ResolutionStatus.VERIFIED,
                            via_di_edge=True,
                            note=(
                                f"IMPLEMENTED_BY ({link.relation}, {link.confidence} confidence)"
                            ),
                            line=a_sig.line_start,
                        )

        for mod in modules:
            for cs in mod.call_sites:
                target_qname = self._resolve_call_target(cs, mod, index)
                if target_qname is not None:
                    cs.resolved_callee = target_qname
                    target_file = self._symbol_file(target_qname, index)
                    if cs.caller != target_qname:
                        call_graph.add_edge(
                            cs.caller,
                            target_qname,
                            caller_file=mod.file_path,
                            callee_file=target_file,
                            resolution_status=ResolutionStatus.VERIFIED,
                            via_di_edge=False,
                            note=None,
                            line=cs.line,
                        )
                elif self._is_genuine_dynamic_call(cs, mod, index):
                    unresolved_by_caller[cs.caller].append(
                        FlowStep(
                            depth=1,
                            caller=cs.caller,
                            callee=cs.callee,
                            caller_file=mod.file_path,
                            callee_file=None,
                            callee_role=UniversalRole.UNKNOWN,
                            resolution_status=ResolutionStatus.DYNAMIC_UNRESOLVED,
                            via_di_edge=False,
                            is_async_boundary=cs.is_awaited,
                            note="Dynamic dispatch or untyped injected callable",
                            line=cs.line,
                        )
                    )

        return call_graph, unresolved_by_caller

    def _resolve_call_target(self, cs: object, mod: ModuleInfo, index: _SymbolIndex) -> str | None:
        from arch_lens.core.models import CallSite

        assert isinstance(cs, CallSite)
        callee = cs.callee
        bindings = index.file_internal_bindings.get(mod.file_path, {})
        caller_sig = index.symbols_by_qname.get(cs.caller)

        # 1. Direct name: fn() or ClassName()
        if "." not in callee:
            if callee in bindings:
                bound = bindings[callee]
                return self._normalize_callable_qname(bound, index)
            same_mod_qname = f"{mod.module_name}.{callee}"
            if same_mod_qname in index.symbols_by_qname:
                return self._normalize_callable_qname(same_mod_qname, index)
            return None

        parts = callee.split(".")

        # 2. self.method() inside a class method
        if (
            parts[0] in {"self", "cls"}
            and len(parts) == 2
            and caller_sig is not None
            and caller_sig.kind == "method"
        ):
            enclosing_cls = caller_sig.qualified_name.rsplit(".", 1)[0]
            m_sig = index.class_methods.get(enclosing_cls, {}).get(parts[1])
            if m_sig is not None:
                return m_sig.qualified_name
            # Check inherited base class methods
            cls_sig = index.classes_by_qname.get(enclosing_cls)
            if cls_sig is not None:
                for raw_base in cls_sig.bases:
                    base_cls = self._resolve_class_reference(
                        raw_base.split("[", 1)[0], mod.file_path, index
                    )
                    if base_cls is not None:
                        bm = index.class_methods.get(base_cls.qualified_name, {}).get(parts[1])
                        if bm is not None:
                            return bm.qualified_name

        # 3. self.attr.method() or typed_var.method() via attribute_types!
        if caller_sig is not None:
            receiver = ".".join(parts[:-1])
            method_name = parts[-1]
            type_hint = caller_sig.attribute_types.get(receiver)
            if type_hint:
                target_cls = self._resolve_class_reference(type_hint, mod.file_path, index)
                if target_cls is not None:
                    m_sig = index.class_methods.get(target_cls.qualified_name, {}).get(method_name)
                    if m_sig is not None:
                        return m_sig.qualified_name

        # 4. Inline constructor chaining: ClassName(...).method()
        first_seg = parts[0]
        if "(" in first_seg and len(parts) == 2:
            ctor_name = first_seg.split("(", 1)[0].strip()
            target_cls = self._resolve_class_reference(ctor_name, mod.file_path, index)
            if target_cls is not None:
                m_sig = index.class_methods.get(target_cls.qualified_name, {}).get(parts[1])
                if m_sig is not None:
                    return m_sig.qualified_name

        # 5. Module alias call: imported_mod.fn() or ClassName.static_method()
        prefix = ".".join(parts[:-1])
        leaf = parts[-1]
        if prefix in bindings:
            bound_prefix = bindings[prefix]
            cand_qname = f"{bound_prefix}.{leaf}"
            if cand_qname in index.symbols_by_qname:
                return self._normalize_callable_qname(cand_qname, index)

        return None

    @staticmethod
    def _normalize_callable_qname(qname: str, index: _SymbolIndex) -> str:
        sig = index.symbols_by_qname.get(qname)
        if sig is not None and sig.kind == "class":
            init_sig = index.class_methods.get(qname, {}).get("__init__")
            if init_sig is not None:
                return init_sig.qualified_name
        return qname

    @staticmethod
    def _symbol_file(qname: str, index: _SymbolIndex) -> str | None:
        sig = index.symbols_by_qname.get(qname)
        if sig is not None:
            return sig.file_path
        if qname.endswith(".__main__") or qname.endswith(".<module>"):
            mod_name = qname.rsplit(".", 1)[0]
            mod = index.module_by_name.get(mod_name)
            return mod.file_path if mod else None
        return None

    @staticmethod
    def _is_genuine_dynamic_call(cs: object, mod: ModuleInfo, index: _SymbolIndex) -> bool:
        from arch_lens.core.models import CallSite

        assert isinstance(cs, CallSite)
        callee = cs.callee
        if "(" in callee or "[" in callee:
            return False

        parts = callee.split(".")
        root = parts[0]
        leaf = parts[-1]
        if root in _PYTHON_BUILTINS or leaf in _PYTHON_BUILTINS:
            return False
        if root in index.file_external_roots.get(mod.file_path, set()):
            return False

        caller_sig = index.symbols_by_qname.get(cs.caller)
        if caller_sig is None:
            return False

        raw_param_names = {
            p.split(":", 1)[0].split("=", 1)[0].strip().lstrip("*") for p in caller_sig.parameters
        } - {"self", "cls", ""}

        if root in raw_param_names and root not in caller_sig.attribute_types:
            return True
        if (
            len(parts) >= 3
            and parts[0] == "self"
            and f"self.{parts[1]}" not in caller_sig.attribute_types
        ):
            return parts[1] not in {"config", "logger", "console", "_parser"}
        return False

    def _infer_domains(
        self,
        modules: list[ModuleInfo],
        index: _SymbolIndex,
        file_graph: nx.DiGraph[str],
        call_graph: nx.DiGraph[str],
    ) -> dict[str, list[str]]:
        shared_spec = (
            pathspec.PathSpec.from_lines("gitignore", self.config.roles.shared_paths)
            if self.config.roles.shared_paths
            else None
        )

        # Identify Boundary Stoppers to prevent Domain Bleed
        stopper_files: set[str] = set()
        for mod in modules:
            stem = mod.file_path.rsplit("/", 1)[-1].removesuffix(".py")
            is_leaf_entity = (
                mod.universal_role == UniversalRole.ENTITY_MODEL
                and file_graph.out_degree(mod.file_path) == 0
                and not mod.entry_points
            )
            if (
                (shared_spec and shared_spec.match_file(mod.file_path))
                or stem in _STOPPER_NAME_TOKENS
                or stem == "config"
                or is_leaf_entity
            ):
                stopper_files.add(mod.file_path)

        # 1. Explicit config path rules
        config_domains_by_file: dict[str, set[str]] = defaultdict(set)
        for rule in self.config.domains:
            inc_spec = (
                pathspec.PathSpec.from_lines("gitignore", rule.include_paths)
                if rule.include_paths
                else None
            )
            exc_spec = (
                pathspec.PathSpec.from_lines("gitignore", rule.exclude_paths)
                if rule.exclude_paths
                else None
            )
            if inc_spec is None:
                continue
            for mod in modules:
                if inc_spec.match_file(mod.file_path) and not (
                    exc_spec and exc_spec.match_file(mod.file_path)
                ):
                    config_domains_by_file[mod.file_path].add(rule.name)

        # 2. Seed Entry Points -> Domain names
        all_eps = [ep for mod in modules for ep in mod.entry_points]
        has_non_main_eps = any(ep.kind != EntryPointKind.MAIN for ep in all_eps)

        file_ep_count: dict[str, int] = {mod.file_path: len(mod.entry_points) for mod in modules}
        inferred_hits: dict[str, set[str]] = defaultdict(set)

        for ep in all_eps:
            if ep.kind == EntryPointKind.MAIN and has_non_main_eps:
                continue
            domain_name = self._seed_domain_for_entry_point(ep)
            inferred_hits[ep.file_path].add(domain_name)

            # Symbol-first BFS propagation along Call Graph (+ DI virtual edges)
            visited_syms: set[str] = {ep.qualified_name}
            queue: deque[str] = deque([ep.qualified_name])
            reached_non_multi_ep_files: set[str] = set()
            if file_ep_count.get(ep.file_path, 0) <= 1:
                reached_non_multi_ep_files.add(ep.file_path)

            while queue:
                curr_sym = queue.popleft()
                if curr_sym not in call_graph:
                    continue
                for next_sym in sorted(call_graph.successors(curr_sym)):
                    if next_sym in visited_syms:
                        continue
                    visited_syms.add(next_sym)
                    next_file = self._symbol_file(next_sym, index)
                    if next_file is not None:
                        inferred_hits[next_file].add(domain_name)
                        if next_file in stopper_files:
                            continue
                        reached_non_multi_ep_files.add(next_file)
                    queue.append(next_sym)

            # Expand file-level imports from reached single-purpose modules (stopping at stoppers)
            file_queue: deque[str] = deque(sorted(reached_non_multi_ep_files - stopper_files))
            visited_files: set[str] = set(reached_non_multi_ep_files)
            while file_queue:
                curr_f = file_queue.popleft()
                for imported_f in sorted(file_graph.successors(curr_f)):
                    inferred_hits[imported_f].add(domain_name)
                    if imported_f in visited_files or imported_f in stopper_files:
                        continue
                    # Only continue file-level propagation through schema/contract/utility files
                    imp_mod = index.module_by_file[imported_f]
                    if imp_mod.universal_role in {
                        UniversalRole.PORT_CONTRACT,
                        UniversalRole.ENTITY_MODEL,
                    }:
                        visited_files.add(imported_f)
                        file_queue.append(imported_f)

        # 3. Fallback for pure libraries with zero entry points
        if not all_eps and not config_domains_by_file:
            for mod in modules:
                inferred_hits[mod.file_path].add(self._fallback_package_domain(mod))

        # 4. Assign ownership and domains per module
        threshold = self.config.analysis.shared_domain_threshold
        raw_touching: dict[str, list[str]] = {}

        for mod in modules:
            if mod.file_path in config_domains_by_file:
                assigned = sorted(config_domains_by_file[mod.file_path])
                raw_touching[mod.file_path] = assigned
                mod.domain_source = "config_override"
                if len(assigned) == 1:
                    mod.domains = assigned
                    mod.domain_ownership = DomainOwnership.EXCLUSIVE
                elif len(assigned) < threshold:
                    mod.domains = assigned
                    mod.domain_ownership = DomainOwnership.MULTI_DOMAIN
                else:
                    mod.domains = ["SHARED"]
                    mod.domain_ownership = DomainOwnership.SHARED
                continue

            if shared_spec and shared_spec.match_file(mod.file_path):
                hits = sorted(inferred_hits.get(mod.file_path, set()))
                raw_touching[mod.file_path] = hits
                mod.domains = ["SHARED"]
                mod.domain_ownership = DomainOwnership.SHARED
                mod.domain_source = "config_override"
                continue

            hits = sorted(inferred_hits.get(mod.file_path, set()))
            raw_touching[mod.file_path] = hits
            if not hits:
                mod.domains = []
                mod.domain_ownership = DomainOwnership.UNASSIGNED
            elif len(hits) == 1:
                mod.domains = hits
                mod.domain_ownership = DomainOwnership.EXCLUSIVE
            elif len(hits) < threshold:
                mod.domains = hits
                mod.domain_ownership = DomainOwnership.MULTI_DOMAIN
            else:
                mod.domains = ["SHARED"]
                mod.domain_ownership = DomainOwnership.SHARED

        return raw_touching

    def _seed_domain_for_entry_point(self, ep: EntryPoint) -> str:
        for rule in self.config.domains:
            for pattern in rule.entry_point_patterns:
                candidates = [
                    ep.id,
                    ep.route_path or "",
                    ep.command_name or "",
                    ep.qualified_name,
                ]
                if any(c and fnmatch.fnmatch(c, pattern) for c in candidates):
                    return rule.name

        if ep.kind == EntryPointKind.HTTP_ROUTE and ep.route_path:
            if ep.framework == "fastmcp":
                return "McpServer"
            segments = [
                seg
                for seg in ep.route_path.strip("/").split("/")
                if seg and seg.lower() not in _ROUTE_STOP_SEGMENTS and not seg.startswith("{")
            ]
            if segments:
                return _title_domain_name(segments[0])
            file_stem = ep.file_path.rsplit("/", 1)[-1].removesuffix(".py")
            if file_stem not in {"main", "app", "api", "views", "routes", "router", "urls"}:
                return _title_domain_name(file_stem)

        if ep.kind == EntryPointKind.CLI_COMMAND and ep.command_name:
            return _title_domain_name(ep.command_name)

        if ep.channel:
            prefix = re.split(r"[:./_-]", ep.channel)[0]
            if prefix and prefix != "task":
                return _title_domain_name(prefix)

        parts = [p for p in ep.file_path.split("/") if p not in {"src", "app"}]
        if len(parts) >= 2:
            return _title_domain_name(parts[-2])
        return _title_domain_name(ep.name)

    @staticmethod
    def _fallback_package_domain(mod: ModuleInfo) -> str:
        parts = mod.module_name.split(".")
        if len(parts) >= 2:
            return _title_domain_name(parts[1])
        return _title_domain_name(parts[0])

    def _build_domain_catalog(
        self,
        modules: list[ModuleInfo],
        file_graph: nx.DiGraph[str],
        raw_touching_domains: dict[str, list[str]],
    ) -> tuple[list[DomainInfo], list[DomainEdge]]:
        configured_by_name = {d.name: d for d in self.config.domains}
        all_domain_names: set[str] = set(configured_by_name.keys())
        for hits in raw_touching_domains.values():
            all_domain_names.update(hits)

        ep_seeds_by_domain: dict[str, list[str]] = defaultdict(list)
        for mod in modules:
            for ep in mod.entry_points:
                if ep.kind == EntryPointKind.MAIN and len(all_domain_names) > 1:
                    continue
                dname = self._seed_domain_for_entry_point(ep)
                if dname in all_domain_names:
                    ep_seeds_by_domain[dname].append(ep.id)

        core_by_domain: dict[str, list[str]] = defaultdict(list)
        shared_by_domain: dict[str, list[str]] = defaultdict(list)

        for mod in modules:
            hits = raw_touching_domains.get(mod.file_path, [])
            if mod.domain_ownership == DomainOwnership.EXCLUSIVE and len(hits) == 1:
                core_by_domain[hits[0]].append(mod.file_path)
            elif mod.domain_ownership in {DomainOwnership.MULTI_DOMAIN, DomainOwnership.SHARED}:
                for dname in hits:
                    shared_by_domain[dname].append(mod.file_path)

        # Compute cross-domain edges
        domain_edge_weights: dict[tuple[str, str], int] = defaultdict(int)
        mod_by_file = {m.file_path: m for m in modules}
        for src_file, dst_file in file_graph.edges():
            src_mod = mod_by_file[src_file]
            dst_mod = mod_by_file[dst_file]
            src_doms = (
                ["SHARED"]
                if src_mod.domain_ownership == DomainOwnership.SHARED
                else raw_touching_domains.get(src_file, [])
            )
            dst_doms = (
                ["SHARED"]
                if dst_mod.domain_ownership == DomainOwnership.SHARED
                else raw_touching_domains.get(dst_file, [])
            )
            for sd in src_doms:
                for dd in dst_doms:
                    if sd != dd:
                        domain_edge_weights[(sd, dd)] += 1

        depends_map: dict[str, set[str]] = defaultdict(set)
        domain_edges: list[DomainEdge] = []
        for (sd, dd), weight in sorted(domain_edge_weights.items()):
            depends_map[sd].add(dd)
            domain_edges.append(DomainEdge(source=sd, target=dd, weight=weight))

        catalog: list[DomainInfo] = []
        for dname in sorted(all_domain_names):
            rule = configured_by_name.get(dname)
            catalog.append(
                DomainInfo(
                    name=dname,
                    description=rule.description if rule else "",
                    source="config_override" if rule else "inferred",
                    seed_entry_points=sorted(set(ep_seeds_by_domain.get(dname, []))),
                    core_files=sorted(core_by_domain.get(dname, [])),
                    shared_or_overlapping_files=sorted(shared_by_domain.get(dname, [])),
                    depends_on_domains=sorted(depends_map.get(dname, set())),
                )
            )

        return catalog, domain_edges

    def _trace_execution_flows(
        self,
        modules: list[ModuleInfo],
        index: _SymbolIndex,
        call_graph: nx.DiGraph[str],
        unresolved_by_caller: dict[str, list[FlowStep]],
    ) -> list[ExecutionFlow]:
        max_depth = self.config.analysis.flow_max_depth
        primitives_by_symbol: dict[str, list[ConcurrencyPrimitive]] = defaultdict(list)
        resources_by_symbol: dict[str, list[ResourceAccess]] = defaultdict(list)
        for mod in modules:
            for prim in mod.concurrency_primitives:
                primitives_by_symbol[prim.symbol].append(prim)
            for res in mod.resource_accesses:
                resources_by_symbol[res.symbol].append(res)

        all_eps = sorted(
            (ep for mod in modules for ep in mod.entry_points),
            key=lambda e: (e.file_path, e.line, e.id),
        )
        has_non_main = any(ep.kind != EntryPointKind.MAIN for ep in all_eps)

        flows: list[ExecutionFlow] = []
        for ep in all_eps:
            if ep.kind == EntryPointKind.MAIN and has_non_main:
                continue

            flow_type = self._flow_type_for_ep(ep)
            domain_name = self._seed_domain_for_entry_point(ep)

            steps: list[FlowStep] = []
            touched_files: set[str] = {ep.file_path}
            touched_resources: set[str] = {
                r.resource_name for r in resources_by_symbol.get(ep.qualified_name, [])
            }
            triggered_prims: set[str] = {
                p.id for p in primitives_by_symbol.get(ep.qualified_name, [])
            }
            has_unresolved = False

            seen_edges: set[tuple[str, str]] = set()
            visited_depth: dict[str, int] = {ep.qualified_name: 0}
            queue: deque[tuple[str, int]] = deque([(ep.qualified_name, 1)])

            while queue:
                caller_sym, depth = queue.popleft()
                if depth > max_depth:
                    continue

                caller_file = self._symbol_file(caller_sym, index) or ep.file_path

                if caller_sym in call_graph:
                    neighbors = sorted(
                        call_graph.successors(caller_sym),
                        key=lambda n: (call_graph.edges[caller_sym, n].get("line") or 0, n),
                    )
                    classes_with_method_calls = {
                        n.rsplit(".", 1)[0]
                        for n in neighbors
                        if "." in n and not n.endswith(".__init__")
                    }
                    has_substantive_calls = any(
                        n.split(".")[-1] not in _PLUMBING_CALL_NAMES for n in neighbors
                    )

                    for callee_sym in neighbors:
                        edge_key = (caller_sym, callee_sym)
                        if edge_key in seen_edges:
                            continue
                        seen_edges.add(edge_key)

                        edata = call_graph.edges[caller_sym, callee_sym]
                        callee_file = edata.get("callee_file")
                        callee_sig = index.symbols_by_qname.get(callee_sym)
                        callee_role = (
                            index.module_by_file[callee_file].universal_role
                            if callee_file and callee_file in index.module_by_file
                            else UniversalRole.UNKNOWN
                        )

                        if callee_file:
                            touched_files.add(callee_file)
                        for res in resources_by_symbol.get(callee_sym, []):
                            touched_resources.add(res.resource_name)
                        callee_prims = primitives_by_symbol.get(callee_sym, [])
                        for prim in callee_prims:
                            triggered_prims.add(prim.id)

                        # De-noise: skip pure DTO ctors, redundant __init__, and plumbing
                        callee_leaf = callee_sym.split(".")[-1]
                        is_pure_data_ctor = (
                            callee_sig is not None
                            and callee_sig.kind == "class"
                            and callee_role == UniversalRole.ENTITY_MODEL
                        )
                        is_redundant_init = (
                            callee_leaf == "__init__"
                            and callee_sym.rsplit(".", 1)[0] in classes_with_method_calls
                        )
                        is_plumbing = callee_leaf in _PLUMBING_CALL_NAMES and has_substantive_calls

                        if not (is_pure_data_ctor or is_redundant_init or is_plumbing):
                            is_async_b = bool(
                                callee_prims
                                and any(
                                    p.kind
                                    in {
                                        ConcurrencyKind.BACKGROUND_TASK,
                                        ConcurrencyKind.EVENT_PRODUCER,
                                        ConcurrencyKind.THREAD_SPAWN,
                                        ConcurrencyKind.ASYNC_SPAWN,
                                    }
                                    for p in callee_prims
                                )
                            )

                            steps.append(
                                FlowStep(
                                    depth=depth,
                                    caller=caller_sym,
                                    callee=callee_sym,
                                    caller_file=caller_file,
                                    callee_file=callee_file,
                                    callee_role=callee_role,
                                    resolution_status=edata.get(
                                        "resolution_status", ResolutionStatus.VERIFIED
                                    ),
                                    via_di_edge=bool(edata.get("via_di_edge", False)),
                                    is_async_boundary=is_async_b,
                                    note=edata.get("note"),
                                    line=edata.get("line"),
                                )
                            )

                        if (
                            callee_sym not in visited_depth
                            and not is_pure_data_ctor
                            and not is_plumbing
                        ):
                            visited_depth[callee_sym] = depth
                            queue.append((callee_sym, depth + 1))

                for dyn_step in unresolved_by_caller.get(caller_sym, []):
                    edge_key = (caller_sym, f"dyn:{dyn_step.callee}")
                    if edge_key in seen_edges:
                        continue
                    seen_edges.add(edge_key)
                    has_unresolved = True
                    steps.append(
                        dyn_step.model_copy(update={"depth": depth, "caller_file": caller_file})
                    )

            flows.append(
                ExecutionFlow(
                    id=f"flow:{ep.id}",
                    name=self._format_flow_name(ep),
                    domain=domain_name,
                    flow_type=flow_type,
                    entry_point_id=ep.id,
                    entry_symbol=ep.qualified_name,
                    entry_file=ep.file_path,
                    max_depth=max_depth,
                    steps=steps,
                    touched_files=sorted(touched_files),
                    touched_resources=sorted(touched_resources),
                    triggered_async_primitives=sorted(triggered_prims),
                    has_unresolved_hops=has_unresolved,
                )
            )

        return flows

    @staticmethod
    def _flow_type_for_ep(ep: EntryPoint) -> FlowType:
        if ep.kind == EntryPointKind.CRON_JOB:
            return FlowType.SCHEDULED
        if ep.kind == EntryPointKind.EVENT_CONSUMER:
            return FlowType.EVENT_DRIVEN
        if ep.kind == EntryPointKind.BACKGROUND_TASK:
            return FlowType.ASYNC
        return FlowType.SYNC

    @staticmethod
    def _format_flow_name(ep: EntryPoint) -> str:
        if ep.kind == EntryPointKind.HTTP_ROUTE:
            return f"{ep.http_method or 'HTTP'} {ep.route_path or ep.name}"
        if ep.kind == EntryPointKind.CLI_COMMAND:
            return f"CLI `{ep.command_name or ep.name}`"
        if ep.kind == EntryPointKind.EVENT_CONSUMER:
            return f"Consumer `{ep.channel or ep.name}`"
        if ep.kind == EntryPointKind.CRON_JOB:
            return f"Cron `{ep.name}` ({ep.schedule or 'scheduled'})"
        if ep.kind == EntryPointKind.BACKGROUND_TASK:
            return f"Task `{ep.name}`"
        return f"Main `{ep.file_path}`"

    def _build_concurrency_map(
        self, modules: list[ModuleInfo], flows: list[ExecutionFlow]
    ) -> ConcurrencyMap:
        producers_by_ch: dict[str, set[str]] = defaultdict(set)
        consumers_by_ch: dict[str, set[str]] = defaultdict(set)
        broker_by_ch: dict[str, str] = {}

        background_workers: list[ConcurrencyPrimitive] = []
        spawns: list[ConcurrencyPrimitive] = []
        locks: list[ConcurrencyPrimitive] = []
        locks_by_file: dict[str, list[str]] = defaultdict(list)

        for mod in modules:
            for prim in mod.concurrency_primitives:
                if prim.kind in {ConcurrencyKind.BACKGROUND_TASK, ConcurrencyKind.CRON_JOB}:
                    background_workers.append(prim)
                    if prim.channel_or_topic:
                        if prim.library == "fastapi":
                            producers_by_ch[prim.channel_or_topic].add(prim.symbol)
                            if prim.target_callable:
                                consumers_by_ch[prim.channel_or_topic].add(prim.target_callable)
                        else:
                            consumers_by_ch[prim.channel_or_topic].add(prim.symbol)
                        if prim.library:
                            broker_by_ch.setdefault(prim.channel_or_topic, prim.library)
                elif prim.kind in {ConcurrencyKind.THREAD_SPAWN, ConcurrencyKind.ASYNC_SPAWN}:
                    spawns.append(prim)
                elif prim.kind == ConcurrencyKind.LOCK:
                    locks.append(prim)
                    if prim.lock_name:
                        locks_by_file[mod.file_path].append(prim.lock_name)
                elif prim.kind == ConcurrencyKind.EVENT_PRODUCER and prim.channel_or_topic:
                    producers_by_ch[prim.channel_or_topic].add(prim.symbol)
                    if prim.library:
                        broker_by_ch.setdefault(prim.channel_or_topic, prim.library)
                elif prim.kind == ConcurrencyKind.EVENT_CONSUMER and prim.channel_or_topic:
                    consumers_by_ch[prim.channel_or_topic].add(prim.symbol)
                    if prim.library:
                        broker_by_ch.setdefault(prim.channel_or_topic, prim.library)

        all_channels = sorted(set(producers_by_ch.keys()) | set(consumers_by_ch.keys()))
        channel_links = [
            EventChannelLink(
                channel_name=ch,
                broker_or_library=broker_by_ch.get(ch),
                producers=sorted(producers_by_ch.get(ch, set())),
                consumers=sorted(consumers_by_ch.get(ch, set())),
            )
            for ch in all_channels
        ]

        # Detect Concurrency Hotspots across shared resources
        res_writers: dict[str, set[str]] = defaultdict(set)
        res_readers: dict[str, set[str]] = defaultdict(set)
        res_types: dict[str, str] = {}
        res_files: dict[str, set[str]] = defaultdict(set)

        for mod in modules:
            for ra in mod.resource_accesses:
                res_types[ra.resource_name] = ra.resource_type
                res_files[ra.resource_name].add(mod.file_path)
                if ra.access_mode in {AccessMode.WRITE, AccessMode.READ_WRITE}:
                    res_writers[ra.resource_name].add(ra.symbol)
                else:
                    res_readers[ra.resource_name].add(ra.symbol)

        flows_by_res: dict[str, list[ExecutionFlow]] = defaultdict(list)
        for fl in flows:
            for rname in fl.touched_resources:
                flows_by_res[rname].append(fl)

        has_concurrency_runtime = bool(background_workers or spawns or channel_links)
        hotspots: list[ConcurrencyHotspot] = []

        for rname in sorted(res_types.keys()):
            writers = sorted(res_writers.get(rname, set()))
            readers = sorted(res_readers.get(rname, set()))
            touching_flows = flows_by_res.get(rname, [])
            has_async_flow = any(
                f.flow_type != FlowType.SYNC or f.triggered_async_primitives for f in touching_flows
            )

            is_contended = bool(writers) and (
                len(writers) >= 2
                or (len(touching_flows) >= 2 and (has_async_flow or has_concurrency_runtime))
                or (len(writers) >= 1 and len(readers) >= 1 and has_async_flow)
            )
            if not is_contended:
                continue

            detected_locks = sorted(
                {lk for fpath in res_files[rname] for lk in locks_by_file.get(fpath, [])}
            )
            risk = (
                RiskLevel.HIGH
                if (len(writers) >= 2 or has_async_flow) and not detected_locks
                else RiskLevel.MEDIUM
            )
            lock_note = (
                f"Locks detected: {', '.join(detected_locks)}."
                if detected_locks
                else "No synchronization lock detected in accessing modules."
            )
            rtype = res_types[rname]
            assert rtype in {"database", "cache", "file", "shared_state", "external_api"}
            hotspots.append(
                ConcurrencyHotspot(
                    resource_name=rname,
                    resource_type=rtype,  # type: ignore[arg-type]
                    risk_level=risk,
                    accessing_flows=sorted(f.id for f in touching_flows),
                    writers=writers,
                    readers=readers,
                    locks_detected=detected_locks,
                    warning=(
                        f"Resource '{rname}' touched by {len(writers)} writer(s) and "
                        f"{len(readers)} reader(s) across {len(touching_flows)} flow(s). "
                        f"{lock_note}"
                    ),
                )
            )

        return ConcurrencyMap(
            channel_links=channel_links,
            background_workers=sorted(background_workers, key=lambda p: (p.file_path, p.line)),
            thread_and_async_spawns=sorted(spawns, key=lambda p: (p.file_path, p.line)),
            locks=sorted(locks, key=lambda p: (p.file_path, p.line)),
            hotspots=hotspots,
        )

    def _compute_impact_and_overlap(
        self,
        modules: list[ModuleInfo],
        file_graph: nx.DiGraph[str],
        raw_touching_domains: dict[str, list[str]],
    ) -> tuple[list[list[str]], list[DomainOverlapRecord], list[ImpactRecord]]:
        raw_cycles = [_canonicalize_cycle(c) for c in nx.simple_cycles(file_graph)]
        cycles = sorted(raw_cycles)[:50]
        cycle_nodes: set[str] = {node for cyc in cycles for node in cyc}

        in_cent: dict[str, float] = (
            nx.in_degree_centrality(file_graph) if file_graph.number_of_nodes() > 1 else {}
        )
        bet_cent: dict[str, float] = (
            nx.betweenness_centrality(file_graph) if file_graph.number_of_nodes() > 2 else {}
        )

        key_file_count = max(sum(1 for m in modules if m.is_key_file), 1)
        high_thresh = max(
            self.config.analysis.impact_high_dependents,
            math.ceil(0.25 * key_file_count),
        )
        med_thresh = self.config.analysis.impact_medium_dependents

        impact_records: list[ImpactRecord] = []
        overlap_records: list[DomainOverlapRecord] = []

        for mod in modules:
            fp = mod.file_path
            direct_dependents = sorted(file_graph.predecessors(fp))
            direct_dependencies = sorted(file_graph.successors(fp))
            all_ancestors = nx.ancestors(file_graph, fp)
            indirect_dependents = sorted(all_ancestors - set(direct_dependents) - {fp})

            total_dependents = len(direct_dependents) + len(indirect_dependents)
            in_cyc = fp in cycle_nodes
            centrality = round(
                0.7 * float(in_cent.get(fp, 0.0)) + 0.3 * float(bet_cent.get(fp, 0.0)),
                4,
            )

            reasons: list[str] = []
            if (
                total_dependents >= high_thresh
                or in_cyc
                or (
                    mod.domain_ownership == DomainOwnership.MULTI_DOMAIN
                    and len(direct_dependents) >= 2
                    and total_dependents >= med_thresh
                )
            ):
                risk = RiskLevel.HIGH
            elif total_dependents >= med_thresh or (
                mod.domain_ownership in {DomainOwnership.MULTI_DOMAIN, DomainOwnership.SHARED}
                and total_dependents >= 1
            ):
                risk = RiskLevel.MEDIUM
            else:
                risk = RiskLevel.LOW

            reasons.append(
                f"{total_dependents} dependent(s) ({len(direct_dependents)} direct, "
                f"{len(indirect_dependents)} indirect)"
            )
            if in_cyc:
                reasons.append("participates in circular dependency")
            if mod.domain_ownership == DomainOwnership.MULTI_DOMAIN:
                reasons.append(f"multi-domain overlap [{', '.join(mod.domains)}]")
            elif mod.domain_ownership == DomainOwnership.SHARED:
                reasons.append("shared cross-cutting module")

            impact_records.append(
                ImpactRecord(
                    file_path=fp,
                    universal_role=mod.universal_role,
                    domains=list(mod.domains),
                    domain_ownership=mod.domain_ownership,
                    risk_level=risk,
                    direct_dependents=direct_dependents,
                    indirect_dependents=indirect_dependents,
                    direct_dependencies=direct_dependencies,
                    in_degree=len(direct_dependents),
                    out_degree=len(direct_dependencies),
                    centrality_score=centrality,
                    in_cycle=in_cyc,
                    rationale="; ".join(reasons),
                )
            )

            touching = raw_touching_domains.get(fp, [])
            if (
                mod.domain_ownership
                in {
                    DomainOwnership.MULTI_DOMAIN,
                    DomainOwnership.SHARED,
                }
                and len(touching) >= 2
            ):
                overlap_records.append(
                    DomainOverlapRecord(
                        file_path=fp,
                        universal_role=mod.universal_role,
                        domains=touching,
                        ownership=mod.domain_ownership,
                        risk_level=risk,
                        reason=(
                            f"Touched by {len(touching)} domains ({', '.join(touching)}); "
                            f"{total_dependents} file dependent(s)"
                        ),
                    )
                )

        risk_order = {RiskLevel.HIGH: 0, RiskLevel.MEDIUM: 1, RiskLevel.LOW: 2}
        impact_records.sort(
            key=lambda r: (
                risk_order[r.risk_level],
                -(len(r.direct_dependents) + len(r.indirect_dependents)),
                -r.centrality_score,
                r.file_path,
            )
        )
        overlap_records.sort(
            key=lambda r: (
                0 if r.ownership == DomainOwnership.MULTI_DOMAIN else 1,
                risk_order[r.risk_level],
                -len(r.domains),
                r.file_path,
            )
        )

        return cycles, overlap_records, impact_records

    def _extract_contracts(
        self, modules: list[ModuleInfo], index: _SymbolIndex
    ) -> ContractsSummary:
        api_contracts: list[ApiContract] = []
        data_contracts: list[DataContract] = []
        known_model_names = set(index.classes_by_short.keys())

        for mod in modules:
            for ep in mod.entry_points:
                if ep.kind == EntryPointKind.HTTP_ROUTE:
                    sig = index.symbols_by_qname.get(ep.qualified_name)
                    req_models: list[str] = []
                    resp_model: str | None = None
                    if sig is not None:
                        for t_name in sig.attribute_types.values():
                            if t_name in known_model_names:
                                req_models.append(t_name)
                        if sig.return_type:
                            resp_model = sig.return_type
                    api_contracts.append(
                        ApiContract(
                            method=ep.http_method or "GET",
                            path=ep.route_path or f"/{ep.name}",
                            handler=ep.qualified_name,
                            file_path=mod.file_path,
                            request_models=sorted(set(req_models)),
                            response_model=resp_model,
                        )
                    )

            for sym in mod.symbols:
                if sym.kind != "class" or not sym.is_public:
                    continue
                if sym.is_abstract or sym.is_protocol:
                    method_names = sorted(
                        m
                        for m in index.class_methods.get(sym.qualified_name, {})
                        if not m.startswith("__")
                    )
                    data_contracts.append(
                        DataContract(
                            name=sym.name,
                            kind="port",
                            file_path=mod.file_path,
                            fields=[f"{m}()" for m in method_names],
                            domains=list(mod.domains),
                        )
                    )
                elif sym.fields and mod.universal_role in {
                    UniversalRole.ENTITY_MODEL,
                    UniversalRole.PORT_CONTRACT,
                }:
                    is_dto = any(
                        tok in sym.name.lower()
                        for tok in ("request", "response", "dto", "schema", "payload", "contract")
                    )
                    data_contracts.append(
                        DataContract(
                            name=sym.name,
                            kind="dto" if is_dto else "entity",
                            file_path=mod.file_path,
                            fields=sym.fields[:12],
                            domains=list(mod.domains),
                        )
                    )

        return ContractsSummary(
            api_contracts=sorted(api_contracts, key=lambda a: (a.path, a.method)),
            data_contracts=sorted(data_contracts, key=lambda d: (d.kind, d.file_path, d.name)),
        )

    @staticmethod
    def _merge_detected_frameworks(
        manifest_frameworks: list[str], modules: list[ModuleInfo]
    ) -> list[str]:
        found = set(manifest_frameworks)
        imported_tokens = {
            imp.raw_module.split(".", 1)[0].lower()
            for mod in modules
            for imp in mod.imports
            if imp.raw_module and not imp.is_internal
        }
        for token, display_name in KNOWN_FRAMEWORK_MAP:
            norm = token.replace("-", "_")
            if token in imported_tokens or norm in imported_tokens:
                found.add(display_name)
        return sorted(found)

    def _detect_architecture_style(
        self,
        modules: list[ModuleInfo],
        di_links: list[ImplementationLink],
        concurrency_map: ConcurrencyMap,
        domains: list[DomainInfo],
    ) -> tuple[ArchitectureStyle, Literal["auto_detected", "config_override"], list[str]]:
        signals: list[str] = []
        roles_present = {
            m.universal_role for m in modules if m.universal_role != UniversalRole.UNKNOWN
        }
        has_ports = UniversalRole.PORT_CONTRACT in roles_present
        has_ingress = UniversalRole.INGRESS in roles_present
        has_egress = UniversalRole.EGRESS_INFRA in roles_present
        has_core = UniversalRole.CORE_USE_CASE in roles_present
        smell_count = sum(len(m.architectural_smells) for m in modules)

        if di_links:
            signals.append(f"{len(di_links)} Port -> Adapter DI binding(s) detected")
        if has_ports:
            port_count = sum(1 for m in modules if m.universal_role == UniversalRole.PORT_CONTRACT)
            signals.append(f"{port_count} [PORT / CONTRACT] module(s)")
        if concurrency_map.channel_links:
            signals.append(f"{len(concurrency_map.channel_links)} async event/task channel(s)")
        if len(domains) >= 2:
            signals.append(f"{len(domains)} inferred business/feature domain(s)")
        if smell_count:
            signals.append(f"{smell_count} architectural smell(s) flagged")

        if self.config.architecture.style != "auto":
            return self.config.architecture.style, "config_override", signals  # type: ignore[return-value]

        all_eps = [ep for m in modules for ep in m.entry_points]
        only_cli = bool(all_eps) and all(
            ep.kind in {EntryPointKind.CLI_COMMAND, EntryPointKind.MAIN}
            or ep.framework == "fastmcp"
            for ep in all_eps
        )

        if has_ports and di_links and has_core:
            if smell_count > 0:
                return ArchitectureStyle.HYBRID, "auto_detected", signals
            return ArchitectureStyle.CLEAN_HEXAGONAL, "auto_detected", signals

        if len(concurrency_map.channel_links) >= 2 and concurrency_map.background_workers:
            return ArchitectureStyle.EVENT_DRIVEN, "auto_detected", signals

        if only_cli:
            return ArchitectureStyle.CLI_LIBRARY, "auto_detected", signals

        if len(domains) >= 3 and all(len(d.core_files) >= 1 for d in domains):
            return ArchitectureStyle.MODULAR_MONOLITH, "auto_detected", signals

        if has_ingress and (has_core or has_egress):
            return ArchitectureStyle.LAYERED, "auto_detected", signals

        return ArchitectureStyle.UNKNOWN, "auto_detected", signals


def extract_feature_slice(doc: ArchitectureDocument, query: str) -> FeatureSlice:
    """Extract a vertical feature slice matching an entry point, route, domain, or keyword."""
    needle = query.strip().lower()
    if not needle:
        return FeatureSlice(query=query)

    all_eps = [ep for mod in doc.modules for ep in mod.entry_points]
    matched_eps = [
        ep
        for ep in all_eps
        if needle in ep.id.lower()
        or (ep.route_path and needle in ep.route_path.lower())
        or (ep.command_name and needle in ep.command_name.lower())
        or needle in ep.name.lower()
        or needle in ep.qualified_name.lower()
    ]

    matched_domains = [
        d for d in doc.domains if needle == d.name.lower() or needle in d.name.lower()
    ]

    matched_ep_ids = {ep.id for ep in matched_eps}
    for dom in matched_domains:
        matched_ep_ids.update(dom.seed_entry_points)
    if matched_ep_ids and not matched_eps:
        matched_eps = [ep for ep in all_eps if ep.id in matched_ep_ids]

    matched_flows = [
        fl
        for fl in doc.execution_flows
        if fl.entry_point_id in matched_ep_ids
        or (fl.domain and any(fl.domain == d.name for d in matched_domains))
        or needle in fl.name.lower()
    ]

    # Fallback: keyword match on module paths / symbol names
    touched_files: set[str] = set()
    for fl in matched_flows:
        touched_files.update(fl.touched_files)
    for dom in matched_domains:
        touched_files.update(dom.core_files)
        touched_files.update(dom.shared_or_overlapping_files)

    if not touched_files:
        for mod in doc.modules:
            if needle in mod.file_path.lower() or any(
                needle in s.name.lower() for s in mod.symbols
            ):
                touched_files.add(mod.file_path)
        matched_flows = [fl for fl in doc.execution_flows if touched_files & set(fl.touched_files)]

    mod_by_file = {m.file_path: m for m in doc.modules}
    inferred_domains: set[str] = {d.name for d in matched_domains}
    for fl in matched_flows:
        if fl.domain:
            inferred_domains.add(fl.domain)
    for fp in touched_files:
        mod = mod_by_file.get(fp)
        if mod and mod.domain_ownership == DomainOwnership.EXCLUSIVE:
            inferred_domains.update(mod.domains)

    exclusive_files: list[str] = []
    shared_files: list[str] = []
    for fp in sorted(touched_files):
        mod = mod_by_file.get(fp)
        if mod is None:
            continue
        if mod.domain_ownership == DomainOwnership.EXCLUSIVE and (
            not inferred_domains or set(mod.domains) <= inferred_domains
        ):
            exclusive_files.append(fp)
        else:
            shared_files.append(fp)

    di_bindings = [
        link
        for link in doc.dependency_graph.virtual_di_edges
        if link.port_file in touched_files or link.adapter_file in touched_files
    ]
    flow_ids = {fl.id for fl in matched_flows}
    related_hotspots = [
        hs for hs in doc.concurrency_map.hotspots if flow_ids & set(hs.accessing_flows)
    ]

    return FeatureSlice(
        query=query,
        matched_entry_points=sorted(matched_eps, key=lambda e: e.id),
        inferred_domains=sorted(inferred_domains),
        exclusive_files=exclusive_files,
        shared_or_overlapping_files=shared_files,
        di_bindings=di_bindings,
        flows=matched_flows,
        related_hotspots=related_hotspots,
    )
