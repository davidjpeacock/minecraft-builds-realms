"""A round overgrown keeper's hut in a forest clearing.

The build is 16 x 13 x 16 (x, y, z). The origin is the north-west bottom
corner at the clearing surface, with the hut floor flush at y=0.

The hut is one round room, about nine blocks across, with a big double bed,
an inglenook hearth and chimney, a table with chairs, a cooking and storage
corner, a bookshelf, rugs and hanging lanterns. A conical dark-oak roof
patched with moss rises to a lantern finial, and a stone chimney climbs its
east slope. The flat stone entry bay on the south side frames a dark-oak
door under the eaves, opening onto a mossy path through ferns, pumpkins, a
woodpile and two small oaks.

The room is one floor, so there are no stairs. The clearing is flat, so the
build drops onto open ground. It is standalone: the clearing and garden are
part of the structure, with no site function. The entrance is at (7, 1, 11),
the door is at (7, 1, 12), and the room target is (7, 1, 7).
"""

from tools.builder import Builder
from tools.items import item

DESCRIPTION = (
    "A round keeper's hut tucked into a forest clearing, its moss-patched "
    "conical roof leaning over a warm, cluttered single room. Ferns, pumpkins "
    "and split wood crowd the path to a dark-oak door."
)

SIZE = (16, 13, 16)
CENTER = 7

STONE_BRICK = "minecraft:stone_bricks"
MOSSY_BRICK = "minecraft:mossy_stone_bricks"
CRACKED_BRICK = "minecraft:cracked_stone_bricks"
COBBLE = "minecraft:cobblestone"
MOSSY_COBBLE = "minecraft:mossy_cobblestone"
TUFF = "minecraft:tuff"
POLISHED_ANDESITE = "minecraft:polished_andesite"

DARK_OAK = "minecraft:dark_oak_planks"
DARK_OAK_LOG_X = "minecraft:dark_oak_log[axis=x]"
DARK_OAK_SLAB = "minecraft:dark_oak_slab[type=bottom,waterlogged=false]"
DARK_OAK_FENCE = "minecraft:dark_oak_fence[waterlogged=false]"
DARK_OAK_DOOR = "minecraft:dark_oak_door"
DARK_OAK_STAIRS = "minecraft:dark_oak_stairs"
GLASS_PANE = "minecraft:glass_pane[waterlogged=false]"

GRASS = "minecraft:grass_block[snowy=false]"
COARSE = "minecraft:coarse_dirt"
PODZOL = "minecraft:podzol[snowy=false]"
MOSS = "minecraft:moss_block"
PACKED_MUD = "minecraft:packed_mud"
MUD_BRICK = "minecraft:mud_bricks"

OAK_LOG = "minecraft:oak_log[axis=y]"
OAK_LOG_X = "minecraft:oak_log[axis=x]"
OAK_LEAVES = (
    "minecraft:oak_leaves[distance=1,persistent=true,waterlogged=false]"
)
VINE = "minecraft:vine[east=false,north=false,south=false,up=true,west=false]"

SHORT_GRASS = "minecraft:short_grass"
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

LANTERN = "minecraft:lantern[hanging=false,waterlogged=false]"
HANGING_LANTERN = "minecraft:lantern[hanging=true,waterlogged=false]"
CHAIN = "minecraft:iron_chain[axis=y,waterlogged=false]"
CAMPFIRE = (
    "minecraft:campfire[facing=north,lit=true,signal_fire=false,"
    "waterlogged=false]"
)

BARREL = "minecraft:barrel[facing=up,open=false]"
CHEST_SOUTH = "minecraft:chest[facing=south,type=single,waterlogged=false]"
FURNACE = "minecraft:furnace[facing=east,lit=false]"
SMOKER = "minecraft:smoker[facing=north,lit=false]"
CRAFTING_TABLE = "minecraft:crafting_table"
CAULDRON = "minecraft:cauldron"
RED_BED = "minecraft:red_bed"
BROWN_CARPET = "minecraft:brown_carpet"
RED_CARPET = "minecraft:red_carpet"
POTTED_FERN = "minecraft:potted_fern"

PUMPKIN = "minecraft:pumpkin"
HAY_BALE = "minecraft:hay_block[axis=y]"
COMPOSTER = "minecraft:composter[level=0]"

ROOM_BOUNDS = (
    ((7, 1, 3), (7, 5, 3)),
    ((5, 1, 4), (9, 5, 4)),
    ((4, 1, 5), (10, 5, 5)),
    ((4, 1, 6), (10, 5, 6)),
    ((3, 1, 7), (11, 5, 7)),
    ((4, 1, 8), (10, 5, 8)),
    ((4, 1, 9), (10, 5, 9)),
    ((5, 1, 10), (9, 5, 10)),
    ((6, 1, 11), (8, 5, 11)),
)


def _hash(x: int, y: int, z: int) -> int:
    return ((x * 73856093) ^ (y * 19349663) ^ (z * 83492791)) & 0x7FFFFFFF


def ground_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 17 == 0:
        return MOSS
    if value % 11 == 0:
        return PODZOL
    if value % 7 == 0:
        return COARSE
    return GRASS


def floor_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 13 == 0:
        return MOSSY_BRICK
    if value % 7 == 0:
        return COBBLE
    if value % 5 == 0:
        return TUFF
    return STONE_BRICK


def wall_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if y == 1:
        return MOSSY_COBBLE if value % 4 else COBBLE
    if value % 19 == 0:
        return MOSSY_BRICK
    if value % 13 == 0:
        return CRACKED_BRICK
    if value % 9 == 0:
        return TUFF
    if value % 7 == 0:
        return COBBLE
    return STONE_BRICK


def roof_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 9 == 0:
        return MOSS
    return DARK_OAK


def plant(b: Builder, x: int, z: int, block: str) -> None:
    b.set((x, 1, z), block)


def tall_plant(b: Builder, x: int, z: int, block: str) -> None:
    b.set((x, 1, z), f"{block}[half=lower]")
    b.set((x, 2, z), f"{block}[half=upper]")


def small_tree(b: Builder, x: int, z: int) -> None:
    for y in (1, 2, 3):
        b.set((x, y, z), OAK_LOG)
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            b.set((x + dx, 4, z + dz), OAK_LEAVES)
    b.set((x, 5, z), OAK_LEAVES)


def build() -> Builder:
    b = Builder("buildings/dwellings/keeper_hut", size=SIZE)
    b.floor("ground", 1)
    b.entrance((7, 1, 11))
    b.room(
        "round room",
        ROOM_BOUNDS,
        floor="ground",
        target=(7, 1, 7),
    )

    # Empty the volume so terrain cannot intrude into the clearing or hut.
    b.clear((0, 1, 0), (15, 12, 15))

    # Flat clearing with a stone floor disc under the round hut.
    b.fill_fn((0, 0, 0), (15, 0, 15), ground_block)
    b.disc(CENTER, CENTER, 0, 5, fn=floor_block)

    # Rough stone shell, one room wide, with a flat south entry bay.
    for x in range(16):
        for z in range(16):
            distance = (x - CENTER) ** 2 + (z - CENTER) ** 2
            if 16 < distance <= 25:
                for y in range(1, 6):
                    b.set((x, y, z), wall_block(x, y, z))

    for x in (6, 8):
        for y in range(1, 6):
            b.set((x, y, 12), wall_block(x, y, 12))
    for y in (3, 4, 5):
        b.set((7, y, 12), wall_block(7, y, 12))

    # Open the vestibule and cut the door through the flat bay.
    b.clear((6, 1, 11), (8, 5, 11))
    b.clear((7, 1, 12), (7, 2, 12))
    b.set((7, 3, 12), DARK_OAK_LOG_X)
    b.door(
        (7, 1, 12),
        facing="south",
        block=DARK_OAK_DOOR,
        hinge="left",
        open=False,
        name="front door",
    )

    # Windows at the north and west cardinal points.
    b.window(
        (7, 2, 2),
        facing="north",
        height=3,
        width=1,
        block=GLASS_PANE,
        sill=POLISHED_ANDESITE,
        name="north window",
    )
    b.window(
        (2, 2, 7),
        facing="west",
        height=3,
        width=1,
        block=GLASS_PANE,
        sill=POLISHED_ANDESITE,
        name="west window",
    )

    # Conical roof: stepped full discs with moss growing through the shingles.
    for y, radius in ((6, 6), (7, 5), (8, 4), (9, 3), (10, 2), (11, 1)):
        b.disc(CENTER, CENTER, y, radius, fn=roof_block)

    # Lantern finial on the roof peak.
    b.set((7, 12, 7), LANTERN)

    # A few mossy patches sitting on the exposed eave step.
    for x, z in ((7, 1), (1, 7), (13, 7), (7, 13)):
        b.set((x, 7, z), MOSS_CARPET)

    # Hanging vines under the eaves, kept clear of the door.
    for x, z in ((7, 1), (13, 7), (1, 7)):
        b.set((x, 5, z), VINE)
    b.set((7, 5, 13), VINE)

    # ------------------------------------------------------------------
    # Interior: sleeping corner, hearth, table, kitchen and storage.
    # ------------------------------------------------------------------
    b.bed((5, 1, 5), facing="west", block=RED_BED, name="big bed north")
    b.bed((5, 1, 6), facing="west", block=RED_BED, name="big bed south")

    b.container(
        (5, 1, 4),
        CHEST_SOUTH,
        contents={
            0: item("minecraft:bread", count=4),
            1: item("minecraft:torch", count=6),
            2: item("minecraft:iron_ingot", count=3),
            3: item("minecraft:bone_meal", count=4),
        },
    )
    b.set((6, 1, 4), POTTED_FERN)

    b.set((4, 1, 7), BARREL)
    b.set((4, 2, 7), LANTERN)

    b.hearth(
        (10, 1, 7),
        (11, 3, 8),
        (10, 1, 7),
        (10, 2, 7),
        block=MOSSY_BRICK,
        fire=CAMPFIRE,
        mantel=DARK_OAK_SLAB,
        name="inglenook hearth",
    )
    b.fill((9, 3, 7), (9, 3, 8), DARK_OAK)
    b.set((9, 4, 7), POTTED_FERN)
    b.set((9, 4, 8), LANTERN)

    # Chimney breast climbing out of the roof on the east side.
    for y in range(4, 12):
        b.set((10, y, 7), wall_block(10, y, 7))
    b.set((10, 12, 7), CAMPFIRE)

    b.table(
        (8, 1, 9),
        (9, 1, 10),
        top_block=DARK_OAK_SLAB,
        leg_block=DARK_OAK_FENCE,
        legs="perimeter",
        name="round table",
    )
    b.chair((8, 1, 8), facing="south", block=DARK_OAK_STAIRS)
    b.chair((10, 1, 9), facing="west", block=DARK_OAK_STAIRS)

    b.set((4, 1, 8), CRAFTING_TABLE)
    b.set((5, 1, 8), BARREL)
    b.set((4, 1, 9), FURNACE)
    b.set((5, 1, 9), CAULDRON)
    b.set((5, 1, 10), SMOKER)

    b.bookshelf_wall((9, 1, 4), (9, 2, 4), against="north")
    b.set((9, 1, 5), BARREL)
    b.wall_banner((9, 3, 4), facing="south")

    b.set((8, 1, 11), BARREL)
    b.set((8, 2, 11), LANTERN)

    # Woven rugs and a doormat; all are passable, so the route stays clear.
    for x, z in ((6, 8), (7, 8), (6, 9), (7, 9)):
        b.set((x, 1, z), BROWN_CARPET)
    for x, z in ((9, 7), (9, 8)):
        b.set((x, 1, z), RED_CARPET)
    b.set((7, 1, 11), BROWN_CARPET)

    # Hanging lanterns under the ceiling.
    for x, z in ((7, 7), (8, 9), (7, 11)):
        b.set((x, 5, z), CHAIN)
        b.set((x, 4, z), HANGING_LANTERN)

    # ------------------------------------------------------------------
    # Garden: path, porch lanterns, pumpkins, woodpile and trees.
    # ------------------------------------------------------------------
    for z in range(13, 16):
        b.set((7, 0, z), MUD_BRICK if z == 13 else PACKED_MUD)
        b.set((6, 0, z), MOSSY_COBBLE)
        b.set((8, 0, z), MOSSY_COBBLE)

    for x in (6, 8):
        b.fill((x, 1, 13), (x, 2, 13), DARK_OAK_FENCE)
        b.set((x, 3, 13), LANTERN)

    # Pumpkin patch in the south-west corner.
    for x, z in ((1, 14), (2, 14), (1, 15), (2, 15), (3, 13)):
        b.set((x, 0, z), COARSE)
    for x, z in ((1, 14), (2, 15), (3, 13)):
        b.set((x, 1, z), PUMPKIN)

    # Woodpile, compost and feed store in the south-east corner.
    b.fill((12, 1, 14), (13, 1, 14), OAK_LOG_X)
    b.fill((12, 2, 14), (13, 2, 14), OAK_LOG_X)
    b.set((13, 1, 13), COMPOSTER)
    b.set((14, 1, 13), BARREL)
    b.set((14, 1, 14), HAY_BALE)

    # Stump with a mushroom, and a fallen log on the west side.
    b.set((12, 1, 2), OAK_LOG)
    b.set((12, 2, 2), BROWN_MUSHROOM)
    b.fill((1, 1, 10), (2, 1, 10), OAK_LOG_X)
    b.set((2, 2, 10), RED_MUSHROOM)

    small_tree(b, 1, 1)
    small_tree(b, 14, 1)

    # Overgrown border around the stone foot: ferns, flowers and moss.
    for x, z, block in (
        (2, 13, FERN),
        (4, 14, LARGE_FERN),
        (11, 13, FERN),
        (12, 12, LARGE_FERN),
        (2, 9, FERN),
        (1, 5, FERN),
        (3, 2, FERN),
        (12, 4, FERN),
        (13, 12, FERN),
        (2, 12, LILAC),
        (11, 15, PEONY),
        (4, 12, ROSE_BUSH),
        (13, 4, ALLIUM),
        (4, 1, OXEYE_DAISY),
        (10, 1, AZURE_BLUET),
        (1, 8, CORNFLOWER),
        (14, 6, CORNFLOWER),
        (1, 7, FERN),
        (13, 8, FERN),
        (5, 12, FERN),
        (9, 12, FERN),
    ):
        if block in (LARGE_FERN, LILAC, PEONY, ROSE_BUSH):
            tall_plant(b, x, z, block)
        else:
            plant(b, x, z, block)

    for x, z in (
        (2, 6),
        (12, 8),
        (7, 1),
        (1, 12),
        (14, 10),
        (5, 14),
        (9, 14),
    ):
        b.set((x, 1, z), MOSS_CARPET)

    for x, z in (
        (1, 2),
        (2, 2),
        (13, 2),
        (14, 2),
        (0, 12),
        (3, 15),
        (6, 15),
        (8, 15),
        (15, 6),
        (0, 6),
        (5, 15),
        (10, 12),
    ):
        b.set((x, 1, z), SHORT_GRASS)

    return b
