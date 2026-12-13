"""Shared loading of build recipes for build.py, audit.py and preview.py."""

from __future__ import annotations

import importlib.util
from pathlib import Path

from tools.structure import Build

ROOT = Path(__file__).resolve().parents[1]
BUILDS_DIR = ROOT / "builds"


class RecipeError(RuntimeError):
    """A build recipe could not be loaded or returned an invalid build."""


def recipe_paths() -> list[Path]:
    return sorted(
        path for path in BUILDS_DIR.glob("*.py") if not path.name.startswith("_")
    )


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
    if result.name != path.stem:
        raise RecipeError(
            f"{path.name}: Build name {result.name!r} must match the filename "
            f"({path.stem!r})"
        )

    audit = getattr(module, "AUDIT", None)
    if audit is not None:
        if not isinstance(audit, dict):
            raise RecipeError(f"{path.name}: AUDIT must be a dict")
        result.audit = audit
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
