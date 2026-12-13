"""Load site declarations from ``sites/*.py``.

Sites are independent of build recipes: a site file exports a module-level
``SITE`` object. The loader validates names and that every member build exists.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Sequence

from tools.site import Site, SiteError

ROOT = Path(__file__).resolve().parents[1]
SITES_DIR = ROOT / "sites"


def site_paths() -> list[Path]:
    if not SITES_DIR.is_dir():
        return []
    return sorted(
        path for path in SITES_DIR.glob("*.py") if not path.name.startswith("_")
    )


def load_site(path: Path) -> Site:
    spec = importlib.util.spec_from_file_location(f"_site_{path.stem}", path)
    if spec is None or spec.loader is None:
        raise SiteError(f"Could not load {path}")
    module = importlib.util.module_from_spec(spec)
    try:
        spec.loader.exec_module(module)
    except Exception as exc:
        raise SiteError(f"{path.name}: {exc}") from exc

    site = getattr(module, "SITE", None)
    if not isinstance(site, Site):
        raise SiteError(f"{path.name}: missing a module-level SITE object")
    if site.name != path.stem:
        raise SiteError(
            f"{path.name}: Site name {site.name!r} must match the filename "
            f"({path.stem!r})"
        )
    try:
        site.validate()
    except SiteError as exc:
        raise SiteError(f"{path.name}: {exc}") from exc
    return site


def load_all(builds: Sequence | None = None) -> list[Site]:
    paths = site_paths()
    if not paths:
        return []
    sites = [load_site(path) for path in paths]
    names = [site.name for site in sites]
    if len(set(names)) != len(names):
        raise SiteError("site names must be unique")
    functions = [site.function for site in sites]
    if len(set(functions)) != len(functions):
        raise SiteError("site function paths must be unique")
    if builds is not None:
        known = {build.name for build in builds}
        place_functions = {f"place/{build.name}" for build in builds}
        for site in sites:
            if site.function in place_functions:
                raise SiteError(
                    f"{site.name}: site function {site.function!r} collides "
                    "with a build placement function"
                )
            for member, _offset in site.members:
                if member not in known:
                    raise SiteError(
                        f"{site.name}: site member {member!r} is not a build recipe"
                    )
    return sites
