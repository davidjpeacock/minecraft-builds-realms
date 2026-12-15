"""Tests for 26.4 registry validation."""

from __future__ import annotations

import unittest

from tools.registry import (
    InvalidBlockStateError,
    RegistryError,
    UnknownBlockError,
    UnknownDataComponentError,
    UnknownEntityError,
    UnknownItemError,
    load_registry,
    validate_banner_pattern,
    validate_block_state,
    validate_data_component,
    validate_entity,
    validate_item,
    validate_painting_variant,
)
from tools.structure import Build


class RegistryTests(unittest.TestCase):
    def test_registry_counts(self) -> None:
        registry = load_registry()
        self.assertEqual(registry.minecraft_version, "26.4")
        self.assertEqual(registry.data_version, 5136)
        self.assertEqual(registry.pack_format, 129)
        self.assertEqual(registry.block_count, 1311)
        self.assertEqual(registry.item_count, 1686)
        self.assertEqual(registry.entity_count, 163)
        self.assertEqual(registry.data_component_count, 123)
        self.assertEqual(registry.banner_pattern_count, 43)
        self.assertEqual(registry.painting_variant_count, 51)
        self.assertEqual(registry.block_state_count, 37840)

    def test_valid_state_and_defaults(self) -> None:
        block_id, given, resolved = validate_block_state(
            "minecraft:oak_stairs[facing=west,half=bottom,shape=straight,waterlogged=false]"
        )
        self.assertEqual(block_id, "minecraft:oak_stairs")
        self.assertEqual(given["facing"], "west")
        self.assertEqual(resolved["facing"], "west")
        self.assertEqual(resolved["waterlogged"], "false")

        _block_id, _given, defaults = validate_block_state("minecraft:oak_stairs")
        self.assertEqual(defaults["facing"], "north")
        self.assertEqual(defaults["half"], "bottom")
        self.assertEqual(defaults["shape"], "straight")

    def test_unknown_block(self) -> None:
        with self.assertRaises(UnknownBlockError) as caught:
            validate_block_state("minecraft:deepslate_brickz")
        message = str(caught.exception)
        self.assertIn("unknown block", message)
        self.assertIn("did you mean", message)

    def test_unknown_property(self) -> None:
        with self.assertRaises(InvalidBlockStateError) as caught:
            validate_block_state("minecraft:oak_stairs[colour=red]")
        message = str(caught.exception)
        self.assertIn("no property 'colour'", message)
        self.assertIn("valid properties", message)

    def test_invalid_value(self) -> None:
        with self.assertRaises(InvalidBlockStateError) as caught:
            validate_block_state("minecraft:oak_stairs[shape=banana]")
        message = str(caught.exception)
        self.assertIn("invalid value 'banana'", message)
        self.assertIn("straight", message)

    def test_duplicate_property(self) -> None:
        with self.assertRaises(InvalidBlockStateError) as caught:
            validate_block_state("minecraft:oak_stairs[facing=north,facing=south]")
        self.assertIn("Duplicate", str(caught.exception))

    def test_missing_namespace(self) -> None:
        with self.assertRaises(InvalidBlockStateError) as caught:
            validate_block_state("stone")
        self.assertIn("namespace", str(caught.exception))

    def test_build_set_reports_position(self) -> None:
        build = Build("bad_state", size=(2, 2, 2))
        with self.assertRaises(InvalidBlockStateError) as caught:
            build.set((1, 0, 1), "minecraft:oak_stairs[shape=banana]")
        message = str(caught.exception)
        self.assertIn("bad_state", message)
        self.assertIn("(1, 0, 1)", message)

    def test_items(self) -> None:
        self.assertEqual(validate_item("minecraft:diamond"), "minecraft:diamond")
        with self.assertRaises(UnknownItemError) as caught:
            validate_item("minecraft:not_an_item")
        self.assertIn("unknown item", str(caught.exception))

    def test_entities(self) -> None:
        self.assertEqual(
            validate_entity("minecraft:armor_stand"),
            "minecraft:armor_stand",
        )
        with self.assertRaises(UnknownEntityError) as caught:
            validate_entity("minecraft:not_an_entity")
        self.assertIn("unknown entity", str(caught.exception))

    def test_data_components(self) -> None:
        self.assertEqual(
            validate_data_component("minecraft:custom_name"),
            "minecraft:custom_name",
        )
        with self.assertRaises(UnknownDataComponentError) as caught:
            validate_data_component("minecraft:not_a_component")
        self.assertIn("unknown data component", str(caught.exception))

    def test_banner_patterns(self) -> None:
        self.assertEqual(
            validate_banner_pattern("minecraft:border"),
            "minecraft:border",
        )
        with self.assertRaises(RegistryError) as caught:
            validate_banner_pattern("minecraft:not_a_pattern")
        self.assertIn("unknown banner pattern", str(caught.exception))

    def test_painting_variants(self) -> None:
        self.assertEqual(
            validate_painting_variant("minecraft:kebab"),
            {"width": 1, "height": 1},
        )
        with self.assertRaises(RegistryError) as caught:
            validate_painting_variant("minecraft:not_a_painting")
        self.assertIn("unknown painting variant", str(caught.exception))


class BuildNameTests(unittest.TestCase):
    def test_nested_path_names_are_valid(self) -> None:
        build = Build("buildings/fortifications/keep")
        self.assertEqual(build.name, "buildings/fortifications/keep")

    def test_invalid_path_names_are_rejected(self) -> None:
        for name in (
            "buildings//keep",
            "buildings/../keep",
            "buildings/./keep",
            "/buildings/keep",
            "buildings/keep/",
            "Buildings/keep",
        ):
            with self.subTest(name=name):
                with self.assertRaises(ValueError):
                    Build(name)


if __name__ == "__main__":
    unittest.main()
