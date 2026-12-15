"""Keep: a 20 x 18 three-storey keep on a small mushroom island.

The keep has three full floors and a walkable roof terrace:

- ground: great hall, kitchen and pantry
- second: steward's office, guest room and open study/library
- third: lord's suite (bedchamber, dressing room and solar)
- roof: flat deck, crenellated parapet and a covered stairhouse

The staircase is a switchback. The first flight rises west along the south
wall, the second rises north along the west wall, and the third rises north
along the east wall of the solar to the roof stairhouse.
"""

from tools.builder import Builder

DESCRIPTION = (
    "A wind-bitten deepslate keep on a mushroom-choked isle, its crenellated "
    "parapet standing watch over the water. Inside, the great hall still "
    "holds the smell of woodsmoke, while the lord's solar and roof terrace "
    "catch the last light."
)
ROLES = ("residence",)

SIZE = (20, 26, 18)

DEEPSLATE = "minecraft:deepslate_bricks"
CRACKED = "minecraft:cracked_deepslate_bricks"
COBBLED = "minecraft:cobbled_deepslate"
BLACKSTONE_BRICK = "minecraft:polished_blackstone_bricks"
BLACKSTONE = "minecraft:blackstone"
TUFF = "minecraft:tuff"
MOSSY = "minecraft:mossy_cobblestone"
MOSS_CARPET = "minecraft:moss_carpet"
DARK_OAK = "minecraft:dark_oak_planks"
DARK_OAK_SLAB = "minecraft:dark_oak_slab[type=bottom,waterlogged=false]"
DARK_OAK_FENCE = "minecraft:dark_oak_fence[waterlogged=false]"
GLASS = "minecraft:glass"
GLASS_PANE = "minecraft:glass_pane[waterlogged=false]"
IRON_BARS = "minecraft:iron_bars[waterlogged=false]"
RED_CARPET = "minecraft:red_carpet"
BROWN_CARPET = "minecraft:brown_carpet"
LANTERN = "minecraft:lantern[hanging=false,waterlogged=false]"
HANGING_LANTERN = "minecraft:lantern[hanging=true,waterlogged=false]"
CHAIN = "minecraft:iron_chain[axis=y,waterlogged=false]"
WALL_TORCH = "minecraft:wall_torch[facing={facing}]"
CAMPFIRE = (
    "minecraft:campfire[facing=north,lit=true,signal_fire=false,"
    "waterlogged=false]"
)
FURNACE = "minecraft:furnace[facing=west,lit=false]"
SMOKER = "minecraft:smoker[facing=west,lit=false]"
BLAST_FURNACE = "minecraft:blast_furnace[facing=west,lit=false]"
CAULDRON = "minecraft:cauldron"
CRAFTING_TABLE = "minecraft:crafting_table"
CARTOGRAPHY_TABLE = "minecraft:cartography_table"
LECTERN = "minecraft:lectern[facing=north,has_book=true,powered=false]"
BOOKSHELF = "minecraft:bookshelf"
POTTED_FERN = "minecraft:potted_fern"
POTTED_BROWN_MUSHROOM = "minecraft:potted_brown_mushroom"
POTTED_RED_MUSHROOM = "minecraft:potted_red_mushroom"
MUSHROOM_BROWN = (
    "minecraft:brown_mushroom_block[down=true,east=true,north=true,"
    "south=true,up=true,west=true]"
)
MUSHROOM_STEM = (
    "minecraft:mushroom_stem[down=true,east=true,north=true,south=true,"
    "up=true,west=true]"
)


def stone(x: int, y: int, z: int) -> str:
    h = (x * 73856093) ^ (y * 19349663) ^ (z * 83492791)
    h &= 0x7FFFFFFF
    if h % 31 == 0:
        return MOSSY
    if h % 17 == 0:
        return CRACKED
    if h % 13 == 0:
        return COBBLED
    if h % 11 == 0:
        return TUFF
    return DEEPSLATE


def build() -> Builder:
    b = Builder("buildings/fortifications/keep", size=SIZE)
    b.floor("ground", 2)
    b.floor("second", 8)
    b.floor("third", 14)
    b.floor("roof", 20)
    b.entrance((9, 2, 1))
    b.room(
        "great hall",
        ((1, 2, 1), (12, 6, 15)),
        floor="ground",
        target=(10, 2, 7),
    )
    b.room(
        "kitchen",
        ((14, 2, 1), (18, 6, 7)),
        floor="ground",
        target=(16, 2, 4),
    )
    b.room(
        "pantry",
        ((14, 2, 9), (18, 6, 16)),
        floor="ground",
        target=(16, 2, 12),
    )
    b.room(
        "steward's office",
        ((1, 8, 1), (7, 12, 7)),
        floor="second",
        target=(5, 8, 4),
    )
    b.room(
        "guest room",
        ((12, 8, 1), (18, 12, 7)),
        floor="second",
        target=(15, 8, 4),
    )
    b.room(
        "study/library",
        ((1, 8, 9), (18, 12, 16)),
        floor="second",
        target=(11, 8, 11),
    )
    b.room(
        "lord's bedchamber",
        ((1, 14, 1), (8, 18, 6)),
        floor="third",
        target=(5, 14, 4),
    )
    b.room(
        "dressing room",
        ((10, 14, 1), (18, 18, 6)),
        floor="third",
        target=(14, 14, 3),
    )
    b.room(
        "solar",
        ((1, 14, 9), (18, 18, 16)),
        floor="third",
        target=(9, 14, 12),
    )
    b.room(
        "roof terrace",
        ((1, 20, 1), (18, 24, 16)),
        floor="roof",
        target=(10, 20, 10),
    )
    shell(b)
    windows_and_exterior(b)
    entrance(b)
    floors(b)
    stair_flights(b)
    ground_floor(b)
    second_floor(b)
    third_floor(b)
    roof(b)
    return b


# ---------------------------------------------------------------------------
# Shell
# ---------------------------------------------------------------------------
def shell(b: Builder) -> None:
    b.clear((0, 1, 0), (19, 25, 17))
    b.fill_fn((0, 0, 0), (19, 0, 17), stone)
    b.fill((0, 1, 0), (19, 1, 17), BLACKSTONE_BRICK)

    # Perimeter walls, three storeys high.
    b.fill_fn((0, 1, 0), (19, 18, 0), stone)
    b.fill_fn((0, 1, 17), (19, 18, 17), stone)
    b.fill_fn((0, 1, 1), (0, 18, 16), stone)
    b.fill_fn((19, 1, 1), (19, 18, 16), stone)

    # Blackstone corner quoins.
    for x in (0, 19):
        for z in (0, 17):
            b.fill((x, 1, z), (x, 18, z), BLACKSTONE)


def windows_and_exterior(b: Builder) -> None:
    # Three rows of windows: ground, second and third floors.
    for y in (4, 9, 15):
        for x in (3, 5, 13, 15):
            for z in (0, 17):
                facing = "north" if z == 0 else "south"
                b.window((x, y, z), facing=facing, block=GLASS, sill=BLACKSTONE)
        for z in (4, 6, 11, 13):
            for x in (0, 19):
                if y == 15 and x == 19 and z in (11, 13):
                    # The roof stair runs against the east wall here.
                    continue
                facing = "west" if x == 0 else "east"
                b.window((x, y, z), facing=facing, block=GLASS, sill=BLACKSTONE)

    # A little light at the entrance, above head height.
    b.set((8, 4, 1), WALL_TORCH.format(facing="south"))
    b.set((11, 4, 1), WALL_TORCH.format(facing="south"))


def entrance(b: Builder) -> None:
    # Two-wide opening with mushroom-stem jambs and a brown mushroom lintel.
    b.fill((8, 1, 0), (8, 3, 0), MUSHROOM_STEM)
    b.fill((11, 1, 0), (11, 3, 0), MUSHROOM_STEM)
    b.fill((8, 4, 0), (11, 4, 0), MUSHROOM_BROWN)
    b.clear((9, 2, 0), (10, 3, 0))

    # Working double doors, hinged on the outer jambs. facing=north with these
    # hinges folds both leaves back clear of the doorway when opened.
    b.double_door(
        (9, 2, 0),
        facing="north",
        block="minecraft:dark_oak_door",
        open=False,
        name="front door",
    )

    # Raised portcullis: bars start at head height, leaving y2-3 clear.
    for x in (9, 10):
        for y in (4, 5, 6):
            b.set((x, y, 1), IRON_BARS)
    b.clear((9, 2, 1), (10, 3, 1))


# ---------------------------------------------------------------------------
# Floors and stairwell openings
# ---------------------------------------------------------------------------
def floors(b: Builder) -> None:
    # Second-floor deck.
    b.fill((1, 7, 1), (18, 7, 16), DARK_OAK)
    b.clear((4, 7, 14), (8, 7, 15))

    # Third-floor deck.
    b.fill((1, 13, 1), (18, 13, 16), DARK_OAK)
    b.clear((1, 13, 9), (2, 13, 11))

    # Roof terrace deck. The perimeter trim is laid first and the stair
    # opening is cut afterwards, otherwise the x18 trim would cap the east
    # column of the two-wide roof stair.
    b.fill((1, 19, 1), (18, 19, 16), DARK_OAK)
    b.fill((1, 19, 1), (18, 19, 1), "minecraft:polished_deepslate")
    b.fill((1, 19, 16), (18, 19, 16), "minecraft:polished_deepslate")
    b.fill((1, 19, 2), (1, 19, 15), "minecraft:polished_deepslate")
    b.fill((18, 19, 2), (18, 19, 15), "minecraft:polished_deepslate")
    b.clear((17, 19, 10), (18, 19, 12))


def stair_flights(b: Builder) -> None:
    # Ground -> second: rises west along the south wall.
    b.stair_flight(
        (8, 2, 14),
        direction="west",
        steps=6,
        width=2,
        block="minecraft:deepslate_brick_stairs",
        support=lambda x, y, z: stone(x, y, 14),
        name="ground-to-second",
    )

    # Second -> third: rises north along the west wall.
    b.stair_flight(
        (1, 8, 13),
        direction="north",
        steps=6,
        width=2,
        block="minecraft:deepslate_brick_stairs",
        support=lambda x, y, z: stone(1, y, z),
        railing_directions=("east",),
        railing_block=DARK_OAK_FENCE,
        name="second-to-third",
    )

    # Third -> roof: rises north along the east wall of the solar.
    b.stair_flight(
        (17, 14, 14),
        direction="north",
        steps=6,
        width=2,
        block="minecraft:deepslate_brick_stairs",
        support=lambda x, y, z: stone(17, y, z),
        name="third-to-roof",
    )

    # The roof stair is closed on its west side by a solid wall.
    b.fill((16, 14, 9), (16, 18, 14), stone(16, 14, 9))

    # Railings around the first stairwell on the second floor.
    b.railing(
        [(x, 8, 13) for x in range(6, 9)]
        + [(x, 8, 16) for x in range(4, 9)]
        + [(9, 8, z) for z in (14, 15)],
        block=DARK_OAK_FENCE,
        name="second-floor stairwell",
    )

    # Gated opening from the second-floor landing into the study. The gates
    # are open by default so the route reads as an opening on placement; they
    # can be closed later to rail the stairwell.
    b.gate(
        (3, 8, 13),
        facing="east",
        block="minecraft:dark_oak_fence_gate",
        name="stairwell gate",
    )
    b.gate(
        (4, 8, 13),
        facing="north",
        block="minecraft:dark_oak_fence_gate",
    )
    b.gate(
        (5, 8, 13),
        facing="north",
        block="minecraft:dark_oak_fence_gate",
    )

    # Railing around the third-floor stair opening and roof stairwell.
    b.railing(
        [(x, 14, 12) for x in (1, 2)]
        + [(3, 14, z) for z in (9, 10, 11)],
        block=DARK_OAK_FENCE,
        name="third-floor stairwell",
    )


# ---------------------------------------------------------------------------
# Ground floor
# ---------------------------------------------------------------------------
def ground_floor(b: Builder) -> None:
    # Service partition and kitchen/pantry divider.
    b.fill((13, 2, 1), (13, 6, 16), stone(13, 2, 1))
    b.fill((13, 2, 8), (18, 6, 8), stone(13, 2, 8))
    b.clear((13, 2, 3), (13, 3, 4))
    b.clear((13, 2, 11), (13, 3, 12))

    # Great hall table: 5 x 3, with six chairs and clear aisles.
    b.table(
        (4, 2, 5),
        (8, 2, 7),
        top_block=DARK_OAK_SLAB,
        leg_block=DARK_OAK_FENCE,
        legs="corners+center",
        name="great hall table",
    )
    for z in (5, 6, 7):
        b.chair((3, 2, z), facing="east", block="minecraft:dark_oak_stairs")
        b.chair((9, 2, z), facing="west", block="minecraft:dark_oak_stairs")
    b.set((5, 4, 6), LANTERN)
    b.set((7, 4, 6), LANTERN)

    # A runner down the east aisle, and a rug under the sideboard.
    for z in range(1, 14):
        b.set((10, 2, z), RED_CARPET)
        b.set((11, 2, z), RED_CARPET)

    # Sideboard and a little mushroom-biome accent.
    b.set(
        (1, 2, 9),
        "minecraft:chest[facing=east,type=single,waterlogged=false]",
    )
    b.set((1, 2, 10), "minecraft:barrel[facing=up,open=false]")
    b.set((1, 3, 10), POTTED_BROWN_MUSHROOM)

    # Wall banners and the high chandeliers.
    b.wall_banner((4, 4, 1), facing="south")
    b.wall_banner((12, 4, 1), facing="south")
    b.wall_banner((1, 4, 12), facing="east")
    b.wall_banner((18, 4, 12), facing="west")
    for x, z in ((5, 9), (7, 12)):
        b.set((x, 6, z), CHAIN)
        b.set((x, 5, z), HANGING_LANTERN)

    # Fireplace and chimney on the south wall, east of the stair.
    b.hearth(
        (8, 2, 16),
        (11, 4, 16),
        (9, 2, 16),
        (10, 3, 16),
        block=stone(9, 2, 16),
        fire=CAMPFIRE,
        mantel=DARK_OAK_SLAB,
        name="great hall hearth",
    )

    # The chimney rises through the whole keep.
    b.fill_fn((9, 5, 16), (10, 18, 16), stone)

    # Kitchen, with everything at counter height and a clear centre aisle.
    b.kitchen_run(
        (18, 2, 2),
        direction="south",
        blocks=[FURNACE, FURNACE, SMOKER, BLAST_FURNACE, CAULDRON],
        name="kitchen run",
    )
    b.set(
        (17, 2, 2),
        "minecraft:chest[facing=west,type=single,waterlogged=false]",
    )
    b.set((16, 2, 2), "minecraft:barrel[facing=up,open=false]")
    b.set((15, 2, 2), "minecraft:barrel[facing=up,open=false]")
    b.set((14, 2, 2), CRAFTING_TABLE)
    b.set((17, 2, 6), "minecraft:barrel[facing=up,open=false]")
    b.set((16, 2, 6), CRAFTING_TABLE)
    b.set((14, 2, 6), "minecraft:barrel[facing=up,open=false]")
    b.set((15, 6, 4), CHAIN)
    b.set((15, 5, 4), HANGING_LANTERN)
    for z in (3, 4):
        b.set((14, 4, z), DARK_OAK_SLAB)

    # Pantry, with storage around the edges and a clear centre.
    for z in (9, 10, 11):
        b.set(
            (18, 2, z),
            "minecraft:chest[facing=west,type=single,waterlogged=false]",
        )
    for z in (13, 14, 15):
        b.set((18, 2, z), "minecraft:barrel[facing=up,open=false]")
    b.set((14, 2, 16), "minecraft:barrel[facing=up,open=false]")
    b.set((15, 2, 16), "minecraft:barrel[facing=up,open=false]")
    b.set((14, 2, 9), "minecraft:barrel[facing=up,open=false]")
    b.set((16, 6, 12), CHAIN)
    b.set((16, 5, 12), HANGING_LANTERN)
    b.set((14, 4, 10), DARK_OAK_SLAB)
    b.set((14, 4, 11), DARK_OAK_SLAB)
    b.set((14, 5, 10), POTTED_FERN)


# ---------------------------------------------------------------------------
# Second floor
# ---------------------------------------------------------------------------
def second_floor(b: Builder) -> None:
    # Cross wall and the two north rooms.
    b.fill((1, 8, 8), (18, 12, 8), stone(1, 8, 8))
    b.clear((9, 8, 8), (10, 9, 8))
    b.fill((8, 8, 1), (8, 12, 7), stone(8, 8, 1))
    b.fill((11, 8, 1), (11, 12, 7), stone(11, 8, 1))
    b.clear((8, 8, 4), (8, 9, 5))
    b.clear((11, 8, 4), (11, 9, 5))

    # --- Steward's office -------------------------------------------------
    b.set((3, 8, 3), CARTOGRAPHY_TABLE)
    b.set((4, 8, 3), LECTERN)
    b.chair((3, 8, 4), facing="north", block="minecraft:dark_oak_stairs")
    b.set(
        (6, 8, 2),
        "minecraft:chest[facing=west,type=single,waterlogged=false]",
    )
    b.set((6, 8, 5), "minecraft:barrel[facing=up,open=false]")
    b.set((5, 8, 5), "minecraft:barrel[facing=up,open=false]")
    for z in (2, 3, 5):
        b.bookshelf_wall((1, 9, z), (1, 10, z), against="west")
    for x in (2, 3, 4):
        b.set((x, 8, 5), BROWN_CARPET)
    b.set((2, 8, 2), MOSS_CARPET)
    b.wall_banner((2, 10, 1), facing="south")
    b.set((5, 9, 5), POTTED_BROWN_MUSHROOM)
    b.set((5, 12, 4), CHAIN)
    b.set((5, 11, 4), HANGING_LANTERN)

    # --- Guest room -------------------------------------------------------
    b.bed((14, 8, 2), facing="south", block="minecraft:red_bed")
    b.set((13, 8, 3), "minecraft:barrel[facing=up,open=false]")
    b.set(
        (15, 8, 3),
        "minecraft:chest[facing=south,type=single,waterlogged=false]",
    )
    b.set(
        (17, 8, 2),
        "minecraft:chest[facing=west,type=single,waterlogged=false]",
    )
    b.set((18, 8, 5), "minecraft:barrel[facing=up,open=false]")
    b.set((18, 8, 6), "minecraft:barrel[facing=up,open=false]")
    b.table(
        (16, 8, 5),
        (17, 8, 5),
        top_block=DARK_OAK_SLAB,
        leg_block=DARK_OAK_FENCE,
        legs="perimeter",
        name="guest room sideboard",
    )
    b.chair((16, 8, 4), facing="south", block="minecraft:dark_oak_stairs")
    b.set((16, 10, 5), POTTED_FERN)
    for x in (13, 14, 15):
        b.set((x, 8, 5), BROWN_CARPET)
    b.wall_banner((16, 10, 1), facing="south")
    b.set((13, 9, 3), LANTERN)
    b.set((13, 12, 5), CHAIN)
    b.set((13, 11, 5), HANGING_LANTERN)

    # --- Open study/library ----------------------------------------------
    # Bookshelves stay against the walls, never in the walking aisle.
    for low_z, high_z in ((9, 10), (12, 12), (14, 15)):
        b.bookshelf_wall(
            (18, 9, low_z), (18, 10, high_z), against="east"
        )
    b.bookshelf_wall((13, 9, 9), (17, 10, 9), against="north")

    # Two reading tables with chairs. The first table sits east of the gated
    # stair landing so the two-wide route from the stairwell stays clear; its
    # chairs are on the south side so they do not replace the x9 stairwell
    # railing.
    for x0, z0 in ((10, 14), (13, 12)):
        b.table(
            (x0, 8, z0),
            (x0 + 2, 8, z0 + 1),
            top_block=DARK_OAK_SLAB,
            leg_block=DARK_OAK_FENCE,
            legs="corners",
        )
        if x0 == 10:
            b.chair((x0, 8, z0 + 2), facing="north", block="minecraft:dark_oak_stairs")
            b.chair((x0 + 2, 8, z0 + 2), facing="north", block="minecraft:dark_oak_stairs")
        else:
            b.chair((x0 - 1, 8, z0), facing="east", block="minecraft:dark_oak_stairs")
            b.chair((x0 + 3, 8, z0), facing="west", block="minecraft:dark_oak_stairs")
        b.set((x0 + 1, 10, z0), LANTERN)

    b.set((16, 8, 13), DARK_OAK_SLAB)
    b.chair((15, 8, 13), facing="east", block="minecraft:dark_oak_stairs")
    b.set((17, 8, 13), POTTED_FERN)

    for x in (9, 10, 11, 12):
        b.set((x, 8, 10), RED_CARPET)
        b.set((x, 8, 11), RED_CARPET)
    b.wall_banner((4, 10, 16), facing="north")
    b.wall_banner((14, 10, 16), facing="north")
    b.set((11, 10, 15), POTTED_FERN)
    b.set((6, 12, 13), CHAIN)
    b.set((6, 11, 13), HANGING_LANTERN)
    b.set((11, 12, 11), CHAIN)
    b.set((11, 11, 11), HANGING_LANTERN)


# ---------------------------------------------------------------------------
# Third floor: lord's suite
# ---------------------------------------------------------------------------
def third_floor(b: Builder) -> None:
    # North rooms and the private gallery.
    b.fill((9, 14, 1), (9, 18, 6), stone(9, 14, 1))
    b.fill((1, 14, 7), (8, 18, 7), stone(1, 14, 7))
    b.fill((10, 14, 7), (18, 18, 7), stone(10, 14, 7))
    # The bedchamber doorway is shifted one block west so the third-floor
    # stair landing is two blocks wide before it opens into the gallery.
    b.clear((3, 14, 7), (4, 15, 7))
    b.clear((14, 14, 7), (15, 15, 7))

    # South wall of the gallery: keep the stair arrival and solar arcade open.
    b.fill((1, 14, 8), (18, 18, 8), stone(1, 14, 8))
    b.clear((1, 14, 8), (5, 18, 8))
    b.clear((8, 14, 8), (15, 15, 8))

    # --- Lord's bedchamber ------------------------------------------------
    b.bed((2, 14, 2), facing="south", block="minecraft:red_bed")
    b.set((1, 14, 3), "minecraft:barrel[facing=up,open=false]")
    b.set(
        (3, 14, 3),
        "minecraft:chest[facing=south,type=single,waterlogged=false]",
    )
    b.set(
        (7, 14, 2),
        "minecraft:chest[facing=west,type=single,waterlogged=false]",
    )
    b.set((7, 14, 3), "minecraft:barrel[facing=up,open=false]")
    for x in (4, 5, 6):
        b.set((x, 14, 5), RED_CARPET)
    b.wall_banner((2, 16, 1), facing="south")
    b.wall_banner((6, 16, 1), facing="south")
    b.set((1, 14, 5), DARK_OAK)
    b.set((1, 15, 5), POTTED_BROWN_MUSHROOM)
    b.set((4, 18, 4), CHAIN)
    b.set((4, 17, 4), HANGING_LANTERN)
    b.chair((6, 14, 4), facing="north", block="minecraft:dark_oak_stairs")

    # --- Dressing room ----------------------------------------------------
    for x in (11, 12, 13, 14):
        b.set((x, 14, 2), "minecraft:barrel[facing=up,open=false]")
    b.set((15, 14, 2), CAULDRON)
    b.set((16, 14, 2), "minecraft:barrel[facing=up,open=false]")
    b.set((17, 14, 2), "minecraft:barrel[facing=up,open=false]")
    b.fill((12, 14, 4), (13, 14, 4), DARK_OAK)
    b.chair((12, 14, 5), facing="north", block="minecraft:dark_oak_stairs")
    for x in (13, 14, 15):
        b.set((x, 14, 5), BROWN_CARPET)
    b.set((18, 15, 3), GLASS_PANE)
    b.set((18, 16, 3), GLASS_PANE)
    b.wall_banner((12, 16, 1), facing="south")
    b.set((16, 18, 5), CHAIN)
    b.set((16, 17, 5), HANGING_LANTERN)
    b.set((11, 14, 3), DARK_OAK)
    b.set((11, 15, 3), POTTED_FERN)

    # --- Gallery ----------------------------------------------------------
    for x in range(3, 6):
        b.set((x, 14, 8), RED_CARPET)
    for x in range(8, 16):
        b.set((x, 14, 8), RED_CARPET)
    b.set((12, 18, 7), CHAIN)
    b.set((12, 17, 7), HANGING_LANTERN)

    # --- Solar ------------------------------------------------------------
    # Third-floor fireplace on the chimney breast.
    b.hearth(
        (8, 14, 16),
        (11, 16, 16),
        (9, 14, 16),
        (10, 15, 16),
        block=stone(9, 14, 16),
        fire=CAMPFIRE,
        mantel=None,
        name="solar hearth",
    )
    b.fill((7, 17, 16), (12, 17, 16), DARK_OAK_SLAB)

    # Seating and reading areas, leaving the route to the roof stair clear.
    for x in (4, 5, 6):
        for z in (13, 14):
            b.set((x, 14, z), BROWN_CARPET)
    for x in range(8, 11):
        for z in (12, 13, 14):
            b.set((x, 14, z), RED_CARPET)
    b.fill((4, 14, 13), (6, 14, 14), DARK_OAK_SLAB)
    b.chair((3, 14, 13), facing="east", block="minecraft:dark_oak_stairs")
    b.chair((7, 14, 13), facing="west", block="minecraft:dark_oak_stairs")
    b.set((5, 15, 13), LANTERN)

    b.set((12, 14, 12), DARK_OAK_SLAB)
    b.set((13, 14, 12), DARK_OAK_SLAB)
    b.chair((11, 14, 12), facing="east", block="minecraft:dark_oak_stairs")
    b.chair((14, 14, 12), facing="west", block="minecraft:dark_oak_stairs")
    b.set((12, 15, 12), POTTED_FERN)

    for x in (6, 7, 12):
        b.bookshelf_wall((x, 14, 16), (x, 15, 16), against="south")
    b.wall_banner((6, 16, 9), facing="south")
    b.wall_banner((13, 16, 9), facing="south")
    b.set((6, 18, 12), CHAIN)
    b.set((6, 17, 12), HANGING_LANTERN)
    b.set((13, 14, 15), POTTED_RED_MUSHROOM)
    b.set((3, 14, 15), MOSS_CARPET)

    # A private side table by the gallery arch.
    b.table(
        (11, 14, 10),
        (12, 14, 10),
        top_block=DARK_OAK_SLAB,
        leg_block=DARK_OAK_FENCE,
        legs="perimeter",
        name="gallery side table",
    )
    b.set((12, 16, 10), LANTERN)


# ---------------------------------------------------------------------------
# Roof terrace and stairhouse
# ---------------------------------------------------------------------------
def roof(b: Builder) -> None:
    # Crenellated parapet around the terrace. One block high, so you can
    # actually see over it, with merlons above.
    for x in range(20):
        for z in (0, 17):
            b.fill((x, 19, z), (x, 20, z), stone(x, 20, z))
    for z in range(18):
        for x in (0, 19):
            b.fill((x, 19, z), (x, 20, z), stone(20, 20, z))
    for x in range(0, 20, 2):
        b.set((x, 21, 0), BLACKSTONE_BRICK)
        b.set((x, 21, 17), BLACKSTONE_BRICK)
    for z in range(0, 18, 2):
        b.set((0, 21, z), BLACKSTONE_BRICK)
        b.set((19, 21, z), BLACKSTONE_BRICK)

    # Covered stairhouse over the roof stair opening.
    b.fill((16, 20, 8), (19, 22, 8), stone(18, 20, 8))
    b.fill((16, 20, 13), (19, 22, 13), stone(18, 20, 13))
    b.fill((16, 20, 8), (16, 22, 13), stone(16, 20, 10))
    b.fill((19, 20, 8), (19, 22, 13), stone(19, 20, 10))
    b.clear((17, 20, 8), (17, 21, 8))
    b.door(
        (17, 20, 8),
        facing="north",
        block="minecraft:dark_oak_door",
        hinge="left",
        open=False,
        name="stairhouse door",
    )
    b.fill((16, 23, 8), (19, 23, 13), DARK_OAK)
    b.fill((17, 24, 9), (18, 24, 12), DARK_OAK)
    b.fill((17, 25, 10), (18, 25, 11), DARK_OAK)
    b.set((18, 20, 7), LANTERN)
    b.wall_banner((18, 21, 7), facing="north")

    # The chimney continues above the deck.
    b.fill((9, 19, 16), (10, 24, 16), BLACKSTONE_BRICK)
    b.set((9, 25, 16), CAMPFIRE)

    # Raised corner bartizans.
    for cx, cz in ((1, 1), (18, 1), (1, 16), (18, 16)):
        for y in (20, 21, 22):
            b.disc(cx, cz, y, 1, stone(cx, y, cz))
        b.disc(cx, cz, 23, 1, DARK_OAK)
        b.set((cx, 24, cz), DARK_OAK_FENCE)
        b.standing_banner((cx, 25, cz))

    # Standing banners on the battlement merlons.
    for x, z in ((2, 0), (16, 0), (2, 17), (16, 17), (0, 8)):
        b.standing_banner((x, 22, z))

    # Terrace furniture: benches, planters and lanterns along the edges.
    for x in (3, 4, 5):
        b.chair((x, 20, 15), facing="north", block="minecraft:dark_oak_stairs")
    for x in (14, 15, 16):
        b.chair((x, 20, 15), facing="north", block="minecraft:dark_oak_stairs")
    for x in (8, 9, 10):
        b.chair((x, 20, 2), facing="north", block="minecraft:dark_oak_stairs")
    for x, z in ((3, 2), (16, 2), (6, 15), (13, 15)):
        b.set((x, 20, z), POTTED_FERN)
    b.set((2, 20, 2), LANTERN)
    b.set((17, 20, 2), LANTERN)
    b.set((2, 20, 15), LANTERN)
    b.set((17, 20, 15), LANTERN)
    b.set((12, 20, 3), DARK_OAK_SLAB)
    b.set((13, 20, 3), DARK_OAK_SLAB)
    b.set((12, 21, 3), POTTED_FERN)
