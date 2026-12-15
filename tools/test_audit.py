"""Tests for the structural and walkability audit."""

from __future__ import annotations

import unittest

from tools.audit import audit_build, max_contiguous_run
from tools.builder import Builder
from tools.entities import painting_center
from tools.items import item
from tools.nbt import Byte, Int, NBTList
from tools.recipes import BUILDS_DIR, load_recipe
from tools.structure import Build

STONE = "minecraft:stone"


def make_room(*, low_door: bool = False, narrow_door: bool = False) -> Build:
    build = Build("test_room", size=(8, 5, 8))
    build.fill((0, 0, 0), (7, 0, 7), STONE)
    build.fill((0, 1, 0), (7, 3, 0), STONE)
    build.fill((0, 1, 7), (7, 3, 7), STONE)
    build.fill((0, 1, 1), (0, 3, 6), STONE)
    build.fill((7, 1, 1), (7, 3, 6), STONE)
    build.clear((1, 1, 1), (6, 3, 6))
    build.clear((3, 1, 0), (4, 2, 0))

    target = (3, 1, 4)
    if low_door or narrow_door:
        build.fill((1, 1, 3), (6, 3, 3), STONE)
        if low_door:
            build.clear((3, 1, 3), (4, 1, 3))
        else:
            build.clear((3, 1, 3), (3, 2, 3))
        target = (3, 1, 5)

    build.audit = {
        "walkable": True,
        "entrance": (3, 1, 1),
        "rooms": {"room": target},
    }
    return build


class AuditTests(unittest.TestCase):
    def test_valid_room_passes(self) -> None:
        report = audit_build(make_room())
        self.assertTrue(report.passed, [issue.message for issue in report.errors])
        self.assertEqual(report.stats["rooms_reachable"], 1)

    def test_low_doorway_makes_room_unreachable(self) -> None:
        report = audit_build(make_room(low_door=True))
        self.assertFalse(report.passed)
        self.assertTrue(any(issue.check == "rooms" for issue in report.errors))

    def test_one_wide_arch_fails_width(self) -> None:
        report = audit_build(make_room(narrow_door=True))
        self.assertFalse(report.passed)
        self.assertTrue(any(issue.check == "width" for issue in report.errors))

    def test_unsupported_banner_fails(self) -> None:
        build = make_room()
        build.set((2, 2, 2), "minecraft:red_banner[rotation=0]")
        report = audit_build(build)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "support" and "banner" in issue.message
                for issue in report.errors
            )
        )

    def test_supported_bed_passes(self) -> None:
        build = make_room()
        build.set((2, 1, 2), "minecraft:red_bed[facing=south,occupied=false,part=foot]")
        build.set((2, 1, 3), "minecraft:red_bed[facing=south,occupied=false,part=head]")
        report = audit_build(build)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])

    def test_bed_without_head_fails(self) -> None:
        build = make_room()
        build.set((2, 1, 2), "minecraft:red_bed[facing=south,occupied=false,part=foot]")
        report = audit_build(build)
        self.assertFalse(report.passed)
        self.assertTrue(any(issue.check == "support" for issue in report.errors))

    def test_door_pair_passes(self) -> None:
        build = make_room()
        build.set(
            (3, 1, 0),
            "minecraft:dark_oak_door[facing=north,half=lower,hinge=left,open=false,powered=false]",
        )
        build.set(
            (3, 2, 0),
            "minecraft:dark_oak_door[facing=north,half=upper,hinge=left,open=false,powered=false]",
        )
        report = audit_build(build)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])

    def test_door_without_upper_half_fails(self) -> None:
        build = make_room()
        build.set(
            (3, 1, 0),
            "minecraft:dark_oak_door[facing=north,half=lower,hinge=left,open=false,powered=false]",
        )
        report = audit_build(build)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "support" and "upper half" in issue.message
                for issue in report.errors
            )
        )

    def test_water_leak_fails(self) -> None:
        build = make_room()
        build.set((2, 1, 2), "minecraft:water[level=0]")
        report = audit_build(build)
        self.assertFalse(report.passed)
        self.assertTrue(any(issue.check == "fluid" for issue in report.errors))

    def test_falling_sand_fails(self) -> None:
        build = make_room()
        build.set((2, 3, 2), "minecraft:sand")
        report = audit_build(build)
        self.assertFalse(report.passed)
        self.assertTrue(any(issue.check == "falling" for issue in report.errors))

    def test_stair_with_ceiling_three_blocks_above_fails(self) -> None:
        b = Builder("low_stair_ceiling", size=(6, 8, 5))
        b.fill((0, 0, 0), (5, 0, 4), STONE)
        b.fill((0, 1, 0), (5, 4, 0), STONE)
        b.fill((0, 1, 4), (5, 4, 4), STONE)
        b.fill((0, 1, 1), (0, 4, 3), STONE)
        b.fill((5, 1, 1), (5, 4, 3), STONE)
        b.clear((1, 1, 1), (4, 6, 3))
        b.floor("ground", 1)
        b.entrance((3, 1, 2))
        b.room("room", ((1, 1, 1), (4, 4, 3)), floor="ground", target=(3, 1, 2))
        for x, y, z in ((1, 1, 1), (2, 2, 1), (3, 3, 1)):
            b.set(
                (x, y, z),
                "minecraft:oak_stairs[facing=east,half=bottom,"
                "shape=straight,waterlogged=false]",
            )
        b.set((2, 5, 1), STONE)
        report = audit_build(b)
        self.assertTrue(
            any(
                issue.check == "stairs" and "three-block headroom" in issue.message
                for issue in report.errors
            ),
            [issue.message for issue in report.errors],
        )

    def test_preview_size_warning(self) -> None:
        build = Build("too_big", size=(49, 1, 1))
        build.set((0, 0, 0), STONE)
        report = audit_build(build)
        self.assertTrue(report.passed)
        self.assertTrue(
            any(issue.check == "size" and issue.severity == "warning" for issue in report.warnings)
        )

    def test_max_contiguous_run(self) -> None:
        self.assertEqual(max_contiguous_run([(3, 3), (4, 3)]), 2)
        self.assertEqual(max_contiguous_run([(3, 3), (3, 4), (3, 5)]), 3)
        self.assertEqual(max_contiguous_run([(1, 1), (3, 3)]), 1)

    def test_current_builds_pass(self) -> None:
        for name in (
            "buildings/fortifications/keep",
            "terrain/keep_island",
            "infrastructure/keep_dock",
            "buildings/fortifications/moss_hollow_ruin",
            "buildings/dwellings/keeper_hut",
            "buildings/dwellings/mushroom_cottage",
        ):
            build = load_recipe(BUILDS_DIR / f"{name}.py")
            report = audit_build(build)
            self.assertTrue(
                report.passed,
                f"{name}: " + "; ".join(issue.message for issue in report.errors),
            )

    def test_keep_has_all_rooms(self) -> None:
        build = load_recipe(BUILDS_DIR / "buildings/fortifications/keep.py")
        report = audit_build(build)
        self.assertTrue(report.passed)
        self.assertEqual(report.stats["rooms"], 10)
        self.assertEqual(report.stats["rooms_reachable"], 10)
        self.assertEqual(report.stats["stair_flights"], 3)

    def test_keep_second_floor_gates_are_open(self) -> None:
        build = load_recipe(BUILDS_DIR / "buildings/fortifications/keep.py")
        for pos in ((3, 8, 13), (4, 8, 13), (5, 8, 13)):
            block_id, props, _nbt = build._blocks[pos]
            self.assertEqual(block_id, "minecraft:dark_oak_fence_gate")
            self.assertEqual(props.get("open"), "true")

    def test_island_dock_step_faces_the_keep(self) -> None:
        build = load_recipe(BUILDS_DIR / "terrain/keep_island.py")
        for x in (13, 14):
            block_id, props, _nbt = build._blocks[(x, 12, 1)]
            self.assertEqual(block_id, "minecraft:polished_blackstone_stairs")
            self.assertEqual(props.get("facing"), "south")


class EntityAuditTests(unittest.TestCase):
    def test_item_frame_with_solid_backing_passes(self) -> None:
        build = make_room()
        build.entity(
            (1.5, 2.5, 2.5),
            "minecraft:item_frame",
            {"Facing": Byte(5), "ItemRotation": Byte(0)},
        )
        report = audit_build(build)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])
        self.assertEqual(report.stats["entity_types"], {"minecraft:item_frame": 1})

    def test_item_frame_without_backing_fails(self) -> None:
        build = make_room()
        build.entity(
            (3.5, 2.5, 3.5),
            "minecraft:item_frame",
            {"Facing": Byte(5), "ItemRotation": Byte(0)},
        )
        report = audit_build(build)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "entity" and "backing" in issue.message
                for issue in report.errors
            )
        )

    def test_armor_stand_support_and_headroom(self) -> None:
        build = make_room()
        build.entity(
            (2.5, 1.0, 2.5),
            "minecraft:armor_stand",
            {"Marker": True},
        )
        report = audit_build(build)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])
        self.assertFalse(report.warnings)

        unsupported = make_room()
        unsupported.entity((2.5, 2.0, 2.5), "minecraft:armor_stand")
        report = audit_build(unsupported)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "entity" and "unsupported" in issue.message
                for issue in report.errors
            )
        )

        blocked = make_room()
        blocked.set((2, 2, 2), STONE)
        blocked.entity((2.5, 1.0, 2.5), "minecraft:armor_stand")
        report = audit_build(blocked)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "entity" and "solid block" in issue.message
                for issue in report.errors
            )
        )

    def test_armor_stand_on_route_warns(self) -> None:
        build = make_room()
        build.entity((2.5, 1.0, 2.5), "minecraft:armor_stand")
        report = audit_build(build)
        self.assertTrue(report.passed)
        self.assertTrue(
            any(
                issue.check == "entity" and "walkable cell" in issue.message
                for issue in report.warnings
            )
        )

    def test_display_inside_block_fails(self) -> None:
        build = make_room()
        build.set((3, 2, 3), STONE)
        build.entity(
            (3.5, 2.5, 3.5),
            "minecraft:item_display",
            {"item": item("minecraft:diamond")},
        )
        report = audit_build(build)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "entity" and "solid block" in issue.message
                for issue in report.errors
            )
        )

    def test_lectern_book_validation(self) -> None:
        build = make_room()
        build.set(
            (2, 1, 2),
            "minecraft:lectern[facing=north,has_book=true,powered=false]",
            {
                "id": "minecraft:lectern",
                "Book": item("minecraft:written_book"),
                "Page": Int(0),
            },
        )
        report = audit_build(build)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])

        bad = make_room()
        bad.set(
            (2, 1, 2),
            "minecraft:lectern[facing=north,has_book=true,powered=false]",
            {
                "id": "minecraft:lectern",
                "Book": item("minecraft:diamond"),
            },
        )
        report = audit_build(bad)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "support" and "written or writable" in issue.message
                for issue in report.errors
            )
        )

    def test_painting_backing_and_space(self) -> None:
        build = make_room()
        anchor = (1, 2, 2)
        build.entity(
            painting_center(anchor, "east", 1, 1),
            "minecraft:painting",
            {
                "facing": Byte(3),
                "variant": "minecraft:kebab",
                "block_pos": NBTList(3, [Int(1), Int(2), Int(2)]),
            },
            block_pos=anchor,
        )
        report = audit_build(build)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])
        self.assertEqual(report.stats["entity_types"], {"minecraft:painting": 1})

        floating = make_room()
        anchor = (3, 2, 3)
        floating.entity(
            painting_center(anchor, "east", 1, 1),
            "minecraft:painting",
            {
                "facing": Byte(3),
                "variant": "minecraft:kebab",
                "block_pos": NBTList(3, [Int(3), Int(2), Int(3)]),
            },
            block_pos=anchor,
        )
        report = audit_build(floating)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "entity" and "backing" in issue.message
                for issue in report.errors
            )
        )

    def test_vertical_item_frame_and_cushion_support(self) -> None:
        build = make_room()
        build.set((2, 3, 2), STONE)
        build.entity(
            (2.5, 2.03125, 2.5),
            "minecraft:item_frame",
            {"Facing": Byte(0), "ItemRotation": Byte(0)},
            block_pos=(2, 2, 2),
        )
        report = audit_build(build)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])

        cushion = make_room()
        cushion.entity(
            (3.5, 0.9375, 3.5),
            "minecraft:cushion",
            {"color": "blue"},
            block_pos=(3, 0, 3),
        )
        report = audit_build(cushion)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])

        unsupported = make_room()
        unsupported.entity(
            (3.5, 3.9375, 3.5),
            "minecraft:cushion",
            {"color": "blue"},
            block_pos=(3, 3, 3),
        )
        report = audit_build(unsupported)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "entity" and "cushion is unsupported" in issue.message
                for issue in report.errors
            )
        )

    def test_mannequin_support_and_route_warning(self) -> None:
        build = make_room()
        build.entity(
            (2.5, 1.0, 2.5),
            "minecraft:mannequin",
            {"pose": "standing", "main_hand": "right"},
        )
        report = audit_build(build)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])
        self.assertTrue(
            any(
                issue.check == "entity" and "walkable cell" in issue.message
                for issue in report.warnings
            )
        )

        unsupported = make_room()
        unsupported.entity(
            (2.5, 2.0, 2.5),
            "minecraft:mannequin",
            {"pose": "standing"},
        )
        report = audit_build(unsupported)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "entity" and "mannequin is unsupported" in issue.message
                for issue in report.errors
            )
        )

    def test_sign_support_and_backing(self) -> None:
        build = make_room()
        build.set(
            (2, 1, 2),
            "minecraft:oak_sign[rotation=0,waterlogged=false]",
        )
        report = audit_build(build)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])

        floating = make_room()
        floating.clear((2, 1, 2), (2, 1, 2))
        floating.set(
            (2, 3, 2),
            "minecraft:oak_sign[rotation=0,waterlogged=false]",
        )
        report = audit_build(floating)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "support" and "sign is unsupported" in issue.message
                for issue in report.errors
            )
        )

        wall = make_room()
        wall.set(
            (2, 2, 3),
            "minecraft:oak_wall_sign[facing=north,waterlogged=false]",
            {
                "id": "minecraft:sign",
                "front_text": {
                    "messages": [{"text": ""}, {"text": ""}, {"text": ""}, {"text": ""}],
                    "color": "black",
                    "has_glowing_text": False,
                },
            },
        )
        report = audit_build(wall)
        self.assertFalse(report.passed)
        self.assertTrue(
            any(
                issue.check == "support" and "wall sign has no solid backing" in issue.message
                for issue in report.errors
            )
        )


if __name__ == "__main__":
    unittest.main()
