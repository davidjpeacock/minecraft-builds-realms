"""Declarative Minecraft 26.4 loot tables for container contents.

Loot tables are data-pack resources. This module models the validated subset
the toolkit supports, serialises it to the 26.4 JSON shape, and resolves
``builds:`` references declared in ``loot_tables/*.py``.

The subset is deliberately conservative:

* ``minecraft:chest`` tables with one or more pools;
* fixed or uniform rolls;
* weighted item, empty and nested-table entries;
* ``set_count``, ``set_name``, ``set_components``, ``enchant_randomly`` and
  ``explosion_decay`` modifiers;
* ``random_chance`` and ``survives_explosion`` conditions.

Unsupported 26.4 entry/function/condition types fail with a clear error rather
than being emitted as unchecked JSON.
"""

from __future__ import annotations

import importlib.util
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from tools.items import ItemError, text as text_component, validate_item_components
from tools.registry import (
    RegistryError,
    load_registry,
    validate_enchantment,
    validate_enchantment_tag,
    validate_item,
    validate_loot_condition_type,
    validate_loot_function_type,
    validate_loot_pool_entry_type,
    validate_loot_table,
)

ROOT = Path(__file__).resolve().parents[1]
LOOT_TABLES_DIR = ROOT / "loot_tables"

TABLE_NAME_RE = re.compile(r"^[a-z0-9_.-]+(?:/[a-z0-9_.-]+)*$")
NAMESPACED_ID_RE = re.compile(r"^[a-z0-9_.-]+:[a-z0-9_./-]+$")
SUPPORTED_TABLE_TYPES = ("minecraft:chest",)
SET_NAME_TARGETS = ("item_name", "custom_name")


class LootError(ValueError):
    """A loot table declaration or reference is invalid."""


def _where(where: str | None) -> str:
    return f"{where}: " if where else ""


def _is_int(value) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _check_int(value, *, name: str, minimum: int | None = None) -> int:
    if not _is_int(value):
        raise LootError(f"{name} must be an integer")
    if not -(2**31) <= value < 2**31:
        raise LootError(f"{name} must fit in a signed 32-bit integer")
    if minimum is not None and value < minimum:
        raise LootError(f"{name} must be at least {minimum}")
    return value


def _check_condition(condition, *, where: str) -> None:
    if condition is None:
        return
    if getattr(condition, "kind", None) != "condition":
        raise LootError(f"{where}: condition must be a loot condition object")


def _check_modifier_list(modifiers, *, where: str) -> tuple:
    if not isinstance(modifiers, (list, tuple)):
        raise LootError(f"{where}: modifiers must be a sequence")
    result = []
    for modifier in modifiers:
        if getattr(modifier, "kind", None) != "modifier":
            raise LootError(f"{where}: modifier must be a loot modifier object")
        result.append(modifier)
    return tuple(result)


def _condition_json(condition):
    return None if condition is None else condition.to_json()


def _modifier_list_json(modifiers: Sequence) -> object | None:
    if not modifiers:
        return None
    values = [modifier.to_json() for modifier in modifiers]
    return values[0] if len(values) == 1 else values


@dataclass(frozen=True)
class Uniform:
    """A 26.4 uniform integer provider, used by rolls and set_count."""

    minimum: int
    maximum: int

    def __post_init__(self) -> None:
        _check_int(self.minimum, name="uniform minimum", minimum=0)
        _check_int(self.maximum, name="uniform maximum", minimum=0)
        if self.minimum > self.maximum:
            raise LootError("uniform minimum may not exceed maximum")

    def to_json(self) -> dict:
        return {
            "type": "minecraft:uniform",
            "min": self.minimum,
            "max": self.maximum,
        }


@dataclass(frozen=True)
class Chance:
    """A ``minecraft:random_chance`` condition."""

    kind = "condition"

    chance: float

    def __post_init__(self) -> None:
        if isinstance(self.chance, bool) or not isinstance(
            self.chance, (int, float)
        ):
            raise LootError("random chance must be a number")
        if not 0 <= self.chance <= 1:
            raise LootError("random chance must be from 0 to 1")

    def to_json(self) -> dict:
        validate_loot_condition_type("minecraft:random_chance")
        return {
            "type": "minecraft:random_chance",
            "chance": float(self.chance),
        }


@dataclass(frozen=True)
class SurvivesExplosion:
    """A ``minecraft:survives_explosion`` condition."""

    kind = "condition"

    def to_json(self) -> dict:
        validate_loot_condition_type("minecraft:survives_explosion")
        return {"type": "minecraft:survives_explosion"}


@dataclass(frozen=True)
class SetCount:
    """A ``minecraft:set_count`` loot modifier."""

    kind = "modifier"

    count: int | Uniform
    add: bool = False
    condition: object | None = None

    def __post_init__(self) -> None:
        if isinstance(self.count, Uniform):
            if self.count.minimum < 1:
                raise LootError("set_count uniform minimum must be at least 1")
        else:
            _check_int(self.count, name="set_count count", minimum=1)
        if not isinstance(self.add, bool):
            raise LootError("set_count add must be a boolean")
        _check_condition(self.condition, where="set_count")

    def to_json(self) -> dict:
        validate_loot_function_type("minecraft:set_count")
        data: dict[str, Any] = {
            "type": "minecraft:set_count",
            "count": (
                self.count.to_json()
                if isinstance(self.count, Uniform)
                else self.count
            ),
        }
        if self.add:
            data["add"] = True
        if self.condition is not None:
            data["condition"] = _condition_json(self.condition)
        return data


@dataclass(frozen=True)
class SetName:
    """A ``minecraft:set_name`` loot modifier."""

    kind = "modifier"

    name: str | Mapping
    target: str = "item_name"
    condition: object | None = None

    def __post_init__(self) -> None:
        if self.target not in SET_NAME_TARGETS:
            raise LootError(
                f"set_name target must be one of {', '.join(SET_NAME_TARGETS)}"
            )
        try:
            value = text_component(self.name)
        except ItemError as exc:
            raise LootError(str(exc)) from exc
        object.__setattr__(self, "name", value)
        _check_condition(self.condition, where="set_name")

    def to_json(self) -> dict:
        validate_loot_function_type("minecraft:set_name")
        data: dict[str, Any] = {
            "type": "minecraft:set_name",
            "name": self.name,
            "target": self.target,
        }
        if self.condition is not None:
            data["condition"] = _condition_json(self.condition)
        return data


@dataclass(frozen=True)
class SetComponents:
    """A ``minecraft:set_components`` loot modifier."""

    kind = "modifier"

    components: Mapping
    condition: object | None = None

    def __post_init__(self) -> None:
        try:
            clean = validate_item_components(
                self.components, where="loot set_components"
            )
        except ItemError as exc:
            raise LootError(str(exc)) from exc
        object.__setattr__(self, "components", clean)
        _check_condition(self.condition, where="set_components")

    def to_json(self) -> dict:
        validate_loot_function_type("minecraft:set_components")
        data: dict[str, Any] = {
            "type": "minecraft:set_components",
            "components": self.components,
        }
        if self.condition is not None:
            data["condition"] = _condition_json(self.condition)
        return data


@dataclass(frozen=True)
class EnchantRandomly:
    """A ``minecraft:enchant_randomly`` loot modifier."""

    kind = "modifier"

    options: str | None = None
    condition: object | None = None

    def __post_init__(self) -> None:
        if self.options is not None:
            try:
                if self.options.startswith("#"):
                    value = validate_enchantment_tag(self.options)
                else:
                    value = validate_enchantment(self.options)
            except RegistryError as exc:
                raise LootError(str(exc)) from exc
            object.__setattr__(self, "options", value)
        _check_condition(self.condition, where="enchant_randomly")

    def to_json(self) -> dict:
        validate_loot_function_type("minecraft:enchant_randomly")
        data: dict[str, Any] = {"type": "minecraft:enchant_randomly"}
        if self.options is not None:
            data["options"] = self.options
        if self.condition is not None:
            data["condition"] = _condition_json(self.condition)
        return data


@dataclass(frozen=True)
class ExplosionDecay:
    """A ``minecraft:explosion_decay`` loot modifier."""

    kind = "modifier"

    condition: object | None = None

    def __post_init__(self) -> None:
        _check_condition(self.condition, where="explosion_decay")

    def to_json(self) -> dict:
        validate_loot_function_type("minecraft:explosion_decay")
        data: dict[str, Any] = {"type": "minecraft:explosion_decay"}
        if self.condition is not None:
            data["condition"] = _condition_json(self.condition)
        return data


def _entry_json(
    type_id: str,
    *,
    weight: int,
    quality: int,
    condition,
    modifiers: Sequence,
    extra: Mapping | None = None,
) -> dict:
    validate_loot_pool_entry_type(type_id)
    data: dict[str, Any] = {"type": type_id}
    if extra:
        data.update(extra)
    if weight != 1:
        data["weight"] = weight
    if quality:
        data["quality"] = quality
    if condition is not None:
        data["condition"] = _condition_json(condition)
    modifier = _modifier_list_json(modifiers)
    if modifier is not None:
        data["modifier"] = modifier
    return data


def _entry_count_and_max(item_id: str, modifiers: Sequence) -> tuple[int, int]:
    maximum = load_registry().max_stack_size(item_id)
    for modifier in modifiers:
        if isinstance(modifier, SetComponents) and modifier.condition is None:
            override = modifier.components.get("minecraft:max_stack_size")
            if override is not None:
                maximum = int(getattr(override, "value", override))
    count = 1
    for modifier in modifiers:
        if isinstance(modifier, SetCount):
            value = (
                modifier.count
                if isinstance(modifier.count, int)
                else modifier.count.maximum
            )
            count = count + value if modifier.add else value
    return count, maximum


@dataclass(frozen=True)
class ItemEntry:
    """A weighted item entry."""

    kind = "entry"

    item_id: str
    weight: int = 1
    quality: int = 0
    condition: object | None = None
    modifiers: Sequence[object] = ()

    def __post_init__(self) -> None:
        try:
            item_id = validate_item(self.item_id)
        except RegistryError as exc:
            raise LootError(str(exc)) from exc
        object.__setattr__(self, "item_id", item_id)
        _check_int(self.weight, name="item entry weight", minimum=0)
        _check_int(self.quality, name="item entry quality")
        _check_condition(self.condition, where="item entry")
        object.__setattr__(
            self, "modifiers", _check_modifier_list(self.modifiers, where="item entry")
        )
        count, maximum = _entry_count_and_max(self.item_id, self.modifiers)
        if count > maximum:
            raise LootError(
                f"set_count on {self.item_id!r} can reach {count}, "
                f"above the max stack of {maximum}"
            )

    def to_json(self) -> dict:
        return _entry_json(
            "minecraft:item",
            weight=self.weight,
            quality=self.quality,
            condition=self.condition,
            modifiers=self.modifiers,
            extra={"name": self.item_id},
        )


@dataclass(frozen=True)
class EmptyEntry:
    """A weighted empty entry."""

    kind = "entry"

    weight: int = 1
    condition: object | None = None

    def __post_init__(self) -> None:
        _check_int(self.weight, name="empty entry weight", minimum=0)
        _check_condition(self.condition, where="empty entry")

    def to_json(self) -> dict:
        return _entry_json(
            "minecraft:empty",
            weight=self.weight,
            quality=0,
            condition=self.condition,
            modifiers=(),
        )


@dataclass(frozen=True)
class NestedTableEntry:
    """A weighted reference to another loot table."""

    kind = "entry"

    value: str
    weight: int = 1
    quality: int = 0
    condition: object | None = None
    modifiers: Sequence[object] = ()

    def __post_init__(self) -> None:
        if not isinstance(self.value, str) or not NAMESPACED_ID_RE.match(
            self.value.strip()
        ):
            raise LootError(f"nested loot table id is malformed: {self.value!r}")
        object.__setattr__(self, "value", self.value.strip())
        _check_int(self.weight, name="nested table weight", minimum=0)
        _check_int(self.quality, name="nested table quality")
        _check_condition(self.condition, where="nested table")
        object.__setattr__(
            self,
            "modifiers",
            _check_modifier_list(self.modifiers, where="nested table"),
        )

    def to_json(self) -> dict:
        return _entry_json(
            "minecraft:loot_table",
            weight=self.weight,
            quality=self.quality,
            condition=self.condition,
            modifiers=self.modifiers,
            extra={"value": self.value},
        )


@dataclass(frozen=True)
class Pool:
    """One loot pool."""

    entries: Sequence[object]
    rolls: int | Uniform = 1
    condition: object | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.entries, (list, tuple)) or not self.entries:
            raise LootError("a loot pool needs at least one entry")
        entries = []
        for entry in self.entries:
            if getattr(entry, "kind", None) != "entry":
                raise LootError("pool entries must be loot entry objects")
            entries.append(entry)
        object.__setattr__(self, "entries", tuple(entries))
        if isinstance(self.rolls, Uniform):
            pass
        else:
            _check_int(self.rolls, name="pool rolls", minimum=0)
        _check_condition(self.condition, where="pool")

    def to_json(self) -> dict:
        data: dict[str, Any] = {
            "rolls": (
                self.rolls.to_json()
                if isinstance(self.rolls, Uniform)
                else self.rolls
            ),
            "entries": [entry.to_json() for entry in self.entries],
        }
        if self.condition is not None:
            data["condition"] = _condition_json(self.condition)
        return data


@dataclass(frozen=True)
class LootTable:
    """A declared custom loot table."""

    name: str
    pools: Sequence[Pool]
    table_type: str = "minecraft:chest"
    random_sequence: str | None = None

    def __post_init__(self) -> None:
        if not isinstance(self.name, str) or not TABLE_NAME_RE.match(self.name):
            raise LootError(
                f"loot table name {self.name!r} must be lowercase path segments "
                "using letters, numbers, '_', '-' or '/'"
            )
        if any(part in {".", ".."} for part in self.name.split("/")):
            raise LootError(f"loot table name may not contain '.' or '..' segments")
        if self.table_type not in SUPPORTED_TABLE_TYPES:
            raise LootError(
                f"unsupported loot table type {self.table_type!r}; "
                f"supported: {', '.join(SUPPORTED_TABLE_TYPES)}"
            )
        if not isinstance(self.pools, (list, tuple)) or not self.pools:
            raise LootError("a loot table needs at least one pool")
        pools = []
        for pool in self.pools:
            if not isinstance(pool, Pool):
                raise LootError("loot table pools must be Pool objects")
            pools.append(pool)
        object.__setattr__(self, "pools", tuple(pools))
        if self.random_sequence is not None and not NAMESPACED_ID_RE.match(
            self.random_sequence
        ):
            raise LootError(
                f"random_sequence is not a namespaced id: {self.random_sequence!r}"
            )

    @property
    def id(self) -> str:
        return f"builds:{self.name}"

    def nested_references(self) -> set[str]:
        references: set[str] = set()

        def visit(entry) -> None:
            if isinstance(entry, NestedTableEntry):
                references.add(entry.value)

        for pool in self.pools:
            for entry in pool.entries:
                visit(entry)
        return references

    def to_json(self) -> dict:
        data: dict[str, Any] = {
            "type": self.table_type,
            "pools": [pool.to_json() for pool in self.pools],
        }
        if self.random_sequence is not None:
            data["random_sequence"] = self.random_sequence
        return data

    def to_json_text(self) -> str:
        return json.dumps(self.to_json(), indent=2, sort_keys=True) + "\n"


_REGISTERED: dict[str, LootTable] = {}


def _vanilla_reference(table_id: str, *, where: str | None = None) -> str:
    try:
        return validate_loot_table(table_id, where=where)
    except RegistryError as exc:
        raise LootError(str(exc)) from exc


def validate_table_reference(table_id: str, *, where: str | None = None) -> str:
    """Validate a vanilla or declared ``builds:`` loot-table reference."""

    if not isinstance(table_id, str):
        raise LootError(f"{_where(where)}loot table id must be a string")
    value = table_id.strip()
    if value.startswith("builds:"):
        if value not in _REGISTERED:
            raise LootError(
                f"{_where(where)}unknown custom loot table {value!r}; "
                "declare it in loot_tables/"
            )
        return value
    return _vanilla_reference(value, where=where)


def _check_cycles(tables: Mapping[str, LootTable]) -> None:
    visiting: set[str] = set()
    visited: set[str] = set()
    stack: list[str] = []

    def visit(table_id: str) -> None:
        if table_id in visited:
            return
        if table_id in visiting:
            cycle = " -> ".join(stack + [table_id])
            raise LootError(f"loot table cycle: {cycle}")
        visiting.add(table_id)
        stack.append(table_id)
        for reference in sorted(tables[table_id].nested_references()):
            if reference.startswith("builds:") and reference in tables:
                visit(reference)
        stack.pop()
        visiting.remove(table_id)
        visited.add(table_id)

    for table_id in sorted(tables):
        visit(table_id)


def validate_tables(tables: Sequence[LootTable]) -> list[LootTable]:
    """Validate table ids, nested references and cycles."""

    if not isinstance(tables, (list, tuple)):
        raise LootError("loot tables must be a sequence")
    by_id: dict[str, LootTable] = {}
    for table in tables:
        if not isinstance(table, LootTable):
            raise LootError("loot_tables must export LootTable objects")
        if table.id in by_id:
            raise LootError(f"duplicate loot table id {table.id!r}")
        by_id[table.id] = table
    for table in tables:
        for reference in sorted(table.nested_references()):
            if reference.startswith("builds:"):
                if reference not in by_id:
                    raise LootError(
                        f"{table.id}: unknown nested custom loot table "
                        f"{reference!r}"
                    )
            else:
                _vanilla_reference(reference, where=table.id)
    _check_cycles(by_id)
    return list(tables)


def register_tables(tables: Sequence[LootTable]) -> None:
    """Validate and register declared tables for container references."""

    global _REGISTERED
    validated = validate_tables(tables)
    _REGISTERED = {table.id: table for table in validated}


def registered_tables() -> dict[str, LootTable]:
    return dict(_REGISTERED)


def clear_tables() -> None:
    _REGISTERED.clear()


def load_tables(directory: str | Path | None = None) -> list[LootTable]:
    """Load ``loot_tables/*.py`` modules and return their declared tables."""

    base = Path(directory) if directory is not None else LOOT_TABLES_DIR
    if not base.is_dir():
        return []
    tables: list[LootTable] = []
    paths = sorted(
        path for path in base.glob("*.py") if not path.name.startswith("_")
    )
    for path in paths:
        spec = importlib.util.spec_from_file_location(
            f"_loot_table_{path.stem}", path
        )
        if spec is None or spec.loader is None:
            raise LootError(f"could not load loot table module {path}")
        module = importlib.util.module_from_spec(spec)
        try:
            spec.loader.exec_module(module)
        except Exception as exc:
            raise LootError(f"{path.name}: {exc}") from exc
        declared = getattr(module, "TABLES", None)
        if declared is None:
            raise LootError(f"{path.name}: missing a TABLES sequence")
        if isinstance(declared, LootTable):
            declared = (declared,)
        if not isinstance(declared, (list, tuple)):
            raise LootError(f"{path.name}: TABLES must be a sequence")
        for table in declared:
            if not isinstance(table, LootTable):
                raise LootError(f"{path.name}: TABLES must contain LootTable objects")
            tables.append(table)
    return validate_tables(tables)


def load_and_register(directory: str | Path | None = None) -> list[LootTable]:
    tables = load_tables(directory)
    register_tables(tables)
    return tables


__all__ = [
    "Chance",
    "EmptyEntry",
    "EnchantRandomly",
    "ExplosionDecay",
    "ItemEntry",
    "LootError",
    "LootTable",
    "NestedTableEntry",
    "Pool",
    "SetComponents",
    "SetCount",
    "SetName",
    "SurvivesExplosion",
    "Uniform",
    "clear_tables",
    "load_and_register",
    "load_tables",
    "register_tables",
    "registered_tables",
    "validate_table_reference",
    "validate_tables",
]
