"""Minecraft 26.4 item-stack, text-component and book helpers.

These builders are deliberately small and data-driven. They validate item ids
and data-component keys against the committed registry, then return ordinary
NBT compounds that ``Build.set``, ``Build.entity`` and the Builder helpers can
embed.

Version note: 26.4 stores text components as NBT compounds (``{"text": "..."}``)
and item stacks as ``{"id": ..., "count": ..., "components": {...}}``. Older
tutorials that use JSON strings or ``Name``/``Count``/``tag`` do not apply.
"""

from __future__ import annotations

import copy
from collections.abc import Mapping, Sequence

from tools.nbt import NBTError, validate_nbt
from tools.registry import (
    BLOCK_ID_RE,
    UnknownDataComponentError,
    UnknownItemError,
    load_registry,
    validate_banner_pattern,
    validate_data_component,
    validate_enchantment,
    validate_item,
)

RARITIES = ("common", "uncommon", "rare", "epic")

DYE_COLORS = (
    "white",
    "orange",
    "magenta",
    "light_blue",
    "yellow",
    "lime",
    "pink",
    "gray",
    "light_gray",
    "cyan",
    "purple",
    "blue",
    "brown",
    "green",
    "red",
    "black",
)

EQUIPMENT_SLOTS = (
    "head",
    "chest",
    "legs",
    "feet",
    "body",
    "mainhand",
    "offhand",
)


class ItemError(ValueError):
    """An item stack, text component or book value is invalid."""


def _where(where: str | None) -> str:
    return f"{where}: " if where else ""


def _as_text(value, *, where: str | None = None) -> dict:
    if isinstance(value, str):
        return {"text": value}
    if isinstance(value, Mapping):
        result = copy.deepcopy(dict(value))
        try:
            validate_nbt(result, where=where)
        except NBTError as exc:
            raise ItemError(str(exc)) from exc
        if not result:
            raise ItemError(f"{_where(where)}text component may not be empty")
        return result
    raise ItemError(
        f"{_where(where)}text must be a string or an NBT compound, "
        f"not {type(value).__name__}"
    )


def text(value) -> dict:
    """Build a text component. Plain strings become ``{"text": value}``."""

    return _as_text(value, where="text")


def _stack_count(value, maximum: int = 99) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ItemError("item count must be an integer")
    if not 1 <= value <= maximum:
        raise ItemError(f"item count must be from 1 to {maximum}")
    return value


def _effective_max_stack_size(item_id: str, components: Mapping | None = None) -> int:
    maximum = load_registry().max_stack_size(item_id)
    if components:
        override = components.get("minecraft:max_stack_size")
        if override is not None:
            inner = getattr(override, "value", override)
            if isinstance(inner, bool) or not isinstance(inner, int):
                raise ItemError("item max_stack_size component must be an integer")
            maximum = inner
    return maximum


def _validate_text_value(value, *, where: str, list_allowed: bool = False) -> None:
    if isinstance(value, str):
        return
    if isinstance(value, Mapping):
        validate_nbt(value, where=where)
        if not value:
            raise ItemError(f"{where} may not be an empty compound")
        return
    if list_allowed and isinstance(value, (list, tuple)):
        for index, item_value in enumerate(value):
            if not isinstance(item_value, (str, Mapping)):
                raise ItemError(
                    f"{where}[{index}] must be a text component"
                )
            _validate_text_value(item_value, where=f"{where}[{index}]")
        return
    raise ItemError(f"{where} must be a text component")


def _validate_book_content(value, *, where: str) -> None:
    if not isinstance(value, Mapping):
        raise ItemError(f"{where} must be a compound")
    title = value.get("title")
    if not isinstance(title, str) and not isinstance(title, Mapping):
        raise ItemError(f"{where}.title must be a string or compound")
    author = value.get("author")
    if not isinstance(author, str) or not author:
        raise ItemError(f"{where}.author must be a non-empty string")
    pages = value.get("pages", [])
    if not isinstance(pages, (list, tuple)):
        raise ItemError(f"{where}.pages must be a list")
    for index, page in enumerate(pages):
        _validate_text_value(page, where=f"{where}.pages[{index}]")
    generation = value.get("generation", 0)
    if isinstance(generation, bool) or not isinstance(generation, int):
        raise ItemError(f"{where}.generation must be an integer")
    if not 0 <= generation <= 3:
        raise ItemError(f"{where}.generation must be from 0 to 3")
    resolved = value.get("resolved", True)
    if not isinstance(resolved, bool):
        raise ItemError(f"{where}.resolved must be a boolean")


def _validate_writable_book_content(value, *, where: str) -> None:
    if not isinstance(value, Mapping):
        raise ItemError(f"{where} must be a compound")
    pages = value.get("pages", [])
    if not isinstance(pages, (list, tuple)):
        raise ItemError(f"{where}.pages must be a list")
    for index, page in enumerate(pages):
        if isinstance(page, str):
            continue
        if isinstance(page, Mapping):
            raw = page.get("raw")
            if not isinstance(raw, str):
                raise ItemError(f"{where}.pages[{index}].raw must be a string")
            continue
        raise ItemError(f"{where}.pages[{index}] must be a string or filterable string")


def _validate_enchantments(value, *, where: str) -> None:
    if not isinstance(value, Mapping):
        raise ItemError(f"{where} must be a compound")
    for enchantment, level in value.items():
        try:
            validate_enchantment(enchantment, where=where)
        except ValueError as exc:
            raise ItemError(str(exc)) from exc
        if isinstance(level, bool) or not isinstance(level, int):
            raise ItemError(f"{where}[{enchantment!r}] must be an integer")
        if not 1 <= level <= 255:
            raise ItemError(f"{where}[{enchantment!r}] must be from 1 to 255")


def _validate_container_component(
    value, *, where: str, item_id: str | None = None
) -> None:
    if not isinstance(value, (list, tuple)):
        raise ItemError(f"{where} must be a list")
    limit = 27 if item_id is not None and (
        item_id == "minecraft:shulker_box" or item_id.endswith("_shulker_box")
    ) else 256
    if len(value) > limit:
        raise ItemError(f"{where} may contain at most {limit} entries")
    slots: set[int] = set()
    for index, entry in enumerate(value):
        if not isinstance(entry, Mapping):
            raise ItemError(f"{where}[{index}] must be a compound")
        slot = entry.get("slot")
        if isinstance(slot, bool) or not isinstance(slot, int):
            raise ItemError(f"{where}[{index}].slot must be an integer")
        if not 0 <= slot < limit:
            raise ItemError(f"{where}[{index}].slot must be from 0 to {limit - 1}")
        if slot in slots:
            raise ItemError(f"{where} has duplicate slot {slot}")
        slots.add(slot)
        nested = entry.get("item")
        if not isinstance(nested, Mapping):
            raise ItemError(f"{where}[{index}].item must be a compound")
        if "Slot" in nested:
            raise ItemError(
                f"{where}[{index}].item must not include a block-entity Slot"
            )
        try:
            validate_item_stack(nested, where=f"{where}[{index}].item")
        except ItemError as exc:
            raise ItemError(str(exc)) from exc


def _validate_container_loot_component(value, *, where: str) -> None:
    if not isinstance(value, Mapping):
        raise ItemError(f"{where} must be a compound")
    table = value.get("loot_table")
    if not isinstance(table, str) or not BLOCK_ID_RE.match(table):
        raise ItemError(f"{where}.loot_table must be a namespaced loot-table id")
    seed = value.get("seed")
    if seed is not None:
        inner = getattr(seed, "value", seed)
        if (
            isinstance(inner, bool)
            or not isinstance(inner, int)
            or not -(2**63) <= inner < 2**63
        ):
            raise ItemError(f"{where}.seed must be a signed 64-bit integer")


def _validate_item_component_value(
    key: str, value, *, where: str, item_id: str | None = None
) -> None:
    if key in {"minecraft:custom_name", "minecraft:item_name"}:
        _validate_text_value(value, where=where)
        return
    if key == "minecraft:lore":
        _validate_text_value(value, where=where, list_allowed=True)
        return
    if key == "minecraft:written_book_content":
        _validate_book_content(value, where=where)
        return
    if key == "minecraft:writable_book_content":
        _validate_writable_book_content(value, where=where)
        return
    if key in {"minecraft:enchantments", "minecraft:stored_enchantments"}:
        _validate_enchantments(value, where=where)
        return
    if key == "minecraft:banner_patterns":
        if not isinstance(value, (list, tuple)):
            raise ItemError(f"{where} must be a list")
        for index, entry in enumerate(value):
            if not isinstance(entry, Mapping):
                raise ItemError(f"{where}[{index}] must be a compound")
            pattern = entry.get("pattern")
            color = entry.get("color")
            try:
                if isinstance(pattern, str):
                    validate_banner_pattern(pattern, where=where)
                else:
                    raise ValueError(f"invalid banner pattern {pattern!r}")
            except ValueError as exc:
                raise ItemError(str(exc)) from exc
            if color not in DYE_COLORS:
                raise ItemError(f"{where}[{index}] has unknown color {color!r}")
        return
    if key == "minecraft:map_id":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ItemError(f"{where} must be an integer")
        return
    if key == "minecraft:dyed_color":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ItemError(f"{where} must be an RGB integer")
        if not 0 <= value <= 0xFFFFFF:
            raise ItemError(f"{where} must be from 0 to 16777215")
        return
    if key == "minecraft:base_color":
        if value not in DYE_COLORS:
            raise ItemError(f"{where} must be a dye colour")
        return
    if key == "minecraft:rarity":
        if value not in RARITIES:
            raise ItemError(f"{where} must be one of {', '.join(RARITIES)}")
        return
    if key == "minecraft:enchantment_glint_override":
        if not isinstance(value, bool):
            raise ItemError(f"{where} must be a boolean")
        return
    if key == "minecraft:max_stack_size":
        if isinstance(value, bool) or not isinstance(value, int):
            raise ItemError(f"{where} must be an integer")
        if not 1 <= value <= 99:
            raise ItemError(f"{where} must be from 1 to 99")
        return
    if key == "minecraft:container":
        _validate_container_component(value, where=where, item_id=item_id)
        return
    if key == "minecraft:container_loot":
        _validate_container_loot_component(value, where=where)
        return
    if key == "minecraft:pot_decorations":
        if not isinstance(value, (list, tuple)):
            raise ItemError(f"{where} must be a list of item ids")
        for item_id in value:
            try:
                validate_item(item_id, where=where)
            except UnknownItemError as exc:
                raise ItemError(str(exc)) from exc
        return
    # Components without a schema here are still validated as NBT. The key
    # itself is checked separately against the registry.


def validate_item_components(
    components: Mapping,
    *,
    where: str | None = None,
    item_id: str | None = None,
) -> dict:
    """Validate a 26.4 item-component map and return a defensive copy."""

    if not isinstance(components, Mapping):
        raise ItemError(f"{_where(where)}item components must be a mapping")
    clean: dict = {}
    for key, value in components.items():
        if not isinstance(key, str):
            raise ItemError(f"{_where(where)}item component keys must be strings")
        try:
            validate_data_component(key, where=where or "item component")
        except UnknownDataComponentError as exc:
            raise ItemError(str(exc)) from exc
        component_where = (
            f"{where}.components[{key}]" if where else f"components[{key}]"
        )
        try:
            validate_nbt(value, where=component_where)
            _validate_item_component_value(
                key, value, where=component_where, item_id=item_id
            )
        except (NBTError, ItemError) as exc:
            raise ItemError(str(exc)) from exc
        clean[key] = copy.deepcopy(value)
    return clean


def item(
    item_id: str,
    *,
    count: int = 1,
    components: Mapping | None = None,
) -> dict:
    """Build an item stack with registry-validated id and component keys."""

    try:
        item_id = validate_item(item_id, where="item")
    except UnknownItemError as exc:
        raise ItemError(str(exc)) from exc
    if isinstance(count, bool) or not isinstance(count, int):
        raise ItemError("item count must be an integer")
    clean = (
        {}
        if components is None
        else validate_item_components(components, where="item", item_id=item_id)
    )
    maximum = _effective_max_stack_size(item_id, clean)
    result: dict = {"id": item_id, "count": _stack_count(count, maximum)}
    if clean:
        result["components"] = clean
    return result


def equipment(slots: Mapping[str, dict | None]) -> dict:
    """Build an entity ``equipment`` compound from slot -> item stack.

    ``None`` entries are omitted. Valid slots are ``head``, ``chest``,
    ``legs``, ``feet``, ``body``, ``mainhand`` and ``offhand``.
    """

    if not isinstance(slots, Mapping):
        raise ItemError("equipment must be a mapping of slot to item stack")
    result: dict = {}
    for slot, stack in slots.items():
        if slot not in EQUIPMENT_SLOTS:
            raise ItemError(
                f"unknown equipment slot {slot!r}; allowed: "
                + ", ".join(EQUIPMENT_SLOTS)
            )
        if stack is None:
            continue
        result[slot] = validate_item_stack(stack, where=f"equipment slot {slot!r}")
    return result


def written_book(
    title: str,
    author: str,
    pages: Sequence,
    *,
    generation: int = 0,
    resolved: bool = True,
) -> dict:
    """Build a written-book item stack with readable 26.4 content."""

    if not isinstance(title, str) or not title.strip():
        raise ItemError("book title must be a non-empty string")
    if not isinstance(author, str) or not author.strip():
        raise ItemError("book author must be a non-empty string")
    if not isinstance(generation, int) or isinstance(generation, bool):
        raise ItemError("book generation must be an integer")
    if not 0 <= generation <= 3:
        raise ItemError("book generation must be from 0 to 3")
    if not isinstance(pages, Sequence) or isinstance(pages, (str, bytes)):
        raise ItemError("book pages must be a sequence of text components")
    page_values = [
        _as_text(page, where=f"book page {index + 1}")
        for index, page in enumerate(pages)
    ]
    content = {
        "title": {"raw": title},
        "author": author,
        "pages": page_values,
        "generation": generation,
        "resolved": bool(resolved),
    }
    return item(
        "minecraft:written_book",
        components={"minecraft:written_book_content": content},
    )


def _plain_int(value, default: int | None = None) -> int:
    if value is None and default is not None:
        return default
    inner = getattr(value, "value", value)
    if isinstance(inner, bool) or not isinstance(inner, int):
        raise ItemError("item stack count must be an integer")
    return inner


def validate_item_stack(
    stack,
    *,
    where: str | None = None,
    max_count: int | None = None,
) -> dict:
    """Validate an item-stack compound and return a defensive copy.

    This accepts the 26.4 stack shape ``{id, count, components}``. Extra keys
    such as container ``Slot`` values are preserved. Items are identified by
    ``id``; the legacy ``Name``/``Count``/``tag`` shape is rejected. The count
    may not exceed the item's default max stack, or ``max_count`` when a
    container imposes a lower limit.
    """

    if not isinstance(stack, Mapping):
        raise ItemError(
            f"{_where(where)}item stack must be a compound, "
            f"not {type(stack).__name__}"
        )
    result = copy.deepcopy(dict(stack))
    if "Name" in result or "tag" in result:
        raise ItemError(
            f"{_where(where)}item stack uses the pre-1.20.5 Name/tag format; "
            "use id/count/components"
        )
    item_id = result.get("id")
    if not isinstance(item_id, str):
        raise ItemError(f"{_where(where)}item stack needs a string id")
    try:
        validate_item(item_id, where=where)
    except UnknownItemError as exc:
        raise ItemError(str(exc)) from exc
    components = result.get("components")
    if components is not None:
        if not isinstance(components, Mapping):
            raise ItemError(f"{_where(where)}item components must be a compound")
        components = validate_item_components(
            components, where=where, item_id=item_id
        )
        result["components"] = components

    count = _plain_int(result.get("count"), 1)
    if count < 1:
        raise ItemError(f"{_where(where)}item stack count must be positive")
    maximum = _effective_max_stack_size(item_id, components)
    if max_count is not None:
        if (
            isinstance(max_count, bool)
            or not isinstance(max_count, int)
            or max_count < 1
        ):
            raise ItemError(f"{_where(where)}max_count must be a positive integer")
        maximum = min(maximum, max_count)
    if count > maximum:
        raise ItemError(
            f"{_where(where)}item stack count {count} exceeds max stack "
            f"{maximum} for {item_id!r}"
        )
    result["count"] = count
    return result


def is_item_stack(value) -> bool:
    return isinstance(value, Mapping) and "id" in value and (
        "count" in value or "components" in value
    )


__all__ = [
    "DYE_COLORS",
    "EQUIPMENT_SLOTS",
    "ItemError",
    "equipment",
    "is_item_stack",
    "item",
    "text",
    "validate_item_components",
    "validate_item_stack",
    "written_book",
]
