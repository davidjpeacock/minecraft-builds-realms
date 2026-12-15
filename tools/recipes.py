"""Shared loading of build recipes for build.py, audit.py and preview.py.

Recipes live under ``builds/`` in category folders. The path relative to
``builds/``, without the ``.py`` suffix, is the build ID.
"""

from __future__ import annotations

import importlib.util
import re
from pathlib import Path

from tools.structure import Build

ROOT = Path(__file__).resolve().parents[1]
BUILDS_DIR = ROOT / "builds"
ROLE_RE = re.compile(r"^[a-z0-9_.-]+$")


class RecipeError(RuntimeError):
    """A build recipe could not be loaded or returned an invalid build."""


def recipe_paths() -> list[Path]:
    return sorted(
        path
        for path in BUILDS_DIR.rglob("*.py")
        if not path.name.startswith("_") and "__pycache__" not in path.parts
    )


def recipe_name(path: Path) -> str:
    """Return the build ID implied by a recipe path under ``builds/``."""

    return path.relative_to(BUILDS_DIR).with_suffix("").as_posix()


def _description(module, path: Path) -> str:
    value = getattr(module, "DESCRIPTION", None)
    if value is None:
        return ""
    if not isinstance(value, str) or not value.strip():
        raise RecipeError(f"{path.name}: DESCRIPTION must be a non-empty string")
    return value.strip()


def _roles(module, path: Path) -> tuple[str, ...]:
    value = getattr(module, "ROLES", None)
    if value is None:
        return ()
    if not isinstance(value, (tuple, list)):
        raise RecipeError(f"{path.name}: ROLES must be a tuple or list")
    roles = []
    for role in value:
        if not isinstance(role, str) or not ROLE_RE.fullmatch(role):
            raise RecipeError(
                f"{path.name}: role {role!r} must use lowercase letters, "
                "numbers, '_', '-' or '.'"
            )
        roles.append(role)
    if len(set(roles)) != len(roles):
        raise RecipeError(f"{path.name}: ROLES must not contain duplicates")
    return tuple(roles)


def load_recipe(path: Path) -> Build:
    spec = importlib.util.spec_from_file_location(f"_recipe_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise RecipeError(f"Could not load {path}")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as exc:
        raise RecipeError(f"{path.name}: {exc}") from exc

    if not hasattr(module, "build"):
        raise RecipeError(f"{path.name}: missing a build() function")
    try:
        result = module.build()
    except Exception as exc:
        raise RecipeError(f"{path.name}: build() failed: {exc}") from exc

    if not isinstance(result, Build):
        raise RecipeError(f"{path.name}: build() must return a Build")
    expected = recipe_name(path)
    if result.name != expected:
        raise RecipeError(
            f"{path.relative_to(ROOT).as_posix()}: Build name {result.name!r} "
            f"must match its path under builds/ ({expected!r})"
        )

    audit = getattr(module, "AUDIT", None)
    if audit is not None:
        if not isinstance(audit, dict):
            raise RecipeError(f"{path.name}: AUDIT must be a dict")
        result.audit = audit
    result.description = _description(module, path)
    result.roles = _roles(module, path)
    try:
        result.validate_metadata()
    except Exception as exc:
        raise RecipeError(f"{path.name}: {exc}") from exc
    return result


def load_all() -> list[Build]:
    paths = recipe_paths()
    if not paths:
        raise RecipeError("No build recipes found in builds/")
    return [load_recipe(path) for path in paths]
