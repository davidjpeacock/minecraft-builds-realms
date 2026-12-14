"""Tests for tools/install.py."""

from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from tools import install, nbt


class WorldNameTests(unittest.TestCase):
    def test_unwraps_realm_nesting(self) -> None:
        cases = {
            "Goofballia Wilderness": "Goofballia Wilderness",
            "A (A)": "A",
            "A (A (A))-3": "A",
            "A (A (A (A))-3)-2": "A",
            "Otonabee (Otonabee)": "Otonabee",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(install.base_world_name(value), expected)

    def test_leaves_ordinary_parentheses(self) -> None:
        for value in ("Anfield (1)", "My World (Survival)", "Sector-7"):
            with self.subTest(value=value):
                self.assertEqual(install.base_world_name(value), value)

    def test_backup_slug(self) -> None:
        self.assertEqual(
            install.backup_slug("Goofballia Wilderness (Goofballia Wilderness)-3"),
            "goofballia-wilderness",
        )
        self.assertEqual(install.backup_slug("Anfield (1)"), "anfield-1")
        self.assertEqual(install.backup_slug("***"), "world")
        slug = install.backup_slug("A" * 80)
        self.assertLessEqual(len(slug), 48)
        self.assertFalse(slug.endswith("-"))

    def test_backup_slug_folds_accents(self) -> None:
        self.assertEqual(install.backup_slug("Grüner Wald"), "gruner-wald")
        self.assertEqual(install.backup_slug("Мир"), "world")


class WorldOrderTests(unittest.TestCase):
    def test_sort_worlds_newest_first(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            old = root / "Old"
            new = root / "New"
            missing = root / "Missing"
            for path in (old, new, missing):
                path.mkdir()
            (old / "level.dat").write_bytes(b"x")
            (new / "level.dat").write_bytes(b"x")
            os.utime(old / "level.dat", (1_000, 1_000))
            os.utime(new / "level.dat", (2_000, 2_000))
            self.assertEqual(
                install.sort_worlds([old, new, missing]), [new, old, missing]
            )


class BackupNameTests(unittest.TestCase):
    def test_unique_backup_path(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            label = "2026-01-01-010101_world"
            self.assertEqual(install.unique_backup_path(root, label).name, label)
            (root / label).mkdir()
            self.assertEqual(
                install.unique_backup_path(root, label).name, f"{label}-2"
            )


class WorldRenameTests(unittest.TestCase):
    def _world(self, root: Path, name: str, level_name: str) -> Path:
        world = root / name
        world.mkdir(parents=True)
        (world / "level.dat").write_bytes(
            nbt.serialize(
                {
                    "Data": {
                        "LevelName": level_name,
                        "RandomSeed": nbt.Long(123),
                    }
                }
            )
        )
        return world

    def test_rename_and_level_name_are_normalized(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saves = root / "saves"
            backups = root / "backups"
            world = self._world(
                saves,
                "Goofballia Wilderness (Goofballia Wilderness)-3",
                "Goofballia Wilderness (Goofballia Wilderness)",
            )
            original_level = (world / "level.dat").read_bytes()

            result = install.normalize_world(world, backups, assume_yes=True)

            self.assertEqual(result, saves / "Goofballia Wilderness")
            self.assertTrue(result.is_dir())
            self.assertFalse(world.exists())
            data = nbt.load(result / "level.dat")
            self.assertEqual(data["Data"]["LevelName"], "Goofballia Wilderness")
            self.assertEqual(data["Data"]["RandomSeed"], nbt.Long(123))
            kept = list(backups.glob("*_level.dat"))
            self.assertEqual(len(kept), 1)
            self.assertEqual(kept[0].read_bytes(), original_level)
            entries = [
                json.loads(line)
                for line in (backups / "index.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            self.assertEqual(
                {entry["type"] for entry in entries},
                {"level_name", "world_rename"},
            )
            rename = next(entry for entry in entries if entry["type"] == "world_rename")
            self.assertEqual(rename["from"], world.name)
            self.assertEqual(rename["to"], "Goofballia Wilderness")

    def test_rename_is_skipped_when_target_exists(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saves = root / "saves"
            backups = root / "backups"
            self._world(saves, "A", "A")
            world = self._world(saves, "A (A)", "A (A)")

            result = install.normalize_world(world, backups, assume_yes=True)

            self.assertEqual(result, world)
            self.assertTrue(world.is_dir())
            entries = [
                json.loads(line)
                for line in (backups / "index.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            # The LevelName is still repaired (the Realm name comes from it),
            # but the folder rename is skipped.
            self.assertEqual(
                [entry["type"] for entry in entries], ["level_name"]
            )

    def test_rename_respects_a_decline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saves = root / "saves"
            backups = root / "backups"
            world = self._world(saves, "A (A)", "A (A)")
            with mock.patch("builtins.input", return_value="n"):
                result = install.normalize_world(world, backups)
            self.assertEqual(result, world)
            self.assertTrue(world.is_dir())
            self.assertFalse((backups / "index.jsonl").exists())

    def test_clean_level_name_is_left_alone(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saves = root / "saves"
            backups = root / "backups"
            world = self._world(saves, "A (A)", "Anfield (1)")

            result = install.normalize_world(world, backups, assume_yes=True)

            self.assertEqual(result, saves / "A")
            data = nbt.load(result / "level.dat")
            self.assertEqual(data["Data"]["LevelName"], "Anfield (1)")
            self.assertFalse(list(backups.glob("*_level.dat")))
            entries = [
                json.loads(line)
                for line in (backups / "index.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            self.assertEqual([entry["type"] for entry in entries], ["world_rename"])

    def test_main_renames_before_installing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saves = root / "saves"
            backups = root / "backups"
            home = root / "home"
            home.mkdir()
            new = self._world(saves, "New World (New World)", "New World (New World)")
            old = self._world(saves, "Old World", "Old World")
            (new / "datapacks" / "old-pack").mkdir(parents=True)
            (new / "datapacks" / "old-pack" / "pack.mcmeta").write_text(
                "{}", encoding="utf-8"
            )
            os.utime(new / "level.dat", (2_000, 2_000))
            os.utime(old / "level.dat", (1_000, 1_000))

            output = io.StringIO()
            with mock.patch.dict(os.environ, {"HOME": str(home)}):
                with mock.patch("builtins.input", return_value=""):
                    with mock.patch.object(
                        sys,
                        "argv",
                        [
                            "install.py",
                            "--saves",
                            str(saves),
                            "--latest",
                            "--backup-dir",
                            str(backups),
                        ],
                    ):
                        with contextlib.redirect_stdout(output):
                            install.main()

            installed = saves / "New World"
            self.assertTrue(installed.is_dir())
            self.assertFalse(new.exists())
            self.assertTrue(
                (installed / "datapacks" / "minecraft-builds-realms").is_dir()
            )
            self.assertIn('Renamed world: "New World (New World)"', output.getvalue())
            entries = [
                json.loads(line)
                for line in (backups / "index.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            self.assertEqual(
                [entry["type"] for entry in entries],
                ["level_name", "world_rename", "backup"],
            )
            backup_entry = entries[-1]
            self.assertTrue(backup_entry["backup"].endswith("_new-world"))
            self.assertTrue(
                list(backups.glob("*_level.dat")), "original level.dat kept"
            )


class BackupSafetyTests(unittest.TestCase):
    def test_default_backup_root_is_inside_repo(self) -> None:
        self.assertEqual(install.DEFAULT_BACKUP_ROOT, install.ROOT / "backups")

    def test_default_backup_root_is_gitignored(self) -> None:
        if not install.in_git_worktree():
            self.skipTest("not a git worktree")
        install.ensure_backup_root_safe(install.DEFAULT_BACKUP_ROOT)
        self.assertTrue(install.git_ignored(install.DEFAULT_BACKUP_ROOT))

    def test_unignored_repo_path_is_rejected(self) -> None:
        if not install.in_git_worktree():
            self.skipTest("not a git worktree")
        with self.assertRaises(SystemExit):
            install.ensure_backup_root_safe(install.PACK)

    def test_unignored_default_root_is_rejected(self) -> None:
        with mock.patch.object(install, "in_git_worktree", return_value=True):
            with mock.patch.object(install, "git_ignored", return_value=False):
                with self.assertRaises(SystemExit):
                    install.ensure_backup_root_safe(install.DEFAULT_BACKUP_ROOT)

    def test_outside_repo_path_is_allowed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            install.ensure_backup_root_safe(Path(tmp) / "backups")


class LatestSelectionTests(unittest.TestCase):
    def test_latest_installs_into_newest_world(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            saves = root / "saves"
            backups = root / "backups"
            home = root / "home"
            home.mkdir()
            for name, stamp in (("Old World", 1_000), ("New World", 2_000)):
                world = saves / name
                (world / "datapacks" / "old-pack").mkdir(parents=True)
                (world / "level.dat").touch()
                (world / "datapacks" / "old-pack" / "pack.mcmeta").write_text(
                    "{}", encoding="utf-8"
                )
                os.utime(world / "level.dat", (stamp, stamp))

            output = io.StringIO()
            with mock.patch.dict(os.environ, {"HOME": str(home)}):
                with mock.patch.object(
                    sys,
                    "argv",
                    [
                        "install.py",
                        "--saves",
                        str(saves),
                        "--latest",
                        "--backup-dir",
                        str(backups),
                    ],
                ):
                    with contextlib.redirect_stdout(output):
                        install.main()

            text = output.getvalue()
            self.assertIn("Using the newest world:", text)
            self.assertIn("New World", text)
            created = [path.name for path in backups.iterdir() if path.is_dir()]
            self.assertEqual(len(created), 1)
            self.assertTrue(created[0].endswith("_new-world"))
            entries = [
                json.loads(line)
                for line in (backups / "index.jsonl")
                .read_text(encoding="utf-8")
                .splitlines()
            ]
            self.assertEqual(len(entries), 1)
            self.assertEqual(entries[0]["backup"], created[0])
            self.assertEqual(entries[0]["source_label"], "New World")
            self.assertTrue(entries[0]["source_path"].endswith("New World"))
            self.assertTrue(entries[0]["tree_sha256"])
            self.assertEqual(entries[0]["file_count"], 1)
            self.assertTrue(
                (saves / "New World" / "datapacks" / "minecraft-builds-realms").is_dir()
            )
            self.assertFalse(
                (saves / "Old World" / "datapacks" / "minecraft-builds-realms").exists()
            )


if __name__ == "__main__":
    unittest.main()
