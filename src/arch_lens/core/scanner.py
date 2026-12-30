"""Workspace file scanner respecting `.gitignore` and hard-ignore boundaries."""

from __future__ import annotations

import contextlib
import hashlib
import os
import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

import pathspec

from arch_lens.config import ArchLensConfig
from arch_lens.core.models import Language

BUILTIN_HARD_IGNORES: frozenset[str] = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".ai-context",
        "node_modules",
        ".venv",
        "venv",
        "env",
        "__pycache__",
        ".mypy_cache",
        ".ruff_cache",
        ".pytest_cache",
        "dist",
        "build",
        "target",
        ".next",
        ".nuxt",
        "coverage",
    }
)

BINARY_EXTENSIONS: frozenset[str] = frozenset(
    {
        ".pyc",
        ".pyo",
        ".pyd",
        ".so",
        ".dll",
        ".dylib",
        ".exe",
        ".bin",
        ".class",
        ".jar",
        ".war",
        ".zip",
        ".tar",
        ".gz",
        ".bz2",
        ".xz",
        ".7z",
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".webp",
        ".ico",
        ".pdf",
        ".woff",
        ".woff2",
        ".ttf",
        ".otf",
        ".sqlite",
        ".sqlite3",
        ".db",
        ".whl",
    }
)

EXTENSION_TO_LANGUAGE: dict[str, Language] = {
    ".py": Language.PYTHON,
    ".java": Language.JAVA,
    ".ts": Language.TYPESCRIPT,
    ".tsx": Language.TYPESCRIPT,
    ".js": Language.JAVASCRIPT,
    ".jsx": Language.JAVASCRIPT,
}

KNOWN_FRAMEWORK_MAP: tuple[tuple[str, str], ...] = (
    ("fastapi", "FastAPI"),
    ("flask", "Flask"),
    ("django", "Django"),
    ("starlette", "Starlette"),
    ("litestar", "Litestar"),
    ("typer", "Typer"),
    ("click", "Click"),
    ("rich", "Rich"),
    ("mcp", "MCP (FastMCP)"),
    ("fastmcp", "MCP (FastMCP)"),
    ("pydantic", "Pydantic"),
    ("sqlalchemy", "SQLAlchemy"),
    ("sqlmodel", "SQLModel"),
    ("alembic", "Alembic"),
    ("celery", "Celery"),
    ("dramatiq", "Dramatiq"),
    ("kafka", "Kafka"),
    ("aiokafka", "Kafka"),
    ("confluent-kafka", "Kafka"),
    ("pika", "RabbitMQ"),
    ("aio-pika", "RabbitMQ"),
    ("redis", "Redis"),
    ("httpx", "HTTPX"),
    ("aiohttp", "aiohttp"),
    ("grpcio", "gRPC"),
    ("networkx", "NetworkX"),
    ("tree-sitter", "Tree-sitter"),
    ("spring-boot", "Spring Boot"),
    ("@nestjs/core", "NestJS"),
    ("next", "Next.js"),
    ("express", "Express"),
    ("react", "React"),
)


@dataclass(frozen=True, slots=True)
class ScannedFile:
    """Metadata for a single non-binary source file discovered in the workspace."""

    rel_path: str
    abs_path: Path
    language: Language
    size_bytes: int
    mtime_ns: int
    content_sha256: str = ""


@dataclass(slots=True)
class ScanResult:
    """Aggregated workspace scan result and tech-stack metadata."""

    root_path: Path
    files: list[ScannedFile] = field(default_factory=list)
    language_counts: dict[Language, int] = field(default_factory=dict)
    frameworks: list[str] = field(default_factory=list)
    package_managers: list[str] = field(default_factory=list)
    source_fingerprint: str = ""


def _is_binary_bytes(sample: bytes) -> bool:
    """Heuristic binary detector checking for NUL bytes in the initial buffer."""
    return b"\x00" in sample


def _should_hard_ignore_dir(dir_name: str) -> bool:
    return dir_name in BUILTIN_HARD_IGNORES or dir_name.endswith(".egg-info")


class ProjectScanner:
    """Scans a project directory for analyzable source files."""

    def __init__(self, root_path: Path, config: ArchLensConfig) -> None:
        self.root_path = root_path.resolve()
        self.config = config

    def scan(self) -> ScanResult:
        """Walk the repository deterministically, respecting `.gitignore` and config."""
        gitignore_spec = self._build_gitignore_spec()
        exclude_spec = pathspec.PathSpec.from_lines("gitignore", self.config.scan.exclude_patterns)
        allowed_languages = set(self.config.scan.include_languages)
        max_bytes = self.config.scan.max_file_size_kb * 1024

        scanned_files: list[ScannedFile] = []
        lang_counts: dict[Language, int] = {}

        for current_root, dirnames, filenames in os.walk(self.root_path, followlinks=False):
            current_dir = Path(current_root)
            rel_dir = current_dir.relative_to(self.root_path)
            rel_dir_posix = "" if rel_dir == Path() else rel_dir.as_posix()

            kept_dirs: list[str] = []
            for dname in sorted(dirnames):
                if _should_hard_ignore_dir(dname):
                    continue
                candidate_dir = f"{rel_dir_posix}/{dname}" if rel_dir_posix else dname
                if (current_dir / dname).is_symlink():
                    continue
                if gitignore_spec and gitignore_spec.match_file(f"{candidate_dir}/"):
                    continue
                if exclude_spec.match_file(f"{candidate_dir}/"):
                    continue
                kept_dirs.append(dname)
            dirnames[:] = kept_dirs

            for fname in sorted(filenames):
                abs_file = current_dir / fname
                if abs_file.is_symlink():
                    continue

                ext = abs_file.suffix.lower()
                if ext in BINARY_EXTENSIONS:
                    continue

                language = EXTENSION_TO_LANGUAGE.get(ext)
                if language is None or language not in allowed_languages:
                    continue

                rel_posix = f"{rel_dir_posix}/{fname}" if rel_dir_posix else fname
                if gitignore_spec and gitignore_spec.match_file(rel_posix):
                    continue
                if exclude_spec.match_file(rel_posix):
                    continue

                try:
                    stat = abs_file.stat()
                except OSError:
                    continue

                if stat.st_size > max_bytes:
                    continue

                try:
                    raw_bytes = abs_file.read_bytes()
                except OSError:
                    continue

                if _is_binary_bytes(raw_bytes[:8192]):
                    continue

                file_hash = hashlib.sha256(raw_bytes).hexdigest()
                scanned_files.append(
                    ScannedFile(
                        rel_path=rel_posix,
                        abs_path=abs_file,
                        language=language,
                        size_bytes=stat.st_size,
                        mtime_ns=stat.st_mtime_ns,
                        content_sha256=file_hash,
                    )
                )
                lang_counts[language] = lang_counts.get(language, 0) + 1

        scanned_files.sort(key=lambda item: item.rel_path)
        package_managers, frameworks = self._detect_manifests()
        fingerprint = self._compute_fingerprint(scanned_files)

        return ScanResult(
            root_path=self.root_path,
            files=scanned_files,
            language_counts=dict(sorted(lang_counts.items(), key=lambda kv: kv[0].value)),
            frameworks=frameworks,
            package_managers=package_managers,
            source_fingerprint=fingerprint,
        )

    def _build_gitignore_spec(self) -> pathspec.PathSpec | None:
        if not self.config.scan.respect_gitignore:
            return None

        patterns: list[str] = []
        root_gitignore = self.root_path / ".gitignore"
        if root_gitignore.is_file():
            with contextlib.suppress(OSError):
                patterns.extend(root_gitignore.read_text(encoding="utf-8").splitlines())

        for current_root, dirnames, filenames in os.walk(self.root_path, followlinks=False):
            dirnames[:] = sorted(d for d in dirnames if not _should_hard_ignore_dir(d))
            current_dir = Path(current_root)
            if current_dir == self.root_path or ".gitignore" not in filenames:
                continue
            rel_prefix = current_dir.relative_to(self.root_path).as_posix()
            nested_file = current_dir / ".gitignore"
            try:
                lines = nested_file.read_text(encoding="utf-8").splitlines()
            except OSError:
                continue
            for raw_line in lines:
                stripped = raw_line.strip()
                if not stripped or stripped.startswith("#"):
                    continue
                if stripped.startswith("!"):
                    neg_body = stripped[1:].lstrip("/")
                    patterns.append(f"!{rel_prefix}/{neg_body}")
                else:
                    clean_body = stripped.lstrip("/")
                    patterns.append(f"{rel_prefix}/{clean_body}")

        if not patterns:
            return None
        return pathspec.PathSpec.from_lines("gitignore", patterns)

    def _detect_manifests(self) -> tuple[list[str], list[str]]:
        pkg_managers: set[str] = set()
        frameworks: set[str] = set()

        if (self.root_path / "uv.lock").is_file():
            pkg_managers.add("uv")
        if (self.root_path / "poetry.lock").is_file():
            pkg_managers.add("poetry")
        if (self.root_path / "Pipfile").is_file():
            pkg_managers.add("pipenv")
        if (self.root_path / "requirements.txt").is_file():
            pkg_managers.add("pip")
            self._match_frameworks_in_text(
                (self.root_path / "requirements.txt").read_text(encoding="utf-8", errors="ignore"),
                frameworks,
            )

        pyproject_path = self.root_path / "pyproject.toml"
        if pyproject_path.is_file():
            if not pkg_managers:
                pkg_managers.add("pip/pyproject")
            try:
                data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
                deps: list[str] = list(data.get("project", {}).get("dependencies", []))
                for opt_list in data.get("project", {}).get("optional-dependencies", {}).values():
                    if isinstance(opt_list, list):
                        deps.extend(str(x) for x in opt_list)
                if "uv" in data.get("tool", {}):
                    pkg_managers.add("uv")
                if "poetry" in data.get("tool", {}):
                    pkg_managers.add("poetry")
                self._match_frameworks_in_text("\n".join(deps), frameworks)
            except (OSError, tomllib.TOMLDecodeError):
                pass

        pkg_json = self.root_path / "package.json"
        if pkg_json.is_file():
            if (self.root_path / "pnpm-lock.yaml").is_file():
                pkg_managers.add("pnpm")
            elif (self.root_path / "yarn.lock").is_file():
                pkg_managers.add("yarn")
            else:
                pkg_managers.add("npm")
            self._match_frameworks_in_text(
                pkg_json.read_text(encoding="utf-8", errors="ignore"), frameworks
            )

        if (self.root_path / "pom.xml").is_file():
            pkg_managers.add("maven")
            self._match_frameworks_in_text(
                (self.root_path / "pom.xml").read_text(encoding="utf-8", errors="ignore"),
                frameworks,
            )
        if (self.root_path / "build.gradle").is_file() or (
            self.root_path / "build.gradle.kts"
        ).is_file():
            pkg_managers.add("gradle")

        return sorted(pkg_managers), sorted(frameworks)

    @staticmethod
    def _match_frameworks_in_text(text: str, detected: set[str]) -> None:
        lowered = text.lower()
        for token, display_name in KNOWN_FRAMEWORK_MAP:
            pattern = rf"(?<![a-z0-9_-]){re.escape(token)}(?![a-z0-9_-])"
            if re.search(pattern, lowered):
                detected.add(display_name)

    def _compute_fingerprint(self, files: list[ScannedFile]) -> str:
        digest = hashlib.sha256()
        digest.update(self.config.model_dump_json().encode("utf-8"))
        for item in files:
            digest.update(f"{item.rel_path}:{item.content_sha256}\n".encode())
        return f"sha256:{digest.hexdigest()[:16]}"
