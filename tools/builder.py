"""High-level authoring helpers for Minecraft 26.4 structures.

``Build`` remains the low-level block/NBT writer. ``Builder`` adds named floors,
rooms, entrances, anchors and reusable geometry for doors, stairs, windows and
furniture. Everything here is build-agnostic: materials and dimensions are
parameters, never a built-in palette.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Callable, Iterable, Sequence

from tools.containers import build_container, build_double_chest
from tools.entities import PAINTING_FACING, painting_entry_pos
from tools.items import (
    DYE_COLORS,
    ItemError,
    equipment as equipment_nbt,
    text as text_component,
    validate_item_stack,
)
from tools.nbt import Byte, Float, Int, NBTList, TAG_FLOAT, TAG_INT
from tools.registry import (
    parse_block_state,
    validate_banner_pattern,
    validate_block_id_props,
    validate_painting_variant,
)
from tools.structure import Build

Pos = tuple[int, int, int]
Box = tuple[Pos, Pos]

FACINGS = ("north", "east", "south", "west")
HORIZONTAL = {
    "north": (0, -1),
    "south": (0, 1),
    "west": (-1, 0),
    "east": (1, 0),
}
AIR = {"minecraft:air", "minecraft:cave_air", "minecraft:void_air"}

FENCE = "minecraft:oak_fence[waterlogged=false]"
SLAB = "minecraft:{wood}_slab[type=bottom,waterlogged=false]"

ITEM_FRAME_FACING = {
    "down": 0,
    "up": 1,
    "north": 2,
    "south": 3,
    "west": 4,
    "east": 5,
}
ENTITY_FACINGS = ("north", "east", "south", "west", "up", "down")
ENTITY_DIRECTIONS = {
    "north": (0, 0, -1),
    "south": (0, 0, 1),
    "west": (-1, 0, 0),
    "east": (1, 0, 0),
    "up": (0, 1, 0),
    "down": (0, -1, 0),
}
DISPLAY_BILLBOARDS = ("fixed", "vertical", "horizontal", "center")
ITEM_DISPLAY_CONTEXTS = (
    "none",
    "thirdperson_lefthand",
    "thirdperson_righthand",
    "firstperson_lefthand",
    "firstperson_righthand",
    "head",
    "gui",
    "ground",
    "fixed",
)
TEXT_ALIGNMENTS = ("left", "center", "right")
POSE_PARTS = {
    "head": "Head",
    "body": "Body",
    "left_arm": "LeftArm",
    "right_arm": "RightArm",
    "left_leg": "LeftLeg",
    "right_leg": "RightLeg",
}
MANNEQUIN_POSES = ("standing", "crouching", "swimming", "fall_flying", "sleeping")


class BuilderError(ValueError):
    """A Builder call or its metadata is invalid."""


@dataclass(frozen=True)
class FloorSpec:
    name: str
    feet_y: int


@dataclass(frozen=True)
class RoomSpec:
    name: str
    bounds: tuple[Box, ...]
    floor: str | None = None
    target: Pos | None = None


@dataclass(frozen=True)
class OpeningSpec:
    name: str
    kind: str
    cells: tuple[Pos, ...]
    facing: str
    open: bool


@dataclass(frozen=True)
class StairFlightSpec:
    name: str
    cells: tuple[Pos, ...]
    direction: str
    bottom: Pos
    top: Pos
    steps: int


def _is_int(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _as_pos(value) -> Pos:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise BuilderError(f"expected three integers, got {value!r}")
    if not all(_is_int(v) for v in value):
        raise BuilderError(f"expected three integers, got {value!r}")
    return (int(value[0]), int(value[1]), int(value[2]))


def _is_pos(value) -> bool:
    return (
        isinstance(value, (list, tuple))
        and len(value) == 3
        and all(_is_int(v) for v in value)
    )


def _as_box(value) -> Box:
    if not isinstance(value, (list, tuple)) or len(value) != 2:
        raise BuilderError(f"expected a box of two positions, got {value!r}")
    low = _as_pos(value[0])
    high = _as_pos(value[1])
    return (
        tuple(min(low[i], high[i]) for i in range(3)),
        tuple(max(low[i], high[i]) for i in range(3)),
    )


def _as_boxes(bounds) -> tuple[Box, ...]:
    if not isinstance(bounds, (list, tuple)) or not bounds:
        raise BuilderError("room bounds must be a box or a non-empty list of boxes")
    if len(bounds) == 2 and all(_is_pos(value) for value in bounds):
        return (_as_box(bounds),)
    boxes = tuple(_as_box(box) for box in bounds)
    if not boxes:
        raise BuilderError("room bounds must contain at least one box")
    return boxes


def _label(value: object, kind: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise BuilderError(f"{kind} name must be a non-empty string")
    text = value.strip()
    if any(ch in text for ch in "\r\n|"):
        raise BuilderError(f"{kind} name may not contain newlines or '|': {text!r}")
    return text


def _facing(value: str) -> str:
    if value not in FACINGS:
        raise BuilderError(
            f"facing must be one of {', '.join(FACINGS)}, not {value!r}"
        )
    return value


def _entity_facing(value: str) -> str:
    if value not in ENTITY_FACINGS:
        raise BuilderError(
            f"facing must be one of {', '.join(ENTITY_FACINGS)}, not {value!r}"
        )
    return value


def _bool(value: bool) -> str:
    return "true" if value else "false"


def _direction(value: str) -> tuple[int, int]:
    return HORIZONTAL[_facing(value)]


def _lateral(value: str) -> tuple[int, int]:
    """The positive width axis for a flight: +X for north/south, +Z for east/west."""

    return (1, 0) if value in ("north", "south") else (0, 1)


def _state(block: str, **props: object) -> str:
    pairs = ",".join(f"{key}={value}" for key, value in props.items())
    return f"{block}[{pairs}]"


def _float_pos(value, what: str) -> tuple[float, float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 3:
        raise BuilderError(f"{what} must be three numbers, got {value!r}")
    result = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise BuilderError(f"{what} must be three numbers, got {value!r}")
        result.append(float(item))
    return (result[0], result[1], result[2])


def _float_triple(value, what: str) -> tuple[float, float, float]:
    return _float_pos(value, what)


def _quaternion(value, what: str) -> tuple[float, float, float, float]:
    if not isinstance(value, (list, tuple)) or len(value) != 4:
        raise BuilderError(f"{what} must be four numbers, got {value!r}")
    result = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise BuilderError(f"{what} must be four numbers, got {value!r}")
        result.append(float(item))
    return (result[0], result[1], result[2], result[3])


def _float_list(*values: float) -> NBTList:
    return NBTList(TAG_FLOAT, [Float(value) for value in values])


def _unsigned_byte(value: int) -> Byte:
    """Encode an unsigned 0..255 value as a signed NBT byte."""

    if not _is_int(value) or not 0 <= value <= 255:
        raise BuilderError("unsigned byte value must be from 0 to 255")
    return Byte(value if value <= 127 else value - 256)


def _check_range(value, low: float, high: float, what: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise BuilderError(f"{what} must be a number")
    number = float(value)
    if not low <= number <= high:
        raise BuilderError(f"{what} must be from {low} to {high}, not {number}")
    return number


def _sign_lines(value, what: str) -> list[dict]:
    if isinstance(value, str):
        values = [value]
    elif isinstance(value, Mapping):
        values = [value]
    elif isinstance(value, (list, tuple)):
        values = list(value)
    else:
        raise BuilderError(f"{what} must be a string, compound or sequence of lines")
    if len(values) > 4:
        raise BuilderError(f"{what} may contain at most four lines")
    lines = []
    for item in values:
        try:
            lines.append(text_component(item))
        except ItemError as exc:
            raise BuilderError(f"{what}: {exc}") from exc
    while len(lines) < 4:
        lines.append({"text": ""})
    return lines


def _sign_text(
    lines,
    *,
    color: str,
    glowing: bool,
    what: str,
) -> dict:
    if color not in DYE_COLORS:
        raise BuilderError(
            f"{what} color must be one of {', '.join(DYE_COLORS)}, not {color!r}"
        )
    return {
        "messages": _sign_lines(lines, f"{what} lines"),
        "color": color,
        "has_glowing_text": bool(glowing),
    }


def _banner_patterns(patterns) -> list[dict] | None:
    if patterns is None:
        return None
    if not isinstance(patterns, (list, tuple)):
        raise BuilderError("banner patterns must be a sequence")
    result: list[dict] = []
    for entry in patterns:
        if isinstance(entry, Mapping):
            pattern = entry.get("pattern")
            color = entry.get("color")
        elif isinstance(entry, (list, tuple)) and len(entry) == 2:
            pattern, color = entry
        else:
            raise BuilderError(
                "each banner pattern must be (pattern, color) or a mapping"
            )
        if not isinstance(pattern, str) or not pattern:
            raise BuilderError("banner pattern must be a non-empty string")
        if ":" not in pattern:
            pattern = f"minecraft:{pattern}"
        try:
            pattern = validate_banner_pattern(pattern, where="banner pattern")
        except ValueError as exc:
            raise BuilderError(str(exc)) from exc
        if not isinstance(color, str) or color not in DYE_COLORS:
            raise BuilderError(
                f"banner pattern color must be one of "
                f"{', '.join(DYE_COLORS)}, not {color!r}"
            )
        result.append({"pattern": pattern, "color": color})
    return result


def _display_common(
    nbt: dict,
    *,
    billboard: str | None = None,
    brightness: Mapping | None = None,
    view_range: float | None = None,
    shadow_radius: float | None = None,
    shadow_strength: float | None = None,
    width: float | None = None,
    height: float | None = None,
    glow_color_override: int | None = None,
    interpolation_duration: int | None = None,
    teleport_duration: int | None = None,
    start_interpolation: int | None = None,
) -> None:
    if billboard is not None:
        if billboard not in DISPLAY_BILLBOARDS:
            raise BuilderError(
                f"billboard must be one of {', '.join(DISPLAY_BILLBOARDS)}, "
                f"not {billboard!r}"
            )
        nbt["billboard"] = billboard
    if brightness is not None:
        if not isinstance(brightness, Mapping):
            raise BuilderError("display brightness must be a mapping")
        block = brightness.get("block")
        sky = brightness.get("sky")
        for key, value in (("block", block), ("sky", sky)):
            if isinstance(value, bool) or not isinstance(value, int):
                raise BuilderError(f"display brightness {key} must be an integer")
            if not 0 <= value <= 15:
                raise BuilderError(
                    f"display brightness {key} must be from 0 to 15"
                )
        nbt["brightness"] = {"block": block, "sky": sky}
    for key, value in (
        ("view_range", view_range),
        ("shadow_radius", shadow_radius),
        ("shadow_strength", shadow_strength),
        ("width", width),
        ("height", height),
    ):
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise BuilderError(f"display {key} must be a number")
        if key in ("width", "height") and value < 0:
            raise BuilderError(f"display {key} must not be negative")
        nbt[key] = Float(value)
    if glow_color_override is not None:
        if isinstance(glow_color_override, bool) or not isinstance(
            glow_color_override, int
        ):
            raise BuilderError("display glow_color_override must be an integer")
        nbt["glow_color_override"] = Int(glow_color_override)
    for key, value in (
        ("interpolation_duration", interpolation_duration),
        ("teleport_duration", teleport_duration),
        ("start_interpolation", start_interpolation),
    ):
        if value is None:
            continue
        if isinstance(value, bool) or not isinstance(value, int) or value < 0:
            raise BuilderError(f"display {key} must be a non-negative integer")
        nbt[key] = Int(value)


def _display_transform(
    *,
    translation=(0.0, 0.0, 0.0),
    scale=(1.0, 1.0, 1.0),
    left_rotation=(0.0, 0.0, 0.0, 1.0),
    right_rotation=(0.0, 0.0, 0.0, 1.0),
) -> dict | None:
    translation_value = _float_triple(translation, "display translation")
    scale_value = _float_triple(scale, "display scale")
    left_value = _quaternion(left_rotation, "display left_rotation")
    right_value = _quaternion(right_rotation, "display right_rotation")
    if (
        translation_value == (0.0, 0.0, 0.0)
        and scale_value == (1.0, 1.0, 1.0)
        and left_value == (0.0, 0.0, 0.0, 1.0)
        and right_value == (0.0, 0.0, 0.0, 1.0)
    ):
        return None
    return {
        "translation": _float_list(*translation_value),
        "left_rotation": _float_list(*left_value),
        "scale": _float_list(*scale_value),
        "right_rotation": _float_list(*right_value),
    }


def _pose(value) -> dict:
    if not isinstance(value, Mapping):
        raise BuilderError("armor stand pose must be a mapping")
    result: dict = {}
    for name, angles in value.items():
        key = str(name).lower()
        if key not in POSE_PARTS:
            raise BuilderError(
                f"unknown pose part {name!r}; allowed: "
                + ", ".join(POSE_PARTS)
            )
        parts = _float_triple(angles, f"pose {key}")
        result[POSE_PARTS[key]] = _float_list(*parts)
    return result


class Builder(Build):
    """A Build with named layout metadata and checked placement helpers."""

    def __init__(self, name: str, size: tuple[int, int, int] | None = None):
        super().__init__(name, size=size)
        self.floors: dict[str, FloorSpec] = {}
        self.rooms: dict[str, RoomSpec] = {}
        self.anchors: dict[str, Pos] = {}
        self.openings: dict[str, OpeningSpec] = {}
        self.stair_flights: dict[str, StairFlightSpec] = {}
        self.entrance_pos: Pos | None = None
        self.is_exterior = False

    # -- layout metadata -------------------------------------------------
    def floor(self, name: str, feet_y: int) -> None:
        """Name a feet level for reports, preview plans and the audit."""

        label = _label(name, "floor")
        if not _is_int(feet_y):
            raise BuilderError("floor feet_y must be an integer")
        if label in self.floors:
            raise BuilderError(f"duplicate floor name {label!r}")
        if any(spec.feet_y == int(feet_y) for spec in self.floors.values()):
            raise BuilderError(f"duplicate floor feet level {feet_y}")
        self.floors[label] = FloorSpec(label, int(feet_y))

    def room(
        self,
        name: str,
        bounds,
        *,
        floor: str | None = None,
        target: Pos | None = None,
    ) -> None:
        """Declare a room from one inclusive box or a list of boxes."""

        label = _label(name, "room")
        if label in self.rooms:
            raise BuilderError(f"duplicate room name {label!r}")
        boxes = _as_boxes(bounds)
        if floor is not None:
            floor = _label(floor, "floor")
        if target is not None:
            target = _as_pos(target)
        self.rooms[label] = RoomSpec(label, boxes, floor, target)

    def entrance(self, pos) -> None:
        """Record the feet cell just inside the main entrance."""

        self.entrance_pos = _as_pos(pos)

    def anchor(self, name: str, pos) -> Pos:
        """Record a named position for reports and later helpers."""

        label = _label(name, "anchor")
        if label in self.anchors:
            raise BuilderError(f"duplicate anchor name {label!r}")
        value = _as_pos(pos)
        self.anchors[label] = value
        return value

    def exterior(self) -> None:
        """Mark a structure-only build: structural checks, no room walkability."""

        self.is_exterior = True

    # -- validation ------------------------------------------------------
    def _effective_size(self) -> tuple[int, int, int] | None:
        if self.size is not None:
            return self.size
        bounds = self.bounds()
        if bounds is None:
            return None
        high = bounds[1]
        return (high[0] + 1, high[1] + 1, high[2] + 1)

    def _check_pos(self, pos: Pos, size: tuple[int, int, int], what: str) -> None:
        if not all(0 <= pos[i] < size[i] for i in range(3)):
            raise BuilderError(f"{what} {pos} is outside build size {size}")

    def validate_metadata(self) -> None:
        """Check floors, rooms, anchors and openings against the build size."""

        size = self._effective_size()
        if size is None:
            return
        if self.is_exterior and (self.rooms or self.entrance_pos is not None):
            raise BuilderError(
                "an exterior build cannot declare rooms or an entrance"
            )
        for floor in self.floors.values():
            if not 0 <= floor.feet_y < size[1]:
                raise BuilderError(
                    f"floor {floor.name!r} at y={floor.feet_y} is outside "
                    f"the build height {size[1]}"
                )
        for room in self.rooms.values():
            for low, high in room.bounds:
                self._check_pos(low, size, f"room {room.name!r} low corner")
                self._check_pos(high, size, f"room {room.name!r} high corner")
            if room.floor is not None and room.floor not in self.floors:
                raise BuilderError(
                    f"room {room.name!r} uses unknown floor {room.floor!r}"
                )
            if room.target is not None:
                self._check_pos(room.target, size, f"room {room.name!r} target")
                if not any(
                    all(low[i] <= room.target[i] <= high[i] for i in range(3))
                    for low, high in room.bounds
                ):
                    raise BuilderError(
                        f"room {room.name!r} target {room.target} is outside "
                        "its bounds"
                    )
                if room.floor is not None:
                    feet_y = self.floors[room.floor].feet_y
                    if room.target[1] != feet_y:
                        raise BuilderError(
                            f"room {room.name!r} target y={room.target[1]} is not "
                            f"on floor {room.floor!r} (feet y={feet_y})"
                        )
        for name, pos in self.anchors.items():
            self._check_pos(pos, size, f"anchor {name!r}")
        for name, opening in self.openings.items():
            for pos in opening.cells:
                self._check_pos(pos, size, f"opening {name!r}")
            self._validate_opening_blocks(opening)
        for name, flight in self.stair_flights.items():
            for pos in flight.cells:
                self._check_pos(pos, size, f"stair flight {name!r}")
            self._validate_flight_blocks(flight)

    def _validate_opening_blocks(self, opening: OpeningSpec) -> None:
        if opening.kind == "door":
            lowers = uppers = 0
            for pos in opening.cells:
                entry = self.get(pos)
                if entry is None or not entry[0].endswith("_door"):
                    raise BuilderError(
                        f"opening {opening.name!r} expects a door at {pos}"
                    )
                block_id, props, _nbt = entry
                if props.get("facing") != opening.facing:
                    raise BuilderError(
                        f"opening {opening.name!r} door at {pos} faces "
                        f"{props.get('facing')!r}, not {opening.facing!r}"
                    )
                if props.get("open") != _bool(opening.open):
                    raise BuilderError(
                        f"opening {opening.name!r} door at {pos} has the wrong "
                        "open state"
                    )
                if props.get("half") == "lower":
                    lowers += 1
                elif props.get("half") == "upper":
                    uppers += 1
            if lowers != uppers or lowers == 0:
                raise BuilderError(
                    f"opening {opening.name!r} needs matching door halves"
                )
        elif opening.kind == "gate":
            for pos in opening.cells:
                entry = self.get(pos)
                if entry is None or not entry[0].endswith("_fence_gate"):
                    raise BuilderError(
                        f"opening {opening.name!r} expects a fence gate at {pos}"
                    )
                _block_id, props, _nbt = entry
                if props.get("facing") != opening.facing:
                    raise BuilderError(
                        f"opening {opening.name!r} gate at {pos} faces "
                        f"{props.get('facing')!r}, not {opening.facing!r}"
                    )
                if props.get("open") != _bool(opening.open):
                    raise BuilderError(
                        f"opening {opening.name!r} gate at {pos} has the wrong "
                        "open state"
                    )
        else:
            raise BuilderError(f"unknown opening kind {opening.kind!r}")

    def _validate_flight_blocks(self, flight: StairFlightSpec) -> None:
        for pos in flight.cells:
            entry = self.get(pos)
            if entry is None or not entry[0].endswith("_stairs"):
                raise BuilderError(
                    f"stair flight {flight.name!r} expects a stair at {pos}"
                )
            _block_id, props, _nbt = entry
            if props.get("facing") != flight.direction:
                raise BuilderError(
                    f"stair flight {flight.name!r} stair at {pos} faces "
                    f"{props.get('facing')!r}, not {flight.direction!r}"
                )

    # -- opening helpers -------------------------------------------------
    def _require_replaceable(self, pos: Pos, what: str) -> None:
        entry = self.get(pos)
        if entry is not None and entry[0] not in AIR:
            raise BuilderError(f"{what} at {pos} would replace {entry[0]}")

    def _add_opening(
        self,
        name: str | None,
        kind: str,
        cells: Sequence[Pos],
        facing: str,
        open: bool,
    ) -> None:
        if name is None:
            return
        label = _label(name, "opening")
        if label in self.openings:
            raise BuilderError(f"duplicate opening name {label!r}")
        self.openings[label] = OpeningSpec(
            label, kind, tuple(cells), facing, open
        )

    def door(
        self,
        pos,
        *,
        facing: str,
        block: str = "minecraft:oak_door",
        hinge: str = "left",
        open: bool = False,
        name: str | None = None,
    ) -> None:
        """Place a two-block door. ``pos`` is the lower half."""

        origin = _as_pos(pos)
        facing = _facing(facing)
        if hinge not in ("left", "right"):
            raise BuilderError(f"hinge must be 'left' or 'right', not {hinge!r}")
        lower = origin
        upper = (origin[0], origin[1] + 1, origin[2])
        self._require_replaceable(lower, "door")
        self._require_replaceable(upper, "door")
        for half, cell in (("lower", lower), ("upper", upper)):
            self.set(
                cell,
                _state(
                    block,
                    facing=facing,
                    half=half,
                    hinge=hinge,
                    open=_bool(open),
                    powered="false",
                ),
            )
        self._add_opening(name, "door", (lower, upper), facing, open)

    def double_door(
        self,
        pos,
        *,
        facing: str,
        block: str = "minecraft:oak_door",
        open: bool = False,
        name: str | None = None,
    ) -> None:
        """Place a two-leaf door with both hinges on the outer jambs.

        ``pos`` is the lower half of the first leaf in increasing X for a
        north/south wall, or increasing Z for an east/west wall.
        """

        origin = _as_pos(pos)
        facing = _facing(facing)
        if facing in ("north", "south"):
            first = origin
            second = (origin[0] + 1, origin[1], origin[2])
        else:
            first = origin
            second = (origin[0], origin[1], origin[2] + 1)
        hinges = {
            "north": ("left", "right"),
            "south": ("right", "left"),
            "west": ("left", "right"),
            "east": ("right", "left"),
        }[facing]
        self.door(first, facing=facing, block=block, hinge=hinges[0], open=open)
        self.door(second, facing=facing, block=block, hinge=hinges[1], open=open)
        cells = (
            first,
            (first[0], first[1] + 1, first[2]),
            second,
            (second[0], second[1] + 1, second[2]),
        )
        self._add_opening(name, "door", cells, facing, open)

    def gate(
        self,
        pos,
        *,
        facing: str,
        block: str = "minecraft:oak_fence_gate",
        open: bool = True,
        name: str | None = None,
    ) -> None:
        """Place a fence gate opening, open by default."""

        origin = _as_pos(pos)
        facing = _facing(facing)
        existing = self.get(origin)
        if existing is not None and not (
            existing[0] in AIR or existing[0].endswith("_fence")
        ):
            raise BuilderError(
                f"fence gate at {origin} would replace {existing[0]}"
            )
        self.set(
            origin,
            _state(
                block,
                facing=facing,
                in_wall="false",
                open=_bool(open),
                powered="false",
            ),
        )
        self._add_opening(name, "gate", (origin,), facing, open)

    def window(
        self,
        pos,
        *,
        facing: str,
        height: int = 2,
        width: int = 1,
        block: str = "minecraft:glass",
        sill: str | None = "minecraft:blackstone",
        name: str | None = None,
    ) -> None:
        """Place a wall window. ``pos`` is the lower glass cell."""

        origin = _as_pos(pos)
        facing = _facing(facing)
        if not _is_int(height) or height < 1:
            raise BuilderError("window height must be a positive integer")
        if not _is_int(width) or width < 1:
            raise BuilderError("window width must be a positive integer")
        dx, dz = (1, 0) if facing in ("north", "south") else (0, 1)
        for offset in range(width):
            x, y, z = origin[0] + dx * offset, origin[1], origin[2] + dz * offset
            if sill is not None:
                self.set((x, y - 1, z), sill)
            for step in range(height):
                self.set((x, y + step, z), block)
        if name is not None:
            self.anchor(name, origin)

    # -- running structures ----------------------------------------------
    def stair_flight(
        self,
        start,
        *,
        direction: str,
        steps: int,
        width: int = 2,
        block: str = "minecraft:oak_stairs",
        support: str | Callable[[int, int, int], str] | None = None,
        railing_directions: Iterable[str] = (),
        railing_block: str = FENCE,
        name: str | None = None,
    ) -> None:
        """Build a straight, multi-width stair flight.

        ``start`` is the first (lowest) stair block. ``direction`` is the
        direction of ascent. ``width`` extends along +X for north/south
        flights and along +Z for east/west flights. Railing directions are
        absolute compass directions perpendicular to the flight.
        """

        origin = _as_pos(start)
        direction = _facing(direction)
        if not _is_int(steps) or steps < 1:
            raise BuilderError("stair steps must be a positive integer")
        if not _is_int(width) or width < 1:
            raise BuilderError("stair width must be a positive integer")
        dx, dz = _direction(direction)
        px, pz = _lateral(direction)
        direction_axis = {(1, 0), (-1, 0)} if dx else {(0, 1), (0, -1)}
        base_y = origin[1]
        cells: list[Pos] = []
        for step in range(steps):
            y = base_y + step
            for width_step in range(width):
                x = origin[0] + dx * step + px * width_step
                z = origin[2] + dz * step + pz * width_step
                pos = (x, y, z)
                for head in (1, 2, 3):
                    if self.is_solid((x, y + head, z)):
                        raise BuilderError(
                            f"stair step {pos} lacks three-block headroom"
                        )
                if y > base_y and support is not None:
                    fill = (
                        support(x, y - 1, z)
                        if callable(support)
                        else support
                    )
                    for fill_y in range(base_y, y):
                        self.set((x, fill_y, z), fill)
                self.set(
                    pos,
                    _state(
                        block,
                        facing=direction,
                        half="bottom",
                        shape="straight",
                        waterlogged="false",
                    ),
                )
                cells.append(pos)

        for side in railing_directions:
            sx, sz = _direction(_facing(side))
            if (sx, sz) in direction_axis:
                raise BuilderError(
                    f"stair railing direction {side!r} is not perpendicular "
                    f"to a {direction}-rising flight"
                )
            if (sx, sz) == (px, pz):
                lateral_offset = width
            else:
                lateral_offset = -1
            for step in range(max(0, steps - 1)):
                x = origin[0] + dx * step + px * lateral_offset
                z = origin[2] + dz * step + pz * lateral_offset
                y = base_y
                if not self.is_solid((x, y - 1, z)):
                    raise BuilderError(
                        f"stair railing at {(x, y, z)} has no support below"
                    )
                self.set((x, y, z), railing_block)

        top = (
            origin[0] + dx * (steps - 1) + px * (width - 1),
            base_y + steps - 1,
            origin[2] + dz * (steps - 1) + pz * (width - 1),
        )
        if name is not None:
            label = _label(name, "stair flight")
            if label in self.stair_flights:
                raise BuilderError(f"duplicate stair flight name {label!r}")
            self.stair_flights[label] = StairFlightSpec(
                label, tuple(cells), direction, origin, top, steps
            )
            self.anchor(f"{label} bottom", origin)
            self.anchor(f"{label} top", top)

    def railing(
        self,
        cells: Iterable[Pos],
        *,
        block: str = FENCE,
        name: str | None = None,
    ) -> None:
        """Place a fence or wall run, checking support below each cell."""

        placed: list[Pos] = []
        for raw in cells:
            pos = _as_pos(raw)
            if not self.is_solid((pos[0], pos[1] - 1, pos[2])):
                raise BuilderError(f"railing at {pos} has no support below")
            self.set(pos, block)
            placed.append(pos)
        if name is not None and placed:
            self.anchor(_label(name, "railing"), placed[0])

    # -- furniture -------------------------------------------------------
    def table(
        self,
        low,
        high,
        *,
        top_block: str = SLAB.format(wood="oak"),
        leg_block: str = FENCE,
        legs: str | Callable[[int, int], bool] = "perimeter",
        top_y: int | None = None,
        name: str | None = None,
    ) -> None:
        """Place a waist-high table on fence legs."""

        low = _as_pos(low)
        high = _as_pos(high)
        low, high = (
            tuple(min(low[i], high[i]) for i in range(3)),
            tuple(max(low[i], high[i]) for i in range(3)),
        )
        if top_y is None:
            top_y = low[1] + 1
        if top_y <= low[1]:
            raise BuilderError("table top must be above the floor")
        width = high[0] - low[0] + 1
        depth = high[2] - low[2] + 1
        if width < 2 or depth < 1:
            raise BuilderError("table footprint must be at least 2 x 1")

        def leg_cells():
            if callable(legs):
                for x in range(low[0], high[0] + 1):
                    for z in range(low[2], high[2] + 1):
                        if legs(x, z):
                            yield (x, low[1], z)
                return
            if legs == "perimeter":
                for x in range(low[0], high[0] + 1):
                    for z in range(low[2], high[2] + 1):
                        if (
                            x in (low[0], high[0])
                            or z in (low[2], high[2])
                        ):
                            yield (x, low[1], z)
                return
            corners = {
                (low[0], low[2]),
                (low[0], high[2]),
                (high[0], low[2]),
                (high[0], high[2]),
            }
            if legs == "corners":
                for x, z in sorted(corners):
                    yield (x, low[1], z)
                return
            if legs == "corners+center":
                for x, z in sorted(corners):
                    yield (x, low[1], z)
                center = (
                    low[0] + (high[0] - low[0]) // 2,
                    low[2] + (high[2] - low[2]) // 2,
                )
                if center not in corners:
                    yield (center[0], low[1], center[1])
                return
            raise BuilderError(f"unknown table leg style {legs!r}")

        for pos in leg_cells():
            self.set(pos, leg_block)
        self.fill((low[0], top_y, low[2]), (high[0], top_y, high[2]), top_block)
        if name is not None:
            self.anchor(
                name,
                (
                    low[0] + (high[0] - low[0]) // 2,
                    low[1],
                    low[2] + (high[2] - low[2]) // 2,
                ),
            )

    def chair(
        self,
        pos,
        *,
        facing: str,
        block: str = "minecraft:oak_stairs",
        name: str | None = None,
    ) -> None:
        """Place a single stair block as a chair facing ``facing``."""

        origin = _as_pos(pos)
        facing = _facing(facing)
        self.set(
            origin,
            _state(
                block,
                facing=facing,
                half="bottom",
                shape="straight",
                waterlogged="false",
            ),
        )
        if name is not None:
            self.anchor(name, origin)

    def bed(
        self,
        pos,
        *,
        facing: str,
        block: str = "minecraft:red_bed",
        name: str | None = None,
    ) -> None:
        """Place a bed foot/head pair with ``pos`` as the foot."""

        foot = _as_pos(pos)
        facing = _facing(facing)
        dx, dz = _direction(facing)
        head = (foot[0] + dx, foot[1], foot[2] + dz)
        self._require_replaceable(foot, "bed")
        self._require_replaceable(head, "bed")
        for part, cell in (("foot", foot), ("head", head)):
            self.set(
                cell,
                _state(block, facing=facing, occupied="false", part=part),
            )
        if name is not None:
            self.anchor(name, foot)

    def wardrobe(
        self,
        pos,
        *,
        facing: str,
        width: int = 2,
        height: int = 2,
        block: str = "minecraft:oak_planks",
        top_block: str = SLAB.format(wood="oak"),
        name: str | None = None,
    ) -> None:
        """Place a wall-backed cabinet with a slab top."""

        origin = _as_pos(pos)
        facing = _facing(facing)
        if not _is_int(width) or width < 1:
            raise BuilderError("wardrobe width must be a positive integer")
        if not _is_int(height) or height < 1:
            raise BuilderError("wardrobe height must be a positive integer")
        dx, dz = (1, 0) if facing in ("north", "south") else (0, 1)
        for offset in range(width):
            x, z = origin[0] + dx * offset, origin[2] + dz * offset
            self.fill((x, origin[1], z), (x, origin[1] + height - 1, z), block)
            self.set((x, origin[1] + height, z), top_block)
        if name is not None:
            self.anchor(name, origin)

    def kitchen_run(
        self,
        start,
        *,
        direction: str,
        blocks: Sequence[str],
        name: str | None = None,
    ) -> None:
        """Place counters or appliances from ``start`` along ``direction``."""

        origin = _as_pos(start)
        direction = _facing(direction)
        dx, dz = _direction(direction)
        if not blocks:
            raise BuilderError("kitchen run needs at least one block")
        for index, block in enumerate(blocks):
            self.set((origin[0] + dx * index, origin[1], origin[2] + dz * index), block)
        if name is not None:
            self.anchor(name, origin)

    def bookshelf_wall(
        self,
        low,
        high,
        *,
        against: str,
        block: str = "minecraft:bookshelf",
        name: str | None = None,
    ) -> None:
        """Fill a bookshelf run against the solid wall side ``against``."""

        low = _as_pos(low)
        high = _as_pos(high)
        low, high = (
            tuple(min(low[i], high[i]) for i in range(3)),
            tuple(max(low[i], high[i]) for i in range(3)),
        )
        against = _facing(against)
        dx, dz = _direction(against)
        cells = [
            (x, y, z)
            for x in range(low[0], high[0] + 1)
            for y in range(low[1], high[1] + 1)
            for z in range(low[2], high[2] + 1)
        ]
        for pos in cells:
            backing = (pos[0] + dx, pos[1], pos[2] + dz)
            if not self.is_solid(backing):
                raise BuilderError(
                    f"bookshelf wall at {pos} has no solid backing at {backing}"
                )
        for pos in cells:
            self.set(pos, block)
        if name is not None:
            self.anchor(name, low)

    def container(
        self,
        pos,
        block: str,
        *,
        contents: Mapping[int, Mapping] | None = None,
        loot_table: str | None = None,
        loot_seed: int | None = None,
        align_items_to_bottom: bool | None = None,
        last_interacted_slot: int | None = None,
    ) -> None:
        """Place a storage block with contents and/or a loot table.

        ``block`` is a normal block-state string such as
        ``minecraft:chest[facing=south]``. ``contents`` maps slot numbers to
        item stacks. Chiselled bookshelf occupied states are written from the
        contents automatically. See :mod:`tools.containers` for the supported
        families and rules.
        """

        pos = _as_pos(pos)
        block, nbt = build_container(
            block,
            contents=contents,
            loot_table=loot_table,
            loot_seed=loot_seed,
            align_items_to_bottom=align_items_to_bottom,
            last_interacted_slot=last_interacted_slot,
            where=f"build {self.name!r} at {pos}",
        )
        self.set(pos, block, nbt)

    def double_chest(
        self,
        left_pos,
        *,
        facing: str = "north",
        block: str = "minecraft:chest",
        contents: Mapping[int, Mapping] | None = None,
        loot_table: str | None = None,
        loot_seed: int | None = None,
    ) -> None:
        """Place both halves of a double chest.

        ``left_pos`` is the ``type=left`` half. Logical slots 0-26 are the
        right half and 27-53 are the left half, matching the combined chest
        screen. A loot table is written to the right half only.
        """

        left_pos = _as_pos(left_pos)
        facing = _facing(facing)
        placements = build_double_chest(
            block,
            left_pos,
            facing,
            contents=contents,
            loot_table=loot_table,
            loot_seed=loot_seed,
            where=f"build {self.name!r} double chest at {left_pos}",
        )
        size = self._effective_size()
        if size is not None:
            for pos, _state, _nbt in placements:
                self._check_pos(pos, size, "double chest half")
        for pos, state, nbt in placements:
            self.set(pos, state, nbt)

    def hearth(
        self,
        low,
        high,
        opening_low,
        opening_high,
        *,
        block: str = "minecraft:deepslate_bricks",
        fire: str = "minecraft:campfire[facing=north,lit=true,signal_fire=false,waterlogged=false]",
        mantel: str | None = SLAB.format(wood="oak"),
        name: str | None = None,
    ) -> None:
        """Fill a fireplace surround, cut a firebox and place the fire/mantel."""

        low = _as_pos(low)
        high = _as_pos(high)
        opening_low = _as_pos(opening_low)
        opening_high = _as_pos(opening_high)
        low, high = (
            tuple(min(low[i], high[i]) for i in range(3)),
            tuple(max(low[i], high[i]) for i in range(3)),
        )
        opening_low, opening_high = (
            tuple(min(opening_low[i], opening_high[i]) for i in range(3)),
            tuple(max(opening_low[i], opening_high[i]) for i in range(3)),
        )
        for axis in range(3):
            if opening_low[axis] < low[axis] or opening_high[axis] > high[axis]:
                raise BuilderError("hearth opening must be inside the surround")
        self.fill(low, high, block)
        self.clear(opening_low, opening_high)
        for x in range(opening_low[0], opening_high[0] + 1):
            for z in range(opening_low[2], opening_high[2] + 1):
                self.set((x, opening_low[1], z), fire)
        if mantel is not None:
            for x in (low[0], high[0]):
                for z in (low[2], high[2]):
                    if not (
                        opening_low[0] <= x <= opening_high[0]
                        and opening_low[2] <= z <= opening_high[2]
                        and opening_low[1] <= high[1] <= opening_high[1]
                    ):
                        self.set((x, high[1], z), mantel)
        if name is not None:
            self.anchor(
                name,
                (
                    opening_low[0] + (opening_high[0] - opening_low[0]) // 2,
                    opening_low[1],
                    opening_low[2],
                ),
            )

    def wall_banner(
        self,
        pos,
        *,
        facing: str,
        color: str = "red",
        patterns=None,
        name: str | None = None,
    ) -> None:
        """Place a wall banner with optional patterns."""

        origin = _as_pos(pos)
        facing = _facing(facing)
        block = f"minecraft:{color}_wall_banner"
        nbt = None
        pattern_list = _banner_patterns(patterns)
        if pattern_list is not None:
            nbt = {"id": "minecraft:banner", "patterns": pattern_list}
        self.set(origin, _state(block, facing=facing), nbt)
        if name is not None:
            self.anchor(name, origin)

    def standing_banner(
        self,
        pos,
        *,
        color: str = "red",
        rotation: int = 0,
        patterns=None,
        name: str | None = None,
    ) -> None:
        """Place a standing banner with rotation and optional patterns."""

        origin = _as_pos(pos)
        if not _is_int(rotation) or not 0 <= rotation <= 15:
            raise BuilderError("banner rotation must be an integer from 0 to 15")
        block = f"minecraft:{color}_banner"
        nbt = None
        pattern_list = _banner_patterns(patterns)
        if pattern_list is not None:
            nbt = {"id": "minecraft:banner", "patterns": pattern_list}
        self.set(origin, _state(block, rotation=rotation), nbt)
        if name is not None:
            self.anchor(name, origin)

    # -- signs -----------------------------------------------------------
    def wall_sign(
        self,
        pos,
        *,
        facing: str,
        lines=(),
        back_lines=(),
        block: str = "minecraft:oak_wall_sign",
        color: str = "black",
        glowing: bool = False,
        waxed: bool = False,
        name: str | None = None,
    ) -> None:
        """Place a wall sign with front and optional back text."""

        origin = _as_pos(pos)
        facing = _facing(facing)
        self._place_sign(
            origin,
            _state(block, facing=facing, waterlogged="false"),
            "minecraft:sign",
            lines,
            back_lines,
            color,
            glowing,
            waxed,
            name,
            what="wall sign",
        )

    def standing_sign(
        self,
        pos,
        *,
        rotation: int = 0,
        lines=(),
        back_lines=(),
        block: str = "minecraft:oak_sign",
        color: str = "black",
        glowing: bool = False,
        waxed: bool = False,
        name: str | None = None,
    ) -> None:
        """Place a standing sign. ``rotation`` uses the 16-step sign rotation."""

        origin = _as_pos(pos)
        if not _is_int(rotation) or not 0 <= rotation <= 15:
            raise BuilderError("sign rotation must be an integer from 0 to 15")
        self._place_sign(
            origin,
            _state(block, rotation=rotation, waterlogged="false"),
            "minecraft:sign",
            lines,
            back_lines,
            color,
            glowing,
            waxed,
            name,
            what="standing sign",
        )

    def hanging_sign(
        self,
        pos,
        *,
        rotation: int = 0,
        attached: bool = True,
        lines=(),
        back_lines=(),
        block: str = "minecraft:oak_hanging_sign",
        color: str = "black",
        glowing: bool = False,
        waxed: bool = False,
        name: str | None = None,
    ) -> None:
        """Place a ceiling-style hanging sign."""

        origin = _as_pos(pos)
        if not _is_int(rotation) or not 0 <= rotation <= 15:
            raise BuilderError("sign rotation must be an integer from 0 to 15")
        self._place_sign(
            origin,
            _state(
                block,
                attached=_bool(attached),
                rotation=rotation,
                waterlogged="false",
            ),
            "minecraft:hanging_sign",
            lines,
            back_lines,
            color,
            glowing,
            waxed,
            name,
            what="hanging sign",
        )

    def wall_hanging_sign(
        self,
        pos,
        *,
        facing: str,
        lines=(),
        back_lines=(),
        block: str = "minecraft:oak_wall_hanging_sign",
        color: str = "black",
        glowing: bool = False,
        waxed: bool = False,
        name: str | None = None,
    ) -> None:
        """Place a wall-mounted hanging sign."""

        origin = _as_pos(pos)
        facing = _facing(facing)
        self._place_sign(
            origin,
            _state(block, facing=facing, waterlogged="false"),
            "minecraft:hanging_sign",
            lines,
            back_lines,
            color,
            glowing,
            waxed,
            name,
            what="wall hanging sign",
        )

    def _place_sign(
        self,
        origin: Pos,
        block: str,
        entity_id: str,
        lines,
        back_lines,
        color: str,
        glowing: bool,
        waxed: bool,
        name: str | None,
        *,
        what: str,
    ) -> None:
        self._require_replaceable(origin, what)
        nbt = {
            "id": entity_id,
            "front_text": _sign_text(
                lines, color=color, glowing=glowing, what=f"{what} front"
            ),
            "back_text": _sign_text(
                back_lines, color=color, glowing=glowing, what=f"{what} back"
            ),
        }
        if waxed:
            nbt["is_waxed"] = True
        self.set(origin, block, nbt)
        if name is not None:
            self.anchor(name, origin)

    # -- books -----------------------------------------------------------
    def lectern_book(
        self,
        pos,
        *,
        facing: str,
        book: dict,
        page: int = 0,
        block: str = "minecraft:lectern",
        name: str | None = None,
    ) -> None:
        """Place a lectern holding a written or writable book."""

        origin = _as_pos(pos)
        facing = _facing(facing)
        if not _is_int(page) or page < 0:
            raise BuilderError("lectern page must be a non-negative integer")
        try:
            stack = validate_item_stack(book, where="lectern book")
        except ItemError as exc:
            raise BuilderError(str(exc)) from exc
        if stack["id"] not in {
            "minecraft:written_book",
            "minecraft:writable_book",
        }:
            raise BuilderError(
                "a lectern book must be minecraft:written_book or "
                "minecraft:writable_book"
            )
        self._require_replaceable(origin, "lectern")
        self.set(
            origin,
            _state(
                block,
                facing=facing,
                has_book="true",
                powered="false",
            ),
            {
                "id": "minecraft:lectern",
                "Book": stack,
                "Page": Int(page),
            },
        )
        if name is not None:
            self.anchor(name, origin)

    # -- entities --------------------------------------------------------
    def item_frame(
        self,
        pos,
        *,
        facing: str,
        item: dict | None = None,
        glow: bool = False,
        rotation: int = 0,
        fixed: bool = False,
        invisible: bool = False,
        drop_chance: float = 1.0,
        name: str | None = None,
    ) -> None:
        """Place an item frame in the given air cell.

        ``facing`` may be a horizontal direction or ``up``/``down`` for a
        floor/ceiling frame. The backing block is opposite the facing.
        """

        origin = _as_pos(pos)
        facing = _entity_facing(facing)
        if not _is_int(rotation) or not 0 <= rotation <= 7:
            raise BuilderError("item frame rotation must be an integer from 0 to 7")
        drop = _check_range(drop_chance, 0.0, 1.0, "item frame drop chance")
        self._require_replaceable(origin, "item frame")
        nbt: dict = {
            "Facing": Byte(ITEM_FRAME_FACING[facing]),
            "ItemRotation": Byte(rotation),
            "ItemDropChance": Float(drop),
        }
        if item is not None:
            try:
                nbt["Item"] = validate_item_stack(
                    item, where=f"item frame at {origin}"
                )
            except ItemError as exc:
                raise BuilderError(str(exc)) from exc
        if fixed:
            nbt["Fixed"] = True
        if invisible:
            nbt["Invisible"] = True
        # An item frame's entity position sits against the backing block,
        # 0.03125 from the wall-side edge, not at the cell centre.
        dx, dy, dz = ENTITY_DIRECTIONS[facing]
        self.entity(
            (
                origin[0] + 0.5 - dx * 0.46875,
                origin[1] + 0.5 - dy * 0.46875,
                origin[2] + 0.5 - dz * 0.46875,
            ),
            "minecraft:glow_item_frame" if glow else "minecraft:item_frame",
            nbt,
        )
        if name is not None:
            self.anchor(name, origin)

    def painting(
        self,
        pos,
        *,
        facing: str,
        variant: str = "minecraft:kebab",
        name: str | None = None,
    ) -> None:
        """Place a painting anchored at ``pos``.

        Minecraft anchors multi-block paintings on a block at or right of their
        centre. ``pos`` is that anchor block; this helper computes the entity
        centre and writes the anchor as the structure blockPos.
        """

        origin = _as_pos(pos)
        facing = _facing(facing)
        if ":" not in variant:
            variant = f"minecraft:{variant}"
        try:
            validate_painting_variant(variant, where="painting")
        except ValueError as exc:
            raise BuilderError(str(exc)) from exc
        entry_pos = painting_entry_pos(origin, facing)
        nbt = {
            "facing": Byte(PAINTING_FACING[facing]),
            "variant": variant,
            "block_pos": NBTList(
                TAG_INT, [Int(origin[0]), Int(origin[1]), Int(origin[2])]
            ),
        }
        self.entity(entry_pos, "minecraft:painting", nbt, block_pos=origin)
        if name is not None:
            self.anchor(name, origin)

    def cushion(
        self,
        pos,
        *,
        color: str = "white",
        rotation: float = 0.0,
        name: str | None = None,
    ) -> None:
        """Place a coloured cushion on top of the block at ``pos``.

        The cushion entity sits in the top 1/16 of its supporting block, so
        ``pos`` is the floor block, not the air cell above it.
        """

        origin = _as_pos(pos)
        if color not in DYE_COLORS:
            raise BuilderError(
                f"cushion color must be one of {', '.join(DYE_COLORS)}, "
                f"not {color!r}"
            )
        yaw = _check_range(rotation, 0.0, 360.0, "cushion rotation")
        self.entity(
            (origin[0] + 0.5, origin[1] + 0.9375, origin[2] + 0.5),
            "minecraft:cushion",
            {"color": color, "Rotation": _float_list(yaw, 0.0)},
        )
        if name is not None:
            self.anchor(name, origin)

    def mannequin(
        self,
        pos,
        *,
        rotation: float = 0.0,
        equipment: Mapping[str, dict | None] | None = None,
        hidden_layers: int | None = None,
        main_hand: str = "right",
        pose: str = "standing",
        immovable: bool = False,
        hide_description: bool = False,
        description=None,
        name: str | None = None,
    ) -> None:
        """Place a decorative mannequin with its feet at ``pos``."""

        origin = _as_pos(pos)
        self._require_replaceable(origin, "mannequin")
        yaw = _check_range(rotation, 0.0, 360.0, "mannequin rotation")
        nbt: dict = {"Rotation": _float_list(yaw, 0.0)}
        if equipment:
            try:
                slots = equipment_nbt(equipment)
            except ItemError as exc:
                raise BuilderError(str(exc)) from exc
            if slots:
                nbt["equipment"] = slots
        if hidden_layers is not None:
            if (
                not _is_int(hidden_layers)
                or not 0 <= hidden_layers <= 127
            ):
                raise BuilderError(
                    "mannequin hidden_layers must be an integer from 0 to 127"
                )
            nbt["hidden_layers"] = Byte(hidden_layers)
        if main_hand not in ("left", "right"):
            raise BuilderError("mannequin main_hand must be 'left' or 'right'")
        nbt["main_hand"] = main_hand
        if pose not in MANNEQUIN_POSES:
            raise BuilderError(
                f"mannequin pose must be one of "
                f"{', '.join(MANNEQUIN_POSES)}, not {pose!r}"
            )
        nbt["pose"] = pose
        if immovable:
            nbt["immovable"] = True
        if hide_description:
            nbt["hide_description"] = True
        if description is not None:
            try:
                nbt["description"] = text_component(description)
            except ItemError as exc:
                raise BuilderError(str(exc)) from exc
        self.entity(
            (origin[0] + 0.5, float(origin[1]), origin[2] + 0.5),
            "minecraft:mannequin",
            nbt,
        )
        if name is not None:
            self.anchor(name, origin)

    def armor_stand(
        self,
        pos,
        *,
        rotation: float = 0.0,
        equipment: Mapping[str, dict | None] | None = None,
        pose: Mapping | None = None,
        arms: bool = False,
        invisible: bool = False,
        small: bool = False,
        base_plate: bool = True,
        marker: bool = False,
        name: str | None = None,
    ) -> None:
        """Place an armour stand with its feet at ``pos``."""

        origin = _as_pos(pos)
        self._require_replaceable(origin, "armor stand")
        yaw = _check_range(rotation, 0.0, 360.0, "armor stand rotation")
        nbt: dict = {"Rotation": _float_list(yaw, 0.0)}
        if equipment:
            try:
                slots = equipment_nbt(equipment)
            except ItemError as exc:
                raise BuilderError(str(exc)) from exc
            if slots:
                nbt["equipment"] = slots
        if pose:
            nbt["Pose"] = _pose(pose)
        if arms:
            nbt["ShowArms"] = True
        if invisible:
            nbt["Invisible"] = True
        if small:
            nbt["Small"] = True
        if not base_plate:
            nbt["NoBasePlate"] = True
        if marker:
            nbt["Marker"] = True
        self.entity(
            (origin[0] + 0.5, float(origin[1]), origin[2] + 0.5),
            "minecraft:armor_stand",
            nbt,
        )
        if name is not None:
            self.anchor(name, origin)

    def item_display(
        self,
        pos,
        *,
        item: dict,
        rotation: float = 0.0,
        translation=(0.0, 0.0, 0.0),
        scale=(1.0, 1.0, 1.0),
        left_rotation=(0.0, 0.0, 0.0, 1.0),
        right_rotation=(0.0, 0.0, 0.0, 1.0),
        item_display: str = "fixed",
        billboard: str = "fixed",
        brightness: Mapping | None = None,
        view_range: float | None = None,
        shadow_radius: float | None = None,
        shadow_strength: float | None = None,
        width: float | None = None,
        height: float | None = None,
        glow_color_override: int | None = None,
        interpolation_duration: int | None = None,
        teleport_duration: int | None = None,
        start_interpolation: int | None = None,
        name: str | None = None,
    ) -> None:
        """Place an item display at an exact relative position."""

        position = _float_pos(pos, "item display position")
        if item_display not in ITEM_DISPLAY_CONTEXTS:
            raise BuilderError(
                f"item_display must be one of "
                f"{', '.join(ITEM_DISPLAY_CONTEXTS)}, not {item_display!r}"
            )
        try:
            stack = validate_item_stack(item, where="item display")
        except ItemError as exc:
            raise BuilderError(str(exc)) from exc
        nbt: dict = {
            "item": stack,
            "item_display": item_display,
            "Rotation": _float_list(
                _check_range(rotation, 0.0, 360.0, "item display rotation"), 0.0
            ),
        }
        transform = _display_transform(
            translation=translation,
            scale=scale,
            left_rotation=left_rotation,
            right_rotation=right_rotation,
        )
        if transform is not None:
            nbt["transformation"] = transform
        _display_common(
            nbt,
            billboard=billboard,
            brightness=brightness,
            view_range=view_range,
            shadow_radius=shadow_radius,
            shadow_strength=shadow_strength,
            width=width,
            height=height,
            glow_color_override=glow_color_override,
            interpolation_duration=interpolation_duration,
            teleport_duration=teleport_duration,
            start_interpolation=start_interpolation,
        )
        spec = self.entity(position, "minecraft:item_display", nbt)
        if name is not None:
            self.anchor(name, spec.block_pos)

    def text_display(
        self,
        pos,
        *,
        text,
        rotation: float = 0.0,
        line_width: int = 200,
        background: int = 0x40000000,
        text_opacity: int = 255,
        shadow: bool = True,
        see_through: bool = False,
        default_background: bool = True,
        alignment: str = "center",
        billboard: str = "fixed",
        brightness: Mapping | None = None,
        view_range: float | None = None,
        shadow_radius: float | None = None,
        shadow_strength: float | None = None,
        width: float | None = None,
        height: float | None = None,
        glow_color_override: int | None = None,
        interpolation_duration: int | None = None,
        teleport_duration: int | None = None,
        start_interpolation: int | None = None,
        name: str | None = None,
    ) -> None:
        """Place a text display at an exact relative position."""

        position = _float_pos(pos, "text display position")
        if alignment not in TEXT_ALIGNMENTS:
            raise BuilderError(
                f"text alignment must be one of {', '.join(TEXT_ALIGNMENTS)}, "
                f"not {alignment!r}"
            )
        if not _is_int(line_width) or line_width < 0:
            raise BuilderError("text line_width must be a non-negative integer")
        if not _is_int(background):
            raise BuilderError("text background must be an integer")
        if not _is_int(text_opacity) or not 0 <= text_opacity <= 255:
            raise BuilderError("text_opacity must be an integer from 0 to 255")
        try:
            component = text_component(text)
        except ItemError as exc:
            raise BuilderError(str(exc)) from exc
        nbt: dict = {
            "text": component,
            "line_width": Int(line_width),
            "background": Int(background),
            "text_opacity": _unsigned_byte(text_opacity),
            "shadow": bool(shadow),
            "see_through": bool(see_through),
            "default_background": bool(default_background),
            "alignment": alignment,
            "Rotation": _float_list(
                _check_range(rotation, 0.0, 360.0, "text display rotation"), 0.0
            ),
        }
        _display_common(
            nbt,
            billboard=billboard,
            brightness=brightness,
            view_range=view_range,
            shadow_radius=shadow_radius,
            shadow_strength=shadow_strength,
            width=width,
            height=height,
            glow_color_override=glow_color_override,
            interpolation_duration=interpolation_duration,
            teleport_duration=teleport_duration,
            start_interpolation=start_interpolation,
        )
        spec = self.entity(position, "minecraft:text_display", nbt)
        if name is not None:
            self.anchor(name, spec.block_pos)

    def block_display(
        self,
        pos,
        *,
        block: str,
        rotation: float = 0.0,
        translation=(0.0, 0.0, 0.0),
        scale=(1.0, 1.0, 1.0),
        left_rotation=(0.0, 0.0, 0.0, 1.0),
        right_rotation=(0.0, 0.0, 0.0, 1.0),
        billboard: str = "fixed",
        brightness: Mapping | None = None,
        view_range: float | None = None,
        shadow_radius: float | None = None,
        shadow_strength: float | None = None,
        width: float | None = None,
        height: float | None = None,
        glow_color_override: int | None = None,
        interpolation_duration: int | None = None,
        teleport_duration: int | None = None,
        start_interpolation: int | None = None,
        name: str | None = None,
    ) -> None:
        """Place a block display at an exact relative position."""

        position = _float_pos(pos, "block display position")
        block_id, props = parse_block_state(block)
        validate_block_id_props(block_id, props, where="block display")
        state: dict = {"id": block_id}
        if props:
            state["properties"] = dict(sorted(props.items()))
        nbt: dict = {
            "block_state": state,
            "Rotation": _float_list(
                _check_range(rotation, 0.0, 360.0, "block display rotation"), 0.0
            ),
        }
        transform = _display_transform(
            translation=translation,
            scale=scale,
            left_rotation=left_rotation,
            right_rotation=right_rotation,
        )
        if transform is not None:
            nbt["transformation"] = transform
        _display_common(
            nbt,
            billboard=billboard,
            brightness=brightness,
            view_range=view_range,
            shadow_radius=shadow_radius,
            shadow_strength=shadow_strength,
            width=width,
            height=height,
            glow_color_override=glow_color_override,
            interpolation_duration=interpolation_duration,
            teleport_duration=teleport_duration,
            start_interpolation=start_interpolation,
        )
        spec = self.entity(position, "minecraft:block_display", nbt)
        if name is not None:
            self.anchor(name, spec.block_pos)
