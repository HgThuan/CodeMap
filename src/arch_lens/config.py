"""Configuration schema and YAML loader for `.arch-lens.yaml`."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

import yaml
from pydantic import Field

from arch_lens.core.models import ArchitectureStyle, Language, StrictModel

CONFIG_FILENAME = ".arch-lens.yaml"

DEFAULT_EXCLUDE_PATTERNS: tuple[str, ...] = (
    "tests/**",
    "test/**",
    "**/migrations/**",
    "**/alembic/**",
    "**/*.min.js",
    "**/*_pb2.py",
    "**/*.generated.*",
)


class ArchitectureConfig(StrictModel):
    style: ArchitectureStyle | Literal["auto"] = "auto"
    description: str = ""


class ScanConfig(StrictModel):
    include_languages: list[Language] = Field(
        default_factory=lambda: [Language.PYTHON, Language.JAVA, Language.TYPESCRIPT]
    )
    exclude_patterns: list[str] = Field(default_factory=lambda: list(DEFAULT_EXCLUDE_PATTERNS))
    respect_gitignore: bool = True
    max_file_size_kb: int = Field(default=512, ge=16, le=10240)


class AnalysisConfig(StrictModel):
    flow_max_depth: int = Field(default=4, ge=1, le=8)
    shared_domain_threshold: int = Field(default=3, ge=2)
    enable_di_virtual_edges: bool = True
    impact_high_dependents: int = Field(default=5, ge=1)
    impact_medium_dependents: int = Field(default=2, ge=1)


class DomainRuleConfig(StrictModel):
    name: str
    description: str = ""
    entry_point_patterns: list[str] = Field(default_factory=list)
    include_paths: list[str] = Field(default_factory=list)
    exclude_paths: list[str] = Field(default_factory=list)


class RoleOverrideConfig(StrictModel):
    ingress: list[str] = Field(default_factory=list)
    core_use_case: list[str] = Field(default_factory=list)
    port_contract: list[str] = Field(default_factory=list)
    egress_infra: list[str] = Field(default_factory=list)
    entity_model: list[str] = Field(default_factory=list)
    shared_paths: list[str] = Field(default_factory=list)


class OutputConfig(StrictModel):
    context_dir: str = ".ai-context"
    export_file: str = ".ai-context/llms-context.md"
    max_flows_in_diagram: int = Field(default=10, ge=1, le=50)
    max_impact_rows: int = Field(default=25, ge=5, le=200)


class ArchLensConfig(StrictModel):
    version: int = 1
    architecture: ArchitectureConfig = Field(default_factory=ArchitectureConfig)
    scan: ScanConfig = Field(default_factory=ScanConfig)
    analysis: AnalysisConfig = Field(default_factory=AnalysisConfig)
    domains: list[DomainRuleConfig] = Field(default_factory=list)
    roles: RoleOverrideConfig = Field(default_factory=RoleOverrideConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)


def load_config(project_root: Path, config_path: Path | None = None) -> ArchLensConfig:
    """Load `.arch-lens.yaml` from `project_root` if present, otherwise return defaults."""
    target = config_path or (project_root / CONFIG_FILENAME)
    if not target.is_file():
        return ArchLensConfig()

    raw_text = target.read_text(encoding="utf-8")
    loaded = yaml.safe_load(raw_text)
    if loaded is None:
        return ArchLensConfig()
    if not isinstance(loaded, dict):
        msg = f"Invalid configuration format in {target}: expected a YAML mapping."
        raise ValueError(msg)
    return ArchLensConfig.model_validate(loaded)
