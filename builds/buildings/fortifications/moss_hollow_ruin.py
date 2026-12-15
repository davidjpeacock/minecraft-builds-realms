"""Moss Hollow Ruin: an overgrown hillside watchpost ruin.

The build is 24 x 18 x 24 (x, y, z). The origin is the north-west bottom
corner at the low, downhill surface. The west half of the footprint is a
walled lower court at feet y=1; the east half climbs five blocks into a
terraced upper court at feet y=6. The terraces are joined by a two-wide
stone stair cut through the retaining wall, and a broken tower stair climbs
to a small lookout at feet y=11.

Ground level has a breached gate, a roofless great hall with a collapsed
hearth and fallen trusses, and a barrel-vaulted undercroft cut into the
hillside. The upper court holds the roofless chamber and the stair tower.
The palette is mossy and cracked stone brick, cobble, tuff and andesite with
weathered dark-oak beams, turf, vines, ferns and saplings reclaiming the
walls. Chests and barrels are stocked from ``builds:chests/moss_hollow_cache``
and ``builds:chests/moss_hollow_vault``.

It is standalone: the hill, walls and overgrowth are part of the structure,
with no site function. Stand on the low ground at the north-west corner and
run ``/place template builds:buildings/fortifications/moss_hollow_ruin ~ ~-1 ~``;
the entrance is at (4, 1, 21) and the front gate faces south.
"""

from tools.builder import Builder
from tools.items import written_book
from tools.loot import load_and_register, registered_tables

DESCRIPTION = (
    "An overgrown watchpost half-swallowed by the hillside, its roofless hall "
    "open to the sky and its broken stair still climbing to a lookout. Moss, "
    "ferns and saplings are slowly taking back the walls, but the undercroft "
    "below keeps its old store."
)

SIZE = (24, 18, 24)

GRASS = "minecraft:grass_block[snowy=false]"
PODZOL = "minecraft:podzol[snowy=false]"
COARSE = "minecraft:coarse_dirt"
MOSS = "minecraft:moss_block"

STONE_BRICK = "minecraft:stone_bricks"
MOSSY_BRICK = "minecraft:mossy_stone_bricks"
CRACKED_BRICK = "minecraft:cracked_stone_bricks"
COBBLE = "minecraft:cobblestone"
MOSSY_COBBLE = "minecraft:mossy_cobblestone"
TUFF = "minecraft:tuff"
POLISHED_TUFF = "minecraft:polished_tuff"
ANDESITE = "minecraft:andesite"
POLISHED_ANDESITE = "minecraft:polished_andesite"
PACKED_MUD = "minecraft:packed_mud"
MUD_BRICK = "minecraft:mud_bricks"

DARK_OAK_LOG = "minecraft:dark_oak_log[axis=y]"
OAK_LOG = "minecraft:oak_log[axis=y]"
DARK_OAK_LOG_X = "minecraft:dark_oak_log[axis=x]"
DARK_OAK_LOG_Z = "minecraft:dark_oak_log[axis=z]"
DARK_OAK_SLAB = "minecraft:dark_oak_slab[type=bottom,waterlogged=false]"
DARK_OAK_FENCE = "minecraft:dark_oak_fence[waterlogged=false]"
DARK_OAK_STAIRS = "minecraft:dark_oak_stairs"
BROWN_BED = "minecraft:brown_bed"

STONE_BRICK_STAIRS = "minecraft:stone_brick_stairs"
STONE_BRICK_TOP_STAIR = (
    "minecraft:stone_brick_stairs[facing={facing},half=top,"
    "shape=straight,waterlogged=false]"
)

OAK_LEAVES = (
    "minecraft:oak_leaves[distance=1,persistent=true,waterlogged=false]"
)

VINE_NORTH = "minecraft:vine[east=false,north=true,south=false,up=true,west=false]"
VINE_SOUTH = "minecraft:vine[east=false,north=false,south=true,up=true,west=false]"
VINE_EAST = "minecraft:vine[east=true,north=false,south=false,up=true,west=false]"
VINE_WEST = "minecraft:vine[east=false,north=false,south=false,up=true,west=true]"

SHORT_GRASS = "minecraft:short_grass"
TALL_GRASS = "minecraft:tall_grass"
FERN = "minecraft:fern"
LARGE_FERN = "minecraft:large_fern"
LILAC = "minecraft:lilac"
PEONY = "minecraft:peony"
ROSE_BUSH = "minecraft:rose_bush"
ALLIUM = "minecraft:allium"
OXEYE_DAISY = "minecraft:oxeye_daisy"
AZURE_BLUET = "minecraft:azure_bluet"
CORNFLOWER = "minecraft:cornflower"
BROWN_MUSHROOM = "minecraft:brown_mushroom"
RED_MUSHROOM = "minecraft:red_mushroom"
MOSS_CARPET = "minecraft:moss_carpet"
AZALEA = "minecraft:azalea"
OAK_SAPLING = "minecraft:oak_sapling"
HANGING_ROOTS = "minecraft:hanging_roots[waterlogged=false]"

LANTERN = "minecraft:lantern[hanging=false,waterlogged=false]"
HANGING_LANTERN = "minecraft:lantern[hanging=true,waterlogged=false]"
CHAIN = "minecraft:iron_chain[axis=y,waterlogged=false]"
CAMPFIRE = (
    "minecraft:campfire[facing=north,lit=true,signal_fire=false,"
    "waterlogged=false]"
)
WALL_TORCH = "minecraft:wall_torch[facing={facing}]"

BARREL = "minecraft:barrel[facing=up,open=false]"
FURNACE = "minecraft:furnace[facing=east,lit=false]"
CHEST_CACHE = "builds:chests/moss_hollow_cache"
CHEST_VAULT = "builds:chests/moss_hollow_vault"

FLOOR_GROUND = 1
FLOOR_TERRACE = 6
FLOOR_TOWER = 11

JOURNAL = written_book(
    "The Watch at Moss Hollow",
    "The Last Warden",
    [
        "The hill keeps the wind off the low court, and the old vault keeps "
        "the cold off the stores.",
        "The east stair is still sound. I have been up it every morning "
        "since the roof came down.",
        "If you are reading this, take what you need from the undercroft. "
        "Leave the lamp burning.",
    ],
)


def _hash(x: int, y: int, z: int) -> int:
    return ((x * 73856093) ^ (y * 19349663) ^ (z * 83492791)) & 0x7FFFFFFF


def ground_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 23 == 0:
        return MOSS
    if value % 13 == 0:
        return PODZOL
    if value % 7 == 0:
        return COARSE
    return GRASS


def hill_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 17 == 0:
        return MOSSY_COBBLE
    if value % 11 == 0:
        return TUFF
    if value % 7 == 0:
        return COBBLE
    return ANDESITE


def terrace_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 19 == 0:
        return MOSSY_BRICK
    if value % 13 == 0:
        return CRACKED_BRICK
    if value % 7 == 0:
        return POLISHED_ANDESITE
    return STONE_BRICK


def wall_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if y == 1:
        return MOSSY_COBBLE if value % 3 else COBBLE
    if value % 19 == 0:
        return MOSSY_BRICK
    if value % 13 == 0:
        return CRACKED_BRICK
    if value % 11 == 0:
        return MOSSY_COBBLE
    if value % 7 == 0:
        return TUFF
    return STONE_BRICK


def cellar_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 11 == 0:
        return MOSSY_BRICK
    if value % 7 == 0:
        return CRACKED_BRICK
    if value % 5 == 0:
        return TUFF
    return STONE_BRICK


def path_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 5 == 0:
        return COBBLE
    if value % 3 == 0:
        return PACKED_MUD
    return MUD_BRICK


def chest(facing: str) -> str:
    return (
        f"minecraft:chest[facing={facing},type=single,waterlogged=false]"
    )


def plant(b: Builder, x: int, z: int, block: str, y: int = 1) -> None:
    b.set((x, y, z), block)


def tall_plant(b: Builder, x: int, z: int, block: str, y: int = 1) -> None:
    b.set((x, y, z), f"{block}[half=lower]")
    b.set((x, y + 1, z), f"{block}[half=upper]")


def vine(
    b: Builder,
    x: int,
    y: int,
    z: int,
    side: str,
    height: int = 1,
) -> None:
    state = {
        "north": VINE_NORTH,
        "south": VINE_SOUTH,
        "east": VINE_EAST,
        "west": VINE_WEST,
    }[side]
    for offset in range(height):
        b.set((x, y + offset, z), state)


def small_tree(
    b: Builder,
    x: int,
    z: int,
    y: int,
    *,
    trunk: str = DARK_OAK_LOG,
    leaves: str = OAK_LEAVES,
    height: int = 3,
) -> None:
    for offset in range(height):
        b.set((x, y + offset, z), trunk)
    crown_y = y + height
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            b.set((x + dx, crown_y, z + dz), leaves)
    b.set((x, crown_y + 1, z), leaves)


def build() -> Builder:
    # Keep the recipe loadable on its own: tools/build.py preloads loot
    # tables, while tests and one-off imports may call build() directly.
    if CHEST_CACHE not in registered_tables():
        load_and_register()

    b = Builder("buildings/fortifications/moss_hollow_ruin", size=SIZE)
    b.floor("ground", FLOOR_GROUND)
    b.floor("terrace", FLOOR_TERRACE)
    b.floor("tower", FLOOR_TOWER)
    b.entrance((4, 1, 21))

    b.room(
        "gate court",
        ((1, 1, 10), (12, 5, 21)),
        floor="ground",
        target=(4, 1, 18),
    )
    b.room(
        "great hall",
        ((1, 1, 1), (11, 5, 9)),
        floor="ground",
        target=(6, 1, 5),
    )
    b.room(
        "undercroft",
        ((14, 1, 8), (22, 4, 19)),
        floor="ground",
        target=(18, 1, 14),
    )
    b.room(
        "upper chamber",
        ((15, 6, 1), (21, 9, 7)),
        floor="terrace",
        target=(18, 6, 4),
    )
    b.room(
        "tower lookout",
        ((17, 11, 13), (21, 15, 15)),
        floor="tower",
        target=(19, 11, 13),
    )

    # Clear the whole above-ground volume, then lay the cut hillside.
    b.clear((0, 1, 0), (23, 17, 23))
    b.fill_fn((0, 0, 0), (23, 0, 23), ground_block)
    b.fill_fn((14, 1, 0), (23, 4, 23), hill_block)
    b.fill_fn((14, 5, 0), (23, 5, 23), terrace_block)

    low_court(b)
    great_hall(b)
    retaining_wall(b)
    upper_court(b)
    upper_chamber(b)
    stair_tower(b)
    undercroft(b)
    stair_and_paths(b)
    overgrowth(b)
    return b


# ---------------------------------------------------------------------------
# Lower court
# ---------------------------------------------------------------------------
def low_court(b: Builder) -> None:
    # Perimeter wall, one block thick. The west and north sides are shared
    # with the great hall.
    b.fill_fn((1, 1, 1), (1, 4, 22), wall_block)
    b.fill_fn((1, 1, 1), (12, 4, 1), wall_block)
    b.fill_fn((1, 1, 22), (12, 4, 22), wall_block)

    # Gate opening and squat flanking piers.
    b.clear((4, 1, 22), (5, 3, 22))
    b.fill_fn((3, 1, 22), (3, 5, 22), wall_block)
    b.fill_fn((6, 1, 22), (6, 5, 22), wall_block)
    b.set((3, 6, 22), TUFF)
    b.set((6, 6, 22), TUFF)
    b.set((4, 4, 22), CRACKED_BRICK)
    b.set((5, 4, 22), MOSSY_BRICK)

    # A collapsed service range fills the narrow slot between the hall and
    # the retaining wall rather than leaving an unreachable one-wide alley.
    b.fill_fn((12, 1, 2), (12, 3, 8), wall_block)

    # Ragged crenellations on the south and west wall tops.
    for x in (1, 3, 6, 8, 10, 12):
        b.set((x, 5, 22), wall_block(x, 5, 22))
    for z in (3, 6, 9, 12, 16, 20):
        b.set((1, 5, z), wall_block(1, 5, z))


def great_hall(b: Builder) -> None:
    # The hall occupies the north-west corner of the lower court. Its outer
    # walls are the perimeter; the east and south walls are its own.
    b.fill_fn((11, 1, 1), (11, 5, 9), wall_block)
    b.fill_fn((1, 1, 9), (11, 5, 9), wall_block)

    # Doorway from the court, with a broken lintel above.
    b.clear((5, 1, 9), (6, 2, 9))

    # Hearth set into the north wall, with a broken chimney above.
    b.hearth(
        (4, 1, 1),
        (7, 3, 1),
        (5, 1, 1),
        (6, 2, 1),
        block=MOSSY_BRICK,
        fire=CAMPFIRE,
        mantel=DARK_OAK_SLAB,
        name="collapsed hearth",
    )
    b.fill_fn((5, 4, 1), (6, 8, 1), wall_block)
    b.set((5, 8, 1), CRACKED_BRICK)
    b.set((6, 8, 1), MOSSY_BRICK)

    # Surviving roof beams, open to the sky.
    for z in (3, 7):
        b.fill((2, 5, z), (10, 5, z), DARK_OAK_LOG_X)
        b.clear((5, 5, z), (6, 5, z))
    for x in (3, 9):
        b.fill((x, 4, 2), (x, 4, 8), DARK_OAK_LOG_Z)
    b.clear((3, 4, 5), (3, 4, 6))
    b.clear((9, 4, 4), (9, 4, 5))

    # Fallen trusses on the floor, kept away from the central route.
    b.fill((7, 1, 8), (9, 1, 8), DARK_OAK_LOG_X)
    b.set((7, 2, 8), DARK_OAK_LOG_X)
    b.fill((2, 1, 2), (3, 1, 2), DARK_OAK_LOG_X)

    # Rubble in the corners.
    b.fill((2, 1, 8), (2, 2, 8), MOSSY_COBBLE)
    b.set((10, 1, 8), CRACKED_BRICK)
    b.set((10, 2, 8), COBBLE)
    b.set((2, 1, 3), COBBLE)

    # Table, storage and fittings along the walls.
    b.table(
        (8, 1, 3),
        (9, 1, 4),
        top_block=DARK_OAK_SLAB,
        leg_block=DARK_OAK_FENCE,
        legs="corners",
        name="fallen table",
    )
    b.chair((8, 1, 5), facing="west", block=DARK_OAK_STAIRS)
    b.set((2, 1, 3), FURNACE)
    b.set((2, 1, 4), BARREL)
    b.container(
        (2, 1, 7),
        chest("east"),
        loot_table=CHEST_CACHE,
    )
    b.container(
        (10, 1, 2),
        chest("west"),
        loot_table=CHEST_CACHE,
    )
    b.set((10, 1, 7), BARREL)

    # A banner survives on each wall.
    b.wall_banner((3, 2, 2), facing="south", color="red")
    b.wall_banner((2, 2, 6), facing="east", color="black")

    # A self-sown tree in the north-east corner.
    small_tree(b, 9, 2, 1, trunk=DARK_OAK_LOG, leaves=OAK_LEAVES, height=3)

    # Hall greenery, all away from the centre.
    plant(b, 2, 5, FERN)
    plant(b, 2, 6, SHORT_GRASS)
    plant(b, 10, 4, FERN)
    plant(b, 10, 5, BROWN_MUSHROOM)
    b.set((10, 1, 3), MOSS_CARPET)
    b.set((2, 1, 8), MOSS_CARPET)
    for x, z, side in (
        (10, 2, "east"),
        (10, 3, "east"),
        (3, 8, "south"),
        (4, 8, "south"),
        (7, 8, "south"),
    ):
        vine(b, x, 2, z, side, height=2)


# ---------------------------------------------------------------------------
# Retaining wall and upper court
# ---------------------------------------------------------------------------
def retaining_wall(b: Builder) -> None:
    # The west face of the cut hillside. The lower two blocks at z=11..12
    # open into the undercroft.
    b.fill_fn((13, 1, 0), (13, 6, 23), wall_block)
    b.clear((13, 1, 11), (13, 2, 12))

    # Ragged parapet along the top.
    for z in (2, 5, 8, 14, 17, 23):
        b.set((13, 7, z), wall_block(13, 7, z))


def upper_court(b: Builder) -> None:
    # Outer curtain walls of the high terrace.
    b.fill_fn((23, 6, 0), (23, 8, 23), wall_block)
    b.fill_fn((14, 6, 0), (23, 8, 0), wall_block)
    b.fill_fn((14, 6, 23), (23, 8, 23), wall_block)

    # Crenellations and collapsed tops.
    for x in (14, 17, 20, 23):
        b.set((x, 9, 0), wall_block(x, 9, 0))
        b.set((x, 9, 23), wall_block(x, 9, 23))
    for z in (3, 7, 11, 15, 19, 23):
        b.set((23, 9, z), wall_block(23, 9, z))
    b.clear((23, 8, 6), (23, 8, 7))
    b.clear((18, 8, 0), (19, 8, 0))

    # Weathered paving patches.
    b.fill((14, 5, 9), (21, 5, 11), POLISHED_ANDESITE)
    for x in range(14, 22, 3):
        b.set((x, 5, 12), POLISHED_TUFF)

    # A collapsed planter and rubble on the open south terrace.
    b.fill((20, 6, 20), (22, 6, 21), MOSSY_BRICK)
    b.set((20, 7, 20), MOSSY_BRICK)
    b.set((22, 7, 21), CRACKED_BRICK)
    b.set((20, 6, 19), FERN)
    b.set((21, 6, 19), SHORT_GRASS)

    # Vines on the curtain walls.
    for x, z, side in (
        (14, 1, "north"),
        (22, 1, "north"),
        (22, 3, "east"),
        (22, 9, "east"),
        (15, 22, "south"),
        (19, 22, "south"),
    ):
        vine(b, x, 6, z, side, height=3)


def upper_chamber(b: Builder) -> None:
    # A roofless chamber in the north-east corner of the terrace.
    b.fill_fn((15, 6, 1), (21, 9, 1), wall_block)
    b.fill_fn((15, 6, 7), (21, 9, 7), wall_block)
    b.fill_fn((15, 6, 1), (15, 9, 7), wall_block)
    b.fill_fn((21, 6, 1), (21, 9, 7), wall_block)

    # Two-wide south doorway.
    b.clear((17, 6, 7), (18, 7, 7))

    # Ragged wall tops.
    b.clear((16, 9, 1), (17, 9, 1))
    b.clear((21, 8, 5), (21, 9, 5))
    b.clear((15, 9, 3), (15, 9, 3))
    b.set((19, 9, 7), MOSSY_BRICK)

    # Broken ceiling beams and a self-sown tree through the missing roof.
    b.fill((16, 9, 3), (20, 9, 3), DARK_OAK_LOG_X)
    b.clear((18, 9, 3), (19, 9, 3))
    b.fill((16, 9, 6), (19, 9, 6), DARK_OAK_LOG_X)
    b.clear((17, 9, 6), (17, 9, 6))
    small_tree(b, 16, 6, 6, trunk=OAK_LOG, leaves=OAK_LEAVES, height=3)

    # Survivor's bed and stores.
    b.bed((16, 6, 2), facing="east", block=BROWN_BED)
    b.container(
        (20, 6, 2),
        chest("west"),
        loot_table=CHEST_CACHE,
    )
    b.set((20, 6, 3), BARREL)
    b.lectern_book(
        (16, 6, 4),
        facing="south",
        book=JOURNAL,
        name="warden's journal",
    )

    # A little light and greenery.
    b.set((20, 7, 5), WALL_TORCH.format(facing="west"))
    b.set((18, 6, 6), MOSS_CARPET)
    b.set((18, 6, 2), FERN)
    b.set((19, 6, 2), SHORT_GRASS)
    b.set((20, 6, 6), BROWN_MUSHROOM)
    for x, z, side in (
        (16, 3, "west"),
        (16, 5, "west"),
        (19, 2, "north"),
        (19, 6, "south"),
    ):
        vine(b, x, 6, z, side, height=3)


# ---------------------------------------------------------------------------
# Tower
# ---------------------------------------------------------------------------
def stair_tower(b: Builder) -> None:
    # A square stair tower on the south-east terrace.
    b.fill_fn((16, 6, 12), (22, 15, 12), wall_block)
    b.fill_fn((16, 6, 18), (22, 15, 18), wall_block)
    b.fill_fn((16, 6, 13), (16, 15, 17), wall_block)
    b.fill_fn((22, 6, 13), (22, 15, 17), wall_block)

    # Terrace doorway in the west wall.
    b.clear((16, 6, 13), (16, 7, 14))

    # Broken top: keep a one-block parapet on the view sides, a two-block
    # parapet beside the stair, and ragged fragments above.
    for z in range(12, 19):
        b.clear((16, 12, z), (16, 15, z))
        b.clear((22, 13, z), (22, 15, z))
    for x in range(16, 23):
        b.clear((x, 12, 12), (x, 15, 12))
        b.clear((x, 13, 18), (x, 15, 18))
    b.fill_fn((16, 12, 12), (16, 16, 12), wall_block)
    b.fill_fn((22, 12, 18), (22, 16, 18), wall_block)
    b.fill_fn((19, 12, 12), (21, 13, 12), wall_block)
    b.fill_fn((16, 12, 17), (16, 14, 17), wall_block)
    b.fill_fn((18, 12, 18), (18, 13, 18), wall_block)
    b.fill_fn((22, 12, 16), (22, 13, 16), wall_block)

    # The stair rises east along the south wall. A solid support ramp makes
    # the flight read as part of the masonry.
    b.stair_flight(
        (17, 6, 16),
        direction="east",
        steps=5,
        width=2,
        block=STONE_BRICK_STAIRS,
        support=lambda x, y, z: wall_block(x, y, z),
        name="tower stair",
    )

    # The upper floor is a broken platform; its south edge has a parapet
    # except for the two-wide stair landing. Two open gates make the stair
    # head read as a rail rather than an unguarded drop.
    b.fill((17, 10, 13), (21, 10, 15), STONE_BRICK)
    b.fill_fn((17, 11, 15), (19, 11, 15), wall_block)
    for x in (20, 21):
        b.gate(
            (x, 11, 15),
            facing="south",
            block="minecraft:dark_oak_fence_gate",
            open=True,
        )
    b.set((19, 10, 13), POLISHED_ANDESITE)
    b.set((20, 10, 13), POLISHED_ANDESITE)
    b.set((19, 10, 14), POLISHED_ANDESITE)
    b.set((20, 10, 14), POLISHED_ANDESITE)

    # Tower stores and light.
    b.container(
        (17, 11, 13),
        chest("east"),
        loot_table=CHEST_VAULT,
    )
    b.container(
        (21, 6, 15),
        chest("west"),
        loot_table=CHEST_VAULT,
    )
    b.set((21, 6, 13), BARREL)
    b.set((21, 6, 14), BARREL)
    b.set((17, 7, 13), WALL_TORCH.format(facing="south"))
    b.set((20, 12, 13), WALL_TORCH.format(facing="south"))
    b.set((18, 6, 15), MOSS_CARPET)
    b.set((20, 6, 14), FERN)
    b.set((18, 11, 13), BROWN_MUSHROOM)
    b.set((17, 11, 14), MOSS_CARPET)


# ---------------------------------------------------------------------------
# Undercroft
# ---------------------------------------------------------------------------
def undercroft(b: Builder) -> None:
    # Cut the cellar out of the hill and line it.
    b.clear((14, 1, 8), (22, 3, 19))
    b.fill_fn((14, 0, 8), (22, 0, 19), cellar_block)
    b.fill_fn((14, 4, 8), (22, 4, 19), cellar_block)

    b.fill_fn((14, 1, 8), (14, 3, 19), cellar_block)
    b.fill_fn((22, 1, 8), (22, 3, 19), cellar_block)
    b.fill_fn((14, 1, 8), (22, 3, 8), cellar_block)
    b.fill_fn((14, 1, 19), (22, 3, 19), cellar_block)

    # Top-half stairs turn the ceiling edges into a low barrel vault.
    for z in range(9, 19):
        b.set((15, 4, z), STONE_BRICK_TOP_STAIR.format(facing="east"))
        b.set((21, 4, z), STONE_BRICK_TOP_STAIR.format(facing="west"))
    for x in range(15, 22):
        b.set((x, 4, 8), STONE_BRICK_TOP_STAIR.format(facing="south"))
        b.set((x, 4, 19), STONE_BRICK_TOP_STAIR.format(facing="north"))

    # Two-wide entrance through the retaining wall and the cellar face.
    b.clear((13, 1, 11), (14, 2, 12))
    b.set((13, 3, 10), MOSSY_BRICK)
    b.set((13, 3, 13), CRACKED_BRICK)

    # Two heavy piers carry the ceiling.
    for z in (10, 17):
        b.fill_fn((18, 1, z), (18, 3, z), cellar_block)
        b.set((18, 1, z), POLISHED_ANDESITE)

    # Ceiling beams and hanging roots.
    for z in (12, 16):
        b.fill((15, 4, z), (21, 4, z), DARK_OAK_LOG_X)
    for x, z in ((15, 9), (21, 18), (16, 16), (20, 12)):
        b.set((x, 3, z), HANGING_ROOTS)

    # Stores along the walls, with a clear central aisle.
    b.container((21, 1, 9), chest("west"), loot_table=CHEST_CACHE)
    b.container((21, 1, 11), chest("west"), loot_table=CHEST_VAULT)
    b.container((21, 1, 13), chest("west"), loot_table=CHEST_CACHE)
    b.container((21, 1, 15), chest("west"), loot_table=CHEST_VAULT)
    b.set((21, 1, 17), BARREL)
    b.container((15, 1, 9), chest("east"), loot_table=CHEST_CACHE)
    b.set((15, 1, 15), BARREL)
    b.container((15, 1, 18), chest("east"), loot_table=CHEST_VAULT)
    b.container((17, 1, 9), chest("south"), loot_table=CHEST_CACHE)
    b.container((19, 1, 9), chest("south"), loot_table=CHEST_CACHE)
    b.set((16, 1, 18), BARREL)
    b.container((20, 1, 18), chest("north"), loot_table=CHEST_VAULT)

    # Wall torches and a pair of low lanterns under the ceiling.
    b.set((15, 2, 10), WALL_TORCH.format(facing="east"))
    b.set((21, 2, 12), WALL_TORCH.format(facing="west"))
    for x, z in ((16, 13), (20, 15)):
        b.set((x, 3, z), CHAIN)
        b.set((x, 2, z), HANGING_LANTERN)

    # Damp growth.
    b.set((15, 1, 10), MOSS_CARPET)
    b.set((21, 1, 10), MOSS_CARPET)
    b.set((16, 1, 17), BROWN_MUSHROOM)
    b.set((20, 1, 10), RED_MUSHROOM)
    b.set((19, 1, 18), FERN)
    b.set((15, 1, 12), MOSS_CARPET)
    vine(b, 15, 1, 14, "west", height=2)
    vine(b, 21, 1, 16, "east", height=2)


# ---------------------------------------------------------------------------
# Stair and paths
# ---------------------------------------------------------------------------
def stair_and_paths(b: Builder) -> None:
    # Paths on the lower court ground.
    for z in range(10, 22):
        for x in (4, 5):
            b.set((x, 0, z), path_block(x, 0, z))
    for x in range(5, 13):
        for z in (11, 12):
            b.set((x, 0, z), path_block(x, 0, z))
    for x in range(4, 9):
        for z in (19, 20):
            b.set((x, 0, z), path_block(x, 0, z))

    # A torch lights the mouth of the undercroft from the court side.
    b.set((12, 2, 10), WALL_TORCH.format(facing="east"))

    # Trench walls flank the grand stair through the retaining wall.
    for z in (18, 21):
        b.fill_fn((9, 1, z), (12, 6, z), wall_block)
    for x in (9, 10, 11, 12):
        b.set((x, 7, 18), wall_block(x, 7, 18))
        b.set((x, 7, 21), wall_block(x, 7, 21))

    # Open the top of the retaining wall before laying the top step, so the
    # flight has two blocks of headroom at the landing.
    b.clear((13, 6, 19), (13, 7, 20))

    # Five steps rise east from the lower court to the terrace.
    b.stair_flight(
        (9, 1, 19),
        direction="east",
        steps=5,
        width=2,
        block=STONE_BRICK_STAIRS,
        support=lambda x, y, z: wall_block(x, y, z),
        name="terrace stair",
    )

    # The upper landing is open, but the stair mouth gets a broken arch.
    for z in (18, 21):
        b.set((13, 7, z), wall_block(13, 7, z))
        b.set((13, 8, z), MOSSY_BRICK)
        b.set((14, 8, z), MOSSY_BRICK)


# ---------------------------------------------------------------------------
# Overgrowth and camp dressing
# ---------------------------------------------------------------------------
def overgrowth(b: Builder) -> None:
    # Adventurer's camp in the south-west corner of the court.
    b.set((2, 1, 17), CAMPFIRE)
    b.chair((3, 1, 17), facing="west", block=DARK_OAK_STAIRS)
    b.chair((2, 1, 18), facing="north", block=DARK_OAK_STAIRS)
    b.container((2, 1, 19), chest("east"), loot_table=CHEST_CACHE)
    b.set((3, 1, 16), BARREL)
    b.set((3, 2, 16), LANTERN)

    # A dead-ish tree in the court and a sapling in the hall.
    small_tree(b, 10, 16, 1, trunk=DARK_OAK_LOG, leaves=OAK_LEAVES, height=3)

    # Courtyard border planting.
    for x, z, block in (
        (2, 11, FERN),
        (3, 11, FERN),
        (8, 10, SHORT_GRASS),
        (9, 10, TALL_GRASS),
        (11, 11, LARGE_FERN),
        (2, 14, LARGE_FERN),
        (3, 14, FERN),
        (10, 13, FERN),
        (6, 16, SHORT_GRASS),
        (7, 17, FERN),
        (2, 20, LILAC),
        (7, 21, ROSE_BUSH),
        (8, 21, PEONY),
        (11, 14, CORNFLOWER),
        (12, 15, OXEYE_DAISY),
        (12, 16, AZURE_BLUET),
        (3, 20, ALLIUM),
        (6, 21, ROSE_BUSH),
    ):
        if block in (LARGE_FERN, LILAC, PEONY, ROSE_BUSH):
            tall_plant(b, x, z, block)
        else:
            plant(b, x, z, block)

    for x, z in (
        (2, 12),
        (8, 11),
        (9, 16),
        (10, 17),
        (3, 21),
        (11, 17),
    ):
        b.set((x, 1, z), MOSS_CARPET)
    for x, z in (
        (8, 13),
        (9, 13),
        (11, 16),
        (11, 15),
        (4, 15),
        (6, 14),
    ):
        b.set((x, 1, z), SHORT_GRASS)

    # Upper terrace greenery, away from the main terrace corridor.
    for x, z, block in (
        (14, 2, FERN),
        (14, 4, FERN),
        (14, 6, FERN),
        (14, 10, SHORT_GRASS),
        (14, 21, FERN),
        (22, 2, LARGE_FERN),
        (22, 5, PEONY),
        (22, 8, FERN),
        (18, 9, SHORT_GRASS),
        (19, 10, FERN),
        (20, 21, LILAC),
        (21, 20, FERN),
        (15, 12, SHORT_GRASS),
    ):
        if block in (LARGE_FERN, LILAC, PEONY):
            tall_plant(b, x, z, block, y=FLOOR_TERRACE)
        else:
            plant(b, x, z, block, y=FLOOR_TERRACE)

    for x, z in (
        (14, 9),
        (22, 9),
        (20, 22),
        (15, 21),
        (22, 11),
    ):
        b.set((x, FLOOR_TERRACE, z), MOSS_CARPET)
    b.set((19, FLOOR_TERRACE, 3), BROWN_MUSHROOM)
    b.set((14, FLOOR_TERRACE, 8), OAK_SAPLING)
    b.set((22, FLOOR_TERRACE, 10), AZALEA)

    # Vines on the lower walls.
    for x, z, side, height in (
        (2, 2, "north", 3),
        (7, 2, "north", 2),
        (2, 5, "west", 3),
        (2, 12, "west", 2),
        (2, 17, "west", 3),
        (7, 10, "south", 2),
        (10, 10, "south", 3),
        (10, 4, "east", 3),
        (10, 6, "east", 2),
        (12, 10, "east", 3),
        (12, 15, "east", 3),
    ):
        vine(b, x, 2, z, side, height=height)
