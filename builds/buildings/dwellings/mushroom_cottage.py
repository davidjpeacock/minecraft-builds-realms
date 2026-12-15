"""A small mushroom-biome cottage in a walled English country garden.

The build is 23 x 10 x 23 (x, y, z). The origin is the north-west bottom
corner at the garden surface. The cottage itself is 13 x 8 at the west rear,
with a living and kitchen room on the west and a pink-bedded bedroom on the
east. The garden expands east and south around the existing cottage: the path
stays on the same axis as the single front door, with a deep east lawn.

The garden is walled, with a south gate lined up with the front door, a
two-wide path, a rose arch, a bench, a birdbath and two small giant mushrooms.
All decorative leaves are persistent so they survive placement.
"""

from tools.builder import Builder
from tools.items import item

DESCRIPTION = (
    "A small mushroom-biome cottage hiding inside a walled country garden, "
    "with a rose arch and a gate that lines up with the front door. Giant "
    "mushrooms lean over the lawn while the house keeps its kitchen and "
    "pink-bedded bedroom close."
)

SIZE = (23, 10, 23)

MUSHROOM_STEM = (
    "minecraft:mushroom_stem[down=true,east=true,north=true,south=true,"
    "up=true,west=true]"
)
MUSHROOM_BROWN = (
    "minecraft:brown_mushroom_block[down=true,east=true,north=true,"
    "south=true,up=true,west=true]"
)
MUSHROOM_RED = (
    "minecraft:red_mushroom_block[down=true,east=true,north=true,"
    "south=true,up=true,west=true]"
)

MOSSY = "minecraft:mossy_cobblestone"
MOSSY_BRICK = "minecraft:mossy_stone_bricks"
MOSSY_WALL = "minecraft:mossy_cobblestone_wall[waterlogged=false]"
MOSSY_COPING = (
    "minecraft:mossy_stone_brick_slab[type=bottom,waterlogged=false]"
)
TUFF = "minecraft:tuff"
TUFF_SLAB = "minecraft:tuff_slab[type=bottom,waterlogged=false]"

DARK_OAK = "minecraft:dark_oak_planks"
DARK_OAK_LOG = "minecraft:dark_oak_log[axis=y]"
DARK_OAK_LOG_X = "minecraft:dark_oak_log[axis=x]"
DARK_OAK_SLAB = "minecraft:dark_oak_slab[type=bottom,waterlogged=false]"
DARK_OAK_FENCE = "minecraft:dark_oak_fence[waterlogged=false]"
DARK_OAK_DOOR = "minecraft:dark_oak_door"
DARK_OAK_GATE = "minecraft:dark_oak_fence_gate"
DARK_OAK_TRAPDOOR = (
    "minecraft:dark_oak_trapdoor[facing=south,half=bottom,open=false,"
    "powered=false,waterlogged=false]"
)
SPRUCE = "minecraft:spruce_planks"
GLASS_PANE = "minecraft:glass_pane[waterlogged=false]"

GRASS = "minecraft:grass_block[snowy=false]"
MYCELIUM = "minecraft:mycelium"
MOSS = "minecraft:moss_block"
PODZOL = "minecraft:podzol[snowy=false]"
SHORT_GRASS = "minecraft:short_grass"
PACKED_MUD = "minecraft:packed_mud"
MUD_BRICK = "minecraft:mud_bricks"

LANTERN = "minecraft:lantern[hanging=false,waterlogged=false]"
HANGING_LANTERN = "minecraft:lantern[hanging=true,waterlogged=false]"
CAMPFIRE = (
    "minecraft:campfire[facing=north,lit=true,signal_fire=false,"
    "waterlogged=false]"
)
BARREL = "minecraft:barrel[facing=up,open=false]"
CHEST = "minecraft:chest[facing=north,type=single,waterlogged=false]"
FURNACE = "minecraft:furnace[facing=south,lit=false]"
SMOKER = "minecraft:smoker[facing=south,lit=false]"
CRAFTING_TABLE = "minecraft:crafting_table"
CAULDRON = "minecraft:cauldron"
COMPOSTER = "minecraft:composter[level=0]"
WATER_CAULDRON = "minecraft:water_cauldron[level=3]"

FERN = "minecraft:fern"
LARGE_FERN = "minecraft:large_fern"
LILAC = "minecraft:lilac"
PEONY = "minecraft:peony"
ROSE_BUSH = "minecraft:rose_bush"
ALLIUM = "minecraft:allium"
OXEYE_DAISY = "minecraft:oxeye_daisy"
AZURE_BLUET = "minecraft:azure_bluet"
CORNFLOWER = "minecraft:cornflower"
AZALEA = "minecraft:azalea"
FLOWERING_AZALEA = "minecraft:flowering_azalea"
BROWN_MUSHROOM = "minecraft:brown_mushroom"
RED_MUSHROOM = "minecraft:red_mushroom"
MOSS_CARPET = "minecraft:moss_carpet"

AZALEA_LEAVES = (
    "minecraft:flowering_azalea_leaves[distance=1,persistent=true,"
    "waterlogged=false]"
)

POTTED_FERN = "minecraft:potted_fern"
POTTED_BROWN_MUSHROOM = "minecraft:potted_brown_mushroom"
POTTED_RED_MUSHROOM = "minecraft:potted_red_mushroom"

PINK_BED = "minecraft:pink_bed"


def _hash(x: int, y: int, z: int) -> int:
    return ((x * 73856093) ^ (y * 19349663) ^ (z * 83492791)) & 0x7FFFFFFF


def ground_block(x: int, y: int, z: int) -> str:
    # Keep a mushroom-biome bed under each giant mushroom; the rest of the
    # walled garden is a green lawn.
    west_bed = 0 <= x <= 4 and 16 <= z <= 20
    east_bed = 17 <= x <= 21 and 16 <= z <= 20
    if not (west_bed or east_bed):
        return GRASS
    value = _hash(x, y, z)
    if value % 5 == 0:
        return MOSS
    if value % 3 == 0:
        return PODZOL
    return MYCELIUM


def plinth_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 5 == 0:
        return TUFF
    return MOSSY


def tall_plant(b: Builder, x: int, z: int, block: str) -> None:
    b.set((x, 1, z), f"{block}[half=lower]")
    b.set((x, 2, z), f"{block}[half=upper]")


def plant(b: Builder, x: int, z: int, block: str) -> None:
    b.set((x, 1, z), block)


def giant_mushroom(b: Builder, cx: int, cz: int, cap: str) -> None:
    b.fill((cx, 1, cz), (cx, 2, cz), MUSHROOM_STEM)
    for dx in (-1, 0, 1):
        for dz in (-1, 0, 1):
            b.set((cx + dx, 3, cz + dz), cap)
    b.set((cx, 4, cz), cap)


def build() -> Builder:
    b = Builder("buildings/dwellings/mushroom_cottage", size=SIZE)
    b.floor("ground", 1)
    b.entrance((6, 1, 21))
    b.room(
        "living/kitchen",
        ((4, 1, 3), (8, 3, 8)),
        floor="ground",
        target=(6, 1, 5),
    )
    b.room(
        "bedroom",
        ((10, 1, 3), (14, 3, 8)),
        floor="ground",
        target=(11, 1, 5),
    )

    # Empty the whole above-ground volume so terrain cannot intrude into the
    # garden or the cottage.
    b.clear((0, 1, 0), (22, 9, 22))

    # Garden ground and cottage floor.
    b.fill_fn((0, 0, 0), (22, 0, 22), ground_block)
    b.fill((3, 0, 2), (15, 0, 9), SPRUCE)

    # Path, doorstep and edging. The path stays on the front-door axis.
    b.fill((5, 0, 10), (8, 0, 10), MUD_BRICK)
    for z in range(11, 23):
        for x in (6, 7):
            b.set((x, 0, z), MUD_BRICK if z % 3 == 0 else PACKED_MUD)
    for z in range(11, 23):
        b.set((5, 0, z), TUFF if z % 2 == 0 else MOSSY)
        b.set((8, 0, z), MOSSY if z % 2 == 0 else TUFF)

    # Low garden wall: one block with a slab coping.
    for x in (0, 22):
        b.fill((x, 1, 0), (x, 1, 22), MOSSY)
        b.fill((x, 2, 0), (x, 2, 22), MOSSY_COPING)
    for z in (0, 22):
        b.fill((0, 1, z), (22, 1, z), MOSSY)
        b.fill((0, 2, z), (22, 2, z), MOSSY_COPING)

    # Gate opening, posts, gates and lanterns. No lintel: the opening stays
    # two blocks high even though the wall itself is only one and a half.
    b.clear((6, 1, 22), (7, 2, 22))
    b.fill((5, 1, 22), (5, 2, 22), TUFF)
    b.fill((8, 1, 22), (8, 2, 22), TUFF)
    b.set((5, 3, 22), LANTERN)
    b.set((8, 3, 22), LANTERN)
    b.gate((6, 1, 22), facing="north", block=DARK_OAK_GATE, name="garden gate west")
    b.gate((7, 1, 22), facing="north", block=DARK_OAK_GATE, name="garden gate east")

    # Cottage shell.
    b.fill((3, 1, 2), (15, 3, 2), MUSHROOM_STEM)
    b.fill((3, 1, 9), (15, 3, 9), MUSHROOM_STEM)
    b.fill((3, 1, 3), (3, 3, 8), MUSHROOM_STEM)
    b.fill((15, 1, 3), (15, 3, 8), MUSHROOM_STEM)

    # A stone plinth around the outside walls.
    b.fill_fn((3, 1, 2), (15, 1, 2), plinth_block)
    b.fill_fn((3, 1, 9), (15, 1, 9), plinth_block)
    b.fill_fn((3, 1, 3), (3, 1, 8), plinth_block)
    b.fill_fn((15, 1, 3), (15, 1, 8), plinth_block)

    # Dark oak corner posts and front door jambs.
    for x in (3, 15):
        for z in (2, 9):
            b.fill((x, 1, z), (x, 3, z), DARK_OAK_LOG)
    b.fill((5, 1, 9), (5, 3, 9), DARK_OAK_LOG)
    b.fill((8, 1, 9), (8, 3, 9), DARK_OAK_LOG)

    # Single front door and a small fixed pane where the second leaf would be.
    b.clear((6, 1, 9), (6, 2, 9))
    b.door(
        (6, 1, 9),
        facing="south",
        block=DARK_OAK_DOOR,
        hinge="left",
        open=False,
        name="front door",
    )
    b.window(
        (7, 2, 9),
        facing="south",
        height=1,
        width=1,
        block=GLASS_PANE,
        sill=TUFF,
        name="door sidelight",
    )

    # Front and side windows.
    b.window(
        (4, 2, 9),
        facing="south",
        height=2,
        width=1,
        block=GLASS_PANE,
        sill=TUFF,
        name="living window",
    )
    b.window(
        (12, 2, 9),
        facing="south",
        height=2,
        width=2,
        block=GLASS_PANE,
        sill=TUFF,
        name="bedroom window",
    )
    b.window(
        (3, 2, 4),
        facing="west",
        height=2,
        width=1,
        block=GLASS_PANE,
        sill=TUFF,
        name="west window",
    )
    b.window(
        (15, 2, 4),
        facing="east",
        height=2,
        width=2,
        block=GLASS_PANE,
        sill=TUFF,
        name="east window",
    )
    b.window(
        (6, 3, 2),
        facing="north",
        height=1,
        width=2,
        block=GLASS_PANE,
        sill=TUFF,
        name="kitchen window",
    )

    # Interior partition and the bedroom door.
    b.fill((9, 1, 3), (9, 3, 8), MUSHROOM_STEM)
    b.fill_fn((9, 1, 3), (9, 1, 8), plinth_block)
    b.clear((9, 1, 6), (9, 2, 6))
    b.door(
        (9, 1, 6),
        facing="east",
        block=DARK_OAK_DOOR,
        hinge="left",
        open=False,
        name="bedroom door",
    )

    # Ceiling, with a dark oak edge beam.
    b.fill((3, 4, 2), (15, 4, 9), SPRUCE)
    for x in range(3, 16):
        b.set((x, 4, 2), DARK_OAK)
        b.set((x, 4, 9), DARK_OAK)
    for z in range(3, 9):
        b.set((3, 4, z), DARK_OAK)
        b.set((15, 4, z), DARK_OAK)

    # Stepped mushroom-cap roof. The shell is one block thick.
    for z in range(1, 11):
        for x in (2, 3, 15, 16):
            b.set((x, 5, z), MUSHROOM_BROWN)
        for x in (4, 5, 13, 14):
            b.set((x, 6, z), MUSHROOM_BROWN)
        for x in (6, 7, 8, 10, 11, 12):
            b.set((x, 7, z), MUSHROOM_BROWN)
        b.set((9, 8, z), MUSHROOM_RED)

    # Gable infill at both ends, with dark oak trim and a loft hatch.
    for z in (2, 9):
        b.fill((4, 5, z), (14, 5, z), MUSHROOM_STEM)
        b.fill((6, 6, z), (12, 6, z), MUSHROOM_STEM)
        b.set((9, 7, z), MUSHROOM_STEM)
        for x in (4, 14):
            b.set((x, 5, z), DARK_OAK_LOG)
        for x in (6, 12):
            b.set((x, 6, z), DARK_OAK_LOG)
        b.set((9, 7, z), DARK_OAK_LOG)
    b.set((8, 5, 9), DARK_OAK_TRAPDOOR)
    b.set((9, 5, 9), DARK_OAK_TRAPDOOR)

    # Chimney above the hearth, rising through the west roof.
    b.fill((2, 1, 5), (3, 9, 6), MOSSY)
    b.fill((2, 9, 5), (3, 9, 6), TUFF)

    # Living room and kitchen.
    b.kitchen_run(
        (4, 1, 3),
        direction="east",
        blocks=[FURNACE, SMOKER, CRAFTING_TABLE, CAULDRON],
        name="kitchen run",
    )
    b.bookshelf_wall((8, 1, 3), (8, 2, 4), against="east")
    b.set((4, 1, 4), BARREL)
    b.set((4, 2, 4), POTTED_FERN)
    b.table(
        (4, 1, 7),
        (5, 1, 7),
        top_block=DARK_OAK_SLAB,
        leg_block=DARK_OAK_FENCE,
        legs="perimeter",
        name="cottage table",
    )
    b.chair((5, 1, 8), facing="north", block="minecraft:dark_oak_stairs")
    b.chair((5, 1, 5), facing="west", block="minecraft:dark_oak_stairs")
    b.hearth(
        (3, 1, 5),
        (4, 3, 6),
        (4, 1, 5),
        (4, 2, 6),
        block=MOSSY,
        fire=CAMPFIRE,
        mantel=DARK_OAK_SLAB,
        name="cottage hearth",
    )
    b.container(
        (4, 1, 8),
        CHEST,
        contents={
            0: item("minecraft:bread", count=6),
            1: item("minecraft:torch", count=8),
            2: item("minecraft:bone_meal", count=8),
            3: item("minecraft:iron_ingot", count=4),
        },
    )
    b.set((6, 3, 5), HANGING_LANTERN)
    b.painting((8, 2, 8), facing="north", variant="minecraft:plant")

    # Bedroom: pink bed, wardrobe, chest, nightstand and painting.
    b.bed((12, 1, 4), facing="north", block=PINK_BED)
    b.wardrobe(
        (14, 1, 6),
        facing="east",
        width=2,
        height=2,
        block=DARK_OAK,
        top_block=DARK_OAK_SLAB,
    )
    b.container(
        (10, 1, 8),
        CHEST,
        contents={
            0: item("minecraft:paper", count=12),
            1: item("minecraft:pink_dye", count=4),
        },
    )
    b.set((10, 1, 3), DARK_OAK)
    b.set((10, 2, 3), POTTED_FERN)
    b.set((13, 1, 7), POTTED_RED_MUSHROOM)
    b.set((12, 3, 6), HANGING_LANTERN)
    b.painting((12, 2, 3), facing="south", variant="minecraft:baroque")

    # Garden lighting: posts flanking the front door.
    for x in (5, 8):
        b.fill((x, 1, 10), (x, 2, 10), DARK_OAK_FENCE)
        b.set((x, 3, 10), LANTERN)

    # Rose arch over the path, now deeper in the garden.
    for x in (5, 8):
        b.fill((x, 1, 15), (x, 3, 15), DARK_OAK_LOG)
    b.fill((5, 4, 15), (8, 4, 15), DARK_OAK_LOG_X)
    for x in range(5, 9):
        b.set((x, 5, 15), AZALEA_LEAVES)
    b.set((6, 3, 15), HANGING_LANTERN)
    tall_plant(b, 4, 15, ROSE_BUSH)
    tall_plant(b, 9, 15, ROSE_BUSH)

    # More garden lighting: path, bench, birdbath and the second arch light.
    for x, z in ((5, 12), (8, 18), (4, 14), (17, 14)):
        b.fill((x, 1, z), (x, 2, z), DARK_OAK_FENCE)
        b.set((x, 3, z), LANTERN)
    b.set((7, 3, 15), HANGING_LANTERN)

    # Bench, birdbath and two giant mushrooms, spread into the larger beds.
    b.chair((2, 1, 14), facing="east", block="minecraft:dark_oak_stairs")
    b.chair((2, 1, 15), facing="east", block="minecraft:dark_oak_stairs")
    b.set((15, 1, 14), WATER_CAULDRON)
    giant_mushroom(b, 2, 18, MUSHROOM_RED)
    giant_mushroom(b, 19, 18, MUSHROOM_BROWN)

    # Rear utility corner, moved to the far east.
    b.set((20, 1, 1), BARREL)
    b.set((21, 1, 1), COMPOSTER)

    # West front border: bench and red giant mushroom, with a few clumps.
    tall_plant(b, 1, 11, LILAC)
    tall_plant(b, 4, 20, PEONY)
    plant(b, 2, 10, FERN)
    plant(b, 3, 13, FERN)
    plant(b, 1, 17, FERN)
    plant(b, 2, 12, BROWN_MUSHROOM)
    plant(b, 1, 19, BROWN_MUSHROOM)
    plant(b, 1, 12, RED_MUSHROOM)
    plant(b, 3, 21, RED_MUSHROOM)
    plant(b, 3, 10, ALLIUM)
    plant(b, 1, 15, ALLIUM)
    plant(b, 3, 14, OXEYE_DAISY)
    plant(b, 4, 19, OXEYE_DAISY)
    plant(b, 1, 10, AZURE_BLUET)
    plant(b, 4, 13, CORNFLOWER)
    plant(b, 2, 16, MOSS_CARPET)
    plant(b, 1, 21, MOSS_CARPET)
    plant(b, 4, 11, FLOWERING_AZALEA)

    # East front border: birdbath and brown giant mushroom, with open lawn.
    tall_plant(b, 21, 10, LILAC)
    tall_plant(b, 21, 13, PEONY)
    tall_plant(b, 9, 11, ROSE_BUSH)
    tall_plant(b, 11, 21, PEONY)
    plant(b, 9, 10, FERN)
    plant(b, 21, 16, FERN)
    plant(b, 9, 20, FERN)
    plant(b, 18, 15, BROWN_MUSHROOM)
    plant(b, 21, 17, BROWN_MUSHROOM)
    plant(b, 9, 16, RED_MUSHROOM)
    plant(b, 20, 21, RED_MUSHROOM)
    plant(b, 10, 11, ALLIUM)
    plant(b, 21, 15, ALLIUM)
    plant(b, 12, 10, OXEYE_DAISY)
    plant(b, 21, 18, OXEYE_DAISY)
    plant(b, 14, 21, OXEYE_DAISY)
    plant(b, 11, 12, AZURE_BLUET)
    plant(b, 18, 20, AZURE_BLUET)
    plant(b, 9, 17, CORNFLOWER)
    plant(b, 20, 19, CORNFLOWER)
    plant(b, 13, 17, MOSS_CARPET)
    plant(b, 20, 20, MOSS_CARPET)
    plant(b, 14, 11, FLOWERING_AZALEA)
    plant(b, 10, 16, FLOWERING_AZALEA)
    plant(b, 16, 21, AZALEA)

    # West side border, around the chimney.
    tall_plant(b, 2, 9, LARGE_FERN)
    plant(b, 1, 2, FERN)
    plant(b, 2, 4, FERN)
    plant(b, 2, 3, BROWN_MUSHROOM)
    plant(b, 1, 3, RED_MUSHROOM)
    plant(b, 2, 2, MOSS_CARPET)
    plant(b, 1, 4, FLOWERING_AZALEA)
    plant(b, 1, 6, ALLIUM)

    # East side border, now six blocks deep and mostly lawn.
    tall_plant(b, 21, 2, LILAC)
    plant(b, 17, 2, FERN)
    plant(b, 21, 5, FERN)
    plant(b, 16, 3, BROWN_MUSHROOM)
    plant(b, 20, 7, BROWN_MUSHROOM)
    plant(b, 21, 3, RED_MUSHROOM)
    plant(b, 16, 8, RED_MUSHROOM)
    plant(b, 20, 9, MOSS_CARPET)
    plant(b, 16, 4, FLOWERING_AZALEA)
    plant(b, 19, 2, ALLIUM)
    plant(b, 20, 4, OXEYE_DAISY)

    # Rear border.
    plant(b, 2, 1, FERN)
    plant(b, 12, 1, FERN)
    plant(b, 18, 1, FERN)
    plant(b, 10, 1, BROWN_MUSHROOM)
    plant(b, 19, 1, RED_MUSHROOM)
    plant(b, 8, 1, MOSS_CARPET)

    # Sparse short grass in the open lawn, clear of paths and features.
    for x, z in (
        (12, 12),
        (14, 16),
        (17, 12),
        (11, 17),
        (13, 14),
        (16, 17),
        (18, 13),
        (12, 16),
        (18, 5),
        (19, 7),
        (20, 3),
        (3, 12),
        (19, 21),
        (20, 13),
    ):
        b.set((x, 1, z), SHORT_GRASS)

    return b
