#!/usr/bin/env python3
"""Structural and walkability audit for Minecraft 26.4 build recipes.

Run all builds::

    python3 tools/audit.py

Run one build::

    python3 tools/audit.py my_build

``tools/build.py`` runs the same audit before writing ``pack/``.
"""

from __future__ import annotations

import argparse
import heapq
import json
import sys
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Mapping

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.builder import RoomSpec  # noqa: E402
from tools.containers import (  # noqa: E402
    item_stack_reference_errors,
    spec_for_block,
)
from tools.entities import painting_backing_cell, painting_cells  # noqa: E402
from tools.items import DYE_COLORS, ItemError, validate_item_stack  # noqa: E402
from tools.loot import (  # noqa: E402
    LootError,
    load_and_register as load_loot_tables,
    validate_table_reference,
)
from tools.recipes import RecipeError, load_all  # noqa: E402
from tools.registry import (  # noqa: E402
    load_registry,
    validate_banner_pattern,
    validate_entity,
    validate_painting_variant,
)
from tools.structure import Build  # noqa: E402

AIR_BLOCKS = {"minecraft:air", "minecraft:cave_air", "minecraft:void_air"}
FLUIDS = {"minecraft:water", "minecraft:lava"}

PASSABLE_SUFFIXES = (
    "_banner",
    "_wall_banner",
    "_torch",
    "_wall_torch",
    "_lantern",
    "_chain",
    "_carpet",
    "_sign",
    "_wall_sign",
    "_hanging_sign",
    "_wall_hanging_sign",
    "_button",
    "_pressure_plate",
    "_sapling",
    "_flower",
    "_fern",
    "_grass",
    "_mushroom",
    "_coral",
    "_coral_fan",
    "_roots",
    "_sprouts",
    "_vine",
    "_lily_pad",
)

PASSABLE_IDS = {
    "minecraft:torch",
    "minecraft:soul_torch",
    "minecraft:redstone_torch",
    "minecraft:lantern",
    "minecraft:soul_lantern",
    "minecraft:redstone_wire",
    "minecraft:tripwire",
    "minecraft:moss_carpet",
    "minecraft:snow",
    "minecraft:light",
    "minecraft:structure_void",
}

SUPPORT_SUFFIXES = ("_slab", "_stairs")
SUPPORT_IDS = {
    "minecraft:dirt_path",
    "minecraft:farmland",
}

BARRIER_SUFFIXES = (
    "_fence",
    "_fence_gate",
    "_wall",
    "_pane",
    "_bars",
    "_door",
    "_trapdoor",
)

CAMPFIRES = {"minecraft:campfire", "minecraft:soul_campfire"}
FALLING_BLOCKS = {
    "minecraft:sand",
    "minecraft:red_sand",
    "minecraft:gravel",
    "minecraft:suspicious_sand",
    "minecraft:suspicious_gravel",
    "minecraft:concrete_powder",
    "minecraft:anvil",
    "minecraft:chipped_anvil",
    "minecraft:damaged_anvil",
    "minecraft:dragon_egg",
}

DIRECTION_VECTORS = {
    "north": (0, -1),
    "south": (0, 1),
    "west": (-1, 0),
    "east": (1, 0),
}

CLOCKWISE_DIRECTIONS = {
    "north": "east",
    "east": "south",
    "south": "west",
    "west": "north",
}
COUNTERCLOCKWISE_DIRECTIONS = {
    value: key for key, value in CLOCKWISE_DIRECTIONS.items()
}
OPPOSITE_CHEST_TYPES = {"left": "right", "right": "left"}

ITEM_FRAME_BACKING = {
    0: (0, 1, 0),   # down: attached above
    1: (0, -1, 0),  # up: attached below
    2: (0, 0, 1),   # north: attached south
    3: (0, 0, -1),  # south: attached north
    4: (1, 0, 0),   # west: attached east
    5: (-1, 0, 0),  # east: attached west
}

PAINTING_FACING_NAMES = {
    0: "south",
    1: "west",
    2: "north",
    3: "east",
}

MANNEQUIN_POSES = {
    "standing",
    "crouching",
    "swimming",
    "fall_flying",
    "sleeping",
}

DISPLAY_BILLBOARDS = {"fixed", "vertical", "horizontal", "center"}
ITEM_DISPLAY_CONTEXTS = {
    "none",
    "thirdperson_lefthand",
    "thirdperson_righthand",
    "firstperson_lefthand",
    "firstperson_righthand",
    "head",
    "gui",
    "ground",
    "fixed",
}
TEXT_ALIGNMENTS = {"left", "center", "right"}

Pos = tuple[int, int, int]
Size = tuple[int, int, int]


def _nbt_scalar(value):
    """Unwrap the typed scalar wrappers used by tools.nbt."""

    inner = getattr(value, "value", value)
    return inner if isinstance(inner, (bool, int, float, str)) else None


def _nbt_int(value, default: int | None = None) -> int | None:
    inner = _nbt_scalar(value)
    if isinstance(inner, bool) or not isinstance(inner, int):
        return default
    return inner


def _nbt_bool(value) -> bool:
    inner = _nbt_scalar(value)
    return inner is True or inner == 1


def _nbt_text(value) -> bool:
    return isinstance(value, str) or isinstance(value, dict)


def _item_stack_error(stack, where: str) -> str | None:
    try:
        validate_item_stack(stack, where=where)
    except ItemError as exc:
        return str(exc)
    references = item_stack_reference_errors(stack, where=where)
    return references[0] if references else None


def _direction(props: dict[str, str], default: str = "north") -> tuple[int, int]:
    return DIRECTION_VECTORS.get(props.get("facing", default), DIRECTION_VECTORS[default])


@dataclass(frozen=True)
class Issue:
    severity: str
    check: str
    message: str
    pos: Pos | None = None


@dataclass
class AuditReport:
    build: str
    size: Size
    block_count: int
    state_count: int
    issues: list[Issue] = field(default_factory=list)
    stats: dict[str, Any] = field(default_factory=dict)

    def add(
        self,
        severity: str,
        check: str,
        message: str,
        pos: Pos | None = None,
    ) -> None:
        self.issues.append(Issue(severity, check, message, pos))

    @property
    def errors(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == "error"]

    @property
    def warnings(self) -> list[Issue]:
        return [issue for issue in self.issues if issue.severity == "warning"]

    @property
    def passed(self) -> bool:
        return not self.errors

    def to_dict(self) -> dict[str, Any]:
        return {
            "build": self.build,
            "size": list(self.size),
            "block_count": self.block_count,
            "state_count": self.state_count,
            "passed": self.passed,
            "errors": len(self.errors),
            "warnings": len(self.warnings),
            "stats": self.stats,
            "issues": [
                {
                    "severity": issue.severity,
                    "check": issue.check,
                    "message": issue.message,
                    "pos": list(issue.pos) if issue.pos else None,
                }
                for issue in self.issues
            ],
        }


class BlockGrid:
    """Resolved block grid plus the audit's movement/support classification."""

    def __init__(self, build: Build):
        self.build = build
        # Resolve fence/wall/pane connections before counting states and
        # validating the final block ids.
        build._apply_connections()
        build.validate_metadata()
        registry = load_registry()
        if build.size is not None:
            self.size = build.size
        else:
            bounds = build.bounds()
            if bounds is None:
                raise ValueError(f"Build {build.name!r} is empty")
            high = bounds[1]
            self.size = (high[0] + 1, high[1] + 1, high[2] + 1)
        self.cells: dict[Pos, tuple[str, dict[str, str]]] = {}
        self.block_nbt: dict[Pos, dict] = {}
        for pos, (block_id, props, nbt) in build._blocks.items():
            resolved = registry.validate_block(
                block_id, props, where=f"build {build.name!r} at {pos}"
            )
            self.cells[pos] = (block_id, resolved)
            if nbt is not None:
                self.block_nbt[pos] = nbt
        self.entities = list(getattr(build, "entities", ()))

    def in_bounds(self, pos: Pos) -> bool:
        return all(0 <= pos[i] < self.size[i] for i in range(3))

    def get(self, pos: Pos) -> tuple[str, dict[str, str]] | None:
        return self.cells.get(pos)

    @staticmethod
    def block_passable(block_id: str, props: dict[str, str]) -> bool:
        if block_id in AIR_BLOCKS:
            return True
        if block_id in FLUIDS:
            return False
        if block_id in PASSABLE_IDS or block_id.startswith("minecraft:potted_"):
            return True
        if "hanging" in props and block_id.endswith("lantern"):
            # Lantern blocks (including copper variants) are passable
            # decorations; sea lanterns and jack o'lanterns are solid and do
            # not have a hanging property.
            return True
        if block_id.endswith(PASSABLE_SUFFIXES):
            return True
        if block_id.endswith("_door") or block_id.endswith("_fence_gate"):
            # Players can open doors and gates; closed gates still act as
            # railings for the railing check.
            return True
        if block_id.endswith("_trapdoor"):
            return props.get("open") == "true"
        return False

    @classmethod
    def block_standable(cls, block_id: str, props: dict[str, str]) -> bool:
        if block_id in AIR_BLOCKS or block_id in FLUIDS:
            return False
        if block_id in SUPPORT_IDS or block_id.endswith(SUPPORT_SUFFIXES):
            return True
        if block_id.endswith(BARRIER_SUFFIXES):
            return False
        if block_id.endswith("_bed") or block_id in CAMPFIRES:
            return False
        if block_id.startswith("minecraft:potted_"):
            return False
        if cls.block_passable(block_id, props):
            return False
        return True

    def passable(self, pos: Pos) -> bool:
        if not self.in_bounds(pos):
            return False
        cell = self.get(pos)
        if cell is None:
            # Unset positions may be terrain; treat them as passable for route
            # checks, but never as support.
            return True
        return self.block_passable(*cell)

    def standable(self, pos: Pos) -> bool:
        if not self.in_bounds(pos):
            return False
        cell = self.get(pos)
        if cell is None:
            return False
        return self.block_standable(*cell)

    def walkable(self, pos: Pos) -> bool:
        x, y, z = pos
        return (
            self.standable((x, y - 1, z))
            and self.passable(pos)
            and self.passable((x, y + 1, z))
        )

    def support(self, pos: Pos) -> tuple[str, dict[str, str]] | None:
        return self.get((pos[0], pos[1] - 1, pos[2]))

    def is_slab(self, pos: Pos) -> bool:
        cell = self.support(pos)
        return bool(cell and cell[0].endswith("_slab"))

    def is_floor_slab(self, pos: Pos) -> bool:
        """True for a slab laid directly on a floor, not a table top."""

        cell = self.support(pos)
        if cell is None or not cell[0].endswith("_slab"):
            return False
        below = self.get((pos[0], pos[1] - 2, pos[2]))
        if below is None:
            return False
        # A slab laid on a full floor is a low step/dais. A slab on a fence or
        # stair leg is a table top and must not become part of a walking route.
        return (
            self.block_standable(*below)
            and not below[0].endswith(("_stairs", "_slab"))
            and not self.block_passable(*below)
        )

    def is_full_floor(self, pos: Pos) -> bool:
        cell = self.support(pos)
        if cell is None:
            return False
        block_id, props = cell
        return (
            self.block_standable(block_id, props)
            and not block_id.endswith("_stairs")
            and not block_id.endswith("_slab")
        )

    def is_backing(self, pos: Pos) -> bool:
        """True for a set block that can back a wall-mounted decoration."""

        cell = self.get(pos)
        if cell is None:
            return False
        block_id, props = cell
        if block_id in AIR_BLOCKS or block_id in FLUIDS:
            return False
        return not self.block_passable(block_id, props)

    def is_barrier(self, pos: Pos) -> bool:
        """True for a cell that blocks movement or is a closed door/gate."""

        if not self.in_bounds(pos):
            return True
        cell = self.get(pos)
        if cell is None:
            return False
        block_id, props = cell
        if block_id in AIR_BLOCKS or block_id in FLUIDS:
            return False
        if block_id.endswith(("_door", "_fence_gate", "_trapdoor")):
            return props.get("open") != "true"
        return not self.block_passable(block_id, props)


def _audit_config(build: Build) -> Mapping[str, Any]:
    value = getattr(build, "audit", None)
    if value is None:
        return {}
    if not isinstance(value, Mapping):
        raise ValueError("AUDIT must be a map of walkability metadata")
    return value


def walkable_mode(build: Build) -> bool | None:
    """True, False, or None when the build did not declare walkability."""

    cfg = _audit_config(build)
    if getattr(build, "is_exterior", False):
        if cfg.get("walkable") is True:
            raise ValueError(
                "build declares both exterior() and AUDIT['walkable'] = True"
            )
        return False
    metadata = bool(
        getattr(build, "rooms", None)
        or getattr(build, "floors", None)
        or getattr(build, "entrance_pos", None) is not None
    )
    if "walkable" in cfg:
        value = bool(cfg["walkable"])
        if value is False and metadata:
            raise ValueError(
                "build declares AUDIT['walkable'] = False and layout metadata"
            )
        return value
    if metadata:
        return True
    return None


def collect_floors(build: Build) -> dict[str, int]:
    """Merge legacy AUDIT floors with Builder floor metadata."""

    cfg = _audit_config(build)
    floors: dict[str, int] = {}
    raw = cfg.get("floors") or {}
    if not isinstance(raw, Mapping):
        raise ValueError("AUDIT['floors'] must be a map of name: feet y")
    for name, level in raw.items():
        if isinstance(level, bool) or not isinstance(level, int):
            raise ValueError(f"floor {name!r} level must be an integer")
        floors[str(name)] = int(level)
    for name, spec in (getattr(build, "floors", None) or {}).items():
        level = int(spec.feet_y)
        if name in floors and floors[name] != level:
            raise ValueError(
                f"floor {name!r} is declared twice with different levels"
            )
        floors[str(name)] = level
    if len(set(floors.values())) != len(floors):
        raise ValueError("floors contain duplicate feet levels")
    return floors


def collect_room_specs(build: Build) -> dict[str, RoomSpec]:
    """Merge legacy AUDIT rooms with named Builder room metadata."""

    cfg = _audit_config(build)
    rooms: dict[str, RoomSpec] = {}
    raw = cfg.get("rooms") or {}
    if not isinstance(raw, Mapping):
        raise ValueError("AUDIT['rooms'] must be a map of room targets")
    for name, target in raw.items():
        try:
            pos = tuple(int(v) for v in target)
        except (TypeError, ValueError) as exc:
            raise ValueError(
                f"room {name!r} target must be three integers"
            ) from exc
        if len(pos) != 3:
            raise ValueError(f"room {name!r} target must be three integers")
        rooms[str(name)] = RoomSpec(str(name), (), None, pos)
    for name, spec in (getattr(build, "rooms", None) or {}).items():
        if name in rooms:
            raise ValueError(f"room {name!r} is declared twice")
        rooms[str(name)] = spec
    return rooms


def collect_entrance(build: Build) -> Pos | None:
    cfg = _audit_config(build)
    legacy = cfg.get("entrance")
    metadata = getattr(build, "entrance_pos", None)
    if legacy is not None:
        try:
            legacy_pos = tuple(int(v) for v in legacy)
        except (TypeError, ValueError) as exc:
            raise ValueError("AUDIT['entrance'] must be three integers") from exc
        if len(legacy_pos) != 3:
            raise ValueError("AUDIT['entrance'] must be three integers")
        if metadata is not None and tuple(metadata) != legacy_pos:
            raise ValueError(
                "build declares two different entrances; keep one source of truth"
            )
        return legacy_pos
    return tuple(metadata) if metadata is not None else None


def _within_boxes(pos: Pos, boxes: Iterable[tuple[Pos, Pos]]) -> bool:
    return any(
        all(low[i] <= pos[i] <= high[i] for i in range(3))
        for low, high in boxes
    )


def _room_center(spec: RoomSpec) -> tuple[float, float]:
    lows = [box[0] for box in spec.bounds]
    highs = [box[1] for box in spec.bounds]
    low_x = min(value[0] for value in lows)
    low_z = min(value[2] for value in lows)
    high_x = max(value[0] for value in highs)
    high_z = max(value[2] for value in highs)
    return ((low_x + high_x) / 2.0, (low_z + high_z) / 2.0)


def _nearest_door_distance(pos: Pos, doors: Iterable[Pos]) -> float:
    distances = [
        abs(pos[0] - door[0]) + abs(pos[2] - door[2]) for door in doors
    ]
    return float(min(distances)) if distances else 0.0


def resolve_room_targets(
    grid: BlockGrid,
    rooms: Mapping[str, RoomSpec],
    floors: Mapping[str, int],
) -> tuple[dict[str, Pos], set[str], list[Issue]]:
    """Resolve explicit and auto-picked room targets deterministically.

    Auto-picking prefers a two-by-two walkable patch near the room's centre,
    then prefers distance from doors and gates. The chosen cell is always a
    feet cell on the room's declared floor.
    """

    targets: dict[str, Pos] = {}
    auto: set[str] = set()
    issues: list[Issue] = []
    doors = [
        pos
        for pos, (block_id, props) in grid.cells.items()
        if (
            block_id.endswith("_door")
            and props.get("half") == "lower"
        )
        or block_id.endswith("_fence_gate")
    ]

    for name, spec in rooms.items():
        if spec.target is not None:
            targets[name] = tuple(spec.target)
            continue
        if not spec.bounds:
            issues.append(
                Issue(
                    "error",
                    "rooms",
                    f"room {name!r} has no target and no bounds for auto-picking",
                )
            )
            continue
        if spec.floor is None or spec.floor not in floors:
            issues.append(
                Issue(
                    "error",
                    "rooms",
                    f"room {name!r} needs a declared floor for auto-picking",
                )
            )
            continue
        y = floors[spec.floor]
        boxes = [
            box for box in spec.bounds if box[0][1] <= y <= box[1][1]
        ]
        if not boxes:
            issues.append(
                Issue(
                    "error",
                    "rooms",
                    f"room {name!r} bounds do not include floor "
                    f"{spec.floor!r} at y={y}",
                )
            )
            continue
        cells = sorted(
            {
                (x, y, z)
                for low, high in boxes
                for x in range(low[0], high[0] + 1)
                for z in range(low[2], high[2] + 1)
                if grid.in_bounds((x, y, z))
            }
        )
        walkable = [pos for pos in cells if grid.walkable(pos)]
        if not walkable:
            issues.append(
                Issue(
                    "error",
                    "rooms",
                    f"room {name!r} has no walkable target on floor "
                    f"{spec.floor!r}",
                    boxes[0][0],
                )
            )
            continue
        center_x, center_z = _room_center(spec)
        patches: list[tuple[float, float, int, int]] = []
        for x, _y, z in walkable:
            patch = ((x, y, z), (x + 1, y, z), (x, y, z + 1), (x + 1, y, z + 1))
            if not all(
                grid.in_bounds(pos)
                and grid.walkable(pos)
                and _within_boxes(pos, spec.bounds)
                for pos in patch
            ):
                continue
            center_distance = abs((x + 0.5) - center_x) + abs((z + 0.5) - center_z)
            door_distance = _nearest_door_distance((x, y, z), doors)
            patches.append((center_distance, -door_distance, x, z))
        if patches:
            _center_distance, _door_distance, x, z = min(patches)
            patch_cells = [
                (x, y, z),
                (x + 1, y, z),
                (x, y, z + 1),
                (x + 1, y, z + 1),
            ]
            target = min(
                patch_cells,
                key=lambda pos: (
                    abs(pos[0] - center_x) + abs(pos[2] - center_z),
                    pos[0],
                    pos[2],
                ),
            )
            targets[name] = target
            auto.add(name)
            continue
        target = min(
            walkable,
            key=lambda pos: (
                abs(pos[0] - center_x) + abs(pos[2] - center_z),
                -_nearest_door_distance(pos, doors),
                pos[0],
                pos[2],
            ),
        )
        targets[name] = target
        auto.add(name)
        issues.append(
            Issue(
                "warning",
                "rooms",
                f"room {name!r} has no two-by-two open target patch; "
                "the route width check may fail",
                target,
            )
        )
    return targets, auto, issues


def find_stair_flights(grid: BlockGrid) -> tuple[list[set[Pos]], set[Pos]]:
    """Group stair blocks into flights (same-level width + ascending links)."""

    stairs = {
        pos for pos, (block_id, _props) in grid.cells.items() if block_id.endswith("_stairs")
    }
    links: dict[Pos, set[Pos]] = {pos: set() for pos in stairs}
    for x, y, z in stairs:
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for dy in (0, 1):
                neighbor = (x + dx, y + dy, z + dz)
                if neighbor in stairs:
                    links[(x, y, z)].add(neighbor)
                    links[neighbor].add((x, y, z))

    seen: set[Pos] = set()
    flights: list[set[Pos]] = []
    for start in sorted(stairs):
        if start in seen:
            continue
        component = {start}
        seen.add(start)
        queue = deque([start])
        while queue:
            current = queue.popleft()
            for neighbor in links[current]:
                if neighbor not in seen:
                    seen.add(neighbor)
                    component.add(neighbor)
                    queue.append(neighbor)
        # Furniture stairs (single chairs) have one level and/or only a few
        # blocks; only multi-level runs are stair flights.
        if len({pos[1] for pos in component}) >= 2 and len(component) >= 3:
            flights.append(component)
    flights.sort(key=lambda flight: (min(p[1] for p in flight), min(p[0] for p in flight)))
    flight_stairs = {pos for flight in flights for pos in flight}
    return flights, flight_stairs


def can_step(grid: BlockGrid, current: Pos, target: Pos, flight_stairs: set[Pos]) -> bool:
    dy = target[1] - current[1]
    if dy == 0:
        return True
    if abs(dy) != 1:
        return False

    current_stair = (current[0], current[1] - 1, current[2]) in flight_stairs
    target_stair = (target[0], target[1] - 1, target[2]) in flight_stairs
    current_slab = grid.is_floor_slab(current)
    target_slab = grid.is_floor_slab(target)
    target_floor = grid.is_full_floor(target)

    if target_stair or target_slab:
        return True
    if (current_stair or current_slab) and target_floor:
        return True
    return False


def reachable_nodes(
    grid: BlockGrid, start: Pos, flight_stairs: set[Pos]
) -> tuple[set[Pos], dict[Pos, Pos | None]]:
    if not grid.walkable(start):
        return set(), {start: None}
    queue = deque([start])
    parent: dict[Pos, Pos | None] = {start: None}
    while queue:
        x, y, z = queue.popleft()
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for dy in (0, 1, -1):
                target = (x + dx, y + dy, z + dz)
                if target in parent:
                    continue
                if not grid.walkable(target):
                    continue
                if not can_step(grid, (x, y, z), target, flight_stairs):
                    continue
                parent[target] = (x, y, z)
                queue.append(target)
    return set(parent), parent


def find_entrance(grid: BlockGrid, audit_cfg: dict[str, Any]) -> Pos | None:
    configured = audit_cfg.get("entrance")
    if configured is not None:
        try:
            pos = tuple(int(v) for v in configured)
        except (TypeError, ValueError):
            return None
        return pos if len(pos) == 3 else None

    # Fall back to the lowest door and the first walkable cell beside it. New
    # builds should set Builder.entrance() explicitly.
    doors: list[tuple[Pos, dict[str, str]]] = []
    for pos, (block_id, props) in grid.cells.items():
        if block_id.endswith("_door") and props.get("half") == "lower":
            doors.append((pos, props))
    if not doors:
        return None
    lowest = min(pos[1] for pos, _props in doors)
    candidates: list[Pos] = []
    for (x, y, z), _props in doors:
        if y != lowest:
            continue
        for dx, dz in DIRECTION_VECTORS.values():
            candidate = (x + dx, y, z + dz)
            if grid.walkable(candidate):
                candidates.append(candidate)
    return min(candidates) if candidates else None


def has_landing_patch(
    grid: BlockGrid, all_stairs: set[Pos], steps: Iterable[Pos], level: int, dy: int
) -> bool:
    candidates: set[Pos] = set()
    for x, _y, z in steps:
        for ox in range(-3, 4):
            for oz in range(-3, 4):
                pos = (x + ox, level + dy, z + oz)
                if not grid.walkable(pos):
                    continue
                if (pos[0], pos[1] - 1, pos[2]) in all_stairs:
                    continue
                candidates.add(pos)
    for x, y, z in candidates:
        if all(
            (x + ax, y, z + az) in candidates
            for ax in (0, 1)
            for az in (0, 1)
        ):
            return True
    return False


def max_contiguous_run(coords: Iterable[tuple[int, int]]) -> int:
    coords = list(coords)
    best = 1
    for axis in (0, 1):
        groups: dict[int, list[int]] = {}
        for x, z in coords:
            key = z if axis == 0 else x
            value = x if axis == 0 else z
            groups.setdefault(key, []).append(value)
        for values in groups.values():
            values.sort()
            run = 1
            for previous, current in zip(values, values[1:]):
                run = run + 1 if current == previous + 1 else 1
                best = max(best, run)
    return best


def check_size(report: AuditReport, build: Build, grid: BlockGrid) -> None:
    if any(axis <= 0 for axis in grid.size):
        report.add("error", "size", f"invalid structure size {grid.size}")
        return
    report.stats["size"] = list(grid.size)
    report.stats["max_axis"] = max(grid.size)
    if max(grid.size) > 48:
        report.add(
            "warning",
            "size",
            f"structure is {'x'.join(map(str, grid.size))}; a structure block "
            "preview is limited to 48 blocks per axis (/place template still works)",
        )
    for pos in build._blocks:
        if not grid.in_bounds(pos):
            report.add("error", "size", "block is outside the declared structure size", pos)


def _block_state_error(state, registry) -> str | None:
    if isinstance(state, str):
        try:
            registry.validate_block_state(state)
        except ValueError as exc:
            return str(exc)
        return None
    if not isinstance(state, dict):
        return "block_state must be a block-state compound or string"
    block_id = _nbt_scalar(state.get("id", state.get("Name")))
    if not isinstance(block_id, str):
        return "block_state needs a string id"
    raw_props = state.get("properties", state.get("Properties", {}))
    if not isinstance(raw_props, dict):
        return "block_state properties must be a compound"
    props = {}
    for key, value in raw_props.items():
        text = _nbt_scalar(value)
        if not isinstance(text, str):
            return f"block_state property {key!r} must be a string"
        props[key] = text
    try:
        registry.validate_block(block_id, props, where="block display")
    except ValueError as exc:
        return str(exc)
    return None


def check_entities(report: AuditReport, grid: BlockGrid) -> None:
    entities = grid.entities
    report.stats["entities"] = len(entities)
    if not entities:
        return
    counts: dict[str, int] = {}
    registry = load_registry()

    for entity in entities:
        entity_id = getattr(entity, "entity_id", None)
        block_pos = getattr(entity, "block_pos", None)
        if not isinstance(entity_id, str) or block_pos is None:
            report.add("error", "entity", "invalid entity record")
            continue
        counts[entity_id] = counts.get(entity_id, 0) + 1
        if not all(
            isinstance(value, int) and not isinstance(value, bool)
            for value in block_pos
        ):
            report.add(
                "error", "entity", f"entity {entity_id!r} has invalid block position"
            )
            continue
        if not grid.in_bounds(block_pos):
            report.add(
                "error",
                "entity",
                f"entity {entity_id!r} is outside the structure bounds",
                block_pos,
            )
            continue
        try:
            validate_entity(entity_id, where=f"entity at {block_pos}")
        except ValueError as exc:
            report.add("error", "entity", str(exc), block_pos)
            continue
        nbt = getattr(entity, "nbt", {})
        if not isinstance(nbt, dict):
            report.add("error", "entity", "entity nbt must be a compound", block_pos)
            continue
        if entity_id != "minecraft:cushion" and not grid.passable(block_pos):
            report.add(
                "error",
                "entity",
                f"{entity_id} is inside a solid block",
                block_pos,
            )
            continue

        if entity_id in {"minecraft:item_frame", "minecraft:glow_item_frame"}:
            raw_block_pos = nbt.get("block_pos")
            if raw_block_pos is None:
                report.add(
                    "warning",
                    "entity",
                    "block-attached entity has no block_pos; placement will log an error",
                    block_pos,
                )
            else:
                values = getattr(raw_block_pos, "items", raw_block_pos)
                if not (
                    isinstance(values, (list, tuple))
                    and len(values) == 3
                    and all(
                        _nbt_int(value) is not None
                        for value in values
                    )
                ):
                    report.add(
                        "error",
                        "entity",
                        "block_pos must contain three integers",
                        block_pos,
                    )
            facing = _nbt_int(nbt.get("Facing"))
            if facing not in ITEM_FRAME_BACKING:
                report.add(
                    "error",
                    "entity",
                    "item frame needs a Facing value from 0 to 5",
                    block_pos,
                )
            else:
                dx, dy, dz = ITEM_FRAME_BACKING[facing]
                backing = (block_pos[0] + dx, block_pos[1] + dy, block_pos[2] + dz)
                cell = grid.get(backing)
                if cell is None:
                    report.add(
                        "warning",
                        "entity",
                        "item frame backing is unset terrain; not checked",
                        block_pos,
                    )
                elif not grid.is_backing(backing):
                    report.add(
                        "error",
                        "entity",
                        f"item frame has no solid backing: {cell[0]}",
                        block_pos,
                    )
            rotation = _nbt_int(nbt.get("ItemRotation"))
            if rotation is not None and not 0 <= rotation <= 7:
                report.add(
                    "error",
                    "entity",
                    "item frame rotation must be from 0 to 7",
                    block_pos,
                )
            item = nbt.get("Item")
            if item is not None:
                error = _item_stack_error(item, "item frame")
                if error:
                    report.add("error", "entity", error, block_pos)

        elif entity_id == "minecraft:painting":
            facing_value = _nbt_int(nbt.get("facing"))
            facing = PAINTING_FACING_NAMES.get(facing_value)
            variant = nbt.get("variant")
            if facing is None:
                report.add(
                    "error",
                    "entity",
                    "painting needs a facing value from 2 to 5",
                    block_pos,
                )
            elif not isinstance(variant, str):
                report.add(
                    "error",
                    "entity",
                    "painting needs a string variant",
                    block_pos,
                )
            else:
                try:
                    info = validate_painting_variant(variant, where="painting")
                except ValueError as exc:
                    report.add("error", "entity", str(exc), block_pos)
                    info = None
                if info is not None:
                    width = int(info["width"])
                    height = int(info["height"])
                    cells = painting_cells(block_pos, facing, width, height)
                    for cell in cells:
                        if not grid.in_bounds(cell):
                            report.add(
                                "error",
                                "entity",
                                f"painting cell {cell} is outside the structure",
                                cell,
                            )
                            continue
                        if not grid.passable(cell):
                            report.add(
                                "error",
                                "entity",
                                "painting intersects a solid block",
                                cell,
                            )
                        backing = painting_backing_cell(cell, facing)
                        backing_cell = grid.get(backing)
                        if backing_cell is None:
                            report.add(
                                "warning",
                                "entity",
                                "painting backing is unset terrain; not checked",
                                cell,
                            )
                        elif not grid.is_backing(backing):
                            report.add(
                                "error",
                                "entity",
                                f"painting has no solid backing: {backing_cell[0]}",
                                cell,
                            )

        elif entity_id == "minecraft:cushion":
            color = nbt.get("color", "white")
            if color not in DYE_COLORS:
                report.add(
                    "error",
                    "entity",
                    f"unknown cushion color {color!r}",
                    block_pos,
                )
            anchor = grid.get(block_pos)
            if anchor is None:
                report.add(
                    "warning",
                    "entity",
                    "cushion support block is unset terrain; not checked",
                    block_pos,
                )
            elif not grid.is_backing(block_pos):
                report.add(
                    "error",
                    "entity",
                    f"cushion is unsupported: block is {anchor[0]}",
                    block_pos,
                )

        elif entity_id == "minecraft:armor_stand":
            below = grid.get((block_pos[0], block_pos[1] - 1, block_pos[2]))
            if below is None:
                report.add(
                    "warning",
                    "entity",
                    "armor stand support below is unset terrain; not checked",
                    block_pos,
                )
            elif not grid.standable((block_pos[0], block_pos[1] - 1, block_pos[2])):
                report.add(
                    "error",
                    "entity",
                    f"armor stand is unsupported: block below is {below[0]}",
                    block_pos,
                )
            for offset in (0, 1):
                cell = (block_pos[0], block_pos[1] + offset, block_pos[2])
                if grid.in_bounds(cell) and not grid.passable(cell):
                    report.add(
                        "error",
                        "entity",
                        "armor stand is inside a solid block",
                        cell,
                    )
            slots = nbt.get("equipment")
            if isinstance(slots, dict):
                for slot, stack in slots.items():
                    error = _item_stack_error(
                        stack, f"armor stand equipment {slot!r}"
                    )
                    if error:
                        report.add("error", "entity", error, block_pos)
            for key in ("ArmorItems", "HandItems"):
                stacks = nbt.get(key)
                stacks = getattr(stacks, "items", stacks)
                if isinstance(stacks, (list, tuple)):
                    for stack in stacks:
                        if stack:
                            error = _item_stack_error(stack, f"armor stand {key}")
                            if error:
                                report.add("error", "entity", error, block_pos)
            if not _nbt_bool(nbt.get("Marker")) and grid.walkable(block_pos):
                report.add(
                    "warning",
                    "entity",
                    "armor stand occupies a walkable cell; move it or use marker=True",
                    block_pos,
                )

        elif entity_id == "minecraft:mannequin":
            below = grid.get((block_pos[0], block_pos[1] - 1, block_pos[2]))
            if below is None:
                report.add(
                    "warning",
                    "entity",
                    "mannequin support below is unset terrain; not checked",
                    block_pos,
                )
            elif not grid.standable(
                (block_pos[0], block_pos[1] - 1, block_pos[2])
            ):
                report.add(
                    "error",
                    "entity",
                    f"mannequin is unsupported: block below is {below[0]}",
                    block_pos,
                )
            for offset in (0, 1):
                cell = (block_pos[0], block_pos[1] + offset, block_pos[2])
                if grid.in_bounds(cell) and not grid.passable(cell):
                    report.add(
                        "error",
                        "entity",
                        "mannequin is inside a solid block",
                        cell,
                    )
            slots = nbt.get("equipment")
            if isinstance(slots, dict):
                for slot, stack in slots.items():
                    error = _item_stack_error(
                        stack, f"mannequin equipment {slot!r}"
                    )
                    if error:
                        report.add("error", "entity", error, block_pos)
            pose = nbt.get("pose", "standing")
            if pose not in MANNEQUIN_POSES:
                report.add(
                    "error",
                    "entity",
                    f"unknown mannequin pose {pose!r}",
                    block_pos,
                )
            main_hand = nbt.get("main_hand", "right")
            if main_hand not in ("left", "right"):
                report.add(
                    "error",
                    "entity",
                    f"unknown mannequin main_hand {main_hand!r}",
                    block_pos,
                )
            layers = _nbt_int(nbt.get("hidden_layers"))
            if layers is not None and not 0 <= layers <= 127:
                report.add(
                    "error",
                    "entity",
                    "mannequin hidden_layers must be from 0 to 127",
                    block_pos,
                )
            description = nbt.get("description")
            if description is not None and not _nbt_text(description):
                report.add(
                    "error",
                    "entity",
                    "mannequin description must be a text component",
                    block_pos,
                )
            if grid.walkable(block_pos):
                report.add(
                    "warning",
                    "entity",
                    "mannequin occupies a walkable cell; move it or make it a feature",
                    block_pos,
                )

        elif entity_id == "minecraft:item_display":
            display = nbt.get("item_display")
            if display is not None and display not in ITEM_DISPLAY_CONTEXTS:
                report.add(
                    "error",
                    "entity",
                    f"unknown item_display context {display!r}",
                    block_pos,
                )
            _check_display_common(report, nbt, block_pos)
            item = nbt.get("item")
            if item is None:
                report.add(
                    "warning",
                    "entity",
                    "item display has no item",
                    block_pos,
                )
            else:
                error = _item_stack_error(item, "item display")
                if error:
                    report.add("error", "entity", error, block_pos)

        elif entity_id == "minecraft:text_display":
            if not _nbt_text(nbt.get("text")):
                report.add(
                    "error",
                    "entity",
                    "text display needs a text component",
                    block_pos,
                )
            alignment = nbt.get("alignment")
            if alignment is not None and alignment not in TEXT_ALIGNMENTS:
                report.add(
                    "error",
                    "entity",
                    f"unknown text display alignment {alignment!r}",
                    block_pos,
                )
            _check_display_common(report, nbt, block_pos)

        elif entity_id == "minecraft:block_display":
            if "block_state" not in nbt:
                report.add(
                    "error",
                    "entity",
                    "block display needs block_state",
                    block_pos,
                )
            else:
                error = _block_state_error(nbt["block_state"], registry)
                if error:
                    report.add("error", "entity", error, block_pos)
            _check_display_common(report, nbt, block_pos)

    report.stats["entity_types"] = dict(sorted(counts.items()))


def _check_display_common(
    report: AuditReport, nbt: dict, block_pos: Pos
) -> None:
    billboard = nbt.get("billboard")
    if billboard is not None and billboard not in DISPLAY_BILLBOARDS:
        report.add(
            "error",
            "entity",
            f"unknown display billboard {billboard!r}",
            block_pos,
        )
    brightness = nbt.get("brightness")
    if isinstance(brightness, dict):
        for key in ("block", "sky"):
            value = _nbt_int(brightness.get(key))
            if value is None or not 0 <= value <= 15:
                report.add(
                    "error",
                    "entity",
                    f"display brightness {key} must be from 0 to 15",
                    block_pos,
                )
    elif brightness is not None:
        report.add(
            "error",
            "entity",
            "display brightness must be a compound",
            block_pos,
        )


def _check_sign_nbt(
    report: AuditReport, pos: Pos, nbt: dict | None, block_id: str
) -> None:
    if nbt is None:
        return
    expected = (
        "minecraft:hanging_sign"
        if block_id.endswith("_hanging_sign")
        else "minecraft:sign"
    )
    if "id" in nbt and nbt["id"] != expected:
        report.add(
            "error",
            "support",
            f"sign block entity id is {nbt['id']!r}, expected {expected!r}",
            pos,
        )
    for key in ("front_text", "back_text"):
        side = nbt.get(key)
        if side is None:
            continue
        if not isinstance(side, dict):
            report.add(
                "error", "support", f"sign {key} must be a compound", pos
            )
            continue
        messages = side.get("messages")
        messages = getattr(messages, "items", messages)
        if not isinstance(messages, (list, tuple)) or len(messages) != 4:
            report.add(
                "error",
                "support",
                f"sign {key} needs exactly four message lines",
                pos,
            )
        else:
            for index, message in enumerate(messages):
                if not _nbt_text(message):
                    report.add(
                        "error",
                        "support",
                        f"sign {key} line {index + 1} is not a text component",
                        pos,
                    )
        color = side.get("color", "black")
        if color not in DYE_COLORS:
            report.add(
                "error",
                "support",
                f"sign {key} has unknown color {color!r}",
                pos,
            )


def _check_banner_nbt(report: AuditReport, pos: Pos, nbt: dict | None) -> None:
    if nbt is None:
        return
    if "id" in nbt and nbt["id"] != "minecraft:banner":
        report.add(
            "error",
            "support",
            f"banner block entity id is {nbt['id']!r}",
            pos,
        )
    patterns = nbt.get("patterns")
    if patterns is None:
        return
    patterns = getattr(patterns, "items", patterns)
    if not isinstance(patterns, (list, tuple)):
        report.add("error", "support", "banner patterns must be a list", pos)
        return
    for index, entry in enumerate(patterns):
        if not isinstance(entry, dict):
            report.add(
                "error",
                "support",
                f"banner pattern {index + 1} must be a compound",
                pos,
            )
            continue
        pattern = entry.get("pattern")
        color = entry.get("color")
        try:
            if isinstance(pattern, str):
                validate_banner_pattern(pattern, where="banner pattern")
            else:
                raise ValueError(f"invalid banner pattern {pattern!r}")
        except ValueError as exc:
            report.add("error", "support", str(exc), pos)
        if color not in DYE_COLORS:
            report.add(
                "error",
                "support",
                f"banner pattern {index + 1} has unknown color {color!r}",
                pos,
            )


def _check_lectern_nbt(
    report: AuditReport, pos: Pos, nbt: dict | None, props: dict[str, str]
) -> None:
    if nbt is None:
        return
    if "id" in nbt and nbt["id"] != "minecraft:lectern":
        report.add(
            "error",
            "support",
            f"lectern block entity id is {nbt['id']!r}",
            pos,
        )
    book = nbt.get("Book")
    if book is not None:
        error = _item_stack_error(book, "lectern book")
        if error:
            report.add("error", "support", error, pos)
        else:
            item_id = book.get("id")
            if item_id not in {
                "minecraft:written_book",
                "minecraft:writable_book",
            }:
                report.add(
                    "error",
                    "support",
                    "lectern book must be a written or writable book",
                    pos,
                )
        if props.get("has_book") != "true":
            report.add(
                "error",
                "support",
                "lectern has a Book but has_book is false",
                pos,
            )
    page = nbt.get("Page")
    if page is not None:
        page_number = _nbt_int(page)
        if page_number is None or page_number < 0:
            report.add(
                "error",
                "support",
                "lectern Page must be a non-negative integer",
                pos,
            )


def _check_container_nbt(
    report: AuditReport,
    pos: Pos,
    block_id: str,
    props: dict[str, str],
    nbt: dict | None,
) -> None:
    spec = spec_for_block(block_id)
    if spec is None:
        return

    item_slots: set[int] = set()
    if nbt is None:
        if spec.occupied_state:
            for slot in range(spec.slots):
                if props.get(f"slot_{slot}_occupied") == "true":
                    report.add(
                        "error",
                        "container",
                        f"chiselled bookshelf slot {slot} is marked occupied "
                        "but has no Items",
                        pos,
                    )
        if spec.bottle_state:
            for slot in range(3):
                if props.get(f"has_bottle_{slot}") == "true":
                    report.add(
                        "error",
                        "container",
                        f"brewing stand bottle slot {slot} is marked filled "
                        "but has no Items",
                        pos,
                    )
        return
    if not isinstance(nbt, dict):
        report.add("error", "container", "container NBT must be a compound", pos)
        return
    if "id" in nbt and nbt["id"] != spec.block_entity:
        report.add(
            "error",
            "container",
            f"container block entity id is {nbt['id']!r}, "
            f"expected {spec.block_entity!r}",
            pos,
        )

    single_item_present = False
    if spec.single_item:
        if "Items" in nbt:
            report.add(
                "error",
                "container",
                "single-item container uses 'item', not 'Items'",
                pos,
            )
        single = nbt.get("item")
        if single is not None:
            if not isinstance(single, dict):
                report.add(
                    "error", "container", "container item must be a compound", pos
                )
            else:
                if "Slot" in single:
                    report.add(
                        "error",
                        "container",
                        "single-item containers must not use a Slot field",
                        pos,
                    )
                try:
                    validate_item_stack(
                        single,
                        where="container item",
                        max_count=spec.max_stack_size,
                    )
                except ItemError as exc:
                    report.add("error", "container", str(exc), pos)
                else:
                    single_item_present = True
                    for message in item_stack_reference_errors(
                        single, where="container item"
                    ):
                        report.add("error", "container", message, pos)
                    item_id = single.get("id")
                    if (
                        spec.allowed_items is not None
                        and item_id not in spec.allowed_items
                    ):
                        allowed = ", ".join(sorted(spec.allowed_items))
                        report.add(
                            "error",
                            "container",
                            f"container item {item_id!r} is not allowed; "
                            f"allowed: {allowed}",
                            pos,
                        )
    else:
        if "item" in nbt:
            report.add(
                "error",
                "container",
                "listed container uses 'Items', not 'item'",
                pos,
            )
        raw_items = nbt.get("Items")
        if raw_items is not None:
            raw_items = getattr(raw_items, "items", raw_items)
            if not isinstance(raw_items, (list, tuple)):
                report.add(
                    "error", "container", "container Items must be a list", pos
                )
            else:
                for index, entry in enumerate(raw_items):
                    if not isinstance(entry, dict):
                        report.add(
                            "error",
                            "container",
                            f"container item {index + 1} must be a compound",
                            pos,
                        )
                        continue
                    slot = _nbt_int(entry.get("Slot"))
                    if slot is None:
                        report.add(
                            "error",
                            "container",
                            f"container item {index + 1} needs an integer Slot",
                            pos,
                        )
                        continue
                    if not 0 <= slot < spec.slots:
                        report.add(
                            "error",
                            "container",
                            f"container slot {slot} is outside 0..{spec.slots - 1}",
                            pos,
                        )
                        continue
                    if slot in item_slots:
                        report.add(
                            "error",
                            "container",
                            f"container has duplicate slot {slot}",
                            pos,
                        )
                        continue
                    item_slots.add(slot)
                    try:
                        validate_item_stack(
                            entry,
                            where=f"container slot {slot}",
                            max_count=spec.max_stack_size,
                        )
                    except ItemError as exc:
                        report.add("error", "container", str(exc), pos)
                        continue
                    for message in item_stack_reference_errors(
                        entry, where=f"container slot {slot}"
                    ):
                        report.add("error", "container", message, pos)
                    item_id = entry.get("id")
                    if (
                        spec.allowed_items is not None
                        and item_id not in spec.allowed_items
                    ):
                        allowed = ", ".join(sorted(spec.allowed_items))
                        report.add(
                            "error",
                            "container",
                            f"container slot {slot} item {item_id!r} is not "
                            f"allowed; allowed: {allowed}",
                            pos,
                        )

    loot_table = nbt.get("LootTable")
    if loot_table is not None:
        if not spec.loot_table:
            report.add(
                "error",
                "container",
                f"{block_id!r} does not support loot tables",
                pos,
            )
        elif not isinstance(loot_table, str):
            report.add(
                "error", "container", "container LootTable must be a string", pos
            )
        else:
            try:
                validate_table_reference(loot_table, where="container")
            except ValueError as exc:
                report.add("error", "container", str(exc), pos)
        if item_slots or single_item_present:
            report.add(
                "error",
                "container",
                "container has both a loot table and item contents",
                pos,
            )

    seed = nbt.get("LootTableSeed")
    if seed is not None:
        value = _nbt_int(seed)
        if loot_table is None:
            report.add(
                "error",
                "container",
                "container has a LootTableSeed without a LootTable",
                pos,
            )
        elif value is None or not -(2**63) <= value < 2**63:
            report.add(
                "error",
                "container",
                "container LootTableSeed must be a signed 64-bit integer",
                pos,
            )

    if "align_items_to_bottom" in nbt:
        if not spec.align_items_to_bottom:
            report.add(
                "error",
                "container",
                f"{block_id!r} does not use align_items_to_bottom",
                pos,
            )
        else:
            value = _nbt_scalar(nbt["align_items_to_bottom"])
            if value not in (True, False, 0, 1):
                report.add(
                    "error",
                    "container",
                    "shelf align_items_to_bottom must be a boolean",
                    pos,
                )

    if "last_interacted_slot" in nbt:
        if not spec.last_interacted_slot:
            report.add(
                "error",
                "container",
                f"{block_id!r} does not use last_interacted_slot",
                pos,
            )
        else:
            value = _nbt_int(nbt["last_interacted_slot"])
            if value is None or not -1 <= value < spec.slots:
                report.add(
                    "error",
                    "container",
                    f"chiselled bookshelf last_interacted_slot must be from "
                    f"-1 to {spec.slots - 1}",
                    pos,
                )

    if spec.occupied_state:
        for slot in range(spec.slots):
            marked = props.get(f"slot_{slot}_occupied") == "true"
            if marked != (slot in item_slots):
                report.add(
                    "error",
                    "container",
                    f"chiselled bookshelf slot {slot} occupied state is "
                    f"{'true' if marked else 'false'} but "
                    f"{'has' if slot in item_slots else 'has no'} item",
                    pos,
                )
    if spec.bottle_state:
        for slot in range(3):
            marked = props.get(f"has_bottle_{slot}") == "true"
            if marked != (slot in item_slots):
                report.add(
                    "error",
                    "container",
                    f"brewing stand bottle slot {slot} state is "
                    f"{'true' if marked else 'false'} but "
                    f"{'has' if slot in item_slots else 'has no'} item",
                    pos,
                )


def _check_double_chest(
    report: AuditReport,
    grid: BlockGrid,
    pos: Pos,
    block_id: str,
    props: dict[str, str],
) -> None:
    spec = spec_for_block(block_id)
    if spec is None or not spec.double_chest:
        return
    chest_type = props.get("type", "single")
    if chest_type not in OPPOSITE_CHEST_TYPES:
        return
    facing = props.get("facing", "north")
    if facing not in CLOCKWISE_DIRECTIONS:
        return
    direction = (
        CLOCKWISE_DIRECTIONS[facing]
        if chest_type == "left"
        else COUNTERCLOCKWISE_DIRECTIONS[facing]
    )
    dx, dz = DIRECTION_VECTORS[direction]
    other_pos = (pos[0] + dx, pos[1], pos[2] + dz)
    other = grid.get(other_pos)
    if other is None:
        report.add(
            "error",
            "support",
            f"double chest half is missing its other half at {other_pos}",
            pos,
        )
        return
    other_id, other_props = other
    if other_id != block_id:
        report.add(
            "error",
            "support",
            f"double chest half connects to a different block: {other_id}",
            pos,
        )
    elif other_props.get("type") != OPPOSITE_CHEST_TYPES[chest_type]:
        report.add(
            "error",
            "support",
            f"double chest half connects to type "
            f"{other_props.get('type', 'single')!r}, expected "
            f"{OPPOSITE_CHEST_TYPES[chest_type]!r}",
            pos,
        )
    elif other_props.get("facing", "north") != facing:
        report.add(
            "error",
            "support",
            "double chest halves face different directions",
            pos,
        )


def check_containers(report: AuditReport, grid: BlockGrid) -> None:
    for pos, (block_id, props) in sorted(grid.cells.items()):
        if spec_for_block(block_id) is None:
            continue
        _check_container_nbt(
            report, pos, block_id, props, grid.block_nbt.get(pos)
        )
        _check_double_chest(report, grid, pos, block_id, props)


def check_support(report: AuditReport, grid: BlockGrid) -> None:
    counts: dict[str, int] = {}

    def count(kind: str) -> None:
        counts[kind] = counts.get(kind, 0) + 1

    def support_cell(pos: Pos) -> tuple[str, dict[str, str]] | None:
        return grid.get((pos[0], pos[1] - 1, pos[2]))

    def require_below(pos: Pos, kind: str) -> None:
        below = support_cell(pos)
        if below is None:
            report.add(
                "warning",
                "support",
                f"{kind} support below is unset terrain; not checked",
                pos,
            )
        elif not grid.standable((pos[0], pos[1] - 1, pos[2])):
            report.add(
                "error",
                "support",
                f"{kind} is unsupported: block below is {below[0]}",
                pos,
            )

    for pos, (block_id, props) in sorted(grid.cells.items()):
        x, y, z = pos
        nbt = grid.block_nbt.get(pos)
        if block_id.endswith("_wall_hanging_sign") or block_id.endswith(
            "_wall_sign"
        ):
            count("wall_sign")
            dx, dz = _direction(props)
            behind = grid.get((x - dx, y, z - dz))
            if behind is None:
                report.add(
                    "warning",
                    "support",
                    "wall sign backing is unset terrain; not checked",
                    pos,
                )
            elif not grid.is_backing((x - dx, y, z - dz)):
                report.add(
                    "error",
                    "support",
                    f"wall sign has no solid backing: {behind[0]}",
                    pos,
                )
            _check_sign_nbt(report, pos, nbt, block_id)
        elif block_id.endswith("_hanging_sign"):
            count("hanging_sign")
            above = grid.get((x, y + 1, z))
            if above is None:
                report.add(
                    "warning",
                    "support",
                    "hanging sign support above is unset terrain; not checked",
                    pos,
                )
            elif not (
                grid.is_backing((x, y + 1, z))
                or above[0].endswith("_chain")
            ):
                report.add(
                    "error",
                    "support",
                    f"hanging sign is unsupported: {above[0]}",
                    pos,
                )
            _check_sign_nbt(report, pos, nbt, block_id)
        elif block_id.endswith("_sign"):
            count("sign")
            below = support_cell(pos)
            if below is None:
                report.add(
                    "warning",
                    "support",
                    "sign support below is unset terrain; not checked",
                    pos,
                )
            elif not grid.is_backing((x, y - 1, z)):
                report.add(
                    "error",
                    "support",
                    f"standing sign is unsupported: {below[0]}",
                    pos,
                )
            _check_sign_nbt(report, pos, nbt, block_id)
        elif block_id == "minecraft:lectern":
            count("lectern")
            _check_lectern_nbt(report, pos, nbt, props)
        elif block_id.endswith("_door") and props.get("half") == "lower":
            count("door")
            require_below(pos, "door")
            upper = grid.get((x, y + 1, z))
            if upper is None or not upper[0].endswith("_door"):
                report.add("error", "support", "door is missing its upper half", pos)
            elif upper[1].get("half") != "upper":
                report.add("error", "support", "door upper half has the wrong half state", pos)
            elif (
                upper[1].get("facing") != props.get("facing")
                or upper[1].get("hinge") != props.get("hinge")
            ):
                report.add("error", "support", "door halves disagree", pos)
            dx, dz = _direction(props)
            for direction in (1, -1):
                for head in (0, 1):
                    beside = (x + dx * direction, y + head, z + dz * direction)
                    if grid.in_bounds(beside) and not grid.passable(beside):
                        report.add(
                            "error",
                            "support",
                            "doorway is blocked by a solid block",
                            beside,
                        )
        elif block_id.endswith("_bed"):
            count("bed")
            dx, dz = _direction(props)
            if props.get("part") == "head":
                dx, dz = -dx, -dz
            other = grid.get((x + dx, y, z + dz))
            if other is None or not other[0].endswith("_bed"):
                report.add(
                    "error",
                    "support",
                    f"bed is missing its counterpart at {(x + dx, y, z + dz)}",
                    pos,
                )
                continue
            if other[0] != block_id:
                report.add("error", "support", "bed halves use different block ids", pos)
            if other[1].get("part") == props.get("part"):
                report.add("error", "support", "bed has two parts with the same half", pos)
            for part in (pos, (x + dx, y, z + dz)):
                below = support_cell(part)
                if below is None:
                    report.add(
                        "warning",
                        "support",
                        "bed support below is unset terrain; not checked",
                        part,
                    )
                elif not grid.standable((part[0], part[1] - 1, part[2])):
                    report.add(
                        "error",
                        "support",
                        f"bed is unsupported: block below is {below[0]}",
                        part,
                    )
                if not (
                    grid.passable((part[0], part[1] + 1, part[2]))
                    and grid.passable((part[0], part[1] + 2, part[2]))
                ):
                    report.add("error", "support", "bed lacks two-block headroom", part)
        elif block_id.startswith("minecraft:potted_"):
            count("potted")
            require_below(pos, "potted plant")
        elif block_id.endswith("_wall_banner"):
            count("wall_banner")
            dx, dz = _direction(props)
            behind = grid.get((x - dx, y, z - dz))
            if behind is None:
                report.add(
                    "warning",
                    "support",
                    "wall banner backing is unset terrain; not checked",
                    pos,
                )
            elif not grid.standable((x - dx, y, z - dz)):
                report.add(
                    "error",
                    "support",
                    f"wall banner has no solid backing: {behind[0]}",
                    pos,
                )
            _check_banner_nbt(report, pos, nbt)
        elif block_id.endswith("_banner"):
            count("banner")
            below = support_cell(pos)
            if below is None:
                report.add(
                    "warning",
                    "support",
                    "banner support below is unset terrain; not checked",
                    pos,
                )
            elif not (
                grid.standable((x, y - 1, z))
                or below[0].endswith(("_fence", "_wall"))
            ):
                report.add(
                    "error",
                    "support",
                    f"standing banner is unsupported: {below[0]}",
                    pos,
                )
            _check_banner_nbt(report, pos, nbt)
        elif block_id.endswith("_wall_torch"):
            count("wall_torch")
            dx, dz = _direction(props)
            behind = grid.get((x - dx, y, z - dz))
            if behind is None:
                report.add(
                    "warning",
                    "support",
                    "wall torch backing is unset terrain; not checked",
                    pos,
                )
            elif not grid.standable((x - dx, y, z - dz)):
                report.add(
                    "error",
                    "support",
                    f"wall torch has no solid backing: {behind[0]}",
                    pos,
                )
        elif block_id in {
            "minecraft:torch",
            "minecraft:soul_torch",
            "minecraft:redstone_torch",
        }:
            count("torch")
            require_below(pos, "torch")
        elif block_id in CAMPFIRES:
            count("campfire")
            require_below(pos, "campfire")
        elif "hanging" in props and block_id.endswith("lantern"):
            count("lantern")
            if props.get("hanging") == "true":
                above = grid.get((x, y + 1, z))
                if above is None:
                    report.add(
                        "warning",
                        "support",
                        "hanging lantern support above is unset terrain; not checked",
                        pos,
                    )
                elif not (
                    grid.standable((x, y + 1, z))
                    or above[0].endswith("_chain")
                ):
                    report.add(
                        "error",
                        "support",
                        f"hanging lantern is unsupported: {above[0]}",
                        pos,
                    )
            else:
                below = support_cell(pos)
                if below is None:
                    report.add(
                        "warning",
                        "support",
                        "lantern support below is unset terrain; not checked",
                        pos,
                    )
                elif not (
                    grid.standable((x, y - 1, z))
                    or below[0].endswith(("_fence", "_wall"))
                ):
                    report.add(
                        "error",
                        "support",
                        f"lantern is unsupported: {below[0]}",
                        pos,
                    )
        elif block_id.endswith("_chain"):
            count("chain")
            above = grid.get((x, y + 1, z))
            if above is None:
                report.add(
                    "warning",
                    "support",
                    "chain support above is unset terrain; not checked",
                    pos,
                )
            elif not (
                grid.standable((x, y + 1, z)) or above[0].endswith("_chain")
            ):
                report.add(
                    "error",
                    "support",
                    f"chain is unsupported: {above[0]}",
                    pos,
                )

    report.stats["support"] = counts


def check_fluids_and_falling(report: AuditReport, grid: BlockGrid) -> None:
    fluids = 0
    falling = 0
    for pos, (block_id, props) in sorted(grid.cells.items()):
        x, y, z = pos
        if block_id in FLUIDS:
            fluids += 1
            try:
                level = int(props.get("level", "0"))
            except ValueError:
                level = 0
            if level != 0:
                report.add(
                    "error",
                    "fluid",
                    f"flowing fluid with level {level}; use a source or enclose it",
                    pos,
                )
            for dx, dy, dz in ((1, 0, 0), (-1, 0, 0), (0, 0, 1), (0, 0, -1), (0, -1, 0)):
                neighbor = (x + dx, y + dy, z + dz)
                cell = grid.get(neighbor)
                if cell is None:
                    continue
                if cell[0] in AIR_BLOCKS or grid.block_passable(*cell):
                    report.add(
                        "error",
                        "fluid",
                        f"fluid can flow into {neighbor} ({cell[0]}); enclose it",
                        pos,
                    )
        elif block_id in FALLING_BLOCKS:
            falling += 1
            below = grid.get((x, y - 1, z))
            if below is not None and not grid.standable((x, y - 1, z)):
                report.add(
                    "error",
                    "falling",
                    f"falling block has no support below: {below[0]}",
                    pos,
                )
    report.stats["fluids"] = fluids
    report.stats["falling_blocks"] = falling


def check_stairs(
    report: AuditReport,
    grid: BlockGrid,
    flights: list[set[Pos]],
    all_stairs: set[Pos],
) -> None:
    report.stats["stair_flights"] = len(flights)
    report.stats["stair_steps"] = sum(len(flight) for flight in flights)
    for flight in flights:
        levels: dict[int, list[Pos]] = {}
        for pos in flight:
            levels.setdefault(pos[1], []).append(pos)
        ys = sorted(levels)

        for level in ys:
            width = max_contiguous_run((pos[0], pos[2]) for pos in levels[level])
            if width < 2:
                report.add(
                    "error",
                    "stairs",
                    f"stair flight is only {width} block wide at y={level}",
                    min(levels[level]),
                )

        for pos in sorted(flight):
            x, y, z = pos
            if not (
                grid.passable((x, y + 1, z))
                and grid.passable((x, y + 2, z))
                and grid.passable((x, y + 3, z))
            ):
                report.add(
                    "error",
                    "stairs",
                    "stair step lacks three-block headroom",
                    pos,
                )

        bottom = min(ys)
        top = max(ys)
        if not has_landing_patch(grid, all_stairs, levels[bottom], bottom, 0):
            report.add(
                "error",
                "stairs",
                "stair flight has no two-by-two bottom landing",
                min(levels[bottom]),
            )
        if not has_landing_patch(grid, all_stairs, levels[top], top, 1):
            report.add(
                "error",
                "stairs",
                "stair flight has no two-by-two top landing",
                min(levels[top]),
            )


def check_railings(
    report: AuditReport,
    grid: BlockGrid,
    reachable: set[Pos],
    flight_stairs: set[Pos],
) -> None:
    errors: set[Pos] = set()
    for pos in sorted(reachable):
        x, y, z = pos
        if (x, y - 1, z) in flight_stairs:
            # The arrival/exit edge of a stair flight is intentionally open.
            continue
        cell = grid.get(pos)
        if cell is not None and (
            cell[0].endswith(("_door", "_fence_gate")) or grid.is_barrier(pos)
        ):
            # A door or fence gate is the access/threshold itself. It is
            # accepted whether it is open or closed; the player can close it
            # when the opening is not in use.
            continue
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = (x + dx, y, z + dz)
            if neighbor in reachable:
                continue
            if grid.is_barrier(neighbor):
                continue
            if not grid.passable(neighbor):
                continue
            if grid.standable((neighbor[0], neighbor[1] - 1, neighbor[2])):
                # A normal floor cell that simply was not reached from this
                # side; it is not a hole.
                continue
            drop = None
            # A one-block drop is a normal step or a low bench/table edge,
            # not an open stairwell.
            for depth in range(2, 9):
                lower = (neighbor[0], neighbor[1] - depth, neighbor[2])
                if grid.walkable(lower):
                    drop = lower
                    break
                cell = grid.get(lower)
                if cell is None:
                    continue
                if cell[0].endswith("_stairs"):
                    drop = lower
                    break
                if not grid.block_passable(*cell):
                    # A solid floor or ceiling blocks the shaft; this is not
                    # an open drop.
                    break
            if drop is not None and neighbor not in errors:
                errors.add(neighbor)
                report.add(
                    "error",
                    "railing",
                    f"unrailed drop at {neighbor}; add a fence or wall, "
                    f"or make the edge a stair landing",
                    neighbor,
                )
    report.stats["unrailed_drops"] = len(errors)


def is_wide(grid: BlockGrid, pos: Pos) -> bool:
    x, y, z = pos
    for ox in (x - 1, x):
        for oz in (z - 1, z):
            if all(
                grid.walkable((ox + ax, y, oz + az))
                for ax in (0, 1)
                for az in (0, 1)
            ):
                return True
    return False


def route_cell_exempt(grid: BlockGrid, pos: Pos, flight_stairs: set[Pos]) -> bool:
    """True for cells that do not need two-wide route width."""

    if (pos[0], pos[1] - 1, pos[2]) in flight_stairs:
        return True
    cell = grid.get(pos)
    return bool(
        cell
        and (
            cell[0].endswith("_door")
            or cell[0].endswith("_fence_gate")
        )
    )


def best_room_path(
    grid: BlockGrid,
    entrance: Pos,
    target: Pos,
    reachable: set[Pos],
    flight_stairs: set[Pos],
) -> list[Pos] | None:
    """Return the intended two-wide route from the entrance to a room target.

    Dijkstra with a narrow-cell penalty finds the intended two-wide route
    instead of a shortest-path squeeze through furniture. ``None`` means there
    is no usable route.
    """

    distances: dict[Pos, int] = {entrance: 0}
    previous: dict[Pos, Pos | None] = {entrance: None}
    queue: list[tuple[int, Pos]] = [(0, entrance)]
    while queue:
        distance, current = heapq.heappop(queue)
        if distance != distances[current]:
            continue
        x, y, z = current
        for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            for dy in (0, 1, -1):
                neighbor = (x + dx, y + dy, z + dz)
                if neighbor not in reachable:
                    continue
                if not can_step(grid, current, neighbor, flight_stairs):
                    continue
                cost = 1 + (
                    0
                    if route_cell_exempt(grid, neighbor, flight_stairs)
                    or is_wide(grid, neighbor)
                    else 50
                )
                next_distance = distance + cost
                if next_distance < distances.get(neighbor, 10**9):
                    distances[neighbor] = next_distance
                    previous[neighbor] = current
                    heapq.heappush(queue, (next_distance, neighbor))

    if target not in previous:
        return None
    path: list[Pos] = []
    current: Pos | None = target
    while current is not None:
        path.append(current)
        current = previous[current]
    path.reverse()
    return path


def check_rooms_and_width(
    report: AuditReport,
    grid: BlockGrid,
    entrance: Pos,
    rooms: dict[str, Pos],
    reachable: set[Pos],
    flight_stairs: set[Pos],
) -> None:
    report.stats["rooms"] = len(rooms)
    report.stats["rooms_reachable"] = 0
    if not rooms:
        report.add(
            "warning",
            "walkability",
            "no room targets configured; add Builder.room() or AUDIT['rooms'] "
            "to check reachability",
        )
        return

    for name, target in rooms.items():
        if not grid.walkable(target):
            report.add(
                "error",
                "rooms",
                f"room {name!r} target is not walkable",
                target,
            )
            continue
        if target not in reachable:
            report.add(
                "error",
                "rooms",
                f"room {name!r} is not reachable from the entrance",
                target,
            )
            continue
        report.stats["rooms_reachable"] += 1

        path = best_room_path(grid, entrance, target, reachable, flight_stairs)
        if path is None:
            report.add(
                "error",
                "rooms",
                f"room {name!r} has no usable route from the entrance",
                target,
            )
            continue
        narrow = [
            pos
            for pos in path
            if not route_cell_exempt(grid, pos, flight_stairs)
            and not is_wide(grid, pos)
        ]
        if narrow:
            shown = ", ".join(str(pos) for pos in narrow[:5])
            more = f" (+{len(narrow) - 5} more)" if len(narrow) > 5 else ""
            report.add(
                "error",
                "width",
                f"main route to {name!r} is only one block wide at {shown}{more}",
                narrow[0],
            )


def check_walkability(report: AuditReport, build: Build, grid: BlockGrid) -> None:
    configured = collect_entrance(build)
    entrance = find_entrance(
        grid, {"entrance": configured} if configured is not None else {}
    )
    if entrance is None:
        report.add(
            "error",
            "walkability",
            "no entrance configured and no usable door was found; "
            "add Builder.entrance() or AUDIT['entrance']",
        )
        return
    if not grid.in_bounds(entrance):
        report.add("error", "walkability", "configured entrance is out of bounds", entrance)
        return
    if not grid.walkable(entrance):
        report.add(
            "error",
            "walkability",
            "configured entrance does not have two blocks of clear headroom",
            entrance,
        )
        return

    flights, flight_stairs = find_stair_flights(grid)
    all_stairs = {
        pos for pos, (block_id, _props) in grid.cells.items() if block_id.endswith("_stairs")
    }
    reachable, _parent = reachable_nodes(grid, entrance, flight_stairs)
    report.stats["reachable_nodes"] = len(reachable)
    report.stats["flight_stairs"] = len(flight_stairs)
    report.stats["furniture_stairs"] = len(all_stairs - flight_stairs)
    report.stats["stair_flights"] = len(flights)

    floors = collect_floors(build)
    room_specs = collect_room_specs(build)
    rooms, auto, issues = resolve_room_targets(grid, room_specs, floors)
    for issue in issues:
        report.issues.append(issue)
    report.stats["room_targets"] = dict(rooms)
    report.stats["auto_targets"] = sorted(auto)
    check_rooms_and_width(report, grid, entrance, rooms, reachable, flight_stairs)
    check_stairs(report, grid, flights, all_stairs)
    check_railings(report, grid, reachable, flight_stairs)


def audit_build(build: Build) -> AuditReport:
    grid = BlockGrid(build)
    seen_states = {
        (block_id, tuple(sorted(props.items())))
        for block_id, props in grid.cells.values()
    }
    report = AuditReport(
        build=build.name,
        size=grid.size,
        block_count=len(grid.cells),
        state_count=len(seen_states),
    )

    check_size(report, build, grid)
    check_support(report, grid)
    check_containers(report, grid)
    check_fluids_and_falling(report, grid)
    check_entities(report, grid)

    mode = walkable_mode(build)
    if mode is None:
        report.add(
            "warning",
            "walkability",
            "no Builder layout metadata or AUDIT block configured; "
            "only structural checks ran",
        )
    elif mode:
        check_walkability(report, build, grid)
    return report


def format_report(report: AuditReport, *, verbose: bool = False) -> str:
    size = "x".join(str(v) for v in report.size)
    stats: list[str] = []
    if "rooms" in report.stats:
        stats.append(
            f"{report.stats.get('rooms_reachable', 0)}/{report.stats['rooms']} rooms"
        )
    if "stair_flights" in report.stats:
        stats.append(
            f"{report.stats['stair_flights']} stair flights "
            f"({report.stats.get('stair_steps', 0)} steps)"
        )
    if "reachable_nodes" in report.stats:
        stats.append(f"{report.stats['reachable_nodes']} reachable cells")
    if "support" in report.stats and report.stats["support"]:
        support = ", ".join(
            f"{count} {kind}" for kind, count in sorted(report.stats["support"].items())
        )
        stats.append(f"support: {support}")
    if "fluids" in report.stats or "falling_blocks" in report.stats:
        stats.append(
            f"{report.stats.get('fluids', 0)} fluids, "
            f"{report.stats.get('falling_blocks', 0)} falling blocks"
        )
    if report.stats.get("entities"):
        types = report.stats.get("entity_types") or {}
        type_text = ", ".join(
            f"{count} {name.split(':', 1)[-1].replace('_', ' ')}"
            for name, count in sorted(types.items())
        )
        stats.append(f"{report.stats['entities']} entities ({type_text})")

    status = "PASS" if report.passed else "FAIL"
    lines = [
        f"{report.build:<24} {size:<10} {report.block_count:>7,} blocks  "
        f"{report.state_count:>4} states  {status}"
    ]
    if stats:
        lines.append("  " + "; ".join(stats))
    for issue in report.issues:
        if issue.severity == "note" and not verbose:
            continue
        location = f" at {issue.pos}" if issue.pos else ""
        lines.append(
            f"  {issue.severity:<7} {issue.check}: {issue.message}{location}"
        )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit Minecraft 26.4 build recipes")
    parser.add_argument("builds", nargs="*", help="Build name(s), default: all")
    parser.add_argument("--json", action="store_true", help="Emit JSON")
    parser.add_argument("--strict", action="store_true", help="Fail on warnings too")
    parser.add_argument("--verbose", action="store_true", help="Show notes and details")
    args = parser.parse_args(argv)

    try:
        loot_tables = load_loot_tables()
    except LootError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    try:
        builds = load_all()
    except RecipeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    if args.builds:
        wanted = set(args.builds)
        known = {build.name for build in builds}
        missing = sorted(wanted - known)
        if missing:
            print(f"error: unknown build(s): {', '.join(missing)}", file=sys.stderr)
            return 1
        builds = [build for build in builds if build.name in wanted]

    reports = [audit_build(build) for build in builds]
    failed = any(not report.passed for report in reports)
    if args.strict and any(report.warnings for report in reports):
        failed = True

    if args.json:
        print(json.dumps([report.to_dict() for report in reports], indent=2))
    else:
        print(
            f"Minecraft 26.4 audit ({len(reports)} build(s), "
            f"{len(loot_tables)} loot table(s))"
        )
        for report in reports:
            print(format_report(report, verbose=args.verbose))
        errors = sum(len(report.errors) for report in reports)
        warnings = sum(len(report.warnings) for report in reports)
        print(f"{errors} error(s), {warnings} warning(s)")

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
