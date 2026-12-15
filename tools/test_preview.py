"""Tests for generated previews and reports."""

from __future__ import annotations

import re
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

from tools import preview
from tools.audit import audit_build
from tools.build import make_list_function
from tools.nbt import Byte
from tools.recipes import load_all
from tools.site import Site
from tools.sites import load_all as load_sites
from tools.structure import Build

STONE = "minecraft:stone"


def make_room(name: str, floors: dict[str, int] | None = None) -> Build:
    build = Build(name, size=(8, 5, 8))
    build.fill((0, 0, 0), (7, 0, 7), STONE)
    build.fill((0, 1, 0), (7, 3, 0), STONE)
    build.fill((0, 1, 7), (7, 3, 7), STONE)
    build.fill((0, 1, 1), (0, 3, 6), STONE)
    build.fill((7, 1, 1), (7, 3, 6), STONE)
    build.clear((1, 1, 1), (6, 3, 6))
    build.clear((3, 1, 0), (4, 2, 0))
    audit = {
        "walkable": True,
        "entrance": (3, 1, 1),
        "rooms": {"room": (3, 1, 4)},
    }
    if floors is not None:
        audit["floors"] = floors
    build.audit = audit
    return build


def make_exterior(name: str, size=(5, 4, 5)) -> Build:
    build = Build(name, size=size)
    build.fill((0, 0, 0), (size[0] - 1, 0, size[2] - 1), STONE)
    build.audit = {"walkable": False}
    return build


class PreviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.builds = load_all()
        cls.sites = load_sites(cls.builds)
        cls.by_name = {build.name: build for build in cls.builds}
        cls.site_by_name = {site.name: site for site in cls.sites}
        cls.reports = [audit_build(build) for build in cls.builds]
        cls.analyses = preview.analyze_builds(cls.builds)
        cls.bundle = preview.generate_previews(
            cls.builds, cls.sites, reports=cls.reports
        )

    # -- analysis ---------------------------------------------------------

    def test_material_counts_and_volume(self) -> None:
        analysis = self.analyses["buildings/fortifications/keep"]
        self.assertEqual(analysis.non_air_cells, 4053)
        self.assertEqual(analysis.air_cells, 5307)
        self.assertEqual(analysis.untouched_cells, 0)
        self.assertEqual(analysis.distinct_states, 72)
        self.assertEqual(len(analysis.materials), 43)
        self.assertEqual(
            sum(material.count for material in analysis.materials),
            analysis.non_air_cells,
        )
        island = self.analyses["terrain/keep_island"]
        self.assertEqual(
            island.non_air_cells + island.air_cells + island.untouched_cells,
            island.volume,
        )
        self.assertEqual(island.untouched_cells, 5782)

    def test_floor_metadata_and_room_routes(self) -> None:
        analysis = self.analyses["buildings/fortifications/keep"]
        self.assertEqual(
            [(floor.label, floor.feet_y, floor.band_top) for floor in analysis.floors],
            [
                ("ground", 2, 7),
                ("second", 8, 13),
                ("third", 14, 19),
                ("roof", 20, 26),
            ],
        )
        self.assertEqual(len(analysis.routes), 10)
        self.assertEqual(len(analysis.room_targets), 10)
        for name, target in analysis.room_targets.items():
            path = analysis.routes[name]
            self.assertEqual(path[0], analysis.entrance)
            self.assertEqual(path[-1], target)
            self.assertEqual(analysis.room_sources[name], "explicit")

    def test_openings_are_grouped_and_named(self) -> None:
        analysis = self.analyses["buildings/fortifications/keep"]
        doors = [opening for opening in analysis.openings if opening.kind == "door"]
        gates = [opening for opening in analysis.openings if opening.kind == "gate"]
        self.assertEqual([opening.label for opening in doors], ["D1", "D2"])
        self.assertEqual(doors[0].name, "front door")
        self.assertEqual(doors[1].name, "stairhouse door")
        self.assertEqual(len(doors[0].cells), 2)
        self.assertEqual([opening.label for opening in gates], ["G1"])
        self.assertEqual(gates[0].name, "stairwell gate")
        self.assertEqual(len(gates[0].cells), 3)

    def test_site_metadata_commands_and_bounds(self) -> None:
        site = self.site_by_name["keep"]
        self.assertEqual(
            site.members,
            (
                ("terrain/keep_island", (0, 0, 0)),
                ("buildings/fortifications/keep", (4, 11, 4)),
                ("infrastructure/keep_dock", (11, 0, -9)),
            ),
        )
        self.assertEqual(
            site.commands(),
            [
                "place template builds:terrain/keep_island ~ ~ ~",
                "place template builds:buildings/fortifications/keep ~4 ~11 ~4",
                "place template builds:infrastructure/keep_dock ~11 ~ ~-9",
            ],
        )
        self.assertEqual(
            site.suggest(),
            "execute positioned ~ ~ ~ run function builds:keep/place",
        )
        sites = preview._collect_sites(self.builds, self.sites)
        self.assertEqual(len(sites), 1)
        low, high = preview._site_bounds(sites[0], self.analyses)
        self.assertEqual(low, (0, 0, -9))
        self.assertEqual(high, (27, 36, 25))

    # -- SVG output -------------------------------------------------------

    def test_floor_plan_labels_and_xml(self) -> None:
        cases = {
            "buildings/fortifications/keep-floor-ground.svg": (
                "great hall",
                "D1",
                "entrance",
            ),
            "buildings/fortifications/keep-floor-second.svg": (
                "study/library",
                "G1",
            ),
            "buildings/fortifications/keep-floor-third.svg": (
                "solar",
                "dressing room",
            ),
            "buildings/fortifications/keep-floor-roof.svg": (
                "roof terrace",
                "D2",
            ),
        }
        for filename, labels in cases.items():
            with self.subTest(filename=filename):
                content = self.bundle.files[Path(filename)]
                root = ElementTree.fromstring(content)
                self.assertTrue(root.tag.endswith("svg"))
                for label in labels:
                    self.assertIn(label, content)
                self.assertIn("<polyline", content)
                self.assertNotIn("<image", content)
                self.assertNotIn("href=", content)
                self.assertNotIn(str(preview.PREVIEWS_DIR.parent), content)

    def test_isometric_output_is_deterministic(self) -> None:
        analysis = self.analyses["buildings/fortifications/keep"]
        cells = {pos: cell[0] for pos, cell in analysis.grid.cells.items()}
        first = preview.render_iso(
            cells, title="Deterministic iso", subtitle="test"
        )
        second = preview.render_iso(
            cells, title="Deterministic iso", subtitle="test"
        )
        self.assertEqual(first, second)
        ElementTree.fromstring(first)
        self.assertIn("<polygon", first)
        self.assertIn("Deterministic iso", first)

    def test_site_plan_uses_short_member_labels(self) -> None:
        content = self.bundle.files[Path("keep-site-plan.svg")]
        ElementTree.fromstring(content)
        for label in ("Island", "Keep", "Dock"):
            self.assertIn(label, content)
        self.assertIn("28 x 35", content)
        self.assertIn("(0, 0, -9) to (27, 36, 25)", content)

        iso = self.bundle.files[Path("keep-site-iso.svg")]
        ElementTree.fromstring(iso)
        for label in ("Island", "Keep", "Dock"):
            self.assertIn(label, iso)

    def test_report_contains_counts_bounds_and_names(self) -> None:
        report = self.bundle.files[Path("buildings/fortifications/keep.md")]
        self.assertIn("| Non-air blocks | 4,053 |", report)
        self.assertIn("`minecraft:deepslate_bricks`", report)
        self.assertIn("10/10 rooms reachable", report)
        self.assertIn(
            "| [floor-ground](keep-floor-ground.svg) | ground | 2 | 2-6 |",
            report,
        )
        self.assertIn("## Room targets", report)
        self.assertIn("| great hall | ground | 10, 2, 7 | explicit |", report)
        self.assertIn("## Openings", report)
        self.assertIn("| D1 | front door | door | 2 |", report)
        self.assertIn("## Named stair flights", report)
        self.assertIn("ground-to-second", report)
        self.assertNotIn("## Site", report)

        island = self.bundle.files[Path("terrain/keep_island.md")]
        self.assertNotIn("## Site", island)

    def test_catalog_metadata_is_present(self) -> None:
        keep = self.by_name["buildings/fortifications/keep"]
        self.assertEqual(keep.roles, ("residence",))
        for build in self.builds:
            with self.subTest(build=build.name):
                self.assertTrue(build.description)

        report = self.bundle.files[Path("buildings/fortifications/keep.md")]
        self.assertIn("## About", report)
        self.assertIn(keep.description, report)
        self.assertIn("| Roles | residence |", report)

    def test_builds_list_groups_categories_and_shows_descriptions(self) -> None:
        lines = make_list_function(self.builds, self.sites)
        self.assertIn('"text":"Buildings"', lines)
        self.assertIn('"text":"Infrastructure"', lines)
        self.assertIn('"text":"Terrain"', lines)
        self.assertIn(
            "place template builds:buildings/fortifications/keep ~ ~ ~",
            lines,
        )
        self.assertIn("A wind-bitten deepslate keep", lines)

    def test_build_without_description_has_no_about_section(self) -> None:
        build = make_exterior("plain_exterior")
        bundle = preview.generate_previews(
            [build], reports=[audit_build(build)]
        )
        self.assertNotIn("## About", bundle.files[Path("plain_exterior.md")])

    def test_site_report_is_standalone(self) -> None:
        report = self.bundle.files[Path("keep-site.md")]
        self.assertIn("# Keep site", report)
        self.assertIn("| Members | 3 |", report)
        self.assertIn("| Footprint | 28 x 35 |", report)
        self.assertIn(
            "Island bottom is Y=51. From the surface, stand above the "
            "north-west corner and run the command at Y=51.",
            report,
        )
        self.assertIn(
            "execute positioned ~ ~ ~ run function builds:keep/place",
            report,
        )
        self.assertIn("| `terrain/keep_island` | Island | (0, 0, 0) |", report)
        self.assertIn(
            "place template builds:buildings/fortifications/keep ~4 ~11 ~4",
            report,
        )

    def test_generated_files_contain_no_private_paths(self) -> None:
        root = str(preview.PREVIEWS_DIR.parent)
        for relative, content in self.bundle.files.items():
            with self.subTest(file=str(relative)):
                self.assertNotIn(root, content)
                self.assertNotIn("/home/", content)

    # -- generic builds ---------------------------------------------------

    def test_generic_room_with_entity_gets_marker_and_report(self) -> None:
        build = make_room("decorated_room")
        build.entity(
            (1.5, 2.5, 2.5),
            "minecraft:item_frame",
            {"Facing": Byte(5), "ItemRotation": Byte(0)},
        )
        report = audit_build(build)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])
        analysis = preview.analyze_build(build)
        self.assertEqual(analysis.entity_counts, {"minecraft:item_frame": 1})

        bundle = preview.generate_previews([build], reports=[report])
        markdown = bundle.files[Path("decorated_room.md")]
        self.assertIn("| Entities | 1 |", markdown)
        self.assertIn("## Entities", markdown)
        self.assertIn("`minecraft:item_frame`", markdown)
        plan = bundle.files[Path("decorated_room-floor-1.svg")]
        self.assertIn("<polygon", plan)
        self.assertIn("item frame", plan)

    def test_entity_markers_on_build_and_site_previews(self) -> None:
        build = make_exterior("marked_build", size=(4, 5, 4))
        build.entity(
            (1.5, 0.9375, 1.5),
            "minecraft:cushion",
            {"color": "red"},
            block_pos=(1, 0, 1),
        )
        report = audit_build(build)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])
        bundle = preview.generate_previews([build], reports=[report])
        iso = bundle.files[Path("marked_build-iso.svg")]
        self.assertIn("cushion", iso)
        self.assertIn("<polygon", iso)

        site = Site(
            "marked_site",
            members=(("marked_build", (0, 0, 0)),),
        )
        site_bundle = preview.generate_previews(
            [build], [site], reports=[report]
        )
        site_plan = site_bundle.files[Path("marked_site-site-plan.svg")]
        self.assertIn("cushion", site_plan)
        self.assertIn("<polygon", site_plan)
        site_iso = site_bundle.files[Path("marked_site-site-iso.svg")]
        self.assertIn("cushion", site_iso)
        site_report = site_bundle.files[Path("marked_site-site.md")]
        self.assertIn("| Entities | 1 |", site_report)
        self.assertIn("`minecraft:cushion`", site_report)

    def test_generic_room_uses_room_inferred_floor(self) -> None:
        build = make_room("generic_room")
        analysis = preview.analyze_build(build)
        self.assertEqual(len(analysis.floors), 1)
        self.assertEqual(analysis.floors[0].label, "Floor 1")
        self.assertEqual(analysis.floors[0].plan_name, "floor-1")
        self.assertIn("room", analysis.routes)

        bundle = preview.generate_previews(
            [build], reports=[audit_build(build)]
        )
        self.assertIn(Path("generic_room-floor-1.svg"), bundle.files)
        self.assertIn(Path("generic_room-iso.svg"), bundle.files)
        self.assertIn(Path("generic_room.md"), bundle.files)

    def test_generic_room_uses_named_floor_metadata(self) -> None:
        build = make_room("generic_named_room", floors={"chamber": 1})
        analysis = preview.analyze_build(build)
        self.assertEqual(analysis.floors[0].label, "chamber")
        self.assertEqual(analysis.floors[0].plan_name, "floor-chamber")

    def test_exterior_build_gets_one_whole_plan(self) -> None:
        build = make_exterior("generic_exterior")
        analysis = preview.analyze_build(build)
        self.assertEqual(analysis.floors[0].label, "Whole build")
        self.assertEqual(analysis.floors[0].plan_name, "plan")
        bundle = preview.generate_previews(
            [build], reports=[audit_build(build)]
        )
        self.assertIn(Path("generic_exterior-plan.svg"), bundle.files)
        self.assertIn(Path("generic_exterior-iso.svg"), bundle.files)

    def test_build_without_audit_metadata_still_previews(self) -> None:
        build = Build("generic_no_audit", size=(3, 3, 3))
        build.fill((0, 0, 0), (2, 0, 2), STONE)
        analysis = preview.analyze_build(build)
        self.assertEqual(analysis.floors[0].label, "Whole build")
        bundle = preview.generate_previews(
            [build], reports=[audit_build(build)]
        )
        self.assertIn(Path("generic_no_audit-plan.svg"), bundle.files)
        self.assertIn(Path("generic_no_audit.md"), bundle.files)

    def test_generic_site_without_keep_constants(self) -> None:
        tower_a = make_exterior("tower_a", size=(3, 4, 3))
        tower_b = make_exterior("tower_b", size=(2, 3, 2))
        tower_b.clear((0, 1, 0), (1, 2, 1))
        tower_b.set((0, 0, 0), STONE)
        site = Site(
            "tower_site",
            label="Tower site",
            members=(
                ("tower_a", (0, 0, 0)),
                ("tower_b", (5, 2, 5)),
            ),
        )
        builds = [tower_a, tower_b]
        bundle = preview.generate_previews(
            builds,
            [site],
            reports=[audit_build(build) for build in builds],
        )
        self.assertIn(Path("tower_site-site-iso.svg"), bundle.files)
        self.assertIn(Path("tower_site-site-plan.svg"), bundle.files)
        self.assertIn(Path("tower_site-site.md"), bundle.files)
        self.assertIn("tower_a", bundle.files[Path("tower_site-site.md")])

    def test_generic_site_allows_duplicate_member_builds(self) -> None:
        tower = make_exterior("tower", size=(3, 4, 3))
        site = Site(
            "twin_towers",
            members=(
                ("tower", (0, 0, 0)),
                ("tower", (5, 0, 0)),
            ),
        )
        bundle = preview.generate_previews(
            [tower], [site], reports=[audit_build(tower)]
        )
        report = bundle.files[Path("twin_towers-site.md")]
        self.assertIn("Tower 1", report)
        self.assertIn("Tower 2", report)

    def test_block_colours_are_stable_and_generic(self) -> None:
        fallback = preview.block_color("minecraft:ochre_froglight")
        self.assertRegex(fallback, re.compile(r"^#[0-9a-f]{6}$"))
        self.assertEqual(fallback, preview.block_color("minecraft:ochre_froglight"))
        self.assertEqual(
            preview.block_color("minecraft:dark_oak_planks"), "#4a2f1b"
        )
        self.assertNotEqual(
            preview.block_color("minecraft:oak_planks"),
            preview.block_color("minecraft:spruce_planks"),
        )

    def test_tooling_modules_have_no_build_specific_names(self) -> None:
        modules = [
            preview.__file__,
            Path("tools/builder.py"),
            Path("tools/site.py"),
            Path("tools/sites.py"),
            Path("tools/audit.py"),
            Path("tools/build.py"),
            Path("tools/entities.py"),
            Path("tools/items.py"),
            Path("tools/nbt.py"),
            Path("tools/recipes.py"),
            Path("tools/server_smoke.py"),
            Path("tools/structure.py"),
        ]
        for module in modules:
            source = Path(module).read_text(encoding="utf-8")
            self.assertNotIn("first_keep", source.lower(), str(module))

    # -- generation and persistence --------------------------------------

    def test_named_preview_refreshes_dependent_site(self) -> None:
        bundle = preview.generate_previews(
            self.builds,
            self.sites,
            reports=self.reports,
            only={"buildings/fortifications/keep"},
        )
        self.assertFalse(bundle.full)
        self.assertEqual(bundle.build_names, {"buildings/fortifications/keep"})
        self.assertEqual(bundle.site_names, {"keep"})
        self.assertIn(
            Path("buildings/fortifications/keep.md"), bundle.files
        )
        self.assertIn(
            Path("buildings/fortifications/keep-floor-ground.svg"), bundle.files
        )
        self.assertIn(Path("keep-site.md"), bundle.files)
        self.assertIn(Path("keep-site-iso.svg"), bundle.files)
        self.assertNotIn(Path("infrastructure/keep_dock-iso.svg"), bundle.files)
        self.assertNotIn(Path("terrain/keep_island-iso.svg"), bundle.files)

    def test_write_previews_removes_only_stale_selected_files(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            written = preview.write_previews(self.bundle, output)
            self.assertEqual(written, len(self.bundle.files))
            for relative in self.bundle.files:
                self.assertTrue((output / relative).is_file())

            stale_keep = output / "buildings/fortifications/keep-floor-old.svg"
            stale_other = output / "other-build-iso.svg"
            stale_other_site = output / "other-site-site.md"
            stale_keep.parent.mkdir(parents=True, exist_ok=True)
            stale_keep.write_text("stale", encoding="utf-8")
            stale_other.write_text("stale", encoding="utf-8")
            stale_other_site.write_text("stale", encoding="utf-8")

            partial = preview.generate_previews(
                self.builds,
                self.sites,
                reports=self.reports,
                only={"buildings/fortifications/keep"},
            )
            preview.write_previews(partial, output)
            self.assertFalse(stale_keep.exists())
            self.assertTrue(stale_other.exists())
            self.assertTrue(stale_other_site.exists())
            self.assertTrue(
                (output / "terrain/keep_island-iso.svg").exists()
            )

    def test_committed_previews_are_current(self) -> None:
        directory = preview.PREVIEWS_DIR
        self.assertTrue(
            directory.is_dir(),
            "previews/ is missing; run `python3 tools/build.py --preview`",
        )
        expected = {directory / relative for relative in self.bundle.files}
        for relative, content in self.bundle.files.items():
            path = directory / relative
            self.assertTrue(
                path.is_file(),
                f"missing preview {relative}; "
                "run `python3 tools/build.py --preview`",
            )
            self.assertEqual(
                path.read_bytes(),
                content.encode("utf-8"),
                f"stale preview {relative}; "
                "run `python3 tools/build.py --preview`",
            )
        existing = {
            path.relative_to(directory)
            for path in directory.rglob("*")
            if path.is_file() and path.suffix in {".svg", ".md"}
        }
        self.assertEqual(
            existing,
            set(self.bundle.files),
            "stale preview files exist; run `python3 tools/build.py --preview`",
        )


if __name__ == "__main__":
    unittest.main()
