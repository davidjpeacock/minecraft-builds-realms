"""Tests for the generic structure entity pipeline."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from tools.entities import painting_cells, painting_center
from tools.nbt import (
    Byte,
    Double,
    Float,
    Int,
    NBTError,
    NBTList,
    TAG_COMPOUND,
    load,
)
from tools.registry import UnknownEntityError
from tools.structure import Build

STONE = "minecraft:stone"


class EntityPipelineTests(unittest.TestCase):
    def test_entity_is_serialized_with_pos_and_block_pos(self) -> None:
        build = Build("entity_test", size=(5, 5, 5))
        build.set((0, 0, 0), STONE)
        build.entity(
            (1.5, 2.0, 3.5),
            "minecraft:armor_stand",
            {"ShowArms": True, "Rotation": NBTList(5, [Float(90.0), Float(0.0)])},
        )
        with tempfile.TemporaryDirectory() as directory:
            path, blocks, palette, entities = build.save(directory)
            self.assertEqual((blocks, palette, entities), (1, 1, 1))
            parsed = load(path)
        self.assertEqual(parsed["entities"].element_type, TAG_COMPOUND)
        entry = parsed["entities"].items[0]
        self.assertEqual(entry["pos"], NBTList(6, [Double(1.5), Double(2.0), Double(3.5)]))
        self.assertEqual(entry["blockPos"], NBTList(3, [Int(1), Int(2), Int(3)]))
        self.assertEqual(entry["nbt"]["id"], "minecraft:armor_stand")
        self.assertEqual(entry["nbt"]["ShowArms"], Byte(1))

    def test_entity_raw_escape_hatch_accepts_registered_entity(self) -> None:
        build = Build("raw_entity", size=(3, 3, 3))
        build.set((0, 0, 0), STONE)
        build.entity((1.0, 1.0, 1.0), "minecraft:item_display", {})
        build.entity((1.0, 1.0, 2.0), "minecraft:item_frame", {"Facing": Byte(3)})
        self.assertEqual(build.entity_count, 2)
        self.assertEqual(
            build.entities[1].nbt["block_pos"],
            NBTList(3, [Int(1), Int(1), Int(2)]),
        )

    def test_unknown_entity_is_rejected(self) -> None:
        build = Build("bad_entity", size=(3, 3, 3))
        with self.assertRaises(UnknownEntityError):
            build.entity((1.0, 1.0, 1.0), "minecraft:not_an_entity")

    def test_bad_nbt_is_rejected_at_insert_time(self) -> None:
        build = Build("bad_nbt", size=(3, 3, 3))
        with self.assertRaises(NBTError):
            build.entity((1.0, 1.0, 1.0), "minecraft:armor_stand", {"Marker": object()})
        with self.assertRaises(NBTError):
            build.set((0, 0, 0), STONE, {"value": object()})

    def test_entity_id_mismatch_and_non_finite_position(self) -> None:
        build = Build("bad_pos", size=(3, 3, 3))
        with self.assertRaises(ValueError):
            build.entity((1.0, 1.0, 1.0), "minecraft:armor_stand", {"id": "minecraft:item_frame"})
        with self.assertRaises(ValueError):
            build.entity((float("nan"), 1.0, 1.0), "minecraft:armor_stand")
        with self.assertRaises(ValueError):
            build.entity((1.0, 1.0), "minecraft:armor_stand")

    def test_entity_outside_declared_size(self) -> None:
        build = Build("small", size=(3, 3, 3))
        with self.assertRaises(ValueError):
            build.entity((3.0, 1.0, 1.0), "minecraft:armor_stand")

    def test_entity_only_build_gets_a_size(self) -> None:
        build = Build("entity_only")
        build.entity((2.5, 4.0, 1.5), "minecraft:item_frame", {"Facing": Byte(3)})
        with tempfile.TemporaryDirectory() as directory:
            path, blocks, palette, entities = build.save(directory)
            self.assertEqual((blocks, palette, entities), (0, 0, 1))
            parsed = load(path)
        self.assertEqual(parsed["size"], NBTList(3, [Int(3), Int(5), Int(2)]))

    def test_entity_output_is_deterministic(self) -> None:
        build = Build("ordered", size=(5, 5, 5))
        build.set((0, 0, 0), STONE)
        build.entity((2.5, 1.0, 2.5), "minecraft:armor_stand")
        build.entity((1.5, 1.0, 2.5), "minecraft:item_frame", {"Facing": Byte(3)})
        with tempfile.TemporaryDirectory() as directory:
            first = build.save(directory)[0].read_bytes()
            second = build.save(directory)[0].read_bytes()
            parsed = load(Path(directory) / "ordered.nbt")
        self.assertEqual(first, second)
        positions = [entry["blockPos"].items[0].value for entry in parsed["entities"].items]
        self.assertEqual(positions, [1, 2])

    def test_no_entities_still_writes_an_empty_list(self) -> None:
        build = Build("plain", size=(2, 2, 2))
        build.set((0, 0, 0), STONE)
        with tempfile.TemporaryDirectory() as directory:
            path, _blocks, _palette, entities = build.save(directory)
            self.assertEqual(entities, 0)
            parsed = load(path)
        self.assertEqual(parsed["entities"].element_type, TAG_COMPOUND)
        self.assertEqual(parsed["entities"].items, [])


class PaintingGeometryTests(unittest.TestCase):
    def test_odd_and_even_painting_cells(self) -> None:
        self.assertEqual(
            painting_cells((2, 2, 2), "north", 1, 1),
            ((2, 2, 2),),
        )
        self.assertEqual(
            set(painting_cells((2, 2, 2), "north", 3, 1)),
            {(1, 2, 2), (2, 2, 2), (3, 2, 2)},
        )
        self.assertEqual(
            set(painting_cells((2, 2, 2), "south", 2, 2)),
            {(2, 2, 2), (3, 2, 2), (2, 3, 2), (3, 3, 2)},
        )

    def test_painting_centre_uses_wall_offset(self) -> None:
        self.assertEqual(
            painting_center((2, 2, 2), "north", 1, 1),
            (2.5, 2.5, 2.96875),
        )
        self.assertEqual(
            painting_center((2, 2, 2), "south", 2, 1),
            (3.0, 2.5, 2.03125),
        )


if __name__ == "__main__":
    unittest.main()
