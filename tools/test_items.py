"""Tests for item stacks, text components and books."""

from __future__ import annotations

import unittest

from tools.items import (
    ItemError,
    equipment,
    item,
    text,
    validate_item_stack,
    written_book,
)
from tools.nbt import Int


class TextTests(unittest.TestCase):
    def test_plain_string_and_compound(self) -> None:
        self.assertEqual(text("Hello"), {"text": "Hello"})
        value = {"text": "Hello", "color": "gold", "bold": True}
        self.assertEqual(text(value), value)

    def test_invalid_text(self) -> None:
        with self.assertRaises(ItemError):
            text(42)
        with self.assertRaises(ItemError):
            text({})


class ItemTests(unittest.TestCase):
    def test_item_and_components(self) -> None:
        stack = item(
            "minecraft:diamond_sword",
            components={
                "minecraft:custom_name": text("Blade"),
                "minecraft:enchantments": {"minecraft:sharpness": 3},
            },
        )
        self.assertEqual(stack["id"], "minecraft:diamond_sword")
        self.assertEqual(stack["count"], 1)
        self.assertEqual(
            stack["components"]["minecraft:custom_name"], {"text": "Blade"}
        )
        stacked = item("minecraft:iron_ingot", count=2)
        self.assertEqual(stacked["count"], 2)

    def test_component_value_schemas(self) -> None:
        self.assertEqual(
            item(
                "minecraft:paper",
                components={
                    "minecraft:custom_name": text("Named"),
                    "minecraft:lore": [text("Line one"), text("Line two")],
                    "minecraft:map_id": 3,
                    "minecraft:dyed_color": 0x336699,
                    "minecraft:banner_patterns": [
                        {"pattern": "minecraft:border", "color": "red"}
                    ],
                },
            )["id"],
            "minecraft:paper",
        )
        with self.assertRaises(ItemError):
            item(
                "minecraft:paper",
                components={"minecraft:custom_name": 3},
            )
        with self.assertRaises(ItemError):
            item(
                "minecraft:paper",
                components={"minecraft:map_id": "not an int"},
            )
        with self.assertRaises(ItemError):
            item(
                "minecraft:paper",
                components={"minecraft:dyed_color": 0x1000000},
            )
        with self.assertRaises(ItemError):
            item(
                "minecraft:paper",
                components={
                    "minecraft:enchantments": {
                        "minecraft:not_an_enchantment": 1
                    }
                },
            )
        with self.assertRaises(ItemError):
            item(
                "minecraft:paper",
                components={
                    "minecraft:banner_patterns": [
                        {"pattern": "minecraft:not_a_pattern", "color": "red"}
                    ]
                },
            )
        with self.assertRaises(ItemError):
            item(
                "minecraft:written_book",
                components={
                    "minecraft:written_book_content": {
                        "title": {"raw": "Title"},
                        "author": "Author",
                        "pages": [{"text": "Page"}],
                        "generation": 9,
                    }
                },
            )

    def test_item_count_and_unknown_ids(self) -> None:
        with self.assertRaises(ItemError):
            item("minecraft:diamond", count=0)
        with self.assertRaises(ItemError):
            item("minecraft:diamond", count=100)
        with self.assertRaises(ItemError):
            item("minecraft:diamond", count=65)
        with self.assertRaises(ItemError):
            item("minecraft:ender_pearl", count=17)
        with self.assertRaises(ItemError):
            item("minecraft:diamond_sword", count=2)
        with self.assertRaises(ItemError):
            item("minecraft:not_an_item")
        with self.assertRaises(ItemError):
            item(
                "minecraft:diamond",
                components={"minecraft:not_a_component": 1},
            )
        with self.assertRaises(ItemError):
            item(
                "minecraft:diamond",
                components={"minecraft:max_stack_size": 0},
            )
        with self.assertRaises(ItemError):
            item(
                "minecraft:diamond",
                components={"minecraft:max_stack_size": 100},
            )

    def test_item_max_stack_component_override(self) -> None:
        stack = item(
            "minecraft:diamond",
            count=70,
            components={"minecraft:max_stack_size": 99},
        )
        self.assertEqual(stack["count"], 70)

    def test_validate_item_stack_rejects_legacy_shape(self) -> None:
        with self.assertRaises(ItemError):
            validate_item_stack({"Name": "minecraft:diamond", "Count": 1})
        with self.assertRaises(ItemError):
            validate_item_stack({"id": "minecraft:diamond", "count": 0})
        with self.assertRaises(ItemError):
            validate_item_stack({"id": "minecraft:not_an_item"})

    def test_validate_item_stack_accepts_typed_count(self) -> None:
        stack = {
            "id": "minecraft:diamond",
            "count": Int(3),
            "components": {"minecraft:custom_name": text("Gem")},
        }
        self.assertEqual(validate_item_stack(stack)["count"], 3)

    def test_validate_item_stack_enforces_max_count(self) -> None:
        with self.assertRaises(ItemError):
            validate_item_stack({"id": "minecraft:diamond_sword", "count": 2})
        with self.assertRaises(ItemError):
            validate_item_stack(
                {"id": "minecraft:written_book", "count": 2},
                max_count=1,
            )
        self.assertEqual(
            validate_item_stack(
                {"id": "minecraft:diamond", "count": 64},
                max_count=99,
            )["count"],
            64,
        )

    def test_equipment(self) -> None:
        helmet = item("minecraft:iron_helmet")
        self.assertEqual(equipment({"head": helmet, "chest": None}), {"head": helmet})
        with self.assertRaises(ItemError):
            equipment({"hat": helmet})


class BookTests(unittest.TestCase):
    def test_written_book(self) -> None:
        stack = written_book(
            "A Title",
            "Author",
            ["First page", {"text": "Second page", "color": "gray"}],
        )
        self.assertEqual(stack["id"], "minecraft:written_book")
        content = stack["components"]["minecraft:written_book_content"]
        self.assertEqual(content["title"], {"raw": "A Title"})
        self.assertEqual(content["author"], "Author")
        self.assertEqual(content["pages"][0], {"text": "First page"})
        self.assertEqual(content["pages"][1]["color"], "gray")
        self.assertEqual(content["generation"], 0)
        self.assertTrue(content["resolved"])

    def test_written_book_validation(self) -> None:
        with self.assertRaises(ItemError):
            written_book("", "Author", ["page"])
        with self.assertRaises(ItemError):
            written_book("Title", "", ["page"])
        with self.assertRaises(ItemError):
            written_book("Title", "Author", ["page"], generation=4)
        with self.assertRaises(ItemError):
            written_book("Title", "Author", "not a sequence")


if __name__ == "__main__":
    unittest.main()
