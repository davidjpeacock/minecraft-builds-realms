"""Minecraft 26.4 block, item, entity and component registry.

The registry is generated from the official 26.4 client jar with the vanilla
data generator. It is committed so normal builds do not need Java or the game
jar. Only Python's standard library is used here.
"""

from __future__ import annotations

import difflib
import json
import re
from functools import lru_cache
from pathlib import Path
from typing import Any

MINECRAFT_VERSION = "26.4"
DATA_VERSION = 5136
PACK_FORMAT = 129

REGISTRY_PATH = Path(__file__).with_name("mc_registry_26_4.json")

BLOCK_ID_RE = re.compile(r"^[a-z0-9_.-]+:[a-z0-9_./-]+$")
PROPERTY_NAME_RE = re.compile(r"^[a-z0-9_]+$")
PROPERTY_VALUE_RE = re.compile(r"^[A-Za-z0-9_.+-]+$")


class RegistryError(ValueError):
    """Base class for registry and block-state validation errors."""


class UnknownBlockError(RegistryError):
    """A block id that is not in the 26.4 registry."""


class InvalidBlockStateError(RegistryError):
    """A block state property or value that is not valid for the block."""


class UnknownItemError(RegistryError):
    """An item id that is not in the 26.4 registry."""


class UnknownEntityError(RegistryError):
    """An entity id that is not in the 26.4 registry."""


class UnknownDataComponentError(RegistryError):
    """A data-component key that is not in the 26.4 registry."""


def _prefix(where: str | None) -> str:
    return f"{where}: " if where else ""


def parse_block_state(block: str) -> tuple[str, dict[str, str]]:
    """Split ``minecraft:oak_stairs[facing=north,half=bottom]`` into id + props.

    Missing state properties are allowed and resolved to the vanilla default by
    :func:`validate_block_state`. Malformed syntax and duplicate properties are
    rejected immediately.
    """

    if not isinstance(block, str):
        raise InvalidBlockStateError(f"Block state must be a string, not {type(block).__name__}")
    value = block.strip()
    if not value:
        raise InvalidBlockStateError("Block state is empty")
    if ":" not in value:
        raise InvalidBlockStateError(f"Block ids need a namespace: {value!r}")

    name, rest = value.split("[", 1) if "[" in value else (value, None)
    name = name.strip()
    if not BLOCK_ID_RE.match(name):
        raise InvalidBlockStateError(f"Malformed block id: {name!r}")

    props: dict[str, str] = {}
    if rest is None:
        if "]" in name:
            raise InvalidBlockStateError(f"Malformed block state: {value!r}")
        return name, props

    if not rest.endswith("]"):
        raise InvalidBlockStateError(f"Malformed block state: {value!r}")
    if "[" in rest:
        raise InvalidBlockStateError(f"Malformed block state: {value!r}")
    inside = rest[:-1].strip()
    if not inside:
        raise InvalidBlockStateError(f"Empty property list: {value!r}")

    for raw_pair in inside.split(","):
        pair = raw_pair.strip()
        if not pair:
            raise InvalidBlockStateError(f"Empty block state property in: {value!r}")
        if "=" not in pair:
            raise InvalidBlockStateError(f"Malformed block state property: {pair!r}")
        key, prop_value = (part.strip() for part in pair.split("=", 1))
        if not key or not prop_value:
            raise InvalidBlockStateError(f"Malformed block state property: {pair!r}")
        if not PROPERTY_NAME_RE.match(key):
            raise InvalidBlockStateError(f"Malformed block state property name: {key!r}")
        if not PROPERTY_VALUE_RE.match(prop_value):
            raise InvalidBlockStateError(
                f"Malformed value for block state property {key!r}: {prop_value!r}"
            )
        if key in props:
            raise InvalidBlockStateError(
                f"Duplicate block state property {key!r} in: {value!r}"
            )
        props[key] = prop_value

    return name, props


class Registry:
    """The committed 26.4 block/item registry."""

    def __init__(self, data: dict[str, Any], path: Path):
        self.path = path
        self.minecraft_version = data["minecraft_version"]
        self.data_version = int(data["data_version"])
        self.pack_format = int(data["pack_format"])
        self.source_jar = data.get("source_jar")
        self.source_sha256 = data.get("source_sha256")
        self.blocks: dict[str, dict[str, Any]] = data["blocks"]
        self.items: frozenset[str] = frozenset(data["items"])
        self.entities: frozenset[str] = frozenset(data["entities"])
        self.data_component_types: frozenset[str] = frozenset(
            data["data_component_types"]
        )
        self.banner_patterns: frozenset[str] = frozenset(data["banner_patterns"])
        self.painting_variants: dict[str, dict[str, int]] = dict(
            data["painting_variants"]
        )
        self.item_max_stack_sizes: dict[str, int] = {
            item_id: int(value)
            for item_id, value in data["item_max_stack_sizes"].items()
        }
        self.loot_tables: frozenset[str] = frozenset(data["loot_tables"])
        self.bookshelf_books: frozenset[str] = frozenset(data["bookshelf_books"])
        self.loot_function_types: frozenset[str] = frozenset(
            data["loot_function_types"]
        )
        self.loot_condition_types: frozenset[str] = frozenset(
            data["loot_condition_types"]
        )
        self.loot_pool_entry_types: frozenset[str] = frozenset(
            data["loot_pool_entry_types"]
        )
        self.enchantments: frozenset[str] = frozenset(data["enchantments"])
        self.enchantment_tags: frozenset[str] = frozenset(data["enchantment_tags"])
        self.block_state_count = int(
            data.get("block_state_count", sum(len(v.get("states", [])) for v in self.blocks.values()))
        )

    @property
    def block_count(self) -> int:
        return len(self.blocks)

    @property
    def item_count(self) -> int:
        return len(self.items)

    @property
    def entity_count(self) -> int:
        return len(self.entities)

    @property
    def data_component_count(self) -> int:
        return len(self.data_component_types)

    @property
    def banner_pattern_count(self) -> int:
        return len(self.banner_patterns)

    @property
    def painting_variant_count(self) -> int:
        return len(self.painting_variants)

    @property
    def loot_table_count(self) -> int:
        return len(self.loot_tables)

    @property
    def bookshelf_book_count(self) -> int:
        return len(self.bookshelf_books)

    @property
    def loot_function_type_count(self) -> int:
        return len(self.loot_function_types)

    @property
    def loot_condition_type_count(self) -> int:
        return len(self.loot_condition_types)

    @property
    def loot_pool_entry_type_count(self) -> int:
        return len(self.loot_pool_entry_types)

    @property
    def enchantment_count(self) -> int:
        return len(self.enchantments)

    @property
    def enchantment_tag_count(self) -> int:
        return len(self.enchantment_tags)

    def validate_block(
        self,
        block_id: str,
        props: dict[str, str] | None = None,
        *,
        where: str | None = None,
    ) -> dict[str, str]:
        """Validate an already-split block id + properties.

        Returns the fully resolved state (vanilla defaults plus the supplied
        properties).
        """

        entry = self.blocks.get(block_id)
        if entry is None:
            suggestions = difflib.get_close_matches(block_id, self.blocks, n=3, cutoff=0.6)
            message = f"unknown block {block_id!r}"
            if suggestions:
                message += "; did you mean " + ", ".join(repr(s) for s in suggestions) + "?"
            raise UnknownBlockError(_prefix(where) + message)

        provided = props or {}
        allowed = entry.get("properties", {})
        for name, value in provided.items():
            if name not in allowed:
                valid = ", ".join(sorted(allowed)) or "none"
                raise InvalidBlockStateError(
                    _prefix(where)
                    + f"block {block_id!r} has no property {name!r}; "
                    f"valid properties: {valid}"
                )
            values = allowed[name]
            if value not in values:
                suggestions = difflib.get_close_matches(value, values, n=2, cutoff=0.5)
                message = (
                    f"block {block_id!r} property {name!r} has invalid value {value!r}; "
                    f"allowed values: {', '.join(values)}"
                )
                if suggestions:
                    message += "; did you mean " + ", ".join(repr(s) for s in suggestions) + "?"
                raise InvalidBlockStateError(_prefix(where) + message)

        resolved = dict(entry.get("default", {}))
        resolved.update(provided)
        return resolved

    def validate_block_state(
        self, block: str, *, where: str | None = None
    ) -> tuple[str, dict[str, str], dict[str, str]]:
        """Validate a block-state string and return id, given props, resolved props."""

        block_id, props = parse_block_state(block)
        resolved = self.validate_block(block_id, props, where=where)
        return block_id, props, resolved

    def validate_item(self, item: str, *, where: str | None = None) -> str:
        """Validate an item id."""

        if not isinstance(item, str):
            raise UnknownItemError(f"Item id must be a string, not {type(item).__name__}")
        value = item.strip()
        if value not in self.items:
            suggestions = difflib.get_close_matches(value, self.items, n=3, cutoff=0.6)
            message = f"unknown item {value!r}"
            if suggestions:
                message += "; did you mean " + ", ".join(repr(s) for s in suggestions) + "?"
            raise UnknownItemError(_prefix(where) + message)
        return value

    def validate_entity(self, entity: str, *, where: str | None = None) -> str:
        """Validate an entity-type id."""

        if not isinstance(entity, str):
            raise UnknownEntityError(
                f"Entity id must be a string, not {type(entity).__name__}"
            )
        value = entity.strip()
        if value not in self.entities:
            suggestions = difflib.get_close_matches(
                value, self.entities, n=3, cutoff=0.6
            )
            message = f"unknown entity {value!r}"
            if suggestions:
                message += (
                    "; did you mean "
                    + ", ".join(repr(s) for s in suggestions)
                    + "?"
                )
            raise UnknownEntityError(_prefix(where) + message)
        return value

    def validate_data_component(
        self, component: str, *, where: str | None = None
    ) -> str:
        """Validate a data-component key such as ``minecraft:custom_name``."""

        if not isinstance(component, str):
            raise UnknownDataComponentError(
                f"Data component key must be a string, not "
                f"{type(component).__name__}"
            )
        value = component.strip()
        if value not in self.data_component_types:
            suggestions = difflib.get_close_matches(
                value, self.data_component_types, n=3, cutoff=0.6
            )
            message = f"unknown data component {value!r}"
            if suggestions:
                message += (
                    "; did you mean "
                    + ", ".join(repr(s) for s in suggestions)
                    + "?"
                )
            raise UnknownDataComponentError(_prefix(where) + message)
        return value

    def validate_banner_pattern(
        self, pattern: str, *, where: str | None = None
    ) -> str:
        """Validate a data-driven banner-pattern id."""

        if not isinstance(pattern, str):
            raise RegistryError(
                f"Banner pattern id must be a string, not "
                f"{type(pattern).__name__}"
            )
        value = pattern.strip()
        if value not in self.banner_patterns:
            suggestions = difflib.get_close_matches(
                value, self.banner_patterns, n=3, cutoff=0.6
            )
            message = f"unknown banner pattern {value!r}"
            if suggestions:
                message += (
                    "; did you mean "
                    + ", ".join(repr(s) for s in suggestions)
                    + "?"
                )
            raise RegistryError(_prefix(where) + message)
        return value

    def validate_painting_variant(
        self, variant: str, *, where: str | None = None
    ) -> dict[str, int]:
        """Validate a painting variant and return its width/height."""

        if not isinstance(variant, str):
            raise RegistryError(
                f"Painting variant id must be a string, not "
                f"{type(variant).__name__}"
            )
        value = variant.strip()
        entry = self.painting_variants.get(value)
        if entry is None:
            suggestions = difflib.get_close_matches(
                value, self.painting_variants, n=3, cutoff=0.6
            )
            message = f"unknown painting variant {value!r}"
            if suggestions:
                message += (
                    "; did you mean "
                    + ", ".join(repr(s) for s in suggestions)
                    + "?"
                )
            raise RegistryError(_prefix(where) + message)
        return dict(entry)

    def _validate_member(
        self,
        value: str,
        choices: frozenset[str],
        kind: str,
        *,
        where: str | None = None,
    ) -> str:
        if not isinstance(value, str):
            raise RegistryError(
                f"{kind} id must be a string, not {type(value).__name__}"
            )
        cleaned = value.strip()
        if cleaned not in choices:
            suggestions = difflib.get_close_matches(
                cleaned, choices, n=3, cutoff=0.6
            )
            message = f"unknown {kind} {cleaned!r}"
            if suggestions:
                message += (
                    "; did you mean "
                    + ", ".join(repr(s) for s in suggestions)
                    + "?"
                )
            raise RegistryError(_prefix(where) + message)
        return cleaned

    def validate_loot_function_type(
        self, value: str, *, where: str | None = None
    ) -> str:
        return self._validate_member(
            value, self.loot_function_types, "loot function type", where=where
        )

    def validate_loot_condition_type(
        self, value: str, *, where: str | None = None
    ) -> str:
        return self._validate_member(
            value, self.loot_condition_types, "loot condition type", where=where
        )

    def validate_loot_pool_entry_type(
        self, value: str, *, where: str | None = None
    ) -> str:
        return self._validate_member(
            value, self.loot_pool_entry_types, "loot entry type", where=where
        )

    def validate_enchantment(
        self, value: str, *, where: str | None = None
    ) -> str:
        return self._validate_member(
            value, self.enchantments, "enchantment", where=where
        )

    def validate_enchantment_tag(
        self, value: str, *, where: str | None = None
    ) -> str:
        if not isinstance(value, str):
            raise RegistryError(
                f"Enchantment tag id must be a string, not "
                f"{type(value).__name__}"
            )
        cleaned = value.strip()
        if cleaned.startswith("#"):
            cleaned = cleaned[1:]
        return "#" + self._validate_member(
            cleaned, self.enchantment_tags, "enchantment tag", where=where
        )

    def max_stack_size(self, item: str, *, where: str | None = None) -> int:
        """Return the default maximum stack size for an item id."""

        value = self.validate_item(item, where=where)
        maximum = self.item_max_stack_sizes.get(value)
        if maximum is None:
            raise UnknownItemError(
                _prefix(where)
                + f"item {value!r} has no max stack size in the registry"
            )
        return maximum

    def validate_loot_table(
        self, table: str, *, where: str | None = None
    ) -> str:
        """Validate a vanilla loot-table id such as ``minecraft:chests/simple_dungeon``."""

        if not isinstance(table, str):
            raise RegistryError(
                f"Loot table id must be a string, not {type(table).__name__}"
            )
        value = table.strip()
        if not BLOCK_ID_RE.match(value):
            raise RegistryError(_prefix(where) + f"malformed loot table id {value!r}")
        if value not in self.loot_tables:
            suggestions = difflib.get_close_matches(
                value, self.loot_tables, n=3, cutoff=0.6
            )
            message = f"unknown loot table {value!r}"
            if suggestions:
                message += (
                    "; did you mean "
                    + ", ".join(repr(s) for s in suggestions)
                    + "?"
                )
            raise RegistryError(_prefix(where) + message)
        return value


@lru_cache(maxsize=4)
def _load_registry_cached(path_string: str) -> Registry:
    path = Path(path_string)
    if not path.is_file():
        raise RegistryError(
            f"Minecraft {MINECRAFT_VERSION} registry not found: {path}\n"
            "Run: python3 tools/generate_registry.py"
        )
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        raise RegistryError(f"Registry {path} is not valid JSON: {exc}") from exc

    for key in (
        "minecraft_version",
        "data_version",
        "pack_format",
        "blocks",
        "items",
        "entities",
        "data_component_types",
        "banner_patterns",
        "painting_variants",
        "item_max_stack_sizes",
        "loot_tables",
        "bookshelf_books",
        "loot_function_types",
        "loot_condition_types",
        "loot_pool_entry_types",
        "enchantments",
        "enchantment_tags",
    ):
        if key not in data:
            raise RegistryError(f"Registry {path} is missing {key!r}")

    if data["minecraft_version"] != MINECRAFT_VERSION:
        raise RegistryError(
            f"Registry {path} targets Minecraft {data['minecraft_version']}, "
            f"but the tools target {MINECRAFT_VERSION}"
        )
    if int(data["data_version"]) != DATA_VERSION:
        raise RegistryError(
            f"Registry {path} uses data version {data['data_version']}, "
            f"but the tools target {DATA_VERSION}"
        )
    if int(data["pack_format"]) != PACK_FORMAT:
        raise RegistryError(
            f"Registry {path} uses pack format {data['pack_format']}, "
            f"but the tools target {PACK_FORMAT}"
        )
    return Registry(data, path)


def load_registry(path: str | Path | None = None) -> Registry:
    """Load (and cache) the committed registry."""

    return _load_registry_cached(str(Path(path) if path is not None else REGISTRY_PATH))


def validate_block_state(
    block: str, *, where: str | None = None
) -> tuple[str, dict[str, str], dict[str, str]]:
    """Validate a block-state string against the committed registry."""

    return load_registry().validate_block_state(block, where=where)


def validate_block_id_props(
    block_id: str, props: dict[str, str], *, where: str | None = None
) -> dict[str, str]:
    """Validate block id + properties, for computed connection states."""

    return load_registry().validate_block(block_id, props, where=where)


def validate_item(item: str, *, where: str | None = None) -> str:
    """Validate an item id against the committed registry."""

    return load_registry().validate_item(item, where=where)


def validate_entity(entity: str, *, where: str | None = None) -> str:
    """Validate an entity-type id against the committed registry."""

    return load_registry().validate_entity(entity, where=where)


def validate_data_component(component: str, *, where: str | None = None) -> str:
    """Validate a data-component key against the committed registry."""

    return load_registry().validate_data_component(component, where=where)


def validate_banner_pattern(pattern: str, *, where: str | None = None) -> str:
    """Validate a banner-pattern id against the committed registry."""

    return load_registry().validate_banner_pattern(pattern, where=where)


def validate_painting_variant(
    variant: str, *, where: str | None = None
) -> dict[str, int]:
    """Validate a painting variant and return its width/height."""

    return load_registry().validate_painting_variant(variant, where=where)


def max_stack_size(item: str, *, where: str | None = None) -> int:
    """Return the default maximum stack size for an item id."""

    return load_registry().max_stack_size(item, where=where)


def validate_loot_table(table: str, *, where: str | None = None) -> str:
    """Validate a vanilla loot-table id."""

    return load_registry().validate_loot_table(table, where=where)


def validate_loot_function_type(value: str, *, where: str | None = None) -> str:
    return load_registry().validate_loot_function_type(value, where=where)


def validate_loot_condition_type(value: str, *, where: str | None = None) -> str:
    return load_registry().validate_loot_condition_type(value, where=where)


def validate_loot_pool_entry_type(value: str, *, where: str | None = None) -> str:
    return load_registry().validate_loot_pool_entry_type(value, where=where)


def validate_enchantment(value: str, *, where: str | None = None) -> str:
    return load_registry().validate_enchantment(value, where=where)


def validate_enchantment_tag(value: str, *, where: str | None = None) -> str:
    return load_registry().validate_enchantment_tag(value, where=where)
