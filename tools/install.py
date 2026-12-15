#!/usr/bin/env python3
"""Install the generated data pack into a Minecraft world save.

    python3 tools/install.py            # pick a world interactively
    python3 tools/install.py --list     # only list worlds, newest first
    python3 tools/install.py --latest   # install into the newest world
    python3 tools/install.py 2          # pick world number 2
    python3 tools/install.py "My World"
    python3 tools/install.py --saves /path/to/saves
    python3 tools/install.py --backup-dir /path/to/backups "My World"

The script only adds (or replaces) ``datapacks/minecraft-builds-realms`` inside
the chosen world. Existing data packs are copied to ``backups/`` in this
repository first (gitignored); use ``--backup-dir`` for another location.
Backup folders are named ``YYYY-MM-DD-HHMMSS_<slug>`` and recorded in
``index.jsonl`` next to them. An in-repo backup directory is refused unless
git confirms it is ignored.

Repeated Realm downloads arrive with mangled folder names such as
``Name (Name (...))-2``; uploading one nests the name deeper on every cycle.
The installer detects this and offers to rename the world folder and the
``LevelName`` inside ``level.dat`` back to the base name before installing.
It keeps the original ``level.dat`` in ``backups/`` and records every change
in ``index.jsonl``. Pass ``--keep-name`` to leave the world untouched.
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import datetime
from pathlib import Path

try:
    import nbt
except ImportError:  # imported as tools.install from the repository root
    from tools import nbt

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "pack"
PACK_NAME = "minecraft-builds-realms"
DEFAULT_BACKUP_ROOT = ROOT / "backups"


def candidate_save_dirs() -> list[Path]:
    home = Path.home()
    dirs = [
        home / ".minecraft" / "saves",
        home / ".var" / "app" / "com.mojang.Minecraft" / ".minecraft" / "saves",
        home / "Library" / "Application Support" / "minecraft" / "saves",
    ]
    if os.name == "nt":
        appdata = os.environ.get("APPDATA")
        if appdata:
            dirs.append(Path(appdata) / ".minecraft" / "saves")

    launchers = [
        home / ".local" / "share" / "PrismLauncher" / "instances",
        home / ".var" / "app" / "org.prismlauncher.PrismLauncher" / "data"
        / "PrismLauncher" / "instances",
        home / ".local" / "share" / "multimc" / "instances",
    ]
    for launcher in launchers:
        if not launcher.is_dir():
            continue
        for instance in sorted(launcher.iterdir()):
            if not instance.is_dir():
                continue
            dirs.append(instance / "minecraft" / "saves")
            dirs.append(instance / ".minecraft" / "saves")

    seen: set[Path] = set()
    unique = []
    for path in dirs:
        try:
            resolved = path.resolve()
        except OSError:
            continue
        if resolved not in seen:
            seen.add(resolved)
            unique.append(resolved)
    return unique


def find_worlds(extra_dir: Path | None) -> list[Path]:
    bases = candidate_save_dirs()
    if extra_dir is not None:
        bases.insert(0, extra_dir)

    worlds: list[Path] = []
    seen: set[Path] = set()
    for base in bases:
        if not base.is_dir():
            continue
        for entry in sorted(base.iterdir()):
            if not entry.is_dir() or not (entry / "level.dat").is_file():
                continue
            try:
                resolved = entry.resolve()
            except OSError:
                continue
            if resolved not in seen:
                seen.add(resolved)
                worlds.append(entry)
    return worlds


def is_world_open(world: Path) -> bool:
    lock = world / "session.lock"
    if not lock.exists():
        return False
    try:
        import fcntl
    except ImportError:
        return False
    try:
        with open(lock, "r+b") as handle:
            try:
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
            fcntl.flock(handle, fcntl.LOCK_UN)
    except OSError:
        return False
    return False


def base_world_name(name: str) -> str:
    """Reduce ``Name (Name (...))-2`` to the base name, safely."""
    value = name.strip()
    if " (" in value:
        value = re.sub(r"-\d+$", "", value)
    while True:
        prefix, marker, rest = value.partition(" (")
        if not marker or not rest.endswith(")"):
            return value
        inner = rest[:-1]
        if (
            inner == prefix
            or inner.startswith(prefix + " (")
            or inner.startswith(prefix + ")")
        ):
            value = prefix
            continue
        return value


def backup_slug(name: str) -> str:
    text = unicodedata.normalize("NFKD", base_world_name(name))
    text = "".join(char for char in text if not unicodedata.combining(char))
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    slug = slug[:48].rstrip("-")
    return slug or "world"


def rename_target(world: Path) -> Path | None:
    """The normalized folder for a Realms-mangled world name, or ``None``."""
    base = base_world_name(world.name)
    if base == world.name:
        return None
    return world.parent / base


def fix_level_name(world: Path, backup_root: Path, label: str) -> bool:
    """Rewrite a nested ``LevelName`` inside ``level.dat``.

    The Realm slot takes its name from ``LevelName``, so the folder alone is
    not enough. Returns ``True`` when the name was changed. The original
    ``level.dat`` is copied into ``backup_root`` first and the change is
    recorded in ``index.jsonl``.
    """
    level = world / "level.dat"
    try:
        data = nbt.load(level)
    except (OSError, nbt.NBTError) as error:
        print(f"Warning: could not read {level} ({error}); leaving the name inside.")
        return False
    storage = data.get("Data")
    current = storage.get("LevelName") if isinstance(storage, dict) else None
    if not isinstance(current, str):
        return False
    base = base_world_name(current)
    if base == current:
        return False
    backup_root.mkdir(parents=True, exist_ok=True)
    destination = unique_backup_path(backup_root, f"{label}_level.dat")
    shutil.copy2(level, destination)
    temporary = level.with_name(level.name + ".tmp")
    try:
        storage["LevelName"] = base
        temporary.write_bytes(gzip.compress(nbt.serialize(data)))
        os.replace(temporary, level)
    except (OSError, nbt.NBTError) as error:
        temporary.unlink(missing_ok=True)
        print(
            f"Warning: could not rewrite {level} ({error}); the original "
            f"is kept at {destination}."
        )
        return False
    append_index(
        backup_root,
        {
            "backup": destination.name,
            "created": datetime.now().astimezone().isoformat(timespec="seconds"),
            "from": current,
            "source_path": str(world),
            "to": base,
            "type": "level_name",
        },
    )
    print(f'Level name inside the world: "{current}" -> "{base}"')
    return True


def normalize_world(world: Path, backup_root: Path, *, assume_yes: bool = False) -> Path:
    """Offer to un-nest a Realms-mangled world name before installing.

    Downloading a Realm repeatedly produces folder names such as
    ``Name (Name (...))-2``; uploading one nests the name deeper every cycle.
    This rewrites the nested ``LevelName``, renames the folder back to the
    base name, and records both in ``backup_root``. Returns the world path to
    continue with, which may be the unchanged original.
    """
    target = rename_target(world)
    if target is None:
        return world
    if not assume_yes:
        try:
            answer = (
                input(
                    f'\nRename "{world.name}" to "{target.name}" before '
                    "installing? [Y/n] "
                )
                .strip()
                .lower()
            )
        except EOFError:
            answer = "n"
        if answer not in ("", "y", "yes"):
            print("Keeping the existing world name.")
            return world
    ensure_backup_root_safe(backup_root)
    now = datetime.now().astimezone()
    label = f"{now:%Y-%m-%d-%H%M%S}_{backup_slug(world.name)}"
    fix_level_name(world, backup_root, label)
    if target.exists():
        print(
            f"Warning: {target} already exists; the world keeps its current "
            "folder name. Remove or rename the older copy, then run this "
            "again to fix the folder name too."
        )
        return world
    original = world.name
    try:
        world.rename(target)
    except OSError as error:
        print(f"Warning: could not rename {world} ({error}); installing anyway.")
        return world
    backup_root.mkdir(parents=True, exist_ok=True)
    append_index(
        backup_root,
        {
            "created": now.isoformat(timespec="seconds"),
            "from": original,
            "source_path": str(world),
            "to": target.name,
            "type": "world_rename",
        },
    )
    print(f'Renamed world: "{original}" -> "{target.name}"')
    return target


def world_mtime(world: Path) -> float:
    try:
        return (world / "level.dat").stat().st_mtime
    except OSError:
        return 0.0


def sort_worlds(worlds: list[Path]) -> list[Path]:
    """Newest first, with a stable name tie-break."""
    return sorted(
        worlds,
        key=lambda world: (-world_mtime(world), world.name.casefold()),
    )


def world_modified(world: Path) -> str:
    stamp = world_mtime(world)
    if not stamp:
        return "unknown"
    return datetime.fromtimestamp(stamp).strftime("%Y-%m-%d %H:%M")


def tree_digest(path: Path) -> tuple[str, int, int]:
    digest = hashlib.sha256()
    files = 0
    size = 0
    for entry in sorted(path.rglob("*")):
        if entry.is_symlink() or not entry.is_file():
            continue
        relative = entry.relative_to(path).as_posix().encode("utf-8", "surrogateescape")
        digest.update(relative + b"\0")
        with entry.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        files += 1
        size += entry.stat().st_size
    return digest.hexdigest(), files, size


def append_index(root: Path, entry: dict) -> None:
    with (root / "index.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")


def unique_backup_path(root: Path, label: str) -> Path:
    candidate = root / label
    counter = 2
    while candidate.exists():
        candidate = root / f"{label}-{counter}"
        counter += 1
    return candidate


def in_git_worktree() -> bool:
    try:
        result = subprocess.run(
            ["git", "-C", str(ROOT), "rev-parse", "--is-inside-work-tree"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        return False
    return result.returncode == 0 and result.stdout.strip() == b"true"


def git_ignored(path: Path) -> bool:
    try:
        relative = path.expanduser().resolve().relative_to(ROOT)
    except ValueError:
        return False
    try:
        result = subprocess.run(
            [
                "git",
                "-C",
                str(ROOT),
                "check-ignore",
                "-q",
                "--no-index",
                f"{relative.as_posix()}/",
            ],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            check=False,
        )
    except OSError:
        return False
    return result.returncode == 0


def ensure_backup_root_safe(path: Path) -> None:
    """Refuse an in-repo backup path that git does not ignore."""
    resolved = path.expanduser().resolve()
    if not resolved.is_relative_to(ROOT):
        return
    if not in_git_worktree():
        return
    if not git_ignored(resolved):
        raise SystemExit(
            f"Refusing to write backups to {resolved}: it is inside the "
            "repository but not covered by .gitignore."
        )


def choose_world(worlds: list[Path], value: str) -> Path:
    if not worlds:
        raise SystemExit("No Minecraft worlds found. Use --saves <folder>.")

    candidate = Path(value).expanduser()
    if candidate.is_dir() and (candidate / "level.dat").is_file():
        return candidate
    if value.isdigit():
        index = int(value)
        if 1 <= index <= len(worlds):
            return worlds[index - 1]
        raise SystemExit(f"World number must be 1-{len(worlds)}")

    matches = [world for world in worlds if world.name.casefold() == value.casefold()]
    if not matches:
        matches = [
            world for world in worlds if value.casefold() in world.name.casefold()
        ]
    if len(matches) == 1:
        return matches[0]
    if not matches:
        raise SystemExit(f"No world matched {value!r}")
    raise SystemExit("That name matches more than one world; use a number instead.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("world", nargs="?", help="world number, name, or path")
    parser.add_argument(
        "--latest",
        action="store_true",
        help="pick the newest world by level.dat mtime",
    )
    parser.add_argument("--saves", type=Path, help="extra saves folder to search")
    parser.add_argument("--list", action="store_true", help="list worlds and exit")
    parser.add_argument(
        "--backup-dir",
        type=Path,
        help="where to keep datapack backups (default: backups/ in this repo)",
    )
    parser.add_argument(
        "--keep-name",
        action="store_true",
        help="do not offer to rename a Realms-mangled world name",
    )
    parser.add_argument(
        "--force", action="store_true", help="install even if the world looks open"
    )
    args = parser.parse_args()

    if args.list and args.latest:
        parser.error("--list and --latest cannot be combined")
    if args.latest and args.world:
        parser.error("use either a world or --latest, not both")

    if not (PACK / "pack.mcmeta").is_file():
        raise SystemExit("pack/ is missing; run: python3 tools/build.py")

    worlds = sort_worlds(find_worlds(args.saves))
    if args.list:
        if not worlds:
            print("No worlds found.")
            return
        for index, world in enumerate(worlds, 1):
            newest = "  (newest)" if index == 1 else ""
            print(
                f"{index:2d}. {world.name}  (modified {world_modified(world)}){newest}\n"
                f"    {world}"
            )
        return

    if args.latest:
        if not worlds:
            raise SystemExit("No Minecraft worlds found. Use --saves <folder>.")
        world = worlds[0]
        print(f"Using the newest world: {world}")
    elif args.world:
        world = choose_world(worlds, args.world)
    else:
        if not worlds:
            raise SystemExit(
                "No Minecraft worlds found. Start the game once, or use --saves."
            )
        print("Minecraft worlds found:\n")
        for index, world in enumerate(worlds, 1):
            newest = "  (newest)" if index == 1 else ""
            print(
                f"{index:2d}. {world.name}  (modified {world_modified(world)}){newest}\n"
                f"    {world}"
            )
        print("\nPick the world you just downloaded from Realms (newest modified time).")
        answer = input("\nWorld number to install into: ").strip() or "1"
        world = choose_world(worlds, answer)

    backup_root = (
        args.backup_dir.expanduser()
        if args.backup_dir is not None
        else DEFAULT_BACKUP_ROOT
    )

    if not args.keep_name:
        world = normalize_world(world, backup_root)

    if not (world / "level.dat").is_file():
        raise SystemExit(f"{world} does not look like a world (no level.dat)")

    if is_world_open(world) and not args.force:
        raise SystemExit(
            "That world is open in Minecraft. Close it first, then run this again."
        )

    datapacks = world / "datapacks"
    if datapacks.is_dir() and any(datapacks.iterdir()):
        now = datetime.now().astimezone()
        ensure_backup_root_safe(backup_root)
        backup_root.mkdir(parents=True, exist_ok=True)
        label = f"{now:%Y-%m-%d-%H%M%S}_{backup_slug(world.name)}"
        backup = unique_backup_path(backup_root, label)
        shutil.copytree(datapacks, backup)
        digest, files, _size = tree_digest(backup)
        source = base_world_name(world.name)
        append_index(
            backup_root,
            {
                "backup": backup.name,
                "created": now.isoformat(timespec="seconds"),
                "source": source,
                "source_label": source,
                "source_path": str(world),
                "world_name": world.name,
                "type": "backup",
                "tree_sha256": digest,
                "file_count": files,
            },
        )
        print(f"Backed up existing data packs to {backup}")

    destination = datapacks / PACK_NAME
    if destination.exists():
        shutil.rmtree(destination)
    destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(PACK, destination)

    print()
    print(f"Installed into: {world}")
    print(f"Data pack:     {destination}")
    print()
    print("Upload to Realms:")
    print("  1. Quit to the title screen and open Minecraft Realms.")
    print("  2. Select the Realm, click Configure, then choose the active world.")
    print("  3. Choose Reset World -> Upload World and pick:")
    print(f"       {world.name}")
    print("  4. Upload, then join and run:  /function builds:list")
    print()
    print(
        "If this is a Realm download, download the latest backup first so you "
        "do not replace newer progress."
    )


if __name__ == "__main__":
    sys.exit(main())
