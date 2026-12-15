"""Java Edition structure (.nbt) writer plus a small build DSL.

No third-party dependencies. Targets the structure template format used by
Java Edition 26.4 (data version 5136). NBT types live in :mod:`tools.nbt`;
this module adds blocks, entities and the build DSL.
"""

from __future__ import annotations

import copy
import gzip
import math
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from tools.nbt import (
    Int,
    NBTError,
    NBTList,
    TAG_COMPOUND,
    TAG_INT,
    serialize,
    validate_nbt,
)
from tools.registry import (
    DATA_VERSION,
    parse_block_state,
    validate_block_id_props,
    validate_entity,
)

AIR_BLOCKS = {"minecraft:air", "minecraft:cave_air", "minecraft:void_air"}
NAME_RE = re.compile(r"^[a-z0-9_.-]+(?:/[a-z0-9_.-]+)*$")

DIRECTIONS = {
    "north": (0, 0, -1),
    "east": (1, 0, 0),
    "south": (0, 0, 1),
    "west": (-1, 0, 0),
}

NON_SOLID_SUFFIXES = (
    "_banner",
    "_torch",
    "_lantern",
    "_chain",
    "_carpet",
    "_sign",
    "_button",
    "_pressure_plate",
    "_sapling",
    "_flower",
    "_fern",
    "_grass",
)

NON_SOLID_IDS = {
    "minecraft:lantern",
    "minecraft:soul_lantern",
    "minecraft:torch",
    "minecraft:soul_torch",
    "minecraft:redstone_torch",
    "minecraft:water",
    "minecraft:lava",
}

# These entities persist an absolute lowercase block_pos in their NBT. The
# structure placer rewrites it when it is present; leaving it out makes the
# entity log "Block-attached entity at invalid position" on placement.
BLOCK_ATTACHED_ENTITY_IDS = {
    "minecraft:item_frame",
    "minecraft:glow_item_frame",
    "minecraft:painting",
    "minecraft:cushion",
}


@dataclass(frozen=True)
class EntitySpec:
    """One entity in a structure template.

    ``pos`` is relative to the structure origin, in the same coordinate space
    as blocks. ``block_pos`` is the containing/anchor cell and is what the
    audit and previews use. Most entities derive it from ``pos``; paintings use
    an explicit anchor block.
    """

    pos: tuple[float, float, float]
    entity_id: str
    nbt: dict
    block_pos: tuple[int, int, int] | None = None

    def __post_init__(self) -> None:
        if self.block_pos is None:
            object.__setattr__(
                self,
                "block_pos",
                tuple(math.floor(value) for value in self.pos),
            )


def _bool(value: bool) -> str:
    return "true" if value else "false"


class Build:
    """A structure under construction.

    Coordinates start at the north-west-bottom corner: x grows east, y grows
    up, z grows south. Positions that are never set are left untouched when
    the structure is placed; call :meth:`clear` to explicitly place air.
    """

    def __init__(self, name: str, size: tuple[int, int, int] | None = None):
        if not NAME_RE.fullmatch(name) or any(
            part in {".", ".."} for part in name.split("/")
        ):
            raise ValueError(
                f"Build name {name!r} must be a lowercase path of letters, "
                "numbers, '_', '-' or '.', separated by '/'"
            )
        if size is not None:
            if len(size) != 3 or any(int(d) <= 0 for d in size):
                raise ValueError("size must be three positive numbers")
            size = tuple(int(d) for d in size)
        self.name = name
        self.size = size
        self.description = ""
        self.roles: tuple[str, ...] = ()
        self._blocks: dict[tuple[int, int, int], tuple[str, dict[str, str], dict | None]] = {}
        self.entities: list[EntitySpec] = []

    # -- block placement -------------------------------------------------
    def get(self, pos) -> tuple[str, dict[str, str], dict | None] | None:
        """Return the stored block at ``pos``, or ``None`` if it is unset."""

        x, y, z = (int(v) for v in pos)
        return self._blocks.get((x, y, z))

    def is_solid(self, pos) -> bool:
        """True when ``pos`` holds a set, non-air, non-decoration block."""

        x, y, z = (int(v) for v in pos)
        return self._is_solid((x, y, z))

    def set(self, pos, block: str | None, nbt: dict | None = None) -> None:
        if block is None:
            return
        x, y, z = (int(v) for v in pos)
        block_id, props = parse_block_state(block)
        where = f"build {self.name!r} at {(x, y, z)}"
        validate_block_id_props(block_id, props, where=where)
        if nbt is not None:
            if not isinstance(nbt, dict):
                raise TypeError("Block entity nbt must be a dict")
            try:
                validate_nbt(nbt, where=f"{where} block entity")
            except NBTError as exc:
                raise NBTError(str(exc)) from exc
            nbt = copy.deepcopy(nbt)
        self._blocks[(x, y, z)] = (block_id, props, nbt)

    def entity(
        self,
        pos,
        entity_id: str,
        nbt: dict | None = None,
        *,
        block_pos=None,
    ) -> EntitySpec:
        """Add a structure entity at a relative position.

        ``pos`` is a float triple relative to the structure origin.
        ``block_pos`` is normally derived with ``floor``; pass it explicitly
        when the entity anchor is not inside the entity position (paintings).
        The entity id is validated against the committed registry. Use a
        Builder helper for supported decorative entities, or this method as the
        raw escape hatch.
        """

        if not isinstance(pos, (list, tuple)) or len(pos) != 3:
            raise ValueError(f"entity position must be three numbers, got {pos!r}")
        values = []
        for value in pos:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(
                    f"entity position must be three numbers, got {pos!r}"
                )
            number = float(value)
            if not math.isfinite(number):
                raise ValueError(
                    f"entity position must be finite, got {pos!r}"
                )
            values.append(number)
        if not isinstance(entity_id, str):
            raise TypeError("entity id must be a string")
        where = f"build {self.name!r} entity at {tuple(values)}"
        entity_id = validate_entity(entity_id, where=where)
        if nbt is None:
            nbt = {}
        if not isinstance(nbt, dict):
            raise TypeError("entity nbt must be a dict")
        if "id" in nbt and nbt["id"] != entity_id:
            raise ValueError(
                f"{where}: nbt id {nbt['id']!r} does not match entity id "
                f"{entity_id!r}"
            )
        if block_pos is None:
            anchor = tuple(math.floor(value) for value in values)
        else:
            if not isinstance(block_pos, (list, tuple)) or len(block_pos) != 3:
                raise ValueError(
                    f"{where}: block position must be three integers, "
                    f"got {block_pos!r}"
                )
            if not all(
                isinstance(value, int) and not isinstance(value, bool)
                for value in block_pos
            ):
                raise ValueError(
                    f"{where}: block position must be three integers, "
                    f"got {block_pos!r}"
                )
            anchor = tuple(int(value) for value in block_pos)
        clean = copy.deepcopy(nbt)
        clean.pop("id", None)
        if entity_id in BLOCK_ATTACHED_ENTITY_IDS and "block_pos" not in clean:
            clean["block_pos"] = NBTList(
                TAG_INT,
                [Int(anchor[0]), Int(anchor[1]), Int(anchor[2])],
            )
        try:
            validate_nbt(clean, where=f"{where} nbt")
        except NBTError as exc:
            raise NBTError(str(exc)) from exc
        spec = EntitySpec(tuple(values), entity_id, clean, anchor)
        if self.size is not None and not all(
            0 <= anchor[axis] < self.size[axis] for axis in range(3)
        ):
            raise ValueError(
                f"{where}: block position {anchor} is outside size {self.size}"
            )
        self.entities.append(spec)
        return spec

    @property
    def entity_count(self) -> int:
        return len(self.entities)

    def fill(self, a, b, block: str, nbt: dict | None = None) -> None:
        ax, ay, az = (int(v) for v in a)
        bx, by, bz = (int(v) for v in b)
        for x in range(min(ax, bx), max(ax, bx) + 1):
            for y in range(min(ay, by), max(ay, by) + 1):
                for z in range(min(az, bz), max(az, bz) + 1):
                    self.set((x, y, z), block, nbt)

    def fill_fn(self, a, b, fn: Callable[[int, int, int], str | None]) -> None:
        ax, ay, az = (int(v) for v in a)
        bx, by, bz = (int(v) for v in b)
        for x in range(min(ax, bx), max(ax, bx) + 1):
            for y in range(min(ay, by), max(ay, by) + 1):
                for z in range(min(az, bz), max(az, bz) + 1):
                    self.set((x, y, z), fn(x, y, z))

    def clear(self, a, b) -> None:
        self.fill(a, b, "minecraft:air")

    def disc(
        self,
        cx: int,
        cz: int,
        y: int,
        radius: int,
        block: str | None = None,
        fn: Callable[[int, int, int], str | None] | None = None,
    ) -> None:
        if radius < 0:
            return
        radius_sq = radius * radius
        for x in range(cx - radius, cx + radius + 1):
            for z in range(cz - radius, cz + radius + 1):
                if (x - cx) ** 2 + (z - cz) ** 2 <= radius_sq:
                    self.set((x, y, z), fn(x, y, z) if fn else block)

    def cylinder(
        self,
        cx: int,
        cz: int,
        y0: int,
        y1: int,
        radius: int,
        block: str | None = None,
        fn: Callable[[int, int, int], str | None] | None = None,
    ) -> None:
        for y in range(min(y0, y1), max(y0, y1) + 1):
            self.disc(cx, cz, y, radius, block, fn)

    def line(self, a, b, block: str) -> None:
        ax, ay, az = (int(v) for v in a)
        bx, by, bz = (int(v) for v in b)
        steps = max(abs(bx - ax), abs(by - ay), abs(bz - az))
        if steps == 0:
            self.set((ax, ay, az), block)
            return
        for i in range(steps + 1):
            self.set(
                (
                    round(ax + (bx - ax) * i / steps),
                    round(ay + (by - ay) * i / steps),
                    round(az + (bz - az) * i / steps),
                ),
                block,
            )

    def bounds(self):
        if not self._blocks:
            return None
        xs, ys, zs = zip(*self._blocks)
        return (min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs))

    def __len__(self) -> int:
        return len(self._blocks)

    # -- serialization ---------------------------------------------------
    def _is_solid(self, pos) -> bool:
        entry = self._blocks.get(pos)
        if entry is None:
            return False
        block_id = entry[0]
        if block_id in AIR_BLOCKS or block_id in NON_SOLID_IDS:
            return False
        if block_id.endswith(NON_SOLID_SUFFIXES):
            return False
        return True

    def _apply_connections(self) -> None:
        connecting = [
            pos
            for pos, (block_id, _, _) in self._blocks.items()
            if block_id.endswith(("_wall", "_fence", "_pane", "_bars"))
        ]
        for pos in connecting:
            block_id, props, _ = self._blocks[pos]
            x, y, z = pos
            if block_id.endswith("_wall"):
                # Wall sides use none/low/tall; the post is shown when the
                # block above is not solid (air above a standalone post).
                props["up"] = _bool(not self._is_solid((x, y + 1, z)))
                for direction, (dx, dy, dz) in DIRECTIONS.items():
                    connected = self._is_solid((x + dx, y + dy, z + dz))
                    props[direction] = "tall" if connected else "none"
                continue
            for direction, (dx, dy, dz) in DIRECTIONS.items():
                props[direction] = _bool(
                    self._is_solid((x + dx, y + dy, z + dz))
                )

    def validate_metadata(self) -> None:
        """Validate recipe metadata. Low-level builds have none."""

    def _finalize(self):
        self._apply_connections()
        self.validate_metadata()

        # Connections are computed after placement, so validate the final
        # properties too rather than trusting only the input state.
        for (x, y, z), (block_id, props, _nbt) in self._blocks.items():
            validate_block_id_props(
                block_id, props, where=f"build {self.name!r} at {(x, y, z)}"
            )

        if self.size is None:
            if not self._blocks and not self.entities:
                raise ValueError(f"Build {self.name!r} is empty")
            if self._blocks:
                high = self.bounds()[1]
            else:
                high = tuple(
                    max(entity.block_pos[axis] for entity in self.entities)
                    for axis in range(3)
                )
            size = (high[0] + 1, high[1] + 1, high[2] + 1)
        else:
            size = self.size

        for (x, y, z) in self._blocks:
            if not (0 <= x < size[0] and 0 <= y < size[1] and 0 <= z < size[2]):
                raise ValueError(
                    f"Build {self.name!r}: block {(x, y, z)} is outside size {size}"
                )

        entities: list[dict] = []
        for entity in sorted(
            self.entities,
            key=lambda item: (item.block_pos, item.pos, item.entity_id),
        ):
            if not all(
                0 <= entity.block_pos[axis] < size[axis] for axis in range(3)
            ):
                raise ValueError(
                    f"Build {self.name!r}: entity {entity.entity_id!r} at "
                    f"{entity.block_pos} is outside size {size}"
                )
            nbt = copy.deepcopy(entity.nbt)
            if "id" in nbt and nbt["id"] != entity.entity_id:
                raise ValueError(
                    f"Build {self.name!r}: entity nbt id {nbt['id']!r} does "
                    f"not match {entity.entity_id!r}"
                )
            nbt["id"] = entity.entity_id
            try:
                validate_nbt(nbt, where=f"build {self.name!r} entity {entity.entity_id!r}")
            except NBTError as exc:
                raise NBTError(str(exc)) from exc
            entities.append(
                {
                    "pos": list(entity.pos),
                    "blockPos": list(entity.block_pos),
                    "nbt": nbt,
                }
            )

        palette: list[dict] = []
        palette_index: dict[tuple, int] = {}
        blocks: list[dict] = []

        for pos in sorted(self._blocks):
            block_id, props, nbt = self._blocks[pos]
            key = (block_id, tuple(sorted(props.items())))
            state = palette_index.get(key)
            if state is None:
                state = len(palette)
                palette_index[key] = state
                # 26.x structure palettes use lowercase "id"/"properties".
                # Older versions used "Name"/"Properties", and 26.4 silently
                # ignores those keys, resulting in an empty structure.
                entry = {"id": block_id}
                if props:
                    entry["properties"] = dict(sorted(props.items()))
                palette.append(entry)
            block = {"state": state, "pos": list(pos)}
            if nbt is not None:
                block["nbt"] = nbt
            blocks.append(block)

        return palette, blocks, entities, size

    def save(self, directory) -> tuple[Path, int, int, int]:
        palette, blocks, entities, size = self._finalize()
        root = {
            "DataVersion": DATA_VERSION,
            "size": list(size),
            "palette": palette,
            "blocks": blocks,
            "entities": NBTList(TAG_COMPOUND, entities),
        }
        path = Path(directory) / f"{self.name}.nbt"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(gzip.compress(serialize(root), compresslevel=9, mtime=0))
        return path, len(blocks), len(palette), len(entities)
