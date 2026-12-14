"""Tests for generic site declarations and the sites/ loader."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools import preview
from tools.audit import audit_build
from tools.recipes import load_all
from tools.site import Site, SiteError, SiteMember
from tools.sites import load_all as load_sites, load_site
from tools.structure import Build

STONE = "minecraft:stone"


def make_exterior(name: str, size=(4, 3, 4)) -> Build:
    build = Build(name, size=size)
    build.fill((0, 0, 0), (size[0] - 1, 0, size[2] - 1), STONE)
    build.audit = {"walkable": False}
    return build


class SiteTests(unittest.TestCase):
    def test_commands_and_relative_suggestion(self) -> None:
        site = Site(
            "harbor",
            label="Harbor site",
            placement_hint="Stand at the quay corner.",
            members=(
                SiteMember("watchtower"),
                ("warehouse", (6, 0, 4)),
                ("pier", (-3, 2, 12), "Pier"),
            ),
        )
        self.assertEqual(
            site.commands(),
            [
                "place template builds:watchtower ~ ~ ~",
                "place template builds:warehouse ~6 ~ ~4",
                "place template builds:pier ~-3 ~2 ~12",
            ],
        )
        self.assertEqual(
            site.suggest(),
            "execute positioned ~ ~ ~ run function builds:harbor/place",
        )
        self.assertEqual(site.placement_hint, "Stand at the quay corner.")
        self.assertEqual(
            [member.label for member in site.member_specs],
            [None, None, "Pier"],
        )

    def test_same_build_can_be_placed_twice(self) -> None:
        site = Site(
            "twin_towers",
            members=(("tower", (0, 0, 0)), ("tower", (8, 0, 0))),
        )
        self.assertEqual(len(site.members), 2)
        self.assertEqual(site.members[1], ("tower", (8, 0, 0)))

    def test_site_name_need_not_match_a_build(self) -> None:
        site = Site("free_site", members=(("tower", (0, 0, 0)),))
        self.assertEqual(site.function, "free_site/place")

    def test_invalid_sites_are_rejected(self) -> None:
        with self.assertRaises(SiteError):
            Site("Bad Name", members=(("tower", (0, 0, 0)),))
        with self.assertRaises(SiteError):
            Site("empty")
        with self.assertRaises(SiteError):
            Site("bad_offset", members=(("tower", (0, 0)),))
        with self.assertRaises(SiteError):
            Site("bad_member", members=(("Tower", (0, 0, 0)),))
        with self.assertRaises(SiteError):
            Site("bad_hint", members=(("tower",),), placement_hint="two\nlines")

    def test_custom_function_path(self) -> None:
        site = Site(
            "harbor",
            function="sites/harbor/place",
            members=(("tower", (0, 0, 0)),),
        )
        self.assertEqual(
            site.suggest(),
            "execute positioned ~ ~ ~ run function builds:sites/harbor/place",
        )

    def test_member_build_paths_are_allowed(self) -> None:
        site = Site(
            "harbor",
            members=(("buildings/fortifications/keep", (0, 0, 0)),),
        )
        self.assertEqual(
            site.commands(),
            ["place template builds:buildings/fortifications/keep ~ ~ ~"],
        )
        for name in ("../keep", "buildings//keep", "buildings/../keep"):
            with self.subTest(name=name):
                with self.assertRaises(SiteError):
                    Site("bad", members=((name, (0, 0, 0)),))


class SiteLoaderTests(unittest.TestCase):
    def test_repository_sites_load_for_their_builds(self) -> None:
        builds = load_all()
        sites = load_sites(builds)
        self.assertEqual([site.name for site in sites], ["keep"])
        self.assertEqual(
            sites[0].members,
            (
                ("terrain/keep_island", (0, 0, 0)),
                ("buildings/fortifications/keep", (4, 11, 4)),
                ("infrastructure/keep_dock", (11, 0, -9)),
            ),
        )

    def test_missing_member_build_is_rejected(self) -> None:
        class OnlyKeep:
            name = "buildings/fortifications/keep"

        with self.assertRaises(SiteError):
            load_sites([OnlyKeep()])

    def test_load_site_from_a_file(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "harbor.py"
            path.write_text(
                "from tools.site import Site\n"
                "SITE = Site('harbor', members=(('watchtower', (0, 0, 0)),))\n",
                encoding="utf-8",
            )
            site = load_site(path)
            self.assertEqual(site.name, "harbor")

    def test_site_filename_must_match_name(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "wrong.py"
            path.write_text(
                "from tools.site import Site\n"
                "SITE = Site('harbor', members=(('watchtower', (0, 0, 0)),))\n",
                encoding="utf-8",
            )
            with self.assertRaises(SiteError):
                load_site(path)

    def test_missing_site_object_is_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "missing.py"
            path.write_text("SITE = None\n", encoding="utf-8")
            with self.assertRaises(SiteError):
                load_site(path)


class SitePreviewTests(unittest.TestCase):
    def test_site_preview_files_are_standalone_and_collision_safe(self) -> None:
        tower = make_exterior("harbor", size=(4, 3, 4))
        site = Site(
            "harbor",
            label="Harbor site",
            members=(("harbor", (0, 0, 0)),),
        )
        bundle = preview.generate_previews(
            [tower], [site], reports=[audit_build(tower)]
        )
        self.assertIn(Path("harbor.md"), bundle.files)
        self.assertIn(Path("harbor-site.md"), bundle.files)
        self.assertIn(Path("harbor-site-plan.svg"), bundle.files)
        self.assertIn(Path("harbor-site-iso.svg"), bundle.files)

    def test_site_only_refresh_does_not_render_member_build(self) -> None:
        tower = make_exterior("watchtower", size=(4, 3, 4))
        site = Site("harbor", members=(("watchtower", (0, 0, 0)),))
        bundle = preview.generate_previews(
            [tower],
            [site],
            reports=[audit_build(tower)],
            only={"harbor"},
        )
        self.assertEqual(bundle.build_names, set())
        self.assertEqual(bundle.site_names, {"harbor"})
        self.assertIn(Path("harbor-site.md"), bundle.files)
        self.assertNotIn(Path("watchtower.md"), bundle.files)

    def test_naming_a_member_build_refreshes_its_site(self) -> None:
        tower = make_exterior("watchtower", size=(4, 3, 4))
        site = Site("harbor", members=(("watchtower", (0, 0, 0)),))
        bundle = preview.generate_previews(
            [tower],
            [site],
            reports=[audit_build(tower)],
            only={"watchtower"},
        )
        self.assertEqual(bundle.build_names, {"watchtower"})
        self.assertEqual(bundle.site_names, {"harbor"})


if __name__ == "__main__":
    unittest.main()
