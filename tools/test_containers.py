"""Tests for generic container block-entity contents and validation."""

from __future__ import annotations

import unittest

from tools.audit import audit_build
from tools.builder import Builder
from tools.containers import (
    ContainerError,
    build_container,
    build_double_chest,
    container_block_ids,
    container_item,
    item_contents,
    item_loot,
    spec_for_block,
)
from tools.items import item
from tools.loot import (
    ItemEntry,
    LootTable,
    Pool,
    clear_tables,
    register_tables,
)
from tools.nbt import Byte, Long
from tools.structure import Build

STONE = "minecraft:stone"


class ContainerSpecTests(unittest.TestCase):
    def test_supported_families_and_sizes(self) -> None:
        expected = {
            "minecraft:chest": ("minecraft:chest", 27),
            "minecraft:copper_chest": ("minecraft:chest", 27),
            "minecraft:waxed_oxidized_copper_chest": ("minecraft:chest", 27),
            "minecraft:trapped_chest": ("minecraft:trapped_chest", 27),
            "minecraft:barrel": ("minecraft:barrel", 27),
            "minecraft:shulker_box": ("minecraft:shulker_box", 27),
            "minecraft:white_shulker_box": ("minecraft:shulker_box", 27),
            "minecraft:dark_oak_shelf": ("minecraft:shelf", 3),
            "minecraft:chiseled_bookshelf": (
                "minecraft:chiseled_bookshelf",
                6,
            ),
            "minecraft:dispenser": ("minecraft:dispenser", 9),
            "minecraft:dropper": ("minecraft:dropper", 9),
            "minecraft:hopper": ("minecraft:hopper", 5),
            "minecraft:furnace": ("minecraft:furnace", 3),
            "minecraft:blast_furnace": ("minecraft:blast_furnace", 3),
            "minecraft:smoker": ("minecraft:smoker", 3),
            "minecraft:brewing_stand": ("minecraft:brewing_stand", 5),
            "minecraft:crafter": ("minecraft:crafter", 9),
            "minecraft:decorated_pot": ("minecraft:decorated_pot", 1),
        }
        for block_id, (entity_id, slots) in expected.items():
            spec = spec_for_block(block_id)
            self.assertIsNotNone(spec, block_id)
            assert spec is not None
            self.assertEqual(spec.block_entity, entity_id)
            self.assertEqual(spec.slots, slots)

    def test_non_containers_are_excluded(self) -> None:
        for block_id in (
            "minecraft:ender_chest",
            "minecraft:bookshelf",
            "minecraft:shelf_mushroom",
            "minecraft:lectern",
        ):
            self.assertIsNone(spec_for_block(block_id), block_id)
        self.assertIn("minecraft:copper_chest", container_block_ids())


class ContainerContentsTests(unittest.TestCase):
    def tearDown(self) -> None:
        clear_tables()

    def test_items_use_slot_bytes_and_sorted_slots(self) -> None:
        block, nbt = build_container(
            "minecraft:chest[facing=south]",
            contents={
                1: item("minecraft:bread", count=3),
                0: item("minecraft:iron_ingot", count=2),
            },
        )
        self.assertEqual(block, "minecraft:chest[facing=south]")
        assert nbt is not None
        self.assertEqual(nbt["id"], "minecraft:chest")
        items = nbt["Items"]
        self.assertEqual([entry["Slot"] for entry in items], [Byte(0), Byte(1)])
        self.assertEqual(items[0]["id"], "minecraft:iron_ingot")
        self.assertEqual(items[0]["count"], 2)
        self.assertEqual(items[1]["id"], "minecraft:bread")

    def test_bad_slots_and_counts_are_rejected(self) -> None:
        with self.assertRaises(ContainerError):
            build_container("minecraft:chest", contents={27: item("minecraft:bread")})
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:chest",
                contents={0: {"id": "minecraft:diamond_sword", "count": 2}},
            )
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:chest",
                contents={0: {"Slot": Byte(0), "id": "minecraft:bread"}},
            )

    def test_chiseled_bookshelf_is_books_only(self) -> None:
        block, nbt = build_container(
            "minecraft:chiseled_bookshelf[facing=west]",
            contents={
                0: item("minecraft:book"),
                4: item("minecraft:enchanted_book"),
            },
        )
        self.assertEqual(
            block,
            "minecraft:chiseled_bookshelf[facing=west,"
            "slot_0_occupied=true,slot_1_occupied=false,"
            "slot_2_occupied=false,slot_3_occupied=false,"
            "slot_4_occupied=true,slot_5_occupied=false]",
        )
        assert nbt is not None
        self.assertEqual(nbt["id"], "minecraft:chiseled_bookshelf")
        self.assertEqual(len(nbt["Items"]), 2)
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:chiseled_bookshelf",
                contents={0: item("minecraft:bread")},
            )
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:chiseled_bookshelf",
                contents={0: item("minecraft:book", count=2)},
            )
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:chiseled_bookshelf",
                contents={6: item("minecraft:book")},
            )

    def test_shelf_slots_and_alignment(self) -> None:
        block, nbt = build_container(
            "minecraft:dark_oak_shelf[facing=south]",
            contents={
                0: item("minecraft:book"),
                1: item("minecraft:iron_ingot"),
                2: item("minecraft:bread"),
            },
            align_items_to_bottom=True,
        )
        self.assertEqual(block, "minecraft:dark_oak_shelf[facing=south]")
        assert nbt is not None
        self.assertEqual(nbt["id"], "minecraft:shelf")
        self.assertTrue(nbt["align_items_to_bottom"])
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:dark_oak_shelf",
                contents={3: item("minecraft:book")},
            )
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:dark_oak_shelf",
                loot_table="minecraft:chests/simple_dungeon",
            )
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:dark_oak_shelf",
                last_interacted_slot=0,
            )

    def test_loot_table_rules(self) -> None:
        _block, nbt = build_container(
            "minecraft:chest",
            loot_table="minecraft:chests/simple_dungeon",
            loot_seed=123,
        )
        assert nbt is not None
        self.assertEqual(nbt["LootTable"], "minecraft:chests/simple_dungeon")
        self.assertEqual(nbt["LootTableSeed"], Long(123))
        self.assertNotIn("Items", nbt)

        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:chest",
                contents={0: item("minecraft:bread")},
                loot_table="minecraft:chests/simple_dungeon",
            )
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:chest",
                loot_table="minecraft:chests/not_a_table",
            )
        with self.assertRaises(ContainerError):
            build_container("minecraft:chest", loot_seed=123)
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:chest",
                loot_table="minecraft:chests/simple_dungeon",
                loot_seed=2**63,
            )
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:chiseled_bookshelf",
                loot_table="minecraft:chests/simple_dungeon",
            )

    def test_additional_families_and_single_item(self) -> None:
        block, nbt = build_container(
            "minecraft:dispenser[facing=south]",
            contents={8: item("minecraft:arrow", count=8)},
        )
        self.assertEqual(block, "minecraft:dispenser[facing=south]")
        assert nbt is not None
        self.assertEqual(nbt["Items"][0]["Slot"], Byte(8))
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:dispenser", contents={9: item("minecraft:arrow")}
            )
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:furnace",
                loot_table="minecraft:chests/simple_dungeon",
            )
        block, _nbt = build_container(
            "minecraft:brewing_stand",
            contents={0: item("minecraft:glass_bottle")},
        )
        self.assertEqual(
            block,
            "minecraft:brewing_stand[has_bottle_0=true,"
            "has_bottle_1=false,has_bottle_2=false]",
        )

        block, nbt = build_container(
            "minecraft:decorated_pot",
            contents={0: item("minecraft:emerald")},
        )
        self.assertEqual(block, "minecraft:decorated_pot")
        assert nbt is not None
        self.assertNotIn("Items", nbt)
        self.assertEqual(nbt["item"]["id"], "minecraft:emerald")
        with self.assertRaises(ContainerError):
            build_container(
                "minecraft:decorated_pot",
                contents={1: item("minecraft:emerald")},
            )
        _block, loot_nbt = build_container(
            "minecraft:decorated_pot",
            loot_table="minecraft:chests/simple_dungeon",
        )
        assert loot_nbt is not None
        self.assertIn("LootTable", loot_nbt)

    def test_double_chest_splits_logical_slots(self) -> None:
        placements = build_double_chest(
            "minecraft:chest",
            (1, 1, 1),
            "north",
            contents={
                0: item("minecraft:bread"),
                27: item("minecraft:apple"),
            },
        )
        left, right = placements
        self.assertEqual(left[0], (1, 1, 1))
        self.assertEqual(right[0], (2, 1, 1))
        self.assertEqual(left[1], "minecraft:chest[facing=north,type=left]")
        self.assertEqual(right[1], "minecraft:chest[facing=north,type=right]")
        left_nbt = left[2]
        right_nbt = right[2]
        assert left_nbt is not None and right_nbt is not None
        self.assertEqual(left_nbt["Items"][0]["id"], "minecraft:apple")
        self.assertEqual(left_nbt["Items"][0]["Slot"], Byte(0))
        self.assertEqual(right_nbt["Items"][0]["id"], "minecraft:bread")
        self.assertEqual(right_nbt["Items"][0]["Slot"], Byte(0))
        with self.assertRaises(ContainerError):
            build_double_chest(
                "minecraft:chest", (1, 1, 1), "north", contents={54: item("minecraft:bread")}
            )
        with self.assertRaises(ContainerError):
            build_double_chest("minecraft:barrel", (1, 1, 1), "north")

    def test_shulker_item_components(self) -> None:
        stack = container_item(
            "minecraft:shulker_box",
            contents={0: item("minecraft:diamond", count=3)},
        )
        container = stack["components"]["minecraft:container"]
        self.assertEqual(container[0]["slot"], 0)
        self.assertEqual(container[0]["item"]["id"], "minecraft:diamond")
        self.assertEqual(container[0]["item"]["count"], 3)
        with self.assertRaises(ContainerError):
            container_item(
                "minecraft:shulker_box",
                contents={27: item("minecraft:diamond")},
            )
        with self.assertRaises(ContainerError):
            container_item(
                "minecraft:chest",
                contents={0: item("minecraft:diamond")},
            )
        with self.assertRaises(ContainerError):
            container_item(
                "minecraft:shulker_box",
                contents={0: item("minecraft:diamond")},
                loot_table="minecraft:chests/simple_dungeon",
            )
        with self.assertRaises(ContainerError):
            item_contents({0: {"Slot": Byte(0), "id": "minecraft:diamond"}})
        loot = item_loot("minecraft:chests/simple_dungeon", seed=5)
        self.assertEqual(loot["seed"], Long(5))

    def test_empty_container_has_no_nbt(self) -> None:
        block, nbt = build_container("minecraft:barrel[facing=up]")
        self.assertEqual(block, "minecraft:barrel[facing=up]")
        self.assertIsNone(nbt)


class BuilderContainerTests(unittest.TestCase):
    def tearDown(self) -> None:
        clear_tables()

    def test_builder_container_writes_block_and_nbt(self) -> None:
        b = Builder("container_test", size=(3, 3, 3))
        b.exterior()
        b.container(
            (1, 1, 1),
            "minecraft:barrel[facing=up]",
            contents={0: item("minecraft:bread", count=4)},
        )
        entry = b.get((1, 1, 1))
        self.assertIsNotNone(entry)
        assert entry is not None
        block_id, _props, nbt = entry
        self.assertEqual(block_id, "minecraft:barrel")
        assert nbt is not None
        self.assertEqual(nbt["id"], "minecraft:barrel")
        self.assertEqual(nbt["Items"][0]["count"], 4)

    def test_builder_container_rejects_bad_contents(self) -> None:
        b = Builder("container_test", size=(3, 3, 3))
        with self.assertRaises(ContainerError):
            b.container(
                (1, 1, 1),
                "minecraft:chest",
                contents={0: {"id": "minecraft:diamond_sword", "count": 2}},
            )

    def test_builder_double_chest(self) -> None:
        b = Builder("double_chest_test", size=(4, 3, 4))
        b.exterior()
        b.double_chest(
            (1, 1, 1),
            facing="north",
            contents={
                0: item("minecraft:bread"),
                27: item("minecraft:apple"),
            },
        )
        left = b.get((1, 1, 1))
        right = b.get((2, 1, 1))
        self.assertIsNotNone(left)
        self.assertIsNotNone(right)
        assert left is not None and right is not None
        self.assertEqual(left[1]["type"], "left")
        self.assertEqual(right[1]["type"], "right")
        report = audit_build(b)
        self.assertEqual(report.errors, [])

    def test_custom_loot_table_reference(self) -> None:
        table = LootTable(
            "chests/test",
            pools=(Pool(entries=(ItemEntry("minecraft:bread"),)),),
        )
        register_tables([table])
        _block, nbt = build_container(
            "minecraft:chest[facing=north]",
            loot_table="builds:chests/test",
        )
        assert nbt is not None
        self.assertEqual(nbt["LootTable"], "builds:chests/test")


def _raw_build(block: str, nbt: dict | None = None) -> Build:
    build = Build("raw_container", size=(1, 1, 1))
    build.set((0, 0, 0), block, nbt)
    build.is_exterior = True  # type: ignore[attr-defined]
    return build


class ContainerAuditTests(unittest.TestCase):
    def tearDown(self) -> None:
        clear_tables()

    def assert_audit_error(self, build: Build, needle: str) -> None:
        report = audit_build(build)
        messages = [issue.message for issue in report.errors]
        self.assertTrue(
            any(needle in message for message in messages),
            f"missing {needle!r} in {messages}",
        )

    def test_valid_containers_pass(self) -> None:
        b = Builder("container_ok", size=(9, 3, 3))
        b.exterior()
        b.container(
            (1, 1, 1),
            "minecraft:chest",
            contents={0: item("minecraft:bread")},
        )
        b.container(
            (2, 1, 1),
            "minecraft:barrel",
            contents={1: item("minecraft:iron_ingot", count=8)},
        )
        b.container(
            (3, 1, 1),
            "minecraft:oak_shelf",
            contents={0: item("minecraft:book")},
        )
        b.container(
            (4, 1, 1),
            "minecraft:chiseled_bookshelf",
            contents={0: item("minecraft:book")},
        )
        b.container(
            (5, 1, 1),
            "minecraft:shulker_box",
            contents={0: item("minecraft:diamond")},
        )
        b.container(
            (6, 1, 1),
            "minecraft:dispenser[facing=north]",
            contents={0: item("minecraft:arrow", count=4)},
        )
        b.container(
            (7, 1, 1),
            "minecraft:hopper[facing=down]",
            contents={0: item("minecraft:iron_ore")},
        )
        b.container(
            (8, 1, 1),
            "minecraft:decorated_pot",
            contents={0: item("minecraft:emerald")},
        )
        report = audit_build(b)
        self.assertEqual(report.errors, [])

    def test_custom_loot_table_reference_passes(self) -> None:
        register_tables(
            [
                LootTable(
                    "chests/audit",
                    pools=(Pool(entries=(ItemEntry("minecraft:bread"),)),),
                )
            ]
        )
        build = _raw_build(
            "minecraft:chest",
            {"id": "minecraft:chest", "LootTable": "builds:chests/audit"},
        )
        report = audit_build(build)
        self.assertEqual(report.errors, [])

    def test_unknown_custom_loot_table_is_an_error(self) -> None:
        build = _raw_build(
            "minecraft:chest",
            {"id": "minecraft:chest", "LootTable": "builds:chests/missing"},
        )
        self.assert_audit_error(build, "unknown custom loot table")

    def test_slot_range_and_duplicate_slots(self) -> None:
        build = _raw_build(
            "minecraft:chest",
            {
                "id": "minecraft:chest",
                "Items": [
                    {"Slot": Byte(27), "id": "minecraft:bread", "count": 1},
                ],
            },
        )
        self.assert_audit_error(build, "outside 0..26")

        build = _raw_build(
            "minecraft:chest",
            {
                "id": "minecraft:chest",
                "Items": [
                    {"Slot": Byte(0), "id": "minecraft:bread", "count": 1},
                    {"Slot": Byte(0), "id": "minecraft:bread", "count": 1},
                ],
            },
        )
        self.assert_audit_error(build, "duplicate slot")

    def test_wrong_block_entity_and_oversized_stack(self) -> None:
        build = _raw_build(
            "minecraft:chest",
            {
                "id": "minecraft:barrel",
                "Items": [
                    {"Slot": Byte(0), "id": "minecraft:bread", "count": 1},
                ],
            },
        )
        self.assert_audit_error(build, "block entity id")

        build = _raw_build(
            "minecraft:chest",
            {
                "id": "minecraft:chest",
                "Items": [
                    {
                        "Slot": Byte(0),
                        "id": "minecraft:diamond_sword",
                        "count": 2,
                    },
                ],
            },
        )
        self.assert_audit_error(build, "exceeds max stack")

    def test_loot_table_audit(self) -> None:
        build = _raw_build(
            "minecraft:chest",
            {"id": "minecraft:chest", "LootTable": "minecraft:chests/nope"},
        )
        self.assert_audit_error(build, "unknown loot table")

        build = _raw_build(
            "minecraft:chest",
            {
                "id": "minecraft:chest",
                "LootTable": "minecraft:chests/simple_dungeon",
                "Items": [
                    {"Slot": Byte(0), "id": "minecraft:bread", "count": 1},
                ],
            },
        )
        self.assert_audit_error(build, "both a loot table and item contents")

        build = _raw_build(
            "minecraft:chest",
            {"id": "minecraft:chest", "LootTableSeed": Long(1)},
        )
        self.assert_audit_error(build, "without a LootTable")

    def test_chiseled_bookshelf_state_must_match_items(self) -> None:
        build = _raw_build(
            "minecraft:chiseled_bookshelf[facing=north,slot_0_occupied=false]",
            {
                "id": "minecraft:chiseled_bookshelf",
                "Items": [
                    {"Slot": Byte(0), "id": "minecraft:book", "count": 1},
                ],
            },
        )
        self.assert_audit_error(build, "occupied state")

        build = _raw_build(
            "minecraft:chiseled_bookshelf[facing=north]",
            {
                "id": "minecraft:chiseled_bookshelf",
                "Items": [
                    {"Slot": Byte(0), "id": "minecraft:bread", "count": 1},
                ],
            },
        )
        self.assert_audit_error(build, "not allowed")

    def test_double_chest_pairing_audit(self) -> None:
        b = Builder("double_chest_audit", size=(4, 3, 4))
        b.exterior()
        b.set(
            (1, 1, 1),
            "minecraft:chest[facing=north,type=left,waterlogged=false]",
        )
        report = audit_build(b)
        messages = [issue.message for issue in report.errors]
        self.assertTrue(
            any("missing its other half" in message for message in messages),
            messages,
        )

        b = Builder("double_chest_audit", size=(4, 3, 4))
        b.exterior()
        b.set(
            (1, 1, 1),
            "minecraft:chest[facing=north,type=left,waterlogged=false]",
        )
        b.set(
            (2, 1, 1),
            "minecraft:chest[facing=south,type=right,waterlogged=false]",
        )
        report = audit_build(b)
        messages = [issue.message for issue in report.errors]
        self.assertTrue(
            any("face different directions" in message for message in messages),
            messages,
        )

    def test_shulker_item_components_audit(self) -> None:
        register_tables(
            [
                LootTable(
                    "chests/shulker_audit",
                    pools=(Pool(entries=(ItemEntry("minecraft:bread"),)),),
                )
            ]
        )
        b = Builder("shulker_item_audit", size=(4, 3, 4))
        b.exterior()
        b.container(
            (1, 1, 1),
            "minecraft:chest",
            contents={
                0: container_item(
                    "minecraft:shulker_box",
                    contents={0: item("minecraft:diamond")},
                ),
                1: container_item(
                    "minecraft:shulker_box",
                    loot_table="builds:chests/shulker_audit",
                ),
            },
        )
        report = audit_build(b)
        self.assertEqual(report.errors, [])

        build = _raw_build(
            "minecraft:chest",
            {
                "id": "minecraft:chest",
                "Items": [
                    {
                        "Slot": Byte(0),
                        "id": "minecraft:shulker_box",
                        "count": 1,
                        "components": {
                            "minecraft:container": [
                                {
                                    "slot": 27,
                                    "item": {
                                        "id": "minecraft:diamond",
                                        "count": 1,
                                    },
                                }
                            ]
                        },
                    }
                ],
            },
        )
        self.assert_audit_error(build, "slot must be from 0 to 26")

        build = _raw_build(
            "minecraft:chest",
            {
                "id": "minecraft:chest",
                "Items": [
                    {
                        "Slot": Byte(0),
                        "id": "minecraft:shulker_box",
                        "count": 1,
                        "components": {
                            "minecraft:container_loot": {
                                "loot_table": "builds:chests/missing"
                            }
                        },
                    }
                ],
            },
        )
        self.assert_audit_error(build, "unknown custom loot table")

    def test_container_specific_fields(self) -> None:
        build = _raw_build(
            "minecraft:chest",
            {
                "id": "minecraft:chest",
                "Items": [
                    {"Slot": Byte(0), "id": "minecraft:bread", "count": 1},
                ],
                "align_items_to_bottom": True,
            },
        )
        self.assert_audit_error(build, "does not use align_items_to_bottom")

        build = _raw_build(
            "minecraft:oak_shelf",
            {
                "id": "minecraft:shelf",
                "Items": [
                    {"Slot": Byte(0), "id": "minecraft:book", "count": 1},
                ],
                "last_interacted_slot": 0,
            },
        )
        self.assert_audit_error(build, "does not use last_interacted_slot")


if __name__ == "__main__":
    unittest.main()
