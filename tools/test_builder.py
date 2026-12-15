"""Tests for the generic Builder authoring API."""

from __future__ import annotations

import unittest

from tools.audit import audit_build, walkable_mode
from tools.builder import Builder, BuilderError, RoomSpec
from tools.entities import painting_entry_pos
from tools.items import item, written_book
from tools.nbt import Byte, Float, Int, NBTList

STONE = "minecraft:stone"
OAK_DOOR = "minecraft:oak_door"
OAK_STAIRS = "minecraft:oak_stairs"
OAK_FENCE = "minecraft:oak_fence[waterlogged=false]"
OAK_SLAB = "minecraft:oak_slab[type=bottom,waterlogged=false]"


def make_room(
    *,
    name: str = "generic_room",
    auto_target: bool = True,
    entrance=(4, 1, 1),
) -> Builder:
    b = Builder(name, size=(10, 6, 10))
    b.floor("ground", 1)
    b.fill((0, 0, 0), (9, 0, 9), STONE)
    b.fill((0, 1, 0), (9, 3, 0), STONE)
    b.fill((0, 1, 9), (9, 3, 9), STONE)
    b.fill((0, 1, 1), (0, 3, 8), STONE)
    b.fill((9, 1, 1), (9, 3, 8), STONE)
    b.clear((1, 1, 1), (8, 3, 8))
    b.clear((4, 1, 0), (5, 2, 0))
    b.entrance(entrance)
    target = None if auto_target else (4, 1, 4)
    b.room("hall", ((1, 1, 1), (8, 3, 8)), floor="ground", target=target)
    return b


class MetadataTests(unittest.TestCase):
    def test_auto_target_is_walkable_and_inside_room(self) -> None:
        b = make_room()
        report = audit_build(b)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])
        target = report.stats["room_targets"]["hall"]
        self.assertEqual(target[1], 1)
        self.assertTrue(1 <= target[0] <= 8)
        self.assertTrue(1 <= target[2] <= 8)
        self.assertEqual(report.stats["auto_targets"], ["hall"])

    def test_explicit_target_wins(self) -> None:
        b = make_room(auto_target=False)
        report = audit_build(b)
        self.assertTrue(report.passed)
        self.assertEqual(report.stats["room_targets"]["hall"], (4, 1, 4))
        self.assertEqual(report.stats["auto_targets"], [])

    def test_multiple_room_boxes_are_allowed(self) -> None:
        b = make_room()
        b.room(
            "annexe",
            [((1, 1, 1), (2, 3, 2)), ((7, 1, 7), (8, 3, 8))],
            floor="ground",
        )
        report = audit_build(b)
        self.assertTrue(report.passed, [issue.message for issue in report.errors])
        self.assertEqual(report.stats["rooms"], 2)
        self.assertIn("annexe", report.stats["room_targets"])

    def test_room_target_outside_bounds_is_rejected(self) -> None:
        b = make_room(auto_target=False)
        b.rooms["hall"] = RoomSpec(
            "hall", b.rooms["hall"].bounds, "ground", (0, 1, 4)
        )
        with self.assertRaises(BuilderError):
            b.validate_metadata()

    def test_duplicate_room_and_anchor_names_are_rejected(self) -> None:
        b = make_room()
        with self.assertRaises(BuilderError):
            b.room("hall", ((1, 1, 1), (2, 2, 2)), floor="ground")
        b.anchor("point", (1, 1, 1))
        with self.assertRaises(BuilderError):
            b.anchor("point", (2, 1, 2))

    def test_exterior_cannot_have_rooms(self) -> None:
        b = make_room()
        b.exterior()
        with self.assertRaises(BuilderError):
            b.validate_metadata()

    def test_legacy_walkable_false_conflicts_with_layout_metadata(self) -> None:
        b = make_room()
        b.audit = {"walkable": False}
        with self.assertRaises(ValueError):
            walkable_mode(b)

    def test_builder_is_a_build(self) -> None:
        b = Builder("small", size=(2, 2, 2))
        b.set((0, 0, 0), STONE)
        self.assertEqual(b.name, "small")
        self.assertEqual(len(b), 1)


class OpeningTests(unittest.TestCase):
    def test_single_door_halves_and_state(self) -> None:
        b = Builder("single_door", size=(4, 4, 4))
        b.door(
            (1, 1, 1),
            facing="north",
            block=OAK_DOOR,
            hinge="right",
            open=True,
            name="side door",
        )
        lower = b.get((1, 1, 1))
        upper = b.get((1, 2, 1))
        self.assertEqual(lower[0], OAK_DOOR)
        self.assertEqual(lower[1]["half"], "lower")
        self.assertEqual(lower[1]["hinge"], "right")
        self.assertEqual(lower[1]["open"], "true")
        self.assertEqual(upper[1]["half"], "upper")
        self.assertEqual(b.openings["side door"].kind, "door")

    def test_double_door_outer_hinges_for_each_facing(self) -> None:
        cases = {
            "north": ((2, 1, 2), (3, 1, 2), ("left", "right")),
            "south": ((2, 1, 2), (3, 1, 2), ("right", "left")),
            "west": ((2, 1, 2), (2, 1, 3), ("left", "right")),
            "east": ((2, 1, 2), (2, 1, 3), ("right", "left")),
        }
        for facing, (first, second, hinges) in cases.items():
            with self.subTest(facing=facing):
                b = Builder(f"double_{facing}", size=(6, 4, 6))
                b.double_door(first, facing=facing, block=OAK_DOOR)
                self.assertEqual(b.get(first)[1]["hinge"], hinges[0])
                self.assertEqual(b.get(second)[1]["hinge"], hinges[1])

    def test_gate_can_replace_a_fence(self) -> None:
        b = Builder("gate_line", size=(4, 3, 4))
        b.set((1, 1, 1), OAK_FENCE)
        b.gate((1, 1, 1), facing="north", block="minecraft:oak_fence_gate")
        block_id, props, _nbt = b.get((1, 1, 1))
        self.assertEqual(block_id, "minecraft:oak_fence_gate")
        self.assertEqual(props["facing"], "north")
        self.assertEqual(props["open"], "true")

    def test_window_places_sill_and_glass(self) -> None:
        b = Builder("window_wall", size=(6, 5, 3))
        b.fill((0, 0, 0), (5, 4, 2), STONE)
        b.window((2, 2, 0), facing="north", height=2, width=2)
        self.assertEqual(b.get((2, 1, 0))[0], "minecraft:blackstone")
        self.assertEqual(b.get((2, 2, 0))[0], "minecraft:glass")
        self.assertEqual(b.get((3, 3, 0))[0], "minecraft:glass")
        self.assertEqual(b.get((2, 4, 0))[0], STONE)


class StairTests(unittest.TestCase):
    def test_stair_flight_steps_support_and_railing(self) -> None:
        b = Builder("stair_test", size=(8, 6, 6))
        b.fill((0, 0, 0), (7, 0, 5), STONE)
        b.stair_flight(
            (1, 1, 1),
            direction="east",
            steps=3,
            width=2,
            block=OAK_STAIRS,
            support=STONE,
            railing_directions=("north",),
            railing_block=OAK_FENCE,
        )
        self.assertEqual(b.get((1, 1, 1))[0], OAK_STAIRS)
        self.assertEqual(b.get((2, 2, 2))[0], OAK_STAIRS)
        self.assertEqual(b.get((3, 3, 1))[0], OAK_STAIRS)
        self.assertEqual(b.get((3, 2, 1))[0], STONE)
        self.assertEqual(b.get((1, 1, 0))[0], "minecraft:oak_fence")
        self.assertEqual(b.get((2, 1, 0))[0], "minecraft:oak_fence")
        self.assertIsNone(b.get((3, 1, 0)))

    def test_stair_flight_rejects_blocked_headroom(self) -> None:
        b = Builder("blocked_stairs", size=(6, 6, 4))
        b.fill((0, 0, 0), (5, 0, 3), STONE)
        b.set((2, 3, 1), STONE)
        with self.assertRaises(BuilderError):
            b.stair_flight(
                (1, 1, 1),
                direction="east",
                steps=3,
                width=1,
                block=OAK_STAIRS,
                support=STONE,
            )

    def test_stair_flight_rejects_low_ceiling_three_blocks_above(self) -> None:
        b = Builder("low_ceiling_stairs", size=(6, 7, 4))
        b.fill((0, 0, 0), (5, 0, 3), STONE)
        b.set((2, 5, 1), STONE)
        with self.assertRaises(BuilderError):
            b.stair_flight(
                (1, 1, 1),
                direction="east",
                steps=3,
                width=1,
                block=OAK_STAIRS,
                support=STONE,
            )

    def test_stair_flight_rejects_non_perpendicular_railing(self) -> None:
        b = Builder("bad_rail", size=(6, 6, 4))
        b.fill((0, 0, 0), (5, 0, 3), STONE)
        with self.assertRaises(BuilderError):
            b.stair_flight(
                (1, 1, 1),
                direction="east",
                steps=3,
                width=1,
                block=OAK_STAIRS,
                railing_directions=("east",),
            )


class FurnitureTests(unittest.TestCase):
    def test_table_legs_and_top(self) -> None:
        b = Builder("table_test", size=(8, 4, 8))
        b.table(
            (1, 1, 1),
            (5, 1, 3),
            top_block=OAK_SLAB,
            leg_block=OAK_FENCE,
            legs="corners+center",
        )
        self.assertEqual(b.get((1, 1, 1))[0], "minecraft:oak_fence")
        self.assertEqual(b.get((3, 1, 2))[0], "minecraft:oak_fence")
        self.assertEqual(b.get((3, 2, 2))[0], "minecraft:oak_slab")

    def test_bed_parts_and_chair(self) -> None:
        b = Builder("bed_test", size=(6, 4, 6))
        b.bed((2, 1, 2), facing="south", block="minecraft:red_bed")
        self.assertEqual(b.get((2, 1, 2))[1]["part"], "foot")
        self.assertEqual(b.get((2, 1, 3))[1]["part"], "head")
        b.chair((3, 1, 2), facing="west", block=OAK_STAIRS)
        self.assertEqual(b.get((3, 1, 2))[1]["facing"], "west")

    def test_kitchen_run_and_wardrobe(self) -> None:
        b = Builder("kitchen_test", size=(8, 5, 8))
        b.kitchen_run(
            (1, 1, 1),
            direction="south",
            blocks=[
                "minecraft:furnace[facing=west,lit=false]",
                "minecraft:smoker[facing=west,lit=false]",
            ],
        )
        self.assertEqual(b.get((1, 1, 1))[0], "minecraft:furnace")
        self.assertEqual(b.get((1, 1, 2))[0], "minecraft:smoker")
        b.wardrobe((4, 1, 1), facing="north", width=2, height=2)
        self.assertEqual(b.get((4, 1, 1))[0], "minecraft:oak_planks")
        self.assertEqual(b.get((5, 2, 1))[0], "minecraft:oak_planks")
        self.assertEqual(b.get((4, 3, 1))[0], "minecraft:oak_slab")

    def test_bookshelf_wall_requires_backing(self) -> None:
        b = Builder("shelf_test", size=(6, 5, 6))
        b.fill((0, 0, 0), (5, 4, 0), STONE)
        b.bookshelf_wall((1, 1, 1), (4, 2, 1), against="north")
        self.assertEqual(b.get((2, 1, 1))[0], "minecraft:bookshelf")
        with self.assertRaises(BuilderError):
            b.bookshelf_wall((1, 1, 3), (4, 2, 3), against="north")

    def test_hearth_and_banners(self) -> None:
        b = Builder("hearth_test", size=(8, 6, 4))
        b.hearth(
            (1, 1, 2),
            (4, 3, 2),
            (2, 1, 2),
            (3, 2, 2),
            block=STONE,
            fire="minecraft:campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]",
            mantel=OAK_SLAB,
        )
        self.assertEqual(b.get((1, 3, 2))[0], "minecraft:oak_slab")
        self.assertEqual(b.get((2, 1, 2))[0], "minecraft:campfire")
        self.assertEqual(b.get((3, 2, 2))[0], "minecraft:air")
        b.wall_banner((2, 3, 0), facing="south", color="red")
        b.standing_banner((5, 1, 1), color="red", rotation=4)
        self.assertEqual(b.get((2, 3, 0))[0], "minecraft:red_wall_banner")
        self.assertEqual(b.get((5, 1, 1))[1]["rotation"], "4")


class DecorationTests(unittest.TestCase):
    def test_item_frame_stores_entity_and_item(self) -> None:
        b = Builder("frame_test", size=(5, 5, 5))
        b.item_frame(
            (2, 2, 2),
            facing="east",
            item=item("minecraft:filled_map", components={"minecraft:map_id": 4}),
            rotation=3,
            glow=True,
            name="frame",
        )
        self.assertEqual(b.entity_count, 1)
        entity = b.entities[0]
        self.assertEqual(entity.entity_id, "minecraft:glow_item_frame")
        self.assertEqual(entity.block_pos, (2, 2, 2))
        self.assertEqual(entity.nbt["Facing"], Byte(5))
        self.assertEqual(entity.nbt["ItemRotation"], Byte(3))
        self.assertEqual(
            entity.nbt["block_pos"],
            NBTList(3, [Int(2), Int(2), Int(2)]),
        )
        self.assertEqual(entity.nbt["Item"]["id"], "minecraft:filled_map")
        self.assertEqual(b.anchors["frame"], (2, 2, 2))
        with self.assertRaises(BuilderError):
            b.item_frame((1, 1, 1), facing="north", rotation=8)

    def test_armor_stand_equipment_pose_and_flags(self) -> None:
        b = Builder("stand_test", size=(5, 5, 5))
        helmet = item("minecraft:iron_helmet")
        b.armor_stand(
            (2, 1, 2),
            rotation=90,
            equipment={"head": helmet, "mainhand": item("minecraft:iron_sword")},
            pose={"right_arm": (10, 20, 30)},
            arms=True,
            small=True,
        )
        entity = b.entities[0]
        self.assertEqual(entity.entity_id, "minecraft:armor_stand")
        self.assertEqual(entity.pos, (2.5, 1.0, 2.5))
        self.assertEqual(entity.nbt["Rotation"], NBTList(5, [Float(90.0), Float(0.0)]))
        self.assertEqual(entity.nbt["ShowArms"], True)
        self.assertEqual(entity.nbt["Small"], True)
        self.assertEqual(entity.nbt["equipment"]["head"]["id"], "minecraft:iron_helmet")
        self.assertEqual(
            entity.nbt["equipment"]["mainhand"]["id"], "minecraft:iron_sword"
        )
        self.assertEqual(
            entity.nbt["Pose"]["RightArm"],
            NBTList(5, [Float(10.0), Float(20.0), Float(30.0)]),
        )

    def test_displays(self) -> None:
        b = Builder("display_test", size=(10, 6, 10))
        b.item_display(
            (2.5, 2.0, 3.5),
            item=item("minecraft:diamond"),
            billboard="center",
            scale=(2.0, 2.0, 2.0),
        )
        b.text_display(
            (4.5, 3.0, 5.5),
            text={"text": "Label", "color": "gold"},
            alignment="left",
            text_opacity=200,
        )
        b.block_display(
            (6.5, 2.0, 7.5),
            block="minecraft:deepslate_bricks",
            translation=(0.0, 0.5, 0.0),
        )
        self.assertEqual(
            [entity.entity_id for entity in b.entities],
            [
                "minecraft:item_display",
                "minecraft:text_display",
                "minecraft:block_display",
            ],
        )
        item_entity, text_entity, block_entity = b.entities
        self.assertEqual(item_entity.nbt["billboard"], "center")
        self.assertEqual(item_entity.nbt["transformation"]["scale"].items[0], Float(2.0))
        self.assertEqual(text_entity.nbt["text"]["color"], "gold")
        self.assertEqual(text_entity.nbt["text_opacity"], Byte(-56))
        self.assertEqual(
            block_entity.nbt["block_state"], {"id": "minecraft:deepslate_bricks"}
        )
        with self.assertRaises(BuilderError):
            b.text_display((0.5, 1.0, 0.5), text="x", alignment="middle")

    def test_signs_banner_patterns_and_lectern(self) -> None:
        b = Builder("sign_test", size=(10, 6, 10))
        b.wall_sign(
            (1, 2, 1),
            facing="south",
            lines=["Front"],
            back_lines=["Back"],
            glowing=True,
            waxed=True,
        )
        b.standing_sign((2, 1, 2), rotation=4, lines=["Standing"])
        b.hanging_sign((3, 3, 2), rotation=8, attached=True, lines=["Hanging"])
        b.wall_hanging_sign((4, 2, 1), facing="south", lines=["Wall"])
        b.wall_banner(
            (5, 3, 1),
            facing="south",
            patterns=[("border", "yellow"), {"pattern": "cross", "color": "red"}],
        )
        book = written_book("Ledger", "Steward", ["Page one"])
        b.lectern_book((6, 1, 1), facing="north", book=book, page=1)

        sign = b.get((1, 2, 1))
        self.assertEqual(sign[0], "minecraft:oak_wall_sign")
        self.assertEqual(sign[1]["facing"], "south")
        self.assertEqual(sign[2]["id"], "minecraft:sign")
        self.assertEqual(len(sign[2]["front_text"]["messages"]), 4)
        self.assertEqual(sign[2]["front_text"]["messages"][0], {"text": "Front"})
        self.assertEqual(sign[2]["back_text"]["messages"][0], {"text": "Back"})
        self.assertEqual(sign[2]["front_text"]["has_glowing_text"], True)
        self.assertEqual(sign[2]["is_waxed"], True)
        self.assertEqual(b.get((2, 1, 2))[1]["rotation"], "4")
        self.assertEqual(b.get((3, 3, 2))[1]["attached"], "true")
        self.assertEqual(b.get((4, 2, 1))[0], "minecraft:oak_wall_hanging_sign")

        banner = b.get((5, 3, 1))
        self.assertEqual(banner[2]["id"], "minecraft:banner")
        self.assertEqual(
            banner[2]["patterns"],
            [
                {"pattern": "minecraft:border", "color": "yellow"},
                {"pattern": "minecraft:cross", "color": "red"},
            ],
        )

        lectern = b.get((6, 1, 1))
        self.assertEqual(lectern[1]["has_book"], "true")
        self.assertEqual(lectern[2]["id"], "minecraft:lectern")
        self.assertEqual(lectern[2]["Book"]["id"], "minecraft:written_book")
        self.assertEqual(lectern[2]["Page"], Int(1))

    def test_vertical_item_frames(self) -> None:
        b = Builder("vertical_frames", size=(6, 6, 6))
        b.item_frame((2, 2, 2), facing="up", item=item("minecraft:diamond"))
        b.item_frame((3, 3, 3), facing="down")
        up, down = b.entities
        self.assertEqual(up.nbt["Facing"], Byte(1))
        self.assertEqual(up.pos, (2.5, 2.03125, 2.5))
        self.assertEqual(up.block_pos, (2, 2, 2))
        self.assertEqual(down.nbt["Facing"], Byte(0))
        self.assertEqual(down.pos, (3.5, 3.96875, 3.5))
        self.assertEqual(down.block_pos, (3, 3, 3))

    def test_painting_cushion_and_mannequin(self) -> None:
        b = Builder("decorative_entities", size=(12, 8, 12))
        b.painting(
            (2, 2, 2),
            facing="north",
            variant="minecraft:backyard",
        )
        b.cushion((5, 0, 5), color="blue", rotation=90)
        b.mannequin(
            (7, 1, 7),
            rotation=180,
            equipment={"head": item("minecraft:iron_helmet")},
            pose="crouching",
            main_hand="left",
            hidden_layers=3,
            description="A display figure",
            immovable=True,
        )
        painting, cushion, mannequin = b.entities
        self.assertEqual(painting.entity_id, "minecraft:painting")
        self.assertEqual(painting.block_pos, (2, 2, 2))
        self.assertEqual(painting.nbt["facing"], Byte(2))
        self.assertEqual(painting.nbt["variant"], "minecraft:backyard")
        self.assertEqual(
            painting.pos,
            painting_entry_pos((2, 2, 2), "north"),
        )
        self.assertEqual(
            painting.nbt["block_pos"],
            NBTList(3, [Int(2), Int(2), Int(2)]),
        )

        self.assertEqual(cushion.entity_id, "minecraft:cushion")
        self.assertEqual(cushion.pos, (5.5, 0.9375, 5.5))
        self.assertEqual(cushion.nbt["color"], "blue")
        self.assertEqual(cushion.block_pos, (5, 0, 5))

        self.assertEqual(mannequin.entity_id, "minecraft:mannequin")
        self.assertEqual(mannequin.pos, (7.5, 1.0, 7.5))
        self.assertEqual(mannequin.nbt["pose"], "crouching")
        self.assertEqual(mannequin.nbt["main_hand"], "left")
        self.assertEqual(mannequin.nbt["hidden_layers"], Byte(3))
        self.assertEqual(mannequin.nbt["immovable"], True)
        self.assertEqual(
            mannequin.nbt["description"], {"text": "A display figure"}
        )
        self.assertEqual(
            mannequin.nbt["equipment"]["head"]["id"], "minecraft:iron_helmet"
        )

    def test_decoration_errors_are_explicit(self) -> None:
        b = Builder("decoration_errors", size=(6, 5, 6))
        with self.assertRaises(BuilderError):
            b.wall_sign((1, 1, 1), facing="north", lines=["1", "2", "3", "4", "5"])
        with self.assertRaises(BuilderError):
            b.wall_banner((1, 1, 1), facing="south", patterns=[("border", "gold")])
        with self.assertRaises(BuilderError):
            b.lectern_book(
                (2, 1, 1),
                facing="north",
                book=item("minecraft:diamond"),
            )
        with self.assertRaises(BuilderError):
            b.armor_stand((3, 1, 1), pose={"tail": (0, 0, 0)})
        with self.assertRaises(BuilderError):
            b.wall_banner(
                (1, 1, 1),
                facing="south",
                patterns=[("not_a_pattern", "red")],
            )
        with self.assertRaises(BuilderError):
            b.painting((1, 1, 1), facing="north", variant="not_a_painting")
        with self.assertRaises(BuilderError):
            b.mannequin((2, 1, 1), pose="dancing")


if __name__ == "__main__":
    unittest.main()
