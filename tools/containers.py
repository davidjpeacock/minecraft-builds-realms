"""Minecraft 26.4 container block-entity helpers.

Containers store their inventory as an ``Items`` list of item stacks. Each
entry carries an unsigned-byte ``Slot`` plus the normal 26.4 stack fields
(``id``, ``count`` and ``components``). Chest-like containers may instead
carry a ``LootTable`` and optional ``LootTableSeed``; the game ignores
``Items`` when a loot table is present, so the helpers reject that combination.

The module is data-driven: container families are identified from the committed
block registry, and item limits come from the generated item defaults. Recipes
never need to know which blocks the First Keep uses.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache

from tools.items import (
    ItemError,
    item as make_item,
    validate_item_stack,
)
from tools.loot import validate_table_reference
from tools.nbt import Byte, Long
from tools.registry import load_registry, parse_block_state, validate_item

SHELF_SUFFIX = "_shelf"
SHULKER_SUFFIX = "_shulker_box"
COPPER_CHEST_SUFFIX = "_copper_chest"


class ContainerError(ValueError):
    """A container block, contents or loot-table value is invalid."""


def _where(where: str | None) -> str:
    return f"{where}: " if where else ""


@dataclass(frozen=True)
class ContainerSpec:
    """The storage rules for one family of container blocks."""

    block_entity: str
    slots: int
    loot_table: bool = False
    max_stack_size: int | None = None
    allowed_items: frozenset[str] | None = None
    occupied_state: bool = False
    align_items_to_bottom: bool = False
    last_interacted_slot: bool = False
    single_item: bool = False
    double_chest: bool = False
    bottle_state: bool = False


def _chiseled_bookshelf_spec() -> ContainerSpec:
    return ContainerSpec(
        block_entity="minecraft:chiseled_bookshelf",
        slots=6,
        max_stack_size=1,
        allowed_items=frozenset(load_registry().bookshelf_books),
        occupied_state=True,
        last_interacted_slot=True,
    )


@lru_cache(maxsize=1)
def container_specs() -> dict[str, ContainerSpec]:
    """Return the supported container blocks, keyed by block id."""

    registry = load_registry()
    specs: dict[str, ContainerSpec] = {}
    for block_id in registry.blocks:
        if block_id == "minecraft:barrel":
            specs[block_id] = ContainerSpec(
                block_entity="minecraft:barrel",
                slots=27,
                loot_table=True,
            )
        elif block_id == "minecraft:chiseled_bookshelf":
            specs[block_id] = _chiseled_bookshelf_spec()
        elif (
            block_id in {"minecraft:chest", "minecraft:copper_chest"}
            or block_id.endswith(COPPER_CHEST_SUFFIX)
        ):
            specs[block_id] = ContainerSpec(
                block_entity="minecraft:chest",
                slots=27,
                loot_table=True,
                double_chest=True,
            )
        elif block_id == "minecraft:trapped_chest":
            specs[block_id] = ContainerSpec(
                block_entity="minecraft:trapped_chest",
                slots=27,
                loot_table=True,
                double_chest=True,
            )
        elif block_id == "minecraft:shulker_box" or block_id.endswith(
            SHULKER_SUFFIX
        ):
            specs[block_id] = ContainerSpec(
                block_entity="minecraft:shulker_box",
                slots=27,
                loot_table=True,
            )
        elif block_id == "minecraft:dispenser":
            specs[block_id] = ContainerSpec(
                block_entity="minecraft:dispenser",
                slots=9,
                loot_table=True,
            )
        elif block_id == "minecraft:dropper":
            specs[block_id] = ContainerSpec(
                block_entity="minecraft:dropper",
                slots=9,
                loot_table=True,
            )
        elif block_id == "minecraft:hopper":
            specs[block_id] = ContainerSpec(
                block_entity="minecraft:hopper",
                slots=5,
                loot_table=True,
            )
        elif block_id in {
            "minecraft:furnace",
            "minecraft:blast_furnace",
            "minecraft:smoker",
        }:
            specs[block_id] = ContainerSpec(
                block_entity=block_id,
                slots=3,
            )
        elif block_id == "minecraft:brewing_stand":
            specs[block_id] = ContainerSpec(
                block_entity="minecraft:brewing_stand",
                slots=5,
                bottle_state=True,
            )
        elif block_id == "minecraft:crafter":
            specs[block_id] = ContainerSpec(
                block_entity="minecraft:crafter",
                slots=9,
                loot_table=True,
            )
        elif block_id == "minecraft:decorated_pot":
            specs[block_id] = ContainerSpec(
                block_entity="minecraft:decorated_pot",
                slots=1,
                loot_table=True,
                single_item=True,
            )
        elif block_id.endswith(SHELF_SUFFIX):
            specs[block_id] = ContainerSpec(
                block_entity="minecraft:shelf",
                slots=3,
                align_items_to_bottom=True,
            )
    return specs


def spec_for_block(block_id: str) -> ContainerSpec | None:
    """Return the container spec for a block id, or ``None`` if it is not one."""

    return container_specs().get(block_id)


def container_block_ids() -> frozenset[str]:
    """Return every block id that can carry a supported container inventory."""

    return frozenset(container_specs())


def _format_state(block_id: str, props: Mapping[str, str]) -> str:
    if not props:
        return block_id
    values = ",".join(f"{key}={props[key]}" for key in sorted(props))
    return f"{block_id}[{values}]"


def _slot_contents(
    spec: ContainerSpec,
    contents: Mapping[int, Mapping],
    *,
    where: str,
) -> list[dict]:
    items: list[dict] = []
    for slot, stack in sorted(contents.items()):
        if isinstance(slot, bool) or not isinstance(slot, int):
            raise ContainerError(f"{where}: slot keys must be integers")
        if not 0 <= slot < spec.slots:
            raise ContainerError(
                f"{where}: slot {slot} is outside 0..{spec.slots - 1}"
            )
        if not isinstance(stack, Mapping):
            raise ContainerError(f"{where}: slot {slot} must contain an item stack")
        if "Slot" in stack:
            raise ContainerError(
                f"{where}: slot {slot} item stack must not include Slot; "
                "use the contents mapping key"
            )
        try:
            validated = validate_item_stack(
                stack,
                where=f"{where} slot {slot}",
                max_count=spec.max_stack_size,
            )
        except ItemError as exc:
            raise ContainerError(str(exc)) from exc
        item_id = validated["id"]
        if spec.allowed_items is not None and item_id not in spec.allowed_items:
            allowed = ", ".join(sorted(spec.allowed_items))
            raise ContainerError(
                f"{where}: slot {slot} item {item_id!r} is not allowed; "
                f"allowed: {allowed}"
            )
        entry = {"Slot": Byte(slot)}
        entry.update(validated)
        items.append(entry)
    return items


def build_container(
    block: str,
    *,
    contents: Mapping[int, Mapping] | None = None,
    loot_table: str | None = None,
    loot_seed: int | None = None,
    align_items_to_bottom: bool | None = None,
    last_interacted_slot: int | None = None,
    where: str | None = None,
) -> tuple[str, dict | None]:
    """Return a container block state and its block-entity NBT.

    ``contents`` maps slot numbers to item stacks from :func:`tools.items.item`.
    ``loot_table`` accepts a vanilla or declared ``builds:`` loot-table id.
    Loot tables and item contents are mutually exclusive. The returned block
    state has chiselled bookshelf occupied properties synchronised with the
    contents.
    """

    block_id, props = parse_block_state(block)
    spec = spec_for_block(block_id)
    if spec is None:
        raise ContainerError(f"{_where(where)}unknown container block {block_id!r}")

    if contents is not None and not isinstance(contents, Mapping):
        raise ContainerError(f"{_where(where)}contents must be a mapping")
    item_contents = dict(contents or {})
    if loot_table is not None and item_contents:
        raise ContainerError(
            f"{_where(where)}use either contents or a loot table, not both"
        )
    if loot_table is not None and not spec.loot_table:
        raise ContainerError(
            f"{_where(where)}{block_id!r} does not support loot tables"
        )
    if loot_seed is not None and loot_table is None:
        raise ContainerError(f"{_where(where)}loot_seed requires loot_table")
    if align_items_to_bottom is not None and not spec.align_items_to_bottom:
        raise ContainerError(
            f"{_where(where)}align_items_to_bottom is only valid for shelves"
        )
    if last_interacted_slot is not None and not spec.last_interacted_slot:
        raise ContainerError(
            f"{_where(where)}last_interacted_slot is only valid for "
            "chiselled bookshelves"
        )
    if align_items_to_bottom is not None and not isinstance(
        align_items_to_bottom, bool
    ):
        raise ContainerError(
            f"{_where(where)}align_items_to_bottom must be a boolean"
        )
    if last_interacted_slot is not None:
        if (
            isinstance(last_interacted_slot, bool)
            or not isinstance(last_interacted_slot, int)
            or not -1 <= last_interacted_slot < spec.slots
        ):
            raise ContainerError(
                f"{_where(where)}last_interacted_slot must be from -1 to "
                f"{spec.slots - 1}"
            )

    items: list[dict] = []
    single_stack: dict | None = None
    if item_contents:
        if spec.single_item:
            if len(item_contents) != 1 or 0 not in item_contents:
                raise ContainerError(
                    f"{_where(where)}{block_id!r} holds one item in slot 0"
                )
            stack = item_contents[0]
            if not isinstance(stack, Mapping):
                raise ContainerError(
                    f"{_where(where)}slot 0 must contain an item stack"
                )
            if "Slot" in stack:
                raise ContainerError(
                    f"{_where(where)}single-item stacks must not include Slot"
                )
            try:
                single_stack = validate_item_stack(
                    stack,
                    where=f"{where or 'container'} slot 0",
                    max_count=spec.max_stack_size,
                )
            except ItemError as exc:
                raise ContainerError(str(exc)) from exc
        else:
            items = _slot_contents(spec, item_contents, where=where or "container")

    nbt: dict = {}
    if loot_table is not None:
        try:
            loot_table = validate_table_reference(loot_table, where=where)
        except ValueError as exc:
            raise ContainerError(str(exc)) from exc
        nbt["LootTable"] = loot_table
        if loot_seed is not None:
            if isinstance(loot_seed, bool) or not isinstance(loot_seed, int):
                raise ContainerError(f"{_where(where)}loot_seed must be an integer")
            if not -(2**63) <= loot_seed < 2**63:
                raise ContainerError(
                    f"{_where(where)}loot_seed must fit in a signed 64-bit integer"
                )
            if loot_seed:
                nbt["LootTableSeed"] = Long(loot_seed)
    if single_stack is not None:
        nbt["item"] = single_stack
    elif items:
        nbt["Items"] = items
    if align_items_to_bottom:
        nbt["align_items_to_bottom"] = True
    if last_interacted_slot is not None and last_interacted_slot >= 0:
        nbt["last_interacted_slot"] = last_interacted_slot

    if spec.occupied_state:
        for slot in range(spec.slots):
            props[f"slot_{slot}_occupied"] = (
                "true" if slot in item_contents else "false"
            )
    if spec.bottle_state:
        for slot in range(3):
            props[f"has_bottle_{slot}"] = (
                "true" if slot in item_contents else "false"
            )
    if nbt:
        nbt = {"id": spec.block_entity, **nbt}
    else:
        nbt = None
    return _format_state(block_id, props), nbt


def _is_shulker_item(item_id: str) -> bool:
    return item_id == "minecraft:shulker_box" or item_id.endswith(SHULKER_SUFFIX)


def item_contents(
    contents: Mapping[int, Mapping],
    *,
    slots: int = 27,
    where: str | None = None,
) -> list[dict]:
    """Build a ``minecraft:container`` component list.

    The component uses ``{slot, item}`` entries, not the block-entity
    ``{Slot, id, count, components}`` shape. Slots default to a shulker box's
    27 slots.
    """

    if not isinstance(contents, Mapping):
        raise ContainerError(f"{_where(where)}contents must be a mapping")
    if isinstance(slots, bool) or not isinstance(slots, int) or not 1 <= slots <= 256:
        raise ContainerError(f"{_where(where)}slots must be from 1 to 256")
    result: list[dict] = []
    for slot, stack in sorted(contents.items()):
        if isinstance(slot, bool) or not isinstance(slot, int):
            raise ContainerError(f"{_where(where)}slot keys must be integers")
        if not 0 <= slot < slots:
            raise ContainerError(
                f"{_where(where)}slot {slot} is outside 0..{slots - 1}"
            )
        if not isinstance(stack, Mapping):
            raise ContainerError(f"{_where(where)}slot {slot} must contain an item stack")
        if "Slot" in stack:
            raise ContainerError(
                f"{_where(where)}component item stacks must not include Slot"
            )
        try:
            validated = validate_item_stack(
                stack, where=f"{where or 'container item'} slot {slot}"
            )
        except ItemError as exc:
            raise ContainerError(str(exc)) from exc
        result.append({"slot": slot, "item": validated})
    return result


def item_loot(
    loot_table: str,
    *,
    seed: int | None = None,
    where: str | None = None,
) -> dict:
    """Build a ``minecraft:container_loot`` component."""

    try:
        table = validate_table_reference(loot_table, where=where)
    except ValueError as exc:
        raise ContainerError(str(exc)) from exc
    data: dict = {"loot_table": table}
    if seed is not None:
        if isinstance(seed, bool) or not isinstance(seed, int):
            raise ContainerError(f"{_where(where)}seed must be an integer")
        if not -(2**63) <= seed < 2**63:
            raise ContainerError(
                f"{_where(where)}seed must fit in a signed 64-bit integer"
            )
        if seed:
            data["seed"] = Long(seed)
    return data


def container_item(
    item_id: str,
    *,
    contents: Mapping[int, Mapping] | None = None,
    loot_table: str | None = None,
    seed: int | None = None,
    where: str | None = None,
) -> dict:
    """Build a shulker-box item stack with container contents or loot."""

    try:
        item_id = validate_item(item_id, where=where)
    except ValueError as exc:
        raise ContainerError(str(exc)) from exc
    if not _is_shulker_item(item_id):
        raise ContainerError(
            f"{_where(where)}{item_id!r} is not a shulker-box item"
        )
    if contents is not None and loot_table is not None:
        raise ContainerError(
            f"{_where(where)}use either contents or a loot table, not both"
        )
    if contents is None and loot_table is None:
        raise ContainerError(
            f"{_where(where)}container_item needs contents or a loot table"
        )
    if seed is not None and loot_table is None:
        raise ContainerError(f"{_where(where)}seed requires a loot table")
    components: dict = {}
    if contents is not None:
        components["minecraft:container"] = item_contents(
            contents, where=where
        )
    else:
        components["minecraft:container_loot"] = item_loot(
            loot_table, seed=seed, where=where
        )
    return make_item(item_id, components=components)


def item_stack_reference_errors(
    stack, *, where: str | None = None
) -> list[str]:
    """Return errors for loot-table references inside item components."""

    if not isinstance(stack, Mapping):
        return []
    components = stack.get("components")
    if not isinstance(components, Mapping):
        return []
    errors: list[str] = []
    loot = components.get("minecraft:container_loot")
    if isinstance(loot, Mapping):
        table = loot.get("loot_table")
        if not isinstance(table, str):
            errors.append(f"{_where(where)}container_loot needs a string loot_table")
        else:
            try:
                validate_table_reference(table, where=where)
            except ValueError as exc:
                errors.append(str(exc))
    contents = components.get("minecraft:container")
    if isinstance(contents, (list, tuple)):
        for index, entry in enumerate(contents):
            if not isinstance(entry, Mapping):
                continue
            nested = entry.get("item")
            errors.extend(
                item_stack_reference_errors(
                    nested, where=f"{where or 'container item'} entry {index + 1}"
                )
            )
    return errors


FACING_VECTORS = {
    "north": (0, -1),
    "east": (1, 0),
    "south": (0, 1),
    "west": (-1, 0),
}
CLOCKWISE = {
    "north": "east",
    "east": "south",
    "south": "west",
    "west": "north",
}
DOUBLE_CHEST_SLOTS = 54


def build_double_chest(
    block: str,
    left_pos: tuple[int, int, int],
    facing: str,
    *,
    contents: Mapping[int, Mapping] | None = None,
    loot_table: str | None = None,
    loot_seed: int | None = None,
    where: str | None = None,
) -> tuple[
    tuple[tuple[int, int, int], str, dict | None],
    tuple[tuple[int, int, int], str, dict | None],
]:
    """Return both halves of a double chest.

    ``left_pos`` is the half with ``type=left``. The right half is clockwise
    from it when looking at the chest's facing direction. Logical slots 0-26
    are the right half (Minecraft's combined-chest first container); slots
    27-53 are the left half. A loot table is written to the right half only.
    """

    if facing not in FACING_VECTORS:
        raise ContainerError(f"{_where(where)}unknown facing {facing!r}")
    if not isinstance(left_pos, (list, tuple)) or len(left_pos) != 3:
        raise ContainerError(f"{_where(where)}left position must be three integers")
    if not all(
        isinstance(value, int) and not isinstance(value, bool)
        for value in left_pos
    ):
        raise ContainerError(f"{_where(where)}left position must be three integers")
    left = tuple(left_pos)
    dx, dz = FACING_VECTORS[CLOCKWISE[facing]]
    right = (left[0] + dx, left[1], left[2] + dz)

    block_id, props = parse_block_state(block)
    spec = spec_for_block(block_id)
    if spec is None or not spec.double_chest:
        raise ContainerError(
            f"{_where(where)}{block_id!r} is not a double-chest block"
        )
    if contents is not None and not isinstance(contents, Mapping):
        raise ContainerError(f"{_where(where)}contents must be a mapping")
    contents = dict(contents or {})
    right_contents: dict[int, Mapping] = {}
    left_contents: dict[int, Mapping] = {}
    for slot, stack in contents.items():
        if isinstance(slot, bool) or not isinstance(slot, int):
            raise ContainerError(f"{_where(where)}slot keys must be integers")
        if not 0 <= slot < DOUBLE_CHEST_SLOTS:
            raise ContainerError(
                f"{_where(where)}slot {slot} is outside 0..{DOUBLE_CHEST_SLOTS - 1}"
            )
        if slot < 27:
            right_contents[slot] = stack
        else:
            left_contents[slot - 27] = stack
    if loot_table is not None and contents:
        raise ContainerError(
            f"{_where(where)}use either contents or a loot table, not both"
        )

    left_props = dict(props)
    left_props["facing"] = facing
    left_props["type"] = "left"
    right_props = dict(props)
    right_props["facing"] = facing
    right_props["type"] = "right"
    left_block = _format_state(block_id, left_props)
    right_block = _format_state(block_id, right_props)
    left_state, left_nbt = build_container(
        left_block,
        contents=left_contents,
        where=f"{where or 'double chest'} left half",
    )
    right_state, right_nbt = build_container(
        right_block,
        contents=right_contents,
        loot_table=loot_table,
        loot_seed=loot_seed,
        where=f"{where or 'double chest'} right half",
    )
    return (
        (left, left_state, left_nbt),
        (right, right_state, right_nbt),
    )


__all__ = [
    "ContainerError",
    "ContainerSpec",
    "DOUBLE_CHEST_SLOTS",
    "build_container",
    "build_double_chest",
    "container_block_ids",
    "container_item",
    "container_specs",
    "item_contents",
    "item_loot",
    "item_stack_reference_errors",
    "spec_for_block",
]
