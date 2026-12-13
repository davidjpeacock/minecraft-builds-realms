"""Tests for declarative 26.4 loot tables."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from tools.items import text
from tools.loot import (
    Chance,
    EmptyEntry,
    EnchantRandomly,
    ExplosionDecay,
    ItemEntry,
    LootError,
    LootTable,
    NestedTableEntry,
    Pool,
    SetComponents,
    SetCount,
    SetName,
    SurvivesExplosion,
    Uniform,
    clear_tables,
    load_tables,
    register_tables,
    validate_table_reference,
    validate_tables,
)


class LootSerializationTests(unittest.TestCase):
    def test_table_and_entry_json(self) -> None:
        table = LootTable(
            "chests/supplies",
            pools=(
                Pool(
                    rolls=2,
                    entries=(
                        ItemEntry(
                            "minecraft:bread",
                            weight=6,
                            modifiers=(
                                SetCount(Uniform(1, 4)),
                                ExplosionDecay(),
                            ),
                        ),
                        ItemEntry(
                            "minecraft:book",
                            weight=2,
                            condition=Chance(0.25),
                            modifiers=(
                                EnchantRandomly("#minecraft:on_random_loot"),
                            ),
                        ),
                        EmptyEntry(weight=1),
                    ),
                ),
            ),
        )
        data = table.to_json()
        self.assertEqual(data["type"], "minecraft:chest")
        self.assertEqual(data["pools"][0]["rolls"], 2)
        entries = data["pools"][0]["entries"]
        self.assertEqual(entries[0]["name"], "minecraft:bread")
        self.assertEqual(
            entries[0]["modifier"][0]["count"],
            {"type": "minecraft:uniform", "min": 1, "max": 4},
        )
        self.assertEqual(entries[1]["condition"]["chance"], 0.25)
        self.assertEqual(
            entries[1]["modifier"]["options"],
            "#minecraft:on_random_loot",
        )
        self.assertEqual(entries[2], {"type": "minecraft:empty"})

    def test_set_name_and_components(self) -> None:
        table = LootTable(
            "chests/named",
            pools=(
                Pool(
                    entries=(
                        ItemEntry(
                            "minecraft:paper",
                            modifiers=(
                                SetName("Pantry note"),
                                SetComponents(
                                    {
                                        "minecraft:custom_name": text("Label"),
                                        "minecraft:enchantments": {
                                            "minecraft:sharpness": 1
                                        },
                                    }
                                ),
                            ),
                        ),
                    ),
                ),
            ),
        )
        entry = table.to_json()["pools"][0]["entries"][0]
        self.assertEqual(entry["modifier"][0]["target"], "item_name")
        self.assertEqual(entry["modifier"][0]["name"], {"text": "Pantry note"})
        self.assertEqual(
            entry["modifier"][1]["components"]["minecraft:custom_name"],
            {"text": "Label"},
        )

    def test_json_text_is_stable_and_parseable(self) -> None:
        table = LootTable(
            "chests/stable",
            pools=(Pool(entries=(ItemEntry("minecraft:bread"),)),),
        )
        first = table.to_json_text()
        second = table.to_json_text()
        self.assertEqual(first, second)
        self.assertEqual(json.loads(first), table.to_json())


class LootValidationTests(unittest.TestCase):
    def test_uniform_and_condition_ranges(self) -> None:
        with self.assertRaises(LootError):
            Uniform(4, 1)
        with self.assertRaises(LootError):
            Uniform(-1, 2)
        with self.assertRaises(LootError):
            Chance(-0.1)
        with self.assertRaises(LootError):
            Chance(1.1)

    def test_table_names_and_types(self) -> None:
        with self.assertRaises(LootError):
            LootTable("Bad Name", pools=(Pool(entries=(EmptyEntry(),)),))
        with self.assertRaises(LootError):
            LootTable("chests/../escape", pools=(Pool(entries=(EmptyEntry(),)),))
        with self.assertRaises(LootError):
            LootTable(
                "chests/test",
                pools=(Pool(entries=(EmptyEntry(),)),),
                table_type="minecraft:block",
            )

    def test_pool_and_modifier_validation(self) -> None:
        with self.assertRaises(LootError):
            Pool(entries=())
        with self.assertRaises(LootError):
            SetCount(0)
        with self.assertRaises(LootError):
            SetName("Name", target="tooltip")
        with self.assertRaises(LootError):
            ItemEntry("minecraft:not_an_item")
        with self.assertRaises(LootError):
            SetComponents({"minecraft:not_a_component": 1})
        with self.assertRaises(LootError):
            EnchantRandomly("minecraft:not_an_enchantment")
        with self.assertRaises(LootError):
            EnchantRandomly("#minecraft:not_a_tag")
        with self.assertRaises(LootError):
            Pool(entries=(SetCount(1),))
        with self.assertRaises(LootError):
            ItemEntry("minecraft:bread", condition=SetCount(1))
        with self.assertRaises(LootError):
            ItemEntry("minecraft:bread", modifiers=(Chance(0.5),))
        with self.assertRaises(LootError):
            ItemEntry(
                "minecraft:knowledge_book",
                modifiers=(SetCount(2),),
            )
        ItemEntry("minecraft:bread", modifiers=(SetCount(64),))
        with self.assertRaises(LootError):
            ItemEntry("minecraft:bread", modifiers=(SetCount(65),))

    def test_enchantment_options_are_normalised(self) -> None:
        modifier = EnchantRandomly("minecraft:sharpness")
        self.assertEqual(modifier.to_json()["options"], "minecraft:sharpness")
        tag = EnchantRandomly("#minecraft:on_random_loot")
        self.assertEqual(tag.to_json()["options"], "#minecraft:on_random_loot")

    def test_conditions_and_nested_tables(self) -> None:
        condition = SurvivesExplosion().to_json()
        self.assertEqual(condition, {"type": "minecraft:survives_explosion"})
        table = LootTable(
            "chests/nested",
            pools=(
                Pool(
                    entries=(
                        NestedTableEntry("minecraft:chests/simple_dungeon"),
                        NestedTableEntry("builds:chests/child"),
                    ),
                ),
            ),
        )
        child = LootTable(
            "chests/child",
            pools=(Pool(entries=(ItemEntry("minecraft:apple"),)),),
        )
        validate_tables([table, child])
        self.assertEqual(
            table.nested_references(),
            {
                "minecraft:chests/simple_dungeon",
                "builds:chests/child",
            },
        )

    def test_unknown_nested_table_and_cycles(self) -> None:
        table = LootTable(
            "chests/unknown",
            pools=(Pool(entries=(NestedTableEntry("builds:chests/missing"),)),),
        )
        with self.assertRaises(LootError):
            validate_tables([table])

        first = LootTable(
            "chests/first",
            pools=(Pool(entries=(NestedTableEntry("builds:chests/second"),)),),
        )
        second = LootTable(
            "chests/second",
            pools=(Pool(entries=(NestedTableEntry("builds:chests/first"),)),),
        )
        with self.assertRaises(LootError):
            validate_tables([first, second])


class LootRegistrationTests(unittest.TestCase):
    def tearDown(self) -> None:
        clear_tables()

    def test_register_and_resolve_references(self) -> None:
        table = LootTable(
            "chests/registered",
            pools=(Pool(entries=(ItemEntry("minecraft:bread"),)),),
        )
        register_tables([table])
        self.assertEqual(
            validate_table_reference("builds:chests/registered"),
            "builds:chests/registered",
        )
        self.assertEqual(
            validate_table_reference("minecraft:chests/simple_dungeon"),
            "minecraft:chests/simple_dungeon",
        )
        with self.assertRaises(LootError):
            validate_table_reference("builds:chests/missing")

    def test_duplicate_ids_are_rejected(self) -> None:
        first = LootTable(
            "chests/duplicate",
            pools=(Pool(entries=(ItemEntry("minecraft:bread"),)),),
        )
        second = LootTable(
            "chests/duplicate",
            pools=(Pool(entries=(ItemEntry("minecraft:apple"),)),),
        )
        with self.assertRaises(LootError):
            validate_tables([first, second])

    def test_load_tables_from_a_directory(self) -> None:
        source = """
from tools.loot import EmptyEntry, ItemEntry, LootTable, Pool
TABLES = (
    LootTable(
        "chests/loaded",
        pools=(Pool(entries=(ItemEntry("minecraft:bread"), EmptyEntry())),),
    ),
)
"""
        with tempfile.TemporaryDirectory() as directory:
            Path(directory, "loaded.py").write_text(source, encoding="utf-8")
            tables = load_tables(directory)
        self.assertEqual([table.id for table in tables], ["builds:chests/loaded"])


if __name__ == "__main__":
    unittest.main()
