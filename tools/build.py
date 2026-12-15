#!/usr/bin/env python3
"""Compile builds/**/*.py into a Java 26.4 data pack.

Run from anywhere:

    python3 tools/build.py
    python3 tools/build.py --preview
    python3 tools/build.py --preview my_build
"""

from __future__ import annotations

import argparse
import json
import sys
import textwrap
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools import preview  # noqa: E402
from tools.audit import audit_build, format_report  # noqa: E402
from tools.loot import (  # noqa: E402
    LootError,
    load_and_register as load_loot_tables,
)
from tools.recipes import RecipeError, load_all, recipe_paths  # noqa: E402
from tools.registry import MINECRAFT_VERSION, PACK_FORMAT  # noqa: E402
from tools.site import Site, SiteError  # noqa: E402
from tools.sites import load_all as load_sites  # noqa: E402
from tools.structure import Build  # noqa: E402

NAMESPACE = "builds"
MC_VERSION = MINECRAFT_VERSION

PACK = ROOT / "pack"
DIST = ROOT / "dist"


def build_size(build: Build) -> tuple[int, int, int]:
    if build.size is not None:
        return build.size
    high = build.bounds()[1]
    return (high[0] + 1, high[1] + 1, high[2] + 1)


def _list_label(value: str) -> str:
    return value.replace("_", " ").replace("-", " ").replace(".", " ").title()


def _hover_text(build: Build, size: str) -> str:
    lines = [build.name, f"{size} - click to insert"]
    if build.description:
        lines.append(
            textwrap.fill(
                build.description,
                width=54,
                break_long_words=False,
                break_on_hyphens=False,
            )
        )
    return "\n".join(lines)


def _prune_empty_dirs(directory: Path) -> None:
    if not directory.is_dir():
        return
    for path in sorted(directory.rglob("*"), reverse=True):
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()


def make_list_function(builds: list[Build], sites: list[Site] | None = None) -> str:
    lines = [
        "tellraw @s "
        + json.dumps(
            {"text": "Available builds", "color": "gold"},
            separators=(",", ":"),
        ),
        "tellraw @s "
        + json.dumps(
            {
                "text": "Click a name to insert its placement command, then press Enter.",
                "color": "gray",
            },
            separators=(",", ":"),
        ),
    ]
    current_category: str | None = None
    for build in sorted(builds, key=lambda b: b.name):
        category = build.name.split("/", 1)[0] if "/" in build.name else ""
        if category != current_category:
            lines.append(
                "tellraw @s "
                + json.dumps(
                    {
                        "text": _list_label(category) if category else "Builds",
                        "color": "gold",
                    },
                    separators=(",", ":"),
                )
            )
            current_category = category
        size = "x".join(str(v) for v in build_size(build))
        component = [
            {"text": "- ", "color": "gray"},
            {
                "text": Path(build.name).name,
                "color": "aqua",
                "click_event": {
                    "action": "suggest_command",
                    "command": f"place template {NAMESPACE}:{build.name} ~ ~ ~",
                },
                "hover_event": {
                    "action": "show_text",
                    "value": _hover_text(build, size),
                },
            },
        ]
        lines.append(
            "tellraw @s " + json.dumps(component, separators=(",", ":"))
        )

    if sites:
        lines.append(
            "tellraw @s "
            + json.dumps(
                {"text": "Combined placements", "color": "gold"},
                separators=(",", ":"),
            )
        )
        for site in sorted(sites, key=lambda value: value.name):
            suggest = site.suggest()
            hover = suggest
            if site.placement_hint:
                hover = f"{suggest}\n{site.placement_hint}"
            component = [
                {"text": "- ", "color": "gray"},
                {
                    "text": site.label,
                    "color": "light_purple",
                    "click_event": {
                        "action": "suggest_command",
                        "command": suggest,
                    },
                    "hover_event": {
                        "action": "show_text",
                        "value": hover,
                    },
                },
            ]
            lines.append(
                "tellraw @s " + json.dumps(component, separators=(",", ":"))
            )

    lines.append(
        "tellraw @s "
        + json.dumps(
            {
                "text": "Rotate with clockwise_90, 180, or counterclockwise_90 after the coordinates.",
                "color": "gray",
            },
            separators=(",", ":"),
        )
    )
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Compile builds/**/*.py into a Java 26.4 data pack"
    )
    parser.add_argument(
        "--preview",
        nargs="*",
        metavar="BUILD_OR_SITE",
        default=None,
        help=(
            "regenerate previews after a successful build; no names means "
            "all builds and sites"
        ),
    )
    args = parser.parse_args(argv)

    if not recipe_paths():
        raise SystemExit("No build recipes found in builds/")

    try:
        loot_tables = load_loot_tables()
    except LootError as exc:
        raise SystemExit(f"loot table: {exc}") from exc

    try:
        builds = load_all()
        sites = load_sites(builds)
    except (RecipeError, SiteError) as exc:
        raise SystemExit(str(exc)) from exc

    preview_only: set[str] | None = None
    if args.preview is not None:
        known = {build.name for build in builds} | {site.name for site in sites}
        unknown = sorted(set(args.preview) - known)
        if unknown:
            raise SystemExit(
                f"error: unknown build or site for --preview: "
                f"{', '.join(unknown)}"
            )
        preview_only = set(args.preview)

    # Validate and audit before clearing pack/. A failed build must leave the
    # previous generated pack intact.
    print(f"Validating {len(builds)} structure(s) for Minecraft {MC_VERSION}")
    reports = [audit_build(build) for build in builds]
    for report in reports:
        print(format_report(report))
    errors = sum(len(report.errors) for report in reports)
    warnings = sum(len(report.warnings) for report in reports)
    if errors:
        print()
        print(
            f"Build failed: {errors} audit error(s), {warnings} warning(s). "
            "pack/ was not modified."
        )
        raise SystemExit(1)

    # Render previews before touching pack/ so a preview failure leaves both
    # generated trees intact.
    preview_bundle: preview.PreviewBundle | None = None
    if preview_only is not None:
        try:
            preview_bundle = preview.generate_previews(
                builds, sites, reports=reports, only=preview_only
            )
        except preview.PreviewError as exc:
            print(f"Preview failed: {exc}", file=sys.stderr)
            print("pack/ and previews/ were not modified.")
            raise SystemExit(1) from exc

    structure_dir = PACK / "data" / NAMESPACE / "structure"
    function_dir = PACK / "data" / NAMESPACE / "function"
    loot_table_dir = PACK / "data" / NAMESPACE / "loot_table"
    place_dir = function_dir / "place"
    structure_dir.mkdir(parents=True, exist_ok=True)
    loot_table_dir.mkdir(parents=True, exist_ok=True)
    place_dir.mkdir(parents=True, exist_ok=True)

    # pack/ is generated, so clear old output before writing the new set.
    for path in structure_dir.rglob("*.nbt"):
        path.unlink()
    for path in loot_table_dir.rglob("*.json"):
        path.unlink()
    if function_dir.exists():
        for path in function_dir.rglob("*.mcfunction"):
            path.unlink()
    for directory in (structure_dir, loot_table_dir, function_dir):
        _prune_empty_dirs(directory)

    meta = {
        "pack": {
            "description": "Structure library for placement on Java Realms",
            "min_format": [PACK_FORMAT, 0],
            "max_format": PACK_FORMAT,
        }
    }
    (PACK / "pack.mcmeta").write_text(
        json.dumps(meta, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Building {len(builds)} structure(s) for Minecraft {MC_VERSION}")
    for build in builds:
        try:
            nbt_path, block_count, palette_size, entity_count = build.save(
                structure_dir
            )
        except Exception as exc:
            raise SystemExit(f"{build.name}: could not write structure: {exc}") from exc

        place_function = (
            f"place template {NAMESPACE}:{build.name} ~ ~ ~\n"
        )
        place_path = place_dir / f"{build.name}.mcfunction"
        place_path.parent.mkdir(parents=True, exist_ok=True)
        place_path.write_text(place_function, encoding="utf-8")

        size = "x".join(str(v) for v in build_size(build))
        entity_text = f"  {entity_count} entities" if entity_count else ""
        print(
            f"  {build.name:<24} {size:<12} "
            f"{block_count:>7,} blocks  {palette_size:>3} states"
            f"{entity_text}  -> {nbt_path.name}"
        )

    for table in sorted(loot_tables, key=lambda value: value.name):
        table_path = loot_table_dir / f"{table.name}.json"
        table_path.parent.mkdir(parents=True, exist_ok=True)
        table_path.write_text(table.to_json_text(), encoding="utf-8")
        print(f"  {'':<24} loot table -> builds:loot_table/{table.name}.json")

    for site in sites:
        site_path = function_dir / f"{site.function}.mcfunction"
        site_path.parent.mkdir(parents=True, exist_ok=True)
        site_path.write_text(
            "\n".join(site.commands()) + "\n", encoding="utf-8"
        )
        print(f"  {'':<24} combined function -> builds:{site.function}")

    (function_dir / "list.mcfunction").write_text(
        make_list_function(builds, sites), encoding="utf-8"
    )

    DIST.mkdir(exist_ok=True)
    zip_path = DIST / f"minecraft-builds-realms-{MC_VERSION}.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in sorted(PACK.rglob("*")):
            if not path.is_file():
                continue
            info = zipfile.ZipInfo(
                str(path.relative_to(PACK)), date_time=(1980, 1, 1, 0, 0, 0)
            )
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, path.read_bytes())

    if preview_bundle is not None:
        written = preview.write_previews(preview_bundle)
        print(f"Previews:   {preview.PREVIEWS_DIR.relative_to(ROOT)}/ "
              f"({written} files)")

    print()
    print(f"Pack:       {PACK.relative_to(ROOT)}/")
    print(f"Zip:        {zip_path.relative_to(ROOT)}")
    print("Next step:  python3 tools/install.py")


if __name__ == "__main__":
    main()
