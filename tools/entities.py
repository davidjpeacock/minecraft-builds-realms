"""Entity geometry shared by Builder helpers and the audit.

Only entity types whose placement geometry is not a simple point need helpers
here. The structure writer itself treats every entity as a relative position
plus a containing block.
"""

from __future__ import annotations

import math

Pos = tuple[int, int, int]

HORIZONTAL_VECTORS = {
    "north": (0, -1),
    "south": (0, 1),
    "west": (-1, 0),
    "east": (1, 0),
}

# Direction.getCounterClockWise() for the four horizontal directions.
COUNTER_CLOCKWISE = {
    "north": (-1, 0),
    "south": (1, 0),
    "west": (0, 1),
    "east": (0, -1),
}

# Direction.LEGACY_ID_CODEC_2D uses the 2D data values:
# 0 = south, 1 = west, 2 = north, 3 = east.
PAINTING_FACING = {
    "north": 2,
    "south": 0,
    "west": 1,
    "east": 3,
}


def painting_entry_pos(
    anchor: Pos, facing: str
) -> tuple[float, float, float]:
    """Return a structure-entry position inside the painting anchor block.

    The structure placer snaps the entity to ``BlockPos.containing(pos)``
    before recalculating its bounding box. Keeping the entry position inside
    the anchor cell preserves multi-block paintings; using the final AABB
    centre would snap them to the wrong cell.
    """

    x, y, z = anchor
    dx, dz = HORIZONTAL_VECTORS[facing]
    return (
        x + 0.5 - dx * 0.46875,
        y + 0.5,
        z + 0.5 - dz * 0.46875,
    )


def painting_center(
    anchor: Pos, facing: str, width: int, height: int
) -> tuple[float, float, float]:
    """Return the entity position for a painting anchored at ``anchor``.

    This mirrors Painting.calculateBoundingBox in 26.4: start at the centre of
    the anchor block, move 0.46875 toward the wall, then offset by half a block
    for even width/height. The structure entry's blockPos remains the anchor.
    """

    x, y, z = anchor
    dx, dz = HORIZONTAL_VECTORS[facing]
    ccw_x, ccw_z = COUNTER_CLOCKWISE[facing]
    width_offset = 0.5 if width % 2 == 0 else 0.0
    height_offset = 0.5 if height % 2 == 0 else 0.0
    return (
        x + 0.5 - dx * 0.46875 + ccw_x * width_offset,
        y + 0.5 + height_offset,
        z + 0.5 - dz * 0.46875 + ccw_z * width_offset,
    )


def painting_cells(
    anchor: Pos, facing: str, width: int, height: int
) -> tuple[Pos, ...]:
    """Return the block cells covered by a painting at ``anchor``."""

    cx, cy, cz = painting_center(anchor, facing, width, height)
    min_y = math.floor(cy - height / 2)
    if facing in ("north", "south"):
        min_x = math.floor(cx - width / 2)
        return tuple(
            (min_x + dx, min_y + dy, anchor[2])
            for dx in range(width)
            for dy in range(height)
        )
    min_z = math.floor(cz - width / 2)
    return tuple(
        (anchor[0], min_y + dy, min_z + dz)
        for dz in range(width)
        for dy in range(height)
    )


def painting_backing_cell(cell: Pos, facing: str) -> Pos:
    """Return the block behind one painting cell."""

    dx, dz = HORIZONTAL_VECTORS[facing]
    return (cell[0] - dx, cell[1], cell[2] - dz)
