"""Architecture guard: enforces the Onion dependency direction via AST inspection."""

from __future__ import annotations

import ast
import sys
from collections.abc import Iterator
from pathlib import Path

STDLIB = frozenset(sys.stdlib_module_names)
ALL_LAYERS = frozenset(
    {"domain", "application", "infrastructure", "interfaces", "composition", "core"}
)

# Internal layers each layer is allowed to import.
# `core` is a shared kernel (config/logging/paths/security) and must stay I/O-free;
# the B2 spec places Argon2/JWT helpers there and expects use cases to call them.
ALLOWED_INTERNAL: dict[str, frozenset[str]] = {
    "domain": frozenset({"domain"}),
    "application": frozenset({"domain", "application", "core"}),
    "infrastructure": frozenset({"domain", "application", "infrastructure", "core"}),
    "interfaces": frozenset({"domain", "application", "interfaces", "core"}),
    "composition": ALL_LAYERS,
    "core": frozenset({"core"}),
    "main": frozenset({"composition", "core"}),
}

# Vendor SDKs that must never leak into the application layer (ports only).
FORBIDDEN_EXTERNAL: dict[str, frozenset[str]] = {
    "application": frozenset(
        {
            "fastapi",
            "starlette",
            "redis",
            "celery",
            "httpx",
            "openai",
            "torch",
            "transformers",
            "sqlalchemy",
        }
    ),
}

_BACKEND_ROOT = Path(__file__).resolve().parents[2]
_REPO_ROOT = _BACKEND_ROOT.parent


def _iter_modules() -> Iterator[tuple[Path, str, bool]]:
    for path in sorted(_BACKEND_ROOT.rglob("*.py")):
        relative = path.relative_to(_BACKEND_ROOT)
        if relative.parts[0] == "tests":
            continue
        parts = list(path.relative_to(_REPO_ROOT).with_suffix("").parts)
        is_package = parts[-1] == "__init__"
        if is_package:
            parts.pop()
        yield path, ".".join(parts), is_package


def _layer(module: str) -> str | None:
    parts = module.split(".")
    if parts[0] != "backend" or len(parts) < 2:
        return None
    candidate = parts[1]
    if candidate in ALL_LAYERS:
        return candidate
    if candidate == "main":
        return "main"
    return None


def _resolve_relative(module: str, is_package: bool, node: ast.ImportFrom) -> str:
    """Resolve `from ..x import y` to an absolute dotted module name."""
    if node.level == 0:
        return node.module or ""
    package_parts = module.split(".") if is_package else module.split(".")[:-1]
    keep = len(package_parts) - (node.level - 1)
    if keep <= 0:
        return node.module or ""
    parts = package_parts[:keep]
    if node.module:
        parts += node.module.split(".")
    return ".".join(parts)


def _violation(layer: str, imported: str) -> str | None:
    if not imported:
        return None
    root = imported.split(".")[0]
    if root == "backend":
        parts = imported.split(".")
        if len(parts) < 2:
            return None
        target = parts[1]
        if (target in ALL_LAYERS or target == "main") and target not in ALLOWED_INTERNAL.get(
            layer, frozenset()
        ):
            return f"forbidden internal import '{imported}' ({layer} -> {target})"
        return None
    if root in FORBIDDEN_EXTERNAL.get(layer, frozenset()):
        return f"forbidden external import '{imported}' in {layer}"
    if layer == "domain" and root not in STDLIB:
        return f"domain must be pure Python: '{imported}' is not stdlib"
    return None


def test_onion_dependency_direction() -> None:
    violations: list[str] = []
    for path, module, is_package in _iter_modules():
        layer = _layer(module)
        if layer is None:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            imported: list[str] = []
            if isinstance(node, ast.Import):
                imported = [alias.name for alias in node.names]
            elif isinstance(node, ast.ImportFrom):
                imported = [_resolve_relative(module, is_package, node)]
            for name in imported:
                problem = _violation(layer, name)
                if problem:
                    location = path.relative_to(_REPO_ROOT).as_posix()
                    line = getattr(node, "lineno", 0)
                    violations.append(f"{location}:{line}: {problem}")
    assert not violations, "Onion dependency violations:\n" + "\n".join(violations)


def test_all_layers_exist() -> None:
    for layer in ("domain", "application", "infrastructure", "interfaces", "composition", "core"):
        assert (_BACKEND_ROOT / layer).is_dir(), f"missing onion layer: {layer}"
