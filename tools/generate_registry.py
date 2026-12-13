#!/usr/bin/env python3
"""Generate the committed Minecraft 26.4 block/item/entity registry.

Examples
--------

Convert already-generated vanilla reports::

    python3 tools/generate_registry.py --reports /tmp/mcdata/reports

Run the vanilla data generator from the client jar, then convert::

    python3 tools/generate_registry.py \\
        --jar ~/.local/share/PrismLauncher/libraries/com/mojang/minecraft/26.4/minecraft-26.4-client.jar \\
        --java ~/.local/share/PrismLauncher/java/java-runtime-epsilon/bin/java

Only Python's standard library is used. Java 25 is needed for 26.4.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "tools" / "mc_registry_26_4.json"
DEFAULT_PRISM_ROOT = Path.home() / ".local" / "share" / "PrismLauncher"
DEFAULT_PRISM_JAR = (
    DEFAULT_PRISM_ROOT
    / "libraries"
    / "com"
    / "mojang"
    / "minecraft"
    / "26.4"
    / "minecraft-26.4-client.jar"
)
DEFAULT_PRISM_VERSION_JSON = DEFAULT_PRISM_ROOT / "meta" / "net.minecraft" / "26.4.json"
DEFAULT_PRISM_JAVA = (
    DEFAULT_PRISM_ROOT / "java" / "java-runtime-epsilon" / "bin" / "java"
)

MC_VERSION = "26.4"
DATA_VERSION = 5136
PACK_FORMAT = 129


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def read_jar_version(jar: Path) -> dict[str, Any] | None:
    try:
        with zipfile.ZipFile(jar) as archive:
            data = json.loads(archive.read("version.json").decode("utf-8"))
    except (KeyError, OSError, zipfile.BadZipFile, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def _library_path(libraries_root: Path, name: str) -> Path | None:
    parts = name.split(":")
    if len(parts) < 3:
        return None
    group, artifact, version = parts[0], parts[1], parts[2]
    classifier = parts[3] if len(parts) > 3 else None
    # Native-only libraries are platform specific and not needed by the
    # vanilla data generator.
    if classifier and "native" in classifier:
        return None
    filename = f"{artifact}-{version}"
    if classifier:
        filename += f"-{classifier}"
    return libraries_root.joinpath(*group.split("."), artifact, version, filename + ".jar")


def prism_classpath(jar: Path, prism_root: Path = DEFAULT_PRISM_ROOT) -> str:
    """Build a classpath for the client jar from the Prism install, if present."""

    version_json = prism_root / "meta" / "net.minecraft" / f"{MC_VERSION}.json"
    libraries_root = prism_root / "libraries"
    paths: list[str] = [str(jar)]
    if version_json.is_file():
        try:
            data = json.loads(version_json.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict):
            for library in data.get("libraries", []):
                name = library.get("name") if isinstance(library, dict) else None
                if not isinstance(name, str):
                    continue
                path = _library_path(libraries_root, name)
                if path is not None and path.is_file():
                    paths.append(str(path))
    return os.pathsep.join(paths)


def resolve_java(explicit: str | None) -> str:
    candidates = []
    if explicit:
        candidates.append(explicit)
    if os.environ.get("JAVA"):
        candidates.append(os.environ["JAVA"])
    if DEFAULT_PRISM_JAVA.is_file():
        candidates.append(str(DEFAULT_PRISM_JAVA))
    which = shutil.which("java")
    if which:
        candidates.append(which)
    for candidate in candidates:
        path = Path(candidate)
        if path.is_file() or shutil.which(candidate):
            return candidate
    raise SystemExit(
        "No Java runtime found. Pass --java (26.4 needs Java 25), for example:\n"
        f"  --java {DEFAULT_PRISM_JAVA}"
    )


def run_data_generator(
    jar: Path,
    java: str,
    output_dir: Path,
    *,
    classpath: str | None = None,
    prism_root: Path = DEFAULT_PRISM_ROOT,
) -> Path:
    cp = classpath or prism_classpath(jar, prism_root)
    cmd = [java, "-cp", cp, "net.minecraft.data.Main", "--reports", "--output", str(output_dir)]
    result = subprocess.run(cmd, text=True, capture_output=True)
    if result.returncode != 0 and cp == str(jar):
        # A server jar may be a bundler that needs its own main-class switch.
        cmd = [
            java,
            "-DbundlerMainClass=net.minecraft.data.Main",
            "-jar",
            str(jar),
            "--reports",
            "--output",
            str(output_dir),
        ]
        result = subprocess.run(cmd, text=True, capture_output=True)
    if result.returncode != 0:
        tail = "\n".join((result.stdout + result.stderr).splitlines()[-20:])
        raise SystemExit(f"Vanilla data generator failed (exit {result.returncode}):\n{tail}")

    reports = output_dir / "reports"
    for required in ("blocks.json", "registries.json"):
        if not (reports / required).is_file():
            raise SystemExit(f"Data generator did not produce {reports / required}")
    return reports


def load_reports(reports_dir: Path) -> dict[str, Any]:
    blocks_path = reports_dir / "blocks.json"
    registries_path = reports_dir / "registries.json"
    if not blocks_path.is_file() or not registries_path.is_file():
        raise SystemExit(
            f"{reports_dir} must contain blocks.json and registries.json from "
            "the vanilla data generator"
        )

    blocks = json.loads(blocks_path.read_text(encoding="utf-8"))
    registries = json.loads(registries_path.read_text(encoding="utf-8"))
    if not isinstance(blocks, dict):
        raise SystemExit("blocks.json did not contain an object")
    block_registry = set(registries["minecraft:block"]["entries"])
    if set(blocks) != block_registry:
        missing = sorted(block_registry - set(blocks))
        extra = sorted(set(blocks) - block_registry)
        raise SystemExit(
            "blocks.json and registries.json disagree: "
            f"{len(missing)} missing, {len(extra)} extra"
        )

    items = sorted(registries["minecraft:item"]["entries"])
    entities = sorted(registries["minecraft:entity_type"]["entries"])
    components = sorted(registries["minecraft:data_component_type"]["entries"])
    max_stack_sizes = load_item_max_stack_sizes(reports_dir, items)
    return {
        "blocks": blocks,
        "items": items,
        "entities": entities,
        "data_component_types": components,
        "item_max_stack_sizes": max_stack_sizes,
        "loot_function_types": sorted(
            registries["minecraft:loot_function_type"]["entries"]
        ),
        "loot_condition_types": sorted(
            registries["minecraft:loot_condition_type"]["entries"]
        ),
        "loot_pool_entry_types": sorted(
            registries["minecraft:loot_pool_entry_type"]["entries"]
        ),
    }


def load_item_max_stack_sizes(
    reports_dir: Path, items: list[str]
) -> dict[str, int]:
    """Read the per-item default max stack sizes from the component reports.

    The vanilla data generator writes one ``components/item/<item>.json`` file
    per item. The item id is the filename stem for the vanilla namespace, so we
    cross-check the result against ``registries.json`` rather than trusting the
    filenames alone.
    """

    components_dir = reports_dir / "minecraft" / "components" / "item"
    if not components_dir.is_dir():
        raise SystemExit(
            f"{components_dir} is missing; the 26.4 data generator must run "
            "with --reports and include the Default Components provider"
        )

    sizes: dict[str, int] = {}
    for path in sorted(components_dir.glob("*.json")):
        item_id = f"minecraft:{path.stem}"
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise SystemExit(f"{path} is not valid JSON: {exc}") from exc
        components = data.get("components") if isinstance(data, dict) else None
        maximum = components.get("minecraft:max_stack_size") if isinstance(
            components, dict
        ) else None
        if isinstance(maximum, bool) or not isinstance(maximum, int) or maximum < 1:
            raise SystemExit(
                f"{path} has no positive integer minecraft:max_stack_size"
            )
        sizes[item_id] = maximum

    expected = set(items)
    found = set(sizes)
    if found != expected:
        missing = sorted(expected - found)[:5]
        extra = sorted(found - expected)[:5]
        raise SystemExit(
            "item default-component reports disagree with registries.json: "
            f"{len(expected - found)} missing, {len(found - expected)} extra"
            + (f"; missing {missing}" if missing else "")
            + (f"; extra {extra}" if extra else "")
        )
    return dict(sorted(sizes.items()))


def load_data_registries(jar: Path) -> dict[str, Any]:
    """Read the data-driven registries that the reports do not include.

    26.4 stores banner patterns, painting variants, loot tables and item tags
    as data files inside the client jar. They are part of the public vanilla
    data, like the block/item reports, and are committed so normal builds do
    not need Java.
    """

    banner_patterns: list[str] = []
    painting_variants: dict[str, dict[str, int]] = {}
    loot_tables: list[str] = []
    bookshelf_books: list[str] | None = None
    enchantments: list[str] = []
    enchantment_tags: list[str] = []
    with zipfile.ZipFile(jar) as archive:
        for name in archive.namelist():
            if not name.endswith(".json"):
                continue
            if name.startswith("data/minecraft/banner_pattern/"):
                data = json.loads(archive.read(name).decode("utf-8"))
                pattern = data.get("asset_id")
                if not isinstance(pattern, str) or not pattern:
                    pattern = f"minecraft:{Path(name).stem}"
                banner_patterns.append(pattern)
            elif name.startswith("data/minecraft/painting_variant/"):
                data = json.loads(archive.read(name).decode("utf-8"))
                variant = data.get("asset_id")
                if not isinstance(variant, str) or not variant:
                    variant = f"minecraft:{Path(name).stem}"
                width = data.get("width")
                height = data.get("height")
                if (
                    isinstance(width, bool)
                    or not isinstance(width, int)
                    or width <= 0
                    or isinstance(height, bool)
                    or not isinstance(height, int)
                    or height <= 0
                ):
                    raise SystemExit(
                        f"{name}: painting variant needs positive width/height"
                    )
                painting_variants[variant] = {
                    "width": width,
                    "height": height,
                }
            elif name.startswith("data/minecraft/loot_table/"):
                relative = name[len("data/minecraft/loot_table/") : -len(".json")]
                loot_tables.append(f"minecraft:{relative}")
            elif name.startswith("data/minecraft/enchantment/"):
                relative = name[len("data/minecraft/enchantment/") : -len(".json")]
                enchantments.append(f"minecraft:{relative}")
            elif name.startswith("data/minecraft/tags/enchantment/"):
                relative = name[
                    len("data/minecraft/tags/enchantment/") : -len(".json")
                ]
                enchantment_tags.append(f"minecraft:{relative}")
            elif name == "data/minecraft/tags/item/bookshelf_books.json":
                data = json.loads(archive.read(name).decode("utf-8"))
                values = data.get("values") if isinstance(data, dict) else None
                if not isinstance(values, list):
                    raise SystemExit(f"{name}: expected a values list")
                bookshelf_books = []
                for entry in values:
                    if isinstance(entry, str):
                        value = entry
                    elif isinstance(entry, dict):
                        value = entry.get("id")
                    else:
                        value = None
                    if not isinstance(value, str) or not value:
                        raise SystemExit(f"{name}: invalid item tag entry {entry!r}")
                    if ":" not in value:
                        value = f"minecraft:{value}"
                    bookshelf_books.append(value)

    if bookshelf_books is None:
        raise SystemExit(
            "data/minecraft/tags/item/bookshelf_books.json is missing from the jar"
        )
    return {
        "banner_patterns": sorted(banner_patterns),
        "painting_variants": dict(sorted(painting_variants.items())),
        "loot_tables": sorted(loot_tables),
        "bookshelf_books": sorted(bookshelf_books),
        "enchantments": sorted(enchantments),
        "enchantment_tags": sorted(enchantment_tags),
    }


def make_registry(
    reports: dict[str, Any],
    *,
    source_jar: Path | None,
    banner_patterns: list[str] | None = None,
    painting_variants: dict[str, dict[str, int]] | None = None,
    loot_tables: list[str] | None = None,
    bookshelf_books: list[str] | None = None,
    enchantments: list[str] | None = None,
    enchantment_tags: list[str] | None = None,
    minecraft_version: str = MC_VERSION,
    data_version: int = DATA_VERSION,
    pack_format: int = PACK_FORMAT,
) -> dict[str, Any]:
    blocks = reports["blocks"]
    output_blocks: dict[str, Any] = {}
    state_count = 0

    for block_id in sorted(blocks):
        entry = blocks[block_id]
        properties = entry.get("properties", {}) or {}
        states = entry.get("states", []) or []
        state_count += len(states)
        default: dict[str, str] = {}
        for state in states:
            if state.get("default"):
                default = dict(state.get("properties", {}))
                break
        if properties and not default:
            raise SystemExit(f"{block_id} has properties but no default state in blocks.json")
        output_blocks[block_id] = {
            "properties": properties,
            "default": default,
        }

    items = reports["items"]
    item_set = set(items)
    entities = reports["entities"]
    components = reports["data_component_types"]
    patterns = sorted(banner_patterns or [])
    variants = dict(sorted((painting_variants or {}).items()))
    tables = sorted(loot_tables or [])
    books = sorted(bookshelf_books or [])
    enchantment_ids = sorted(enchantments or [])
    enchantment_tag_ids = sorted(enchantment_tags or [])
    max_stack_sizes = dict(sorted(reports["item_max_stack_sizes"].items()))
    if set(max_stack_sizes) != item_set:
        raise SystemExit("item max stack sizes do not match the item registry")
    unknown_books = sorted(set(books) - item_set)
    if unknown_books:
        raise SystemExit(
            "bookshelf_books contains unknown items: "
            + ", ".join(unknown_books[:5])
        )
    return {
        "minecraft_version": minecraft_version,
        "data_version": int(data_version),
        "pack_format": int(pack_format),
        "source_jar": source_jar.name if source_jar else None,
        "source_sha256": sha256_file(source_jar) if source_jar else None,
        "block_count": len(output_blocks),
        "block_state_count": state_count,
        "item_count": len(items),
        "entity_count": len(entities),
        "data_component_count": len(components),
        "banner_pattern_count": len(patterns),
        "painting_variant_count": len(variants),
        "loot_table_count": len(tables),
        "bookshelf_book_count": len(books),
        "loot_function_type_count": len(reports["loot_function_types"]),
        "loot_condition_type_count": len(reports["loot_condition_types"]),
        "loot_pool_entry_type_count": len(reports["loot_pool_entry_types"]),
        "enchantment_count": len(enchantment_ids),
        "enchantment_tag_count": len(enchantment_tag_ids),
        "blocks": output_blocks,
        "items": items,
        "entities": entities,
        "data_component_types": components,
        "banner_patterns": patterns,
        "painting_variants": variants,
        "item_max_stack_sizes": max_stack_sizes,
        "loot_tables": tables,
        "bookshelf_books": books,
        "loot_function_types": reports["loot_function_types"],
        "loot_condition_types": reports["loot_condition_types"],
        "loot_pool_entry_types": reports["loot_pool_entry_types"],
        "enchantments": enchantment_ids,
        "enchantment_tags": enchantment_tag_ids,
    }


def serialize_registry(registry: dict[str, Any]) -> str:
    return json.dumps(registry, sort_keys=True, separators=(",", ":")) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--reports", type=Path, help="Existing vanilla reports directory")
    parser.add_argument("--jar", type=Path, help="26.4 client or server jar")
    parser.add_argument("--java", help="Java 25 executable (defaults to Prism runtime, then PATH)")
    parser.add_argument("--classpath", help="Optional extra classpath for the data generator")
    parser.add_argument("--prism-root", type=Path, default=DEFAULT_PRISM_ROOT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--check", action="store_true", help="Compare with the existing file")
    args = parser.parse_args(argv)

    jar = args.jar
    if jar is None and args.reports is None:
        jar = DEFAULT_PRISM_JAR
    if jar is not None and not jar.is_file():
        raise SystemExit(f"Jar not found: {jar}")

    version_data = read_jar_version(jar) if jar else None
    minecraft_version = str(version_data.get("id", MC_VERSION)) if version_data else MC_VERSION
    data_version = int(version_data.get("world_version", DATA_VERSION)) if version_data else DATA_VERSION
    pack_format = (
        int(version_data.get("pack_version", {}).get("data_major", PACK_FORMAT))
        if version_data
        else PACK_FORMAT
    )

    reports_dir = args.reports
    temp_dir: tempfile.TemporaryDirectory[str] | None = None
    try:
        if reports_dir is None:
            assert jar is not None
            print(f"Running vanilla data generator for Minecraft {minecraft_version}...")
            temp_dir = tempfile.TemporaryDirectory(prefix="mc-registry-")
            reports_dir = run_data_generator(
                jar,
                resolve_java(args.java),
                Path(temp_dir.name),
                classpath=args.classpath,
                prism_root=args.prism_root,
            )

        reports = load_reports(reports_dir)
        data_registries: dict[str, Any] = {}
        if jar is not None:
            data_registries = load_data_registries(jar)
        elif args.output.is_file():
            # Reports-only regeneration cannot rescan the jar; preserve the
            # committed data-driven lists so --check remains meaningful.
            current_data = json.loads(args.output.read_text(encoding="utf-8"))
            missing = [
                key
                for key in (
                    "banner_patterns",
                    "painting_variants",
                    "loot_tables",
                    "bookshelf_books",
                    "enchantments",
                    "enchantment_tags",
                )
                if not isinstance(current_data.get(key), list)
            ]
            if missing:
                raise SystemExit(
                    f"{args.output} is missing jar-derived data "
                    f"({', '.join(missing)}); regenerate with --jar"
                )
            data_registries = {
                "banner_patterns": current_data["banner_patterns"],
                "painting_variants": current_data["painting_variants"],
                "loot_tables": current_data["loot_tables"],
                "bookshelf_books": current_data["bookshelf_books"],
                "enchantments": current_data["enchantments"],
                "enchantment_tags": current_data["enchantment_tags"],
            }
        else:
            raise SystemExit(
                "Reports-only generation needs an existing registry for the "
                "jar-derived lists; pass --jar or write a registry first"
            )
        registry = make_registry(
            reports,
            source_jar=jar,
            **data_registries,
            minecraft_version=minecraft_version,
            data_version=data_version,
            pack_format=pack_format,
        )
        text = serialize_registry(registry)

        if args.check:
            if not args.output.is_file():
                raise SystemExit(f"Registry not found: {args.output}")
            current = args.output.read_text(encoding="utf-8")
            if current == text:
                print(f"Registry is up to date: {args.output}")
                return 0
            current_data = json.loads(current)
            print(
                f"Registry differs: {args.output} "
                f"({current_data.get('block_count')} blocks, "
                f"{current_data.get('item_count')} items, "
                f"{current_data.get('entity_count', 0)} entities) vs generated "
                f"({registry['block_count']} blocks, {registry['item_count']} items, "
                f"{registry['entity_count']} entities)"
            )
            return 1

        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(text, encoding="utf-8")
        print(
            f"Minecraft {minecraft_version}: {registry['block_count']:,} blocks, "
            f"{registry['block_state_count']:,} states, {registry['item_count']:,} items, "
            f"{registry['entity_count']:,} entities, "
            f"{registry['data_component_count']:,} data components, "
            f"{registry['banner_pattern_count']:,} banner patterns, "
            f"{registry['painting_variant_count']:,} painting variants, "
            f"{registry['loot_table_count']:,} loot tables, "
            f"{registry['bookshelf_book_count']:,} bookshelf books, "
            f"{registry['enchantment_count']:,} enchantments, "
            f"{registry['enchantment_tag_count']:,} enchantment tags"
        )
        print(f"Wrote {args.output} ({len(text.encode('utf-8')):,} bytes)")
        return 0
    finally:
        if temp_dir is not None:
            temp_dir.cleanup()


if __name__ == "__main__":
    sys.exit(main())
