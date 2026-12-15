"""Generated floor plans, isometric views and reports for build recipes.

Everything here is build-agnostic: the inputs are builds loaded from
``builds/**/*.py`` and site declarations loaded from ``sites/*.py``. Legacy
``AUDIT`` metadata is still accepted.

Previews are written by::

    python3 tools/build.py --preview
    python3 tools/build.py --preview my_build

The module is a library; the build command is the only entry point. Only the
standard library is used.
"""

from __future__ import annotations

import hashlib
import math
import re
from collections import Counter, defaultdict
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Iterable, Mapping, Sequence
from xml.sax.saxutils import escape

from tools.audit import (
    AIR_BLOCKS,
    AuditReport,
    BlockGrid,
    audit_build,
    best_room_path,
    collect_entrance,
    collect_floors,
    collect_room_specs,
    find_entrance,
    find_stair_flights,
    reachable_nodes,
    resolve_room_targets,
    walkable_mode,
)
from tools.registry import DATA_VERSION, MINECRAFT_VERSION
from tools.site import Site
from tools.structure import Build

PREVIEWS_DIR = Path(__file__).resolve().parents[1] / "previews"

Pos = tuple[int, int, int]
Size = tuple[int, int, int]
Offset = tuple[int, int, int]

PLAN_CELL = 18
ISO_X = math.sqrt(3.0) / 2.0
ISO_Y = 0.5


class PreviewError(RuntimeError):
    """A build cannot be previewed or a site declaration is invalid."""


# ---------------------------------------------------------------------------
# Analysis
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MaterialCount:
    block_id: str
    count: int
    states: int


@dataclass
class Floor:
    index: int
    label: str
    feet_y: int
    band_top: int
    rooms: dict[str, Pos]
    plan_name: str

    def contains(self, y: int) -> bool:
        return self.feet_y <= y < self.band_top


@dataclass(frozen=True)
class Opening:
    kind: str
    label: str
    cells: tuple[Pos, ...]
    center_x: float
    center_z: float
    feet_y: int
    name: str | None = None


@dataclass
class Analysis:
    build: Build
    grid: BlockGrid
    size: Size
    volume: int
    set_cells: int
    air_cells: int
    untouched_cells: int
    non_air_cells: int
    distinct_states: int
    materials: list[MaterialCount]
    occupied_min: Pos | None
    occupied_max: Pos | None
    entrance: Pos | None
    reachable: set[Pos]
    flights: list[set[Pos]]
    flight_stairs: set[Pos]
    routes: dict[str, list[Pos]]
    floors: list[Floor]
    openings: list[Opening]
    room_targets: dict[str, Pos]
    room_sources: dict[str, str]
    room_floors: dict[str, str | None]
    entities: list
    entity_counts: dict[str, int]


@dataclass
class ResolvedSite:
    declaration: Site
    members: list[tuple[Build, Offset]]


@dataclass
class PreviewBundle:
    """Rendered preview files, relative to ``previews/``."""

    files: dict[Path, str]
    build_names: set[str]
    site_names: set[str]
    full: bool


def _is_air(block_id: str) -> bool:
    return block_id in AIR_BLOCKS


def _display_name(name: str) -> str:
    return re.sub(r"[_\-.]+", " ", name).strip().title()


def _slug(text: str) -> str:
    value = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return value or "plan"


def _signed(value: int) -> str:
    if value > 0:
        return f"+{value}"
    return str(value)


def _resolve_floors(
    grid: BlockGrid,
    floors_cfg: Mapping[str, int],
    rooms: dict[str, Pos],
    walkable: bool,
) -> list[Floor]:
    """Resolve plan levels from metadata, room targets, or the whole build."""

    size_y = grid.size[1]
    if not walkable:
        return [Floor(1, "Whole build", 0, size_y, {}, "plan")]

    entries: list[tuple[str, int]] = []
    if floors_cfg:
        for label, level in floors_cfg.items():
            if not isinstance(label, str) or not label.strip():
                raise PreviewError("floor names must be non-empty strings")
            if isinstance(level, bool) or not isinstance(level, int):
                raise PreviewError(f"floor {label!r} level must be an integer")
            if not 0 <= level < size_y:
                raise PreviewError(
                    f"floor {label!r} level {level} is outside the build height"
                )
            entries.append((label.strip(), level))
        if len({level for _label, level in entries}) != len(entries):
            raise PreviewError("floors contain duplicate feet levels")
        entries.sort(key=lambda item: (item[1], item[0]))
    elif rooms:
        levels = sorted({pos[1] for pos in rooms.values()})
        entries = [(f"Floor {index}", level) for index, level in enumerate(levels, 1)]
    else:
        return [Floor(1, "Whole build", 0, size_y, {}, "plan")]

    floors: list[Floor] = []
    used_names: set[str] = set()
    for index, (label, feet_y) in enumerate(entries):
        band_top = entries[index + 1][1] - 1 if index + 1 < len(entries) else size_y
        if band_top <= feet_y:
            raise PreviewError(
                f"floor {label!r} at feet y={feet_y} has no vertical band below "
                f"the next floor at y={entries[index + 1][1]}"
            )
        slug = _slug(label)
        if slug.startswith("floor-"):
            slug = slug[len("floor-"):]
        plan_name = f"floor-{slug or index + 1}"
        suffix = 2
        while plan_name in used_names:
            plan_name = f"floor-{slug}-{suffix}"
            suffix += 1
        used_names.add(plan_name)
        floors.append(
            Floor(
                index=index + 1,
                label=label,
                feet_y=feet_y,
                band_top=band_top,
                rooms={},
                plan_name=plan_name,
            )
        )

    for name, target in rooms.items():
        chosen = floors[0]
        for floor in floors:
            if floor.feet_y <= target[1]:
                chosen = floor
        chosen.rooms[name] = target
    return floors


def _find_openings(grid: BlockGrid, build: Build) -> list[Opening]:
    named_cells: dict[Pos, str] = {}
    for spec in (getattr(build, "openings", None) or {}).values():
        for pos in spec.cells:
            named_cells[pos] = spec.name
    door_cells = [
        pos
        for pos, (block_id, props) in grid.cells.items()
        if block_id.endswith("_door") and props.get("half") == "lower"
    ]
    gate_cells = [
        pos
        for pos, (block_id, _props) in grid.cells.items()
        if block_id.endswith("_fence_gate")
    ]

    openings: list[Opening] = []
    for kind, cells, prefix in (
        ("door", door_cells, "D"),
        ("gate", gate_cells, "G"),
    ):
        remaining = set(cells)
        groups: list[set[Pos]] = []
        while remaining:
            start = min(remaining)
            remaining.remove(start)
            group = {start}
            queue = [start]
            while queue:
                x, y, z = queue.pop()
                for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    neighbor = (x + dx, y, z + dz)
                    if neighbor in remaining:
                        remaining.remove(neighbor)
                        group.add(neighbor)
                        queue.append(neighbor)
            groups.append(group)
        groups.sort(
            key=lambda group: (
                min(pos[1] for pos in group),
                min(pos[2] for pos in group),
                min(pos[0] for pos in group),
            )
        )
        for index, group in enumerate(groups, 1):
            ordered = tuple(sorted(group))
            feet_y = ordered[0][1]
            names = {
                named_cells[pos]
                for pos in ordered
                if pos in named_cells
            }
            name = names.pop() if len(names) == 1 else None
            openings.append(
                Opening(
                    kind=kind,
                    label=f"{prefix}{index}",
                    cells=ordered,
                    center_x=sum(pos[0] for pos in ordered) / len(ordered),
                    center_z=sum(pos[2] for pos in ordered) / len(ordered),
                    feet_y=feet_y,
                    name=name,
                )
            )
    return openings


def analyze_build(build: Build) -> Analysis:
    """Resolve a build and compute every datum the previews and report need."""

    grid = BlockGrid(build)
    mode = walkable_mode(build)
    walkable = bool(mode)
    floors_cfg = collect_floors(build)
    room_specs = collect_room_specs(build)
    configured_entrance = collect_entrance(build)
    entrance = (
        find_entrance(
            grid,
            {"entrance": configured_entrance}
            if configured_entrance is not None
            else {},
        )
        if walkable
        else None
    )
    rooms: dict[str, Pos] = {}
    room_sources: dict[str, str] = {}
    room_floors: dict[str, str | None] = {
        name: spec.floor for name, spec in room_specs.items()
    }
    if walkable:
        rooms, auto, _issues = resolve_room_targets(
            grid, room_specs, floors_cfg
        )
        room_sources = {
            name: ("auto" if name in auto else "explicit") for name in rooms
        }

    reachable: set[Pos] = set()
    flights: list[set[Pos]] = []
    flight_stairs: set[Pos] = set()
    routes: dict[str, list[Pos]] = {}
    if entrance is not None and grid.walkable(entrance):
        flights, flight_stairs = find_stair_flights(grid)
        reachable, _parent = reachable_nodes(grid, entrance, flight_stairs)
        for name, target in rooms.items():
            if target not in reachable or not grid.walkable(target):
                continue
            path = best_room_path(grid, entrance, target, reachable, flight_stairs)
            if path is not None:
                routes[name] = path

    floors = _resolve_floors(grid, floors_cfg, rooms, walkable)
    openings = _find_openings(grid, build)
    entities = list(getattr(build, "entities", ()))
    entity_counts = dict(
        sorted(Counter(entity.entity_id for entity in entities).items())
    )

    counts: Counter[str] = Counter()
    states: dict[str, set[tuple]] = defaultdict(set)
    seen_states: set[tuple] = set()
    occupied_min: list[int] | None = None
    occupied_max: list[int] | None = None
    air_cells = 0
    for pos, (block_id, props) in grid.cells.items():
        state = (block_id, tuple(sorted(props.items())))
        seen_states.add(state)
        if _is_air(block_id):
            air_cells += 1
            continue
        counts[block_id] += 1
        states[block_id].add(tuple(sorted(props.items())))
        if occupied_min is None:
            occupied_min = list(pos)
            occupied_max = list(pos)
        else:
            for axis in range(3):
                occupied_min[axis] = min(occupied_min[axis], pos[axis])
                occupied_max[axis] = max(occupied_max[axis], pos[axis])

    volume = grid.size[0] * grid.size[1] * grid.size[2]
    set_cells = len(grid.cells)
    materials = [
        MaterialCount(block_id, count, len(states[block_id]))
        for block_id, count in sorted(
            counts.items(), key=lambda item: (-item[1], item[0])
        )
    ]

    return Analysis(
        build=build,
        grid=grid,
        size=grid.size,
        volume=volume,
        set_cells=set_cells,
        air_cells=air_cells,
        untouched_cells=volume - set_cells,
        non_air_cells=set_cells - air_cells,
        distinct_states=len(seen_states),
        materials=materials,
        occupied_min=tuple(occupied_min) if occupied_min else None,
        occupied_max=tuple(occupied_max) if occupied_max else None,
        entrance=entrance,
        reachable=reachable,
        flights=flights,
        flight_stairs=flight_stairs,
        routes=routes,
        floors=floors,
        openings=openings,
        room_targets=rooms,
        room_sources=room_sources,
        room_floors=room_floors,
        entities=entities,
        entity_counts=entity_counts,
    )


def analyze_builds(builds: Sequence[Build]) -> dict[str, Analysis]:
    return {build.name: analyze_build(build) for build in builds}


# ---------------------------------------------------------------------------
# Block colours
# ---------------------------------------------------------------------------

_CURATED_COLORS = {
    "minecraft:air": "#fbfbf8",
    "minecraft:cave_air": "#fbfbf8",
    "minecraft:void_air": "#fbfbf8",
    "minecraft:water": "#3f76d1",
    "minecraft:lava": "#e06a1b",
    "minecraft:glass": "#bfe3ef",
    "minecraft:glass_pane": "#bfe3ef",
    "minecraft:tinted_glass": "#5a5a66",
    "minecraft:iron_bars": "#9aa0a6",
    "minecraft:iron_chain": "#7f858c",
    "minecraft:lantern": "#f2c14e",
    "minecraft:soul_lantern": "#59c7c9",
    "minecraft:torch": "#f2c14e",
    "minecraft:wall_torch": "#f2c14e",
    "minecraft:soul_torch": "#59c7c9",
    "minecraft:soul_wall_torch": "#59c7c9",
    "minecraft:redstone_torch": "#d44a3a",
    "minecraft:campfire": "#b06a2c",
    "minecraft:soul_campfire": "#3f9fa8",
    "minecraft:moss_block": "#5b7a3a",
    "minecraft:moss_carpet": "#6f8f45",
    "minecraft:mycelium": "#8a7a8f",
    "minecraft:coarse_dirt": "#7a5537",
    "minecraft:podzol": "#5b3d22",
    "minecraft:gravel": "#8a8580",
    "minecraft:sand": "#d9cf9f",
    "minecraft:red_sand": "#c06a3a",
    "minecraft:stone": "#7f7f7f",
    "minecraft:andesite": "#8a8a87",
    "minecraft:diorite": "#c9c9c4",
    "minecraft:granite": "#a06a55",
    "minecraft:deepslate": "#4a4a52",
    "minecraft:cobbled_deepslate": "#4f4f57",
    "minecraft:polished_deepslate": "#3b3b43",
    "minecraft:deepslate_bricks": "#45454d",
    "minecraft:cracked_deepslate_bricks": "#3e3e45",
    "minecraft:deepslate_tiles": "#3f3f47",
    "minecraft:blackstone": "#2b2530",
    "minecraft:polished_blackstone": "#322b38",
    "minecraft:polished_blackstone_bricks": "#382f3d",
    "minecraft:chiseled_polished_blackstone": "#3b3241",
    "minecraft:tuff": "#6d6d5f",
    "minecraft:polished_tuff": "#77776a",
    "minecraft:tuff_bricks": "#68685b",
    "minecraft:mossy_cobblestone": "#5c6b4f",
    "minecraft:mushroom_stem": "#d8d0bd",
    "minecraft:brown_mushroom_block": "#8a5a3a",
    "minecraft:red_mushroom_block": "#b04a3a",
    "minecraft:bookshelf": "#7a5a34",
    "minecraft:crafting_table": "#8a6a44",
    "minecraft:cartography_table": "#8a6a44",
    "minecraft:lectern": "#8a6a44",
    "minecraft:barrel": "#7a5734",
    "minecraft:chest": "#9a7442",
    "minecraft:furnace": "#6f7378",
    "minecraft:smoker": "#6f7378",
    "minecraft:blast_furnace": "#5f6368",
    "minecraft:cauldron": "#5f6368",
    "minecraft:anvil": "#4d4d52",
    "minecraft:brewing_stand": "#8a6a44",
    "minecraft:sea_lantern": "#c6e5dc",
    "minecraft:glowstone": "#e8c46a",
    "minecraft:shroomlight": "#e08a3a",
    "minecraft:amethyst_block": "#8a6bbf",
    "minecraft:calcite": "#d9d9d2",
    "minecraft:basalt": "#4a4a4f",
    "minecraft:smooth_basalt": "#52525a",
    "minecraft:dripstone_block": "#8a6a55",
    "minecraft:snow": "#f2f7f7",
    "minecraft:ice": "#a8d8ee",
    "minecraft:fern": "#5f8a3f",
    "minecraft:short_grass": "#6d9e3f",
    "minecraft:grass": "#6d9e3f",
    "minecraft:vine": "#4f7a35",
    "minecraft:lily_pad": "#4f7a35",
    "minecraft:azure_bluet": "#d9e6d2",
    "minecraft:oxeye_daisy": "#eee9c8",
    "minecraft:dandelion": "#e8c627",
    "minecraft:poppy": "#c0392b",
}

_DYE_COLORS = {
    "white": "#e9ecec",
    "orange": "#f07613",
    "magenta": "#bd44b3",
    "light_blue": "#3aafd9",
    "yellow": "#f8c627",
    "lime": "#70b919",
    "pink": "#ed8dac",
    "gray": "#3e4447",
    "light_gray": "#8e8e86",
    "cyan": "#158991",
    "purple": "#792aac",
    "blue": "#35399d",
    "brown": "#724728",
    "green": "#546d1b",
    "red": "#a12727",
    "black": "#141519",
}

_WOOD_COLORS = {
    "oak": "#b08b57",
    "spruce": "#6d5132",
    "birch": "#d8c98f",
    "jungle": "#a06a43",
    "acacia": "#b3602c",
    "dark_oak": "#4a2f1b",
    "mangrove": "#7a3b2e",
    "cherry": "#d9a0a4",
    "bamboo": "#c1a95a",
    "crimson": "#6a3a4a",
    "warped": "#3a7a74",
    "pale_oak": "#d8d2c4",
}

_WOOD_SUFFIXES = (
    "_planks",
    "_log",
    "_wood",
    "_stairs",
    "_slab",
    "_fence",
    "_fence_gate",
    "_door",
    "_trapdoor",
    "_sign",
    "_hanging_sign",
    "_button",
    "_pressure_plate",
)

_FAMILY_COLORS = (
    ("deepslate", "#4a4a52"),
    ("blackstone", "#2f2834"),
    ("tuff", "#6d6d5f"),
    ("stone_brick", "#777d77"),
    ("cobblestone", "#747474"),
    ("sandstone", "#d8c98f"),
    ("quartz", "#e6e1d8"),
    ("prismarine", "#6fa98f"),
    ("nether_brick", "#3a2022"),
    ("netherrack", "#6b2f2f"),
    ("mud_brick", "#8a6a58"),
    ("amethyst", "#8a6bbf"),
    ("dripstone", "#8a6a55"),
    ("sculk", "#1f3a3a"),
    ("copper", "#c06a4a"),
    ("andesite", "#8a8a87"),
    ("diorite", "#c9c9c4"),
    ("granite", "#a06a55"),
    ("brick", "#9a5544"),
    ("clay", "#a7a8b3"),
    ("snow", "#f2f7f7"),
    ("ice", "#a8d8ee"),
    ("moss", "#5b7a3a"),
    ("grass", "#6d9e3f"),
    ("leaves", "#4f7a35"),
    ("dirt", "#7a5537"),
    ("gravel", "#8a8580"),
    ("stone", "#7f7f7f"),
)

_DYE_SUFFIXES = (
    "_wool",
    "_concrete",
    "_concrete_powder",
    "_terracotta",
    "_stained_glass",
    "_stained_glass_pane",
    "_banner",
    "_wall_banner",
    "_carpet",
    "_bed",
    "_shulker_box",
)


def _hsl_to_hex(hue: float, saturation: float, lightness: float) -> str:
    def channel(n: float) -> float:
        k = (n + hue / 30.0) % 12.0
        a = saturation * min(lightness, 1.0 - lightness)
        return lightness - a * max(-1.0, min(k - 3.0, min(9.0 - k, 1.0)))

    red = round(255 * channel(0))
    green = round(255 * channel(8))
    blue = round(255 * channel(4))
    return f"#{red:02x}{green:02x}{blue:02x}"


def _hash_color(value: str) -> str:
    digest = hashlib.sha1(value.encode("utf-8")).hexdigest()
    hue = int(digest[:8], 16) % 360
    return _hsl_to_hex(float(hue), 0.42, 0.52)


@lru_cache(maxsize=None)
def block_color(block_id: str) -> str:
    """A stable colour for any block id, including modded/unknown-looking ids."""

    if block_id in _CURATED_COLORS:
        return _CURATED_COLORS[block_id]

    name = block_id.split(":", 1)[-1]
    name = name.removeprefix("stripped_")

    for dye, color in _DYE_COLORS.items():
        if name.startswith(f"{dye}_") and name.endswith(_DYE_SUFFIXES):
            return color

    if name.startswith("potted_"):
        return "#8a5a3a"

    for wood, color in _WOOD_COLORS.items():
        if name.startswith(f"{wood}_") and name.endswith(_WOOD_SUFFIXES):
            return color
        if name.startswith(f"{wood}_") and name.endswith(("_leaves", "_sapling")):
            return "#e0a8c0" if wood == "cherry" else "#4f7a35"

    for token, color in _FAMILY_COLORS:
        if token in name:
            return color

    return _hash_color(block_id)


def _darken(color: str, factor: float) -> str:
    if not color.startswith("#") or len(color) != 7:
        return color
    red = round(int(color[1:3], 16) * factor)
    green = round(int(color[3:5], 16) * factor)
    blue = round(int(color[5:7], 16) * factor)
    return f"#{red:02x}{green:02x}{blue:02x}"


def _block_opacity(block_id: str) -> float:
    name = block_id.split(":", 1)[-1]
    if name in {"water", "tinted_glass"}:
        return 0.72
    if "glass" in name or name in {"ice"}:
        return 0.58
    return 1.0


def _short_block(block_id: str) -> str:
    return block_id.split(":", 1)[-1].replace("_", " ")


def _short_entity(entity_id: str) -> str:
    return entity_id.split(":", 1)[-1].replace("_", " ")


def _entity_color(entity_id: str) -> str:
    return _hash_color(f"entity:{entity_id}")


def _entity_iso_markers(
    entities: Sequence,
    offset: Offset = (0, 0, 0),
) -> list[tuple[str, float, float, float, str]]:
    return [
        (
            _short_entity(entity.entity_id),
            entity.pos[0] + offset[0],
            entity.pos[1] + offset[1],
            entity.pos[2] + offset[2],
            _entity_color(entity.entity_id),
        )
        for entity in entities
    ]


# ---------------------------------------------------------------------------
# SVG helpers
# ---------------------------------------------------------------------------


def _xml_text(value: object) -> str:
    return escape(str(value))


def _fmt(value: float) -> str:
    text = f"{value:.2f}".rstrip("0").rstrip(".")
    return "0" if text in {"", "-0"} else text


def _text(
    x: float,
    y: float,
    value: str,
    *,
    size: float = 12,
    anchor: str = "start",
    fill: str = "#1b1b1b",
    weight: str = "normal",
    halo: bool = True,
) -> list[str]:
    common = (
        f'x="{_fmt(x)}" y="{_fmt(y)}" font-family="sans-serif" '
        f'font-size="{_fmt(size)}" text-anchor="{anchor}"'
    )
    lines: list[str] = []
    if halo:
        lines.append(
            f'<text {common} fill="#ffffff" stroke="#ffffff" stroke-width="3" '
            f'stroke-linejoin="round">{_xml_text(value)}</text>'
        )
    lines.append(
        f'<text {common} fill="{fill}" font-weight="{weight}">'
        f"{_xml_text(value)}</text>"
    )
    return lines


def _svg_document(
    width: int, height: int, title: str, description: str, body: Iterable[str]
) -> str:
    lines = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        (
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
            f'height="{height}" viewBox="0 0 {width} {height}" role="img">'
        ),
        f"<title>{_xml_text(title)}</title>",
        f"<desc>{_xml_text(description)}</desc>",
        '<rect x="0" y="0" width="100%" height="100%" fill="#f7f7f4"/>',
        *body,
        "</svg>",
    ]
    return "\n".join(lines) + "\n"


def _rect_path(cells: Iterable[tuple[int, int]], cell: int, ox: float, oy: float) -> str:
    parts = []
    for x, z in cells:
        left = ox + x * cell
        top = oy + z * cell
        parts.append(f"M{_fmt(left)} {_fmt(top)}h{cell}v{cell}h-{cell}z")
    return "".join(parts)


def _legend_rows(item_count: int, columns: int) -> int:
    return math.ceil(item_count / columns) if item_count else 0


def _draw_legend(
    body: list[str],
    items: Sequence[tuple[str, str, str]],
    x: float,
    y: float,
    width: float,
) -> None:
    if not items:
        return
    columns = max(2, int(width // 190))
    column_width = width / columns
    for index, (label, color, kind) in enumerate(items):
        row, column = divmod(index, columns)
        ix = x + column * column_width
        iy = y + row * 18
        if kind == "line":
            body.append(
                f'<line x1="{_fmt(ix)}" y1="{_fmt(iy + 5)}" '
                f'x2="{_fmt(ix + 14)}" y2="{_fmt(iy + 5)}" '
                f'stroke="{color}" stroke-width="2.5"/>'
            )
        elif kind == "dot":
            body.append(
                f'<circle cx="{_fmt(ix + 7)}" cy="{_fmt(iy + 5)}" r="4" '
                f'fill="{color}" stroke="#ffffff" stroke-width="1"/>'
            )
        elif kind == "diamond":
            body.append(
                f'<polygon points="{_fmt(ix + 7)},{_fmt(iy)} '
                f'{_fmt(ix + 14)},{_fmt(iy + 5)} {_fmt(ix + 7)},{_fmt(iy + 10)} '
                f'{_fmt(ix)},{_fmt(iy + 5)}" fill="{color}" stroke="#ffffff" '
                'stroke-width="1"/>'
            )
        elif kind == "outline":
            body.append(
                f'<rect x="{_fmt(ix)}" y="{_fmt(iy)}" width="14" height="10" '
                f'fill="none" stroke="{color}" stroke-width="1.5" '
                f'stroke-dasharray="3 2"/>'
            )
        else:
            body.append(
                f'<rect x="{_fmt(ix)}" y="{_fmt(iy)}" width="14" height="10" '
                f'fill="{color}" stroke="#6a6a62" stroke-width="0.5"/>'
            )
        body.extend(
            _text(
                ix + 20,
                iy + 9,
                label,
                size=9.5,
                fill="#33332f",
                halo=False,
            )
        )


def _north_arrow(body: list[str], x: float, y: float) -> None:
    body.append(
        f'<circle cx="{_fmt(x)}" cy="{_fmt(y)}" r="14" '
        'fill="#ffffffe8" stroke="#9a9a92" stroke-width="0.8"/>'
    )
    body.append(
        f'<polygon points="{_fmt(x)},{_fmt(y - 9)} '
        f'{_fmt(x - 5)},{_fmt(y + 3)} {_fmt(x + 5)},{_fmt(y + 3)}" '
        'fill="#33332f"/>'
    )
    body.extend(
        _text(x, y + 13, "N", size=9, anchor="middle", fill="#33332f", halo=False)
    )


# ---------------------------------------------------------------------------
# Floor plans
# ---------------------------------------------------------------------------


def _top_cells(analysis: Analysis, floor: Floor) -> dict[tuple[int, int], tuple[str, int]]:
    tops: dict[tuple[int, int], tuple[str, int]] = {}
    size_x, _size_y, size_z = analysis.size
    for x in range(size_x):
        for z in range(size_z):
            found: tuple[str, int] | None = None
            for y in range(floor.band_top - 1, floor.feet_y - 1, -1):
                cell = analysis.grid.get((x, y, z))
                if cell is not None and not _is_air(cell[0]):
                    found = (cell[0], y)
                    break
            if found is None and floor.feet_y > 0:
                cell = analysis.grid.get((x, floor.feet_y - 1, z))
                if cell is not None and not _is_air(cell[0]):
                    found = (cell[0], floor.feet_y - 1)
            if found is not None:
                tops[(x, z)] = found
    return tops


def _room_label(
    body: list[str],
    name: str,
    x: float,
    y: float,
    plot_left: float,
    plot_right: float,
    occupied: list[tuple[float, float, float, float]],
) -> None:
    right = x < (plot_left + plot_right) / 2
    width = len(name) * 5.9 + 12
    height = 15
    label_x = x + (8 if right else -8)
    label_y = y - 10
    for attempt in range(7):
        rect_x = label_x if right else label_x - width
        rect_y = label_y - height + 4 + attempt * (height + 3)
        box = (rect_x, rect_y, rect_x + width, rect_y + height)
        if (
            box[0] >= plot_left
            and box[2] <= plot_right
            and all(
                box[2] < other[0]
                or box[0] > other[2]
                or box[3] < other[1]
                or box[1] > other[3]
                for other in occupied
            )
        ):
            break
    else:
        rect_x = label_x if right else label_x - width
        rect_y = label_y - height + 4
        box = (rect_x, rect_y, rect_x + width, rect_y + height)
    rect_x = min(max(rect_x, plot_left + 2), plot_right - width - 2)
    box = (rect_x, rect_y, rect_x + width, rect_y + height)
    occupied.append(box)
    body.append(
        f'<line x1="{_fmt(x)}" y1="{_fmt(y)}" '
        f'x2="{_fmt(rect_x + width / 2)}" '
        f'y2="{_fmt(rect_y + height / 2)}" stroke="#55554f" stroke-width="0.8"/>'
    )
    body.append(
        f'<circle cx="{_fmt(x)}" cy="{_fmt(y)}" r="2.4" fill="#1b1b1b"/>'
    )
    body.append(
        f'<rect x="{_fmt(rect_x)}" y="{_fmt(rect_y)}" width="{_fmt(width)}" '
        f'height="{height}" rx="2" fill="#ffffffe8" stroke="#b2b2a8" '
        'stroke-width="0.6"/>'
    )
    body.extend(
        _text(
            rect_x + 6,
            rect_y + 11,
            name,
            size=9.5,
            anchor="start",
            fill="#1b1b1b",
            halo=False,
        )
    )


def render_floor_plan(analysis: Analysis, floor: Floor) -> str:
    cell = PLAN_CELL
    margin = 24
    title_h = 62
    size_x, _size_y, size_z = analysis.size
    plot_w = size_x * cell
    plot_h = size_z * cell
    width = max(560, plot_w + margin * 2)
    plot_x = (width - plot_w) / 2
    plot_y = title_h

    tops = _top_cells(analysis, floor)
    material_counts = Counter(block_id for block_id, _top_y in tops.values())
    legend_materials = [
        (_short_block(block_id), block_color(block_id), "swatch")
        for block_id, _count in sorted(
            material_counts.items(), key=lambda item: (-item[1], item[0])
        )
    ]
    other_material = len(legend_materials) > 9
    legend_materials = legend_materials[:9]
    if other_material:
        legend_materials.append(("other materials", "#b8b8b0", "swatch"))

    missing_cells = [
        (x, z)
        for x in range(size_x)
        for z in range(size_z)
        if (x, z) not in tops
    ]

    route_segments: list[list[tuple[int, int]]] = []
    for path in analysis.routes.values():
        segment = [
            (x, z)
            for x, y, z in path
            if floor.contains(y)
        ]
        if len(segment) >= 2:
            route_segments.append(segment)

    floor_openings = [
        opening
        for opening in analysis.openings
        if floor.contains(opening.feet_y)
        or any(floor.contains(pos[1]) for pos in opening.cells)
    ]
    entrance_here = analysis.entrance is not None and floor.contains(
        analysis.entrance[1]
    )
    flight_cells = [
        pos
        for flight in analysis.flights
        for pos in flight
        if floor.contains(pos[1])
    ]
    floor_entities = [
        entity
        for entity in analysis.entities
        if floor.contains(entity.block_pos[1])
    ]
    entity_types = sorted({entity.entity_id for entity in floor_entities})

    legend_items = list(legend_materials)
    if missing_cells:
        legend_items.append(("open / no surface", "#e9e9e3", "swatch"))
    if route_segments:
        legend_items.append(("main route", "#0b6bcb", "line"))
    if entrance_here:
        legend_items.append(("entrance", "#1b7f3a", "dot"))
    if any(opening.kind == "door" for opening in floor_openings):
        legend_items.append(("door", "#f2c14e", "swatch"))
    if any(opening.kind == "gate" for opening in floor_openings):
        legend_items.append(("gate", "#e07a1b", "swatch"))
    if flight_cells:
        legend_items.append(("stair flight", "#8a5a00", "outline"))
    for entity_id in entity_types:
        legend_items.append(
            (_short_entity(entity_id), _entity_color(entity_id), "diamond")
        )

    columns = max(2, int(plot_w // 190))
    legend_h = 28 + _legend_rows(len(legend_items), columns) * 18
    height = int(title_h + plot_h + legend_h + margin)

    body: list[str] = []
    body.extend(
        _text(
            margin,
            28,
            f"{_display_name(Path(analysis.build.name).name)} - {floor.label}",
            size=20,
            weight="bold",
            halo=False,
        )
    )
    subtitle = (
        f"feet y={floor.feet_y} - {size_x} x {size_z} plan - "
        f"Minecraft {MINECRAFT_VERSION} - 1 cell = 1 block"
    )
    body.extend(_text(margin, 48, subtitle, size=11, fill="#5f5f58", halo=False))

    body.append(
        f'<rect x="{_fmt(plot_x)}" y="{_fmt(plot_y)}" width="{plot_w}" '
        f'height="{plot_h}" fill="#fbfbf8" stroke="#c9c9c4" stroke-width="1"/>'
    )
    if missing_cells:
        body.append(
            f'<path d="{_rect_path(missing_cells, cell, plot_x, plot_y)}" '
            'fill="#e9e9e3" stroke="none"/>'
        )

    by_block: dict[str, list[tuple[int, int]]] = defaultdict(list)
    for (x, z), (block_id, _top_y) in tops.items():
        by_block[block_id].append((x, z))
    for block_id, cells in sorted(
        by_block.items(), key=lambda item: (-len(item[1]), item[0])
    ):
        body.append(
            f'<path d="{_rect_path(sorted(cells), cell, plot_x, plot_y)}" '
            f'fill="{block_color(block_id)}" stroke="none"/>'
        )

    grid_parts = []
    for x in range(size_x + 1):
        grid_parts.append(
            f"M{_fmt(plot_x + x * cell)} {_fmt(plot_y)}v{plot_h}"
        )
    for z in range(size_z + 1):
        grid_parts.append(
            f"M{_fmt(plot_x)} {_fmt(plot_y + z * cell)}h{plot_w}"
        )
    body.append(
        f'<path d="{"".join(grid_parts)}" fill="none" '
        'stroke="#00000012" stroke-width="0.5"/>'
    )

    tint_cells = sorted(
        (pos[0], pos[2]) for pos in analysis.reachable if floor.contains(pos[1])
    )
    if tint_cells:
        body.append(
            f'<path d="{_rect_path(tint_cells, cell, plot_x, plot_y)}" '
            'fill="#1b7f3a" fill-opacity="0.10" stroke="none"/>'
        )

    if flight_cells:
        flight_columns = sorted((pos[0], pos[2]) for pos in flight_cells)
        body.append(
            f'<path d="{_rect_path(flight_columns, cell, plot_x, plot_y)}" '
            'fill="none" stroke="#8a5a00" stroke-width="1.2" '
            'stroke-dasharray="3 2" opacity="0.8"/>'
        )
        for flight in analysis.flights:
            climb = sorted(
                (pos for pos in flight if floor.contains(pos[1])),
                key=lambda pos: (pos[1], pos[0], pos[2]),
            )
            if len(climb) >= 2:
                top = climb[-1]
                body.extend(
                    _text(
                        plot_x + (top[0] + 0.5) * cell,
                        plot_y + (top[2] + 0.5) * cell - 6,
                        "UP",
                        size=8.5,
                        anchor="middle",
                        fill="#8a5a00",
                        weight="bold",
                    )
                )

    halos: list[str] = []
    lines: list[str] = []
    for segment in route_segments:
        points = " ".join(
            f"{_fmt(plot_x + (x + 0.5) * cell)},{_fmt(plot_y + (z + 0.5) * cell)}"
            for x, z in segment
        )
        halos.append(
            f'<polyline points="{points}" fill="none" stroke="#ffffff" '
            'stroke-width="5" stroke-linecap="round" stroke-linejoin="round" '
            'opacity="0.85"/>'
        )
        lines.append(
            f'<polyline points="{points}" fill="none" stroke="#0b6bcb" '
            'stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round" '
            'opacity="0.92"/>'
        )
    body.extend(halos)
    body.extend(lines)

    for opening in floor_openings:
        cx = plot_x + (opening.center_x + 0.5) * cell
        cy = plot_y + (opening.center_z + 0.5) * cell
        color = "#f2c14e" if opening.kind == "door" else "#e07a1b"
        body.append(
            f'<rect x="{_fmt(cx - 11)}" y="{_fmt(cy - 7)}" width="22" '
            f'height="14" rx="3" fill="{color}" stroke="#564000" '
            'stroke-width="0.9"/>'
        )
        body.extend(
            _text(
                cx,
                cy + 3,
                opening.label,
                size=8,
                anchor="middle",
                fill="#201800",
                weight="bold",
                halo=False,
            )
        )

    entity_cell_counts: dict[tuple[int, int], int] = defaultdict(int)
    for entity in sorted(
        floor_entities, key=lambda item: (item.block_pos, item.entity_id)
    ):
        x, _y, z = entity.block_pos
        if not (0 <= x < size_x and 0 <= z < size_z):
            continue
        repeat = entity_cell_counts[(x, z)]
        entity_cell_counts[(x, z)] = repeat + 1
        cx = plot_x + (x + 0.5) * cell + repeat * 3
        cy = plot_y + (z + 0.5) * cell
        color = _entity_color(entity.entity_id)
        body.append(
            f'<polygon points="{_fmt(cx)},{_fmt(cy - 6)} '
            f'{_fmt(cx + 6)},{_fmt(cy)} {_fmt(cx)},{_fmt(cy + 6)} '
            f'{_fmt(cx - 6)},{_fmt(cy)}" fill="{color}" stroke="#ffffff" '
            'stroke-width="1.2"/>'
        )

    occupied: list[tuple[float, float, float, float]] = []
    for name, target in sorted(floor.rooms.items()):
        _room_label(
            body,
            name,
            plot_x + (target[0] + 0.5) * cell,
            plot_y + (target[2] + 0.5) * cell,
            plot_x,
            plot_x + plot_w,
            occupied,
        )

    if entrance_here and analysis.entrance is not None:
        ex = plot_x + (analysis.entrance[0] + 0.5) * cell
        ey = plot_y + (analysis.entrance[2] + 0.5) * cell
        body.append(
            f'<circle cx="{_fmt(ex)}" cy="{_fmt(ey)}" r="8" fill="none" '
            'stroke="#1b7f3a" stroke-width="2"/>'
        )
        body.append(
            f'<circle cx="{_fmt(ex)}" cy="{_fmt(ey)}" r="3.5" fill="#1b7f3a" '
            'stroke="#ffffff" stroke-width="1"/>'
        )

    _north_arrow(body, plot_x + plot_w - 20, plot_y + 20)
    legend_y = plot_y + plot_h + 26
    _draw_legend(body, legend_items, margin, legend_y, width - margin * 2)

    short_name = Path(analysis.build.name).name
    title = f"{short_name} {floor.label} floor plan"
    description = (
        f"Top-down plan of {short_name}, {floor.label}, feet y="
        f"{floor.feet_y}. North is up."
    )
    return _svg_document(width, height, title, description, body)


# ---------------------------------------------------------------------------
# Isometric massing
# ---------------------------------------------------------------------------


def _project(x: float, y: float, z: float) -> tuple[float, float]:
    return ((x - z) * ISO_X, (x + z) * ISO_Y - y)


def _iso_face_points(
    x: int, y: int, z: int, face: str
) -> list[tuple[float, float]]:
    corners: list[tuple[float, float, float]]
    if face == "top":
        corners = [
            (x, y + 1, z),
            (x + 1, y + 1, z),
            (x + 1, y + 1, z + 1),
            (x, y + 1, z + 1),
        ]
    elif face == "east":
        corners = [
            (x + 1, y, z),
            (x + 1, y, z + 1),
            (x + 1, y + 1, z + 1),
            (x + 1, y + 1, z),
        ]
    else:
        corners = [
            (x, y, z + 1),
            (x + 1, y, z + 1),
            (x + 1, y + 1, z + 1),
            (x, y + 1, z + 1),
        ]
    return [_project(*corner) for corner in corners]


@dataclass
class _Face:
    depth: int
    order: int
    x: int
    y: int
    z: int
    points: list[tuple[float, float]]
    color: str
    opacity: float


def _iso_faces(cells: Mapping[Pos, str]) -> list[_Face]:
    solid = {pos: block_id for pos, block_id in cells.items() if not _is_air(block_id)}
    faces: list[_Face] = []
    for (x, y, z), block_id in solid.items():
        color = block_color(block_id)
        opacity = _block_opacity(block_id)
        if (x, y + 1, z) not in solid:
            faces.append(
                _Face(
                    depth=x + y + z,
                    order=0,
                    x=x,
                    y=y,
                    z=z,
                    points=_iso_face_points(x, y, z, "top"),
                    color=color,
                    opacity=opacity,
                )
            )
        if (x + 1, y, z) not in solid:
            faces.append(
                _Face(
                    depth=x + y + z,
                    order=1,
                    x=x,
                    y=y,
                    z=z,
                    points=_iso_face_points(x, y, z, "east"),
                    color=_darken(color, 0.78),
                    opacity=opacity,
                )
            )
        if (x, y, z + 1) not in solid:
            faces.append(
                _Face(
                    depth=x + y + z,
                    order=2,
                    x=x,
                    y=y,
                    z=z,
                    points=_iso_face_points(x, y, z, "south"),
                    color=_darken(color, 0.62),
                    opacity=opacity,
                )
            )
    faces.sort(key=lambda face: (face.depth, face.order, face.x, face.y, face.z))
    return faces


def render_iso(
    cells: Mapping[Pos, str],
    *,
    title: str,
    subtitle: str,
    labels: Sequence[tuple[str, float, float, float]] = (),
    markers: Sequence[tuple[str, float, float, float, str]] = (),
) -> str:
    """Render an isometric massing view from the south-east, above.

    ``markers`` are entity markers as ``(label, x, y, z, color)``. They are
    drawn as small diamonds and add legend entries; the block massing itself
    remains blocks-only.
    """

    faces = _iso_faces(cells)
    if not faces:
        raise PreviewError(f"{title}: no blocks to render")
    all_points = [point for face in faces for point in face.points]
    min_x = min(point[0] for point in all_points)
    max_x = max(point[0] for point in all_points)
    min_y = min(point[1] for point in all_points)
    max_y = max(point[1] for point in all_points)
    map_w = max_x - min_x
    map_h = max_y - min_y

    material_counts = Counter(
        block_id for block_id in cells.values() if not _is_air(block_id)
    )
    legend_items = [
        (_short_block(block_id), block_color(block_id), "swatch")
        for block_id, _count in sorted(
            material_counts.items(), key=lambda item: (-item[1], item[0])
        )[:9]
    ]
    if len(material_counts) > 9:
        legend_items.append(("other materials", "#b8b8b0", "swatch"))
    marker_legend: dict[str, str] = {}
    for label, _x, _y, _z, color in markers:
        marker_legend.setdefault(color, label)
    for color, label in sorted(marker_legend.items(), key=lambda item: item[1]):
        legend_items.append((label, color, "diamond"))

    margin = 28
    title_h = 62
    # Use few columns when estimating height: a narrow image would wrap the
    # legend further than a wide one.
    columns = 3
    legend_h = 24 + _legend_rows(len(legend_items), columns) * 18
    available_w = 1000 - margin * 2
    available_h = 760 - title_h - legend_h - margin
    scale = min(available_w / map_w, available_h / map_h)
    scale = min(scale, 12.0)
    width = max(640, int(map_w * scale + margin * 2))
    height = int(title_h + map_h * scale + legend_h + margin)
    origin_x = (width - map_w * scale) / 2 - min_x * scale
    origin_y = title_h - min_y * scale

    body: list[str] = []
    body.extend(
        _text(margin, 28, title, size=20, weight="bold", halo=False)
    )
    body.extend(_text(margin, 48, subtitle, size=11, fill="#5f5f58", halo=False))

    for face in faces:
        points = " ".join(
            f"{_fmt(origin_x + point[0] * scale)},"
            f"{_fmt(origin_y + point[1] * scale)}"
            for point in face.points
        )
        opacity = (
            f' fill-opacity="{_fmt(face.opacity)}"' if face.opacity < 1.0 else ""
        )
        body.append(
            f'<polygon points="{points}" fill="{face.color}"{opacity}/>'
        )

    for _label, x, y, z, color in markers:
        screen_x, screen_y = _project(x, y, z)
        cx = origin_x + screen_x * scale
        cy = origin_y + screen_y * scale
        body.append(
            f'<polygon points="{_fmt(cx)},{_fmt(cy - 5)} '
            f'{_fmt(cx + 5)},{_fmt(cy)} {_fmt(cx)},{_fmt(cy + 5)} '
            f'{_fmt(cx - 5)},{_fmt(cy)}" fill="{color}" stroke="#ffffff" '
            'stroke-width="1.2"/>'
        )

    for label, x, y, z in labels:
        screen_x, screen_y = _project(x, y, z)
        body.extend(
            _text(
                origin_x + screen_x * scale,
                origin_y + screen_y * scale,
                label,
                size=12,
                anchor="middle",
                fill="#1b1b1b",
                weight="bold",
            )
        )

    _draw_legend(
        body,
        legend_items,
        margin,
        title_h + map_h * scale + 26,
        width - margin * 2,
    )
    description = f"Isometric massing view of {title}. South-east is toward the viewer."
    return _svg_document(width, height, title, description, body)


# ---------------------------------------------------------------------------
# Sites
# ---------------------------------------------------------------------------


def _site_bounds(site: ResolvedSite, analyses: Mapping[str, Analysis]) -> tuple[Pos, Pos]:
    mins = [10**9, 10**9, 10**9]
    maxs = [-10**9, -10**9, -10**9]
    for member, offset in site.members:
        size = analyses[member.name].size
        for axis in range(3):
            mins[axis] = min(mins[axis], offset[axis])
            maxs[axis] = max(maxs[axis], offset[axis] + size[axis] - 1)
    return (mins[0], mins[1], mins[2]), (maxs[0], maxs[1], maxs[2])


def _member_box(member: Build, offset: Offset, analysis: Analysis) -> tuple[Pos, Pos]:
    low = offset
    high = tuple(offset[axis] + analysis.size[axis] - 1 for axis in range(3))
    return low, high  # type: ignore[return-value]


def _site_cells(site: ResolvedSite, analyses: Mapping[str, Analysis]) -> dict[Pos, str]:
    cells: dict[Pos, str] = {}
    for member, offset in site.members:
        dx, dy, dz = offset
        for pos, (block_id, _props) in analyses[member.name].grid.cells.items():
            cells[(pos[0] + dx, pos[1] + dy, pos[2] + dz)] = block_id
    return cells


_SITE_COLORS = (
    "#356a9a",
    "#8a6a3a",
    "#3f7d4f",
    "#7a4f8a",
    "#a05a3a",
    "#4f7a7a",
)


def _site_color(index: int) -> str:
    if index < len(_SITE_COLORS):
        return _SITE_COLORS[index]
    return _hash_color(f"site-member-{index}")


def _site_member_names(site: ResolvedSite) -> list[str]:
    """Short, distinct labels for the members of one site."""

    names = [Path(member.name).name for member, _offset in site.members]
    explicit = [
        spec.label for spec in site.declaration.member_specs
    ]
    token_lists = [name.split("_") for name in names]
    prefix: list[str] = []
    for parts in zip(*token_lists):
        first = parts[0]
        if all(part == first for part in parts):
            prefix.append(first)
        else:
            break

    labels = []
    for index, name in enumerate(names):
        if explicit[index]:
            labels.append(explicit[index])
            continue
        tokens = name.split("_")
        remainder = tokens[len(prefix):]
        labels.append(_display_name("_".join(remainder) if remainder else name))

    counts = Counter(labels)
    if any(count > 1 for count in counts.values()):
        seen: Counter[str] = Counter()
        numbered = []
        for label in labels:
            seen[label] += 1
            numbered.append(f"{label} {seen[label]}")
        labels = numbered
    return labels


def _site_member_labels(
    site: ResolvedSite, analyses: Mapping[str, Analysis]
) -> list[tuple[str, float, float, float]]:
    labels = []
    names = _site_member_names(site)
    for index, (member, offset) in enumerate(site.members):
        analysis = analyses[member.name]
        if analysis.occupied_max is None:
            continue
        x = offset[0] + analysis.size[0] / 2.0
        z = offset[2] + analysis.size[2] / 2.0
        top_y = offset[1] + analysis.occupied_max[1]
        labels.append((names[index], x, top_y + 1.0, z))
    return labels


def render_site_iso(site: ResolvedSite, analyses: Mapping[str, Analysis]) -> str:
    cells = _site_cells(site, analyses)
    low, high = _site_bounds(site, analyses)
    footprint_x = high[0] - low[0] + 1
    footprint_z = high[2] - low[2] + 1
    height = high[1] - low[1] + 1
    title = site.declaration.label
    subtitle = (
        f"isometric massing - {len(site.members)} structures - "
        f"{footprint_x} x {footprint_z} footprint - {height} tall"
    )
    markers: list[tuple[str, float, float, float, str]] = []
    for member, offset in site.members:
        markers.extend(
            _entity_iso_markers(analyses[member.name].entities, offset)
        )
    return render_iso(
        cells,
        title=title,
        subtitle=subtitle,
        labels=_site_member_labels(site, analyses),
        markers=markers,
    )


def render_site_plan(site: ResolvedSite, analyses: Mapping[str, Analysis]) -> str:
    low, high = _site_bounds(site, analyses)
    size_x = high[0] - low[0] + 1
    size_z = high[2] - low[2] + 1
    cell = PLAN_CELL
    margin = 24
    title_h = 62
    plot_w = size_x * cell
    plot_h = size_z * cell
    width = max(560, plot_w + margin * 2)
    plot_x = (width - plot_w) / 2
    plot_y = title_h

    member_names = _site_member_names(site)
    legend_items = [
        (
            f"{member_names[index]} ({_signed(offset[0])}, "
            f"{_signed(offset[2])})",
            _site_color(index),
            "swatch",
        )
        for index, (member, offset) in enumerate(site.members)
    ]
    columns = max(2, int(plot_w // 220))
    legend_h = 28 + _legend_rows(len(legend_items), columns) * 18
    height = int(title_h + plot_h + legend_h + margin)

    title = site.declaration.label
    height_blocks = high[1] - low[1] + 1
    subtitle = (
        f"site footprint - {size_x} x {size_z} - {height_blocks} tall - "
        f"box ({low[0]}, {low[1]}, {low[2]}) to ({high[0]}, {high[1]}, {high[2]})"
    )

    body: list[str] = []
    body.extend(_text(margin, 28, title, size=20, weight="bold", halo=False))
    body.extend(_text(margin, 48, subtitle, size=11, fill="#5f5f58", halo=False))
    body.append(
        f'<rect x="{_fmt(plot_x)}" y="{_fmt(plot_y)}" width="{plot_w}" '
        f'height="{plot_h}" fill="#fbfbf8" stroke="#c9c9c4" stroke-width="1"/>'
    )

    for index, (member, offset) in enumerate(site.members):
        analysis = analyses[member.name]
        member_low, _member_high = _member_box(member, offset, analysis)
        x = plot_x + (member_low[0] - low[0]) * cell
        y = plot_y + (member_low[2] - low[2]) * cell
        member_w = analysis.size[0] * cell
        member_h = analysis.size[2] * cell
        color = _site_color(index)
        body.append(
            f'<rect x="{_fmt(x)}" y="{_fmt(y)}" width="{member_w}" '
            f'height="{member_h}" fill="{color}" fill-opacity="0.28" '
            f'stroke="{color}" stroke-width="1.6"/>'
        )
        body.extend(
            _text(
                x + 7,
                y + 16,
                member_names[index],
                size=11,
                anchor="start",
                fill="#1b1b1b",
                weight="bold",
            )
        )

    site_entities: list[tuple[str, Pos]] = []
    for member, offset in site.members:
        for entity in analyses[member.name].entities:
            site_entities.append(
                (
                    entity.entity_id,
                    (
                        entity.block_pos[0] + offset[0],
                        entity.block_pos[1] + offset[1],
                        entity.block_pos[2] + offset[2],
                    ),
                )
            )
    entity_types = sorted({entity_id for entity_id, _pos in site_entities})
    for entity_id in entity_types:
        legend_items.append(
            (_short_entity(entity_id), _entity_color(entity_id), "diamond")
        )
    if entity_types:
        columns = max(2, int(plot_w // 220))
        legend_h = 28 + _legend_rows(len(legend_items), columns) * 18
        height = int(title_h + plot_h + legend_h + margin)

    entity_repeat: dict[tuple[int, int], int] = defaultdict(int)
    for entity_id, entity_pos in sorted(site_entities):
        x = entity_pos[0] - low[0]
        z = entity_pos[2] - low[2]
        if not (0 <= x < size_x and 0 <= z < size_z):
            continue
        repeat = entity_repeat[(x, z)]
        entity_repeat[(x, z)] = repeat + 1
        cx = plot_x + (x + 0.5) * cell + repeat * 3
        cy = plot_y + (z + 0.5) * cell
        color = _entity_color(entity_id)
        body.append(
            f'<polygon points="{_fmt(cx)},{_fmt(cy - 6)} '
            f'{_fmt(cx + 6)},{_fmt(cy)} {_fmt(cx)},{_fmt(cy + 6)} '
            f'{_fmt(cx - 6)},{_fmt(cy)}" fill="{color}" stroke="#ffffff" '
            'stroke-width="1.2"/>'
        )

    body.append(
        f'<rect x="{_fmt(plot_x)}" y="{_fmt(plot_y)}" width="{plot_w}" '
        f'height="{plot_h}" fill="none" stroke="#33332f" stroke-width="1.4" '
        'stroke-dasharray="6 3"/>'
    )
    _north_arrow(body, plot_x + plot_w - 20, plot_y + 20)
    _draw_legend(body, legend_items, margin, plot_y + plot_h + 26, width - margin * 2)

    description = (
        f"Top-down site footprint of {title}. North is up. Dashed outline is "
        "the combined site bounding box."
    )
    return _svg_document(width, height, title, description, body)


# ---------------------------------------------------------------------------
# Markdown report
# ---------------------------------------------------------------------------


def _md(value: object) -> str:
    return str(value).replace("|", r"\|")


def _box_text(low: Pos, high: Pos) -> str:
    return f"({low[0]}, {low[1]}, {low[2]}) to ({high[0]}, {high[1]}, {high[2]})"


def _size_text(size: Size) -> str:
    return f"{size[0]} x {size[1]} x {size[2]}"


def _floor_band_text(floor: Floor) -> str:
    if floor.band_top - 1 <= floor.feet_y:
        return str(floor.feet_y)
    return f"{floor.feet_y}-{floor.band_top - 1}"


def render_report(analysis: Analysis, report: AuditReport) -> str:
    build = analysis.build
    name = build.name
    short_name = Path(name).name
    lines = [
        f"<!-- Generated by tools/build.py --preview from builds/{name}.py. "
        "Do not edit. -->",
        f"# {_display_name(short_name)}",
        "",
        (
            f"Generated from `builds/{name}.py` and the layout audit. "
            "Regenerate with `python3 tools/build.py --preview`."
        ),
        "",
        f"Target: Minecraft Java {MINECRAFT_VERSION} "
        f"(data version {DATA_VERSION}).",
    ]
    if build.description:
        lines.extend(["", "## About", "", _md(build.description)])
    lines.extend(
        [
            "",
            "## Overview",
            "",
            "| Property | Value |",
            "| --- | --- |",
            f"| Structure id | `builds:{name}` |",
        ]
    )
    if build.roles:
        lines.append(
            f"| Roles | {', '.join(_md(role) for role in build.roles)} |"
        )
    lines.extend(
        [
            f"| Declared size | {_size_text(analysis.size)} |",
            f"| Volume | {analysis.volume:,} cells |",
            f"| Set cells | {analysis.set_cells:,} |",
            f"| Non-air blocks | {analysis.non_air_cells:,} |",
            f"| Explicit air | {analysis.air_cells:,} |",
            f"| Untouched cells | {analysis.untouched_cells:,} |",
        ]
    )
    fill = (
        (analysis.non_air_cells / analysis.volume) * 100 if analysis.volume else 0.0
    )
    lines.extend(
        [
            f"| Fill ratio | {fill:.1f}% of declared volume |",
            f"| Distinct blocks | {len(analysis.materials):,} |",
            f"| Distinct states | {analysis.distinct_states:,} |",
        ]
    )
    if analysis.entity_counts:
        lines.append(
            f"| Entities | {sum(analysis.entity_counts.values()):,} |"
        )
    if analysis.occupied_min is not None and analysis.occupied_max is not None:
        lines.append(
            f"| Occupied box | {_box_text(analysis.occupied_min, analysis.occupied_max)} |"
        )
    status = "PASS" if report.passed else "FAIL"
    lines.append(
        f"| Audit | {status} ({len(report.errors)} errors, "
        f"{len(report.warnings)} warnings) |"
    )
    lines.extend(
        [
            "",
            "Preview files:",
            "",
            f"- Isometric massing: [{short_name}-iso.svg]({short_name}-iso.svg)",
        ]
    )
    for floor in analysis.floors:
        lines.append(
            f"- {_md(floor.label)}: "
            f"[{short_name}-{floor.plan_name}.svg]"
            f"({short_name}-{floor.plan_name}.svg)"
        )

    lines.extend(
        [
            "",
            "## Floors",
            "",
            "| Plan | Level | Feet y | Band | Rooms |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    for floor in analysis.floors:
        rooms = ", ".join(_md(room) for room in sorted(floor.rooms)) or "-"
        plan = f"[{floor.plan_name}]({short_name}-{floor.plan_name}.svg)"
        lines.append(
            f"| {plan} | {_md(floor.label)} | {floor.feet_y} | "
            f"{_floor_band_text(floor)} | {rooms} |"
        )

    if analysis.room_targets:
        lines.extend(
            [
                "",
                "## Room targets",
                "",
                "Auto targets are chosen from the room bounds on the final "
                "block grid. An explicit target always wins.",
                "",
                "| Room | Floor | Target | Source |",
                "| --- | --- | --- | --- |",
            ]
        )
        for room in sorted(analysis.room_targets):
            target = analysis.room_targets[room]
            floor = analysis.room_floors.get(room) or "-"
            source = analysis.room_sources.get(room, "explicit")
            lines.append(
                f"| {_md(room)} | {_md(floor)} | {target[0]}, {target[1]}, "
                f"{target[2]} | {source} |"
            )

    if analysis.openings:
        lines.extend(
            [
                "",
                "## Openings",
                "",
                "| Label | Name | Kind | Feet y | Cells |",
                "| --- | --- | --- | --- | --- |",
            ]
        )
        for opening in analysis.openings:
            cells = ", ".join(
                f"({x}, {y}, {z})" for x, y, z in opening.cells
            )
            lines.append(
                f"| {opening.label} | {_md(opening.name or '-')} | "
                f"{opening.kind} | {opening.feet_y} | {_md(cells)} |"
            )

    stair_flights = getattr(analysis.build, "stair_flights", None) or {}
    if stair_flights:
        lines.extend(
            [
                "",
                "## Named stair flights",
                "",
                "| Name | Direction | Bottom | Top | Steps |",
                "| --- | --- | --- | --- | ---: |",
            ]
        )
        for flight in stair_flights.values():
            lines.append(
                f"| {_md(flight.name)} | {flight.direction} | "
                f"{flight.bottom[0]}, {flight.bottom[1]}, {flight.bottom[2]} | "
                f"{flight.top[0]}, {flight.top[1]}, {flight.top[2]} | "
                f"{flight.steps} |"
            )

    if analysis.entity_counts:
        lines.extend(
            [
                "",
                "## Entities",
                "",
                "Entities are placed by the structure template and are not "
                "counted as blocks.",
                "",
                "| Entity | Count |",
                "| --- | ---: |",
            ]
        )
        for entity_id, count in sorted(analysis.entity_counts.items()):
            lines.append(f"| `{entity_id}` | {count:,} |")

    lines.extend(
        [
            "",
            "## Materials",
            "",
            f"Counts use non-air blocks: {analysis.non_air_cells:,} in total. "
            "Explicit air and untouched cells are listed in the overview.",
            "",
            "| Block | Count | Share | States |",
            "| --- | ---: | ---: | ---: |",
        ]
    )
    for material in analysis.materials:
        share = (
            (material.count / analysis.non_air_cells) * 100
            if analysis.non_air_cells
            else 0.0
        )
        lines.append(
            f"| `{material.block_id}` | {material.count:,} | {share:.1f}% | "
            f"{material.states} |"
        )
    if not analysis.materials:
        lines.append("| - | 0 | 0.0% | 0 |")

    lines.extend(["", "## Audit", ""])
    if report.stats.get("rooms") is not None:
        lines.append(
            f"**{status}** - {report.stats.get('rooms_reachable', 0)}/"
            f"{report.stats.get('rooms', 0)} rooms reachable."
        )
    elif getattr(build, "audit", None):
        lines.append(f"**{status}** - walkability checks are disabled.")
    else:
        lines.append(f"**{status}** - structural checks only.")
    lines.append("")
    if report.stats.get("stair_flights") is not None:
        lines.append(
            f"- Stair flights: {report.stats['stair_flights']} "
            f"({report.stats.get('stair_steps', 0)} steps)"
        )
    if report.stats.get("reachable_nodes") is not None:
        lines.append(f"- Reachable cells: {report.stats['reachable_nodes']:,}")
    support = report.stats.get("support") or {}
    if support:
        lines.append(
            "- Support objects: "
            + ", ".join(f"{count} {kind}" for kind, count in sorted(support.items()))
        )
    lines.append(f"- Fluids: {report.stats.get('fluids', 0)}")
    lines.append(f"- Falling blocks: {report.stats.get('falling_blocks', 0)}")
    if report.issues:
        lines.append("")
        lines.append("Issues:")
        for issue in report.issues:
            location = f" at {issue.pos}" if issue.pos else ""
            lines.append(
                f"- **{issue.severity}** {issue.check}: {_md(issue.message)}"
                f"{_md(location)}"
            )

    lines.append("")
    return "\n".join(lines)


def render_site_report(
    site: ResolvedSite, analyses: Mapping[str, Analysis]
) -> str:
    """Markdown report for one combined site declaration."""

    declaration = site.declaration
    low, high = _site_bounds(site, analyses)
    footprint_x = high[0] - low[0] + 1
    footprint_z = high[2] - low[2] + 1
    height = high[1] - low[1] + 1
    entity_counts: Counter[str] = Counter()
    for member, _offset in site.members:
        entity_counts.update(analyses[member.name].entity_counts)
    lines = [
        f"<!-- Generated by tools/build.py --preview from sites/{declaration.name}.py. "
        "Do not edit. -->",
        f"# {_md(declaration.label)}",
        "",
        (
            f"Generated from `sites/{declaration.name}.py` and the member builds. "
            "Regenerate with `python3 tools/build.py --preview`."
        ),
        "",
        f"Target: Minecraft Java {MINECRAFT_VERSION} "
        f"(data version {DATA_VERSION}).",
        "",
        "## Overview",
        "",
        "| Property | Value |",
        "| --- | --- |",
        f"| Site id | `builds:{declaration.function}` |",
        f"| Label | {_md(declaration.label)} |",
        f"| Members | {len(site.members)} |",
        f"| Footprint | {footprint_x} x {footprint_z} |",
        f"| Height | {height} |",
        f"| Bounds | {_box_text(low, high)} |",
        f"| Placement | `{declaration.suggest()}` |",
    ]
    if entity_counts:
        lines.append(f"| Entities | {sum(entity_counts.values()):,} |")
    if declaration.placement_hint:
        lines.append(f"| Hint | {_md(declaration.placement_hint)} |")
    lines.extend(
        [
            "",
            "Preview files:",
            "",
            f"- Site plan: [{declaration.name}-site-plan.svg]"
            f"({declaration.name}-site-plan.svg)",
            f"- Site isometric: [{declaration.name}-site-iso.svg]"
            f"({declaration.name}-site-iso.svg)",
            "",
            "## Members",
            "",
            "| Member | Label | Offset | Size | Box |",
            "| --- | --- | --- | --- | --- |",
        ]
    )
    labels = _site_member_names(site)
    for index, (member, offset) in enumerate(site.members):
        analysis = analyses[member.name]
        member_low, member_high = _member_box(member, offset, analysis)
        lines.append(
            f"| `{member.name}` | {_md(labels[index])} | "
            f"({_signed(offset[0])}, {_signed(offset[1])}, {_signed(offset[2])}) | "
            f"{_size_text(analysis.size)} | "
            f"{_box_text(member_low, member_high)} |"
        )
    if entity_counts:
        lines.extend(
            [
                "",
                "## Entities",
                "",
                "| Entity | Count |",
                "| --- | ---: |",
            ]
        )
        for entity_id, count in sorted(entity_counts.items()):
            lines.append(f"| `{entity_id}` | {count:,} |")

    lines.extend(
        [
            "",
            "## Placement commands",
            "",
            "```text",
            *declaration.commands(),
            "```",
            "",
        ]
    )
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------


def _collect_sites(
    builds: Sequence[Build],
    sites: Sequence[Site],
) -> list[ResolvedSite]:
    by_name = {build.name: build for build in builds}
    resolved: list[ResolvedSite] = []
    for declaration in sites:
        members: list[tuple[Build, Offset]] = []
        for member_name, offset in declaration.members:
            member = by_name.get(member_name)
            if member is None:
                raise PreviewError(
                    f"{declaration.name}: site member {member_name!r} is not "
                    "a build recipe"
                )
            members.append((member, offset))
        resolved.append(ResolvedSite(declaration=declaration, members=members))
    return resolved


def generate_previews(
    builds: Sequence[Build],
    sites: Sequence[Site] = (),
    *,
    reports: Sequence[AuditReport] | None = None,
    only: set[str] | None = None,
) -> PreviewBundle:
    """Render preview files in memory for the selected builds and sites.

    A name in ``only`` may match a build, a site, or both. Naming a build also
    refreshes every site that includes it, because the composite would
    otherwise go stale.
    """

    by_name = {build.name: build for build in builds}
    if len(by_name) != len(builds):
        raise PreviewError("build names must be unique")
    site_by_name = {site.name: site for site in sites}
    if len(site_by_name) != len(sites):
        raise PreviewError("site names must be unique")

    analyses = analyze_builds(builds)
    resolved_sites = _collect_sites(builds, sites)
    resolved_by_name = {
        site.declaration.name: site for site in resolved_sites
    }

    known = set(by_name) | set(site_by_name)
    full = not only
    requested = set(known) if full else set(only or ())
    unknown = requested - known
    if unknown:
        raise PreviewError("unknown build or site: " + ", ".join(sorted(unknown)))

    selected_builds = set(by_name) if full else (requested & set(by_name))
    selected_sites = (
        set(resolved_by_name) if full else (requested & set(resolved_by_name))
    )
    for resolved in resolved_sites:
        member_names = {member.name for member, _offset in resolved.members}
        if selected_builds & member_names:
            selected_sites.add(resolved.declaration.name)

    audit_reports = {report.build: report for report in (reports or ())}
    needed_builds = set(selected_builds)
    for site_name in selected_sites:
        needed_builds.update(
            member.name
            for member, _offset in resolved_by_name[site_name].members
        )
    for name in sorted(needed_builds):
        report = audit_reports.get(name)
        if report is None:
            report = audit_build(by_name[name])
            audit_reports[name] = report
        if not report.passed:
            raise PreviewError(
                f"{name}: audit failed; previews are only generated for a "
                "passing build"
            )

    files: dict[Path, str] = {}
    for name in sorted(selected_builds):
        analysis = analyses[name]
        files[Path(f"{name}.md")] = render_report(
            analysis,
            audit_reports[name],
        )
        entity_text = (
            f" - {sum(analysis.entity_counts.values()):,} entities"
            if analysis.entity_counts
            else ""
        )
        files[Path(f"{name}-iso.svg")] = render_iso(
            {pos: cell[0] for pos, cell in analysis.grid.cells.items()},
            title=f"{_display_name(Path(name).name)} isometric massing",
            subtitle=(
                f"{_size_text(analysis.size)} - "
                f"{analysis.non_air_cells:,} non-air blocks"
                f"{entity_text} - "
                f"Minecraft {MINECRAFT_VERSION}"
            ),
            markers=_entity_iso_markers(analysis.entities),
        )
        for floor in analysis.floors:
            files[Path(f"{name}-{floor.plan_name}.svg")] = render_floor_plan(
                analysis, floor
            )

    for site_name in sorted(selected_sites):
        site = resolved_by_name[site_name]
        files[Path(f"{site_name}-site.md")] = render_site_report(site, analyses)
        files[Path(f"{site_name}-site-iso.svg")] = render_site_iso(site, analyses)
        files[Path(f"{site_name}-site-plan.svg")] = render_site_plan(site, analyses)

    return PreviewBundle(
        files=files,
        build_names=selected_builds,
        site_names=selected_sites,
        full=full,
    )


def write_previews(
    bundle: PreviewBundle, directory: Path = PREVIEWS_DIR
) -> int:
    """Write rendered previews and remove stale generated files.

    A full run clears obsolete generated files. A partial run only clears
    obsolete files belonging to the builds and sites it refreshed.
    """

    directory.mkdir(parents=True, exist_ok=True)
    expected = set(bundle.files)
    for relative, content in sorted(bundle.files.items()):
        if relative.is_absolute() or ".." in relative.parts:
            raise PreviewError(f"invalid preview path {relative}")
        path = directory / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content.encode("utf-8"))

    def belongs_to_build(name: str, relative: Path) -> bool:
        if relative == Path(f"{name}.md"):
            return True
        parent = Path(name).parent
        if relative.parent != parent:
            return False
        stem = Path(name).name
        filename = relative.name
        return (
            filename in {f"{stem}-iso.svg", f"{stem}-plan.svg"}
            or (
                filename.startswith(f"{stem}-floor-")
                and filename.endswith(".svg")
            )
        )

    def belongs_to_site(name: str, relative: Path) -> bool:
        return relative in {
            Path(f"{name}-site.md"),
            Path(f"{name}-site-iso.svg"),
            Path(f"{name}-site-plan.svg"),
        }

    for path in list(directory.rglob("*")):
        if not path.is_file() or path.suffix not in {".svg", ".md"}:
            continue
        relative = path.relative_to(directory)
        if relative in expected:
            continue
        if bundle.full or any(
            belongs_to_build(name, relative) for name in bundle.build_names
        ) or any(
            belongs_to_site(name, relative) for name in bundle.site_names
        ):
            path.unlink()

    for path in sorted(directory.rglob("*"), reverse=True):
        if path.is_dir() and not any(path.iterdir()):
            path.rmdir()
    return len(bundle.files)
