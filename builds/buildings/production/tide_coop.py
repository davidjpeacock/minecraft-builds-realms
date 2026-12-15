"""Tide Coop: a very small overgrown coastal chicken house (9 x 8 x 9).

Footprint and height:
- Overall size is 9 x 8 x 9 (x, y, z): a 9 x 9 footprint, 8 blocks tall.
- The shell is 7 x 7 inside the footprint, leaving a one-block overgrown
  border on all four sides under a 9 x 9 roof overhang.
- Origin is the north-west bottom corner. y=0 is the full stone-and-moss
  footing/floor layer; the usable coop floor is at feet y=1.

Floors and rooms:
- ground (feet y=1): "coop", bounds (2, 1, 2) to (6, 3, 6), target
  (4, 1, 5). The 5 x 5 interior is one room with a clear two-wide entry
  patch at x=4..5, z=5..6 linked to the front door at (4, 1, 7).
- No upper floor. A solid stepped hipped roof covers y=4..7.

Entrance and circulation:
- Single spruce front door at (4, 1, 7) facing south, opening onto the
  overgrown coastal border and a mossy path tile at (4, 0, 8).
- Inside, a hanging lantern lights the centre; furniture hugs the north,
  west and east walls so the two-wide route from the entrance stays clear.

Palette and style:
- Overgrown coast: mossy cobblestone, cobblestone, stone bricks, tuff and
  packed mud at the base; dark oak timber posts and top plates; weathered
  white plaster infill; glass-pane windows; a spruce-and-moss stepped roof
  with moss carpet and flowering azalea creepers.
- Overgrowth spills around the corners and roof eaves with flowering
  azalea leaves, moss blocks, moss carpet, ferns and coastal flowers.

Furniture and containers (furnished, standalone):
- Three hay-bale nest spots, a fenced slab feed trough, a fenced slab
  perch and a fresh-water cauldron.
- A south-facing chest of eggs, feed, leads and assorted seeds on the north
  wall, a barrel of feathers and eggs in the north-east corner, and a
  second chest of seed and straw against the west wall.
- Two resident chickens on the open coop floor, plus a hanging lantern, a
  framed egg on the north timber post, an exterior wall sign above the door
  and two fence-post lanterns flanking the front.

Placement:
- Standalone build, no site declaration. Stand at the north-west bottom
  corner of the footprint on coastal grass, sand or stone and run:
  /place template builds:buildings/production/tide_coop ~ ~-1 ~
  (y=0 replaces the ground-surface block; the interior floor is flush with
  the surrounding feet level).
"""

from tools.builder import Builder
from tools.items import item

DESCRIPTION = (
    "A very small, overgrown coastal chicken house with weathered plaster, "
    "dark-oak timbers and a mossy stepped roof. Inside are hay-bale nests, "
    "a feed trough and a perch for the resident chickens, with flowers and "
    "azalea bushes spilling around the walls."
)

SIZE = (9, 8, 9)

MOSSY = "minecraft:mossy_cobblestone"
COBBLE = "minecraft:cobblestone"
STONE_BRICK = "minecraft:stone_bricks"
MOSSY_BRICK = "minecraft:mossy_stone_bricks"
TUFF = "minecraft:tuff"
PACKED_MUD = "minecraft:packed_mud"
MOSS_BLOCK = "minecraft:moss_block"
MOSS_CARPET = "minecraft:moss_carpet"
GRASS = "minecraft:grass_block[snowy=false]"
COARSE_DIRT = "minecraft:coarse_dirt"

DARK_OAK_LOG_Y = "minecraft:dark_oak_log[axis=y]"
DARK_OAK_LOG_X = "minecraft:dark_oak_log[axis=x]"
DARK_OAK_LOG_Z = "minecraft:dark_oak_log[axis=z]"
SPRUCE_PLANKS = "minecraft:spruce_planks"
DARK_OAK_PLANKS = "minecraft:dark_oak_planks"
PLASTER = "minecraft:white_terracotta"
SPRUCE_SLAB = "minecraft:spruce_slab[type=bottom,waterlogged=false]"
SPRUCE_FENCE = "minecraft:spruce_fence[waterlogged=false]"
SPRUCE_DOOR = "minecraft:spruce_door"
GLASS_PANE = "minecraft:glass_pane[waterlogged=false]"
HAY_BALE = "minecraft:hay_block[axis=y]"
LANTERN = "minecraft:lantern[hanging=false,waterlogged=false]"
HANGING_LANTERN = "minecraft:lantern[hanging=true,waterlogged=false]"
WATER_CAULDRON = "minecraft:water_cauldron[level=3]"
CHEST_NORTH = "minecraft:chest[facing=south,type=single,waterlogged=false]"
CHEST_WEST = "minecraft:chest[facing=east,type=single,waterlogged=false]"
BARREL = "minecraft:barrel[facing=up,open=false]"

FLOWERING_LEAVES = (
    "minecraft:flowering_azalea_leaves[distance=1,persistent=true,"
    "waterlogged=false]"
)
AZALEA_LEAVES = (
    "minecraft:azalea_leaves[distance=1,persistent=true,waterlogged=false]"
)
FERN = "minecraft:fern"
OXEYE_DAISY = "minecraft:oxeye_daisy"
CORNFLOWER = "minecraft:cornflower"
AZURE_BLUET = "minecraft:azure_bluet"


def _hash(x: int, y: int, z: int) -> int:
    return ((x * 73856093) ^ (y * 19349663) ^ (z * 83492791)) & 0x7FFFFFFF


def base_stone(x: int, y: int, z: int) -> str:
    h = _hash(x, y, z)
    if h % 13 == 0:
        return MOSSY_BRICK
    if h % 11 == 0:
        return TUFF
    if h % 7 == 0:
        return MOSSY
    if h % 5 == 0:
        return COBBLE
    return STONE_BRICK


def border_ground(x: int, y: int, z: int) -> str:
    h = _hash(x, y, z)
    if h % 6 == 0:
        return MOSSY
    if h % 5 == 0:
        return TUFF
    if h % 4 == 0:
        return COARSE_DIRT
    if h % 3 == 0:
        return MOSS_BLOCK
    return GRASS


def coop_floor(x: int, z: int) -> str:
    h = _hash(x, 0, z)
    if h % 13 == 0:
        return MOSSY
    if h % 9 == 0:
        return PACKED_MUD
    return SPRUCE_PLANKS


def roof_block(x: int, y: int, z: int) -> str:
    h = _hash(x, y, z)
    if h % 11 == 0:
        return MOSS_BLOCK
    if h % 7 == 0:
        return MOSSY
    if h % 13 == 0:
        return COBBLE
    return SPRUCE_PLANKS


def perimeter(x: int, z: int) -> bool:
    return x in (1, 7) or z in (1, 7)


def build() -> Builder:
    b = Builder("buildings/production/tide_coop", size=SIZE)
    b.floor("ground", 1)
    b.entrance((4, 1, 6))
    b.room(
        "coop",
        ((2, 1, 2), (6, 3, 6)),
        floor="ground",
        target=(4, 1, 5),
    )

    # Clear the whole above-ground volume so terrain cannot intrude into the
    # coop, border planting or roof.
    b.clear((0, 1, 0), (8, 7, 8))

    # Ground layer y=0: overgrown coastal border around a plank-and-mud coop
    # floor. Every border cell is solid so plants and posts sit on real ground.
    b.fill_fn((0, 0, 0), (8, 0, 8), border_ground)
    for x in range(1, 8):
        for z in range(1, 8):
            b.set((x, 0, z), coop_floor(x, z))
    b.set((4, 0, 8), PACKED_MUD)

    # --- Shell: 7 x 7 walls from y=1 to y=3 --------------------------------
    # y=1 stone footing, y=2 pale plaster infill, y=3 dark oak top plate.
    for x in range(1, 8):
        for z in range(1, 8):
            if not perimeter(x, z):
                continue
            b.set((x, 1, z), base_stone(x, 1, z))
            b.set((x, 2, z), PLASTER)
            if z in (1, 7):
                b.set((x, 3, z), DARK_OAK_LOG_X)
            else:
                b.set((x, 3, z), DARK_OAK_LOG_Z)

    # Dark oak corner posts and mid-wall timber posts.
    for x, z in ((1, 1), (7, 1), (1, 7), (7, 7)):
        b.fill((x, 1, z), (x, 3, z), DARK_OAK_LOG_Y)
    for x, z in ((1, 4), (7, 4), (4, 1)):
        b.fill((x, 1, z), (x, 3, z), DARK_OAK_LOG_Y)

    # Front door jambs on the south wall, flanking (4, 1, 7).
    for x in (3, 5):
        b.fill((x, 1, 7), (x, 3, 7), DARK_OAK_LOG_Y)

    # Clear the interior before cutting openings and placing furniture.
    b.clear((2, 1, 2), (6, 3, 6))

    # Windows: paired panes in the y=2 plaster band, leaving plaster panels
    # between the dark oak posts.
    for x in (2, 3):
        b.set((x, 2, 1), GLASS_PANE)
    for z in (2, 3):
        b.set((1, 2, z), GLASS_PANE)
    for z in (5, 6):
        b.set((7, 2, z), GLASS_PANE)
    # South wall only has room for one narrow pane either side of the door.
    for x in (2, 6):
        b.set((x, 2, 7), GLASS_PANE)

    # Door opening and working spruce door.
    b.clear((4, 1, 7), (4, 2, 7))
    b.door(
        (4, 1, 7),
        facing="south",
        block=SPRUCE_DOOR,
        hinge="left",
        open=False,
        name="front door",
    )

    # --- Stepped hipped roof, y=4..7 --------------------------------------
    b.fill_fn((0, 4, 0), (8, 4, 8), roof_block)
    b.fill_fn((1, 5, 1), (7, 5, 7), roof_block)
    b.fill_fn((2, 6, 2), (6, 6, 6), roof_block)
    b.fill_fn((3, 7, 3), (5, 7, 5), roof_block)

    # Moss carpet creeping over the eaves and upper roof steps.
    for x, y, z in (
        (0, 5, 1),
        (0, 5, 4),
        (0, 5, 7),
        (8, 5, 1),
        (8, 5, 4),
        (8, 5, 7),
        (2, 5, 0),
        (6, 5, 0),
        (2, 5, 8),
        (6, 5, 8),
        (1, 6, 3),
        (7, 6, 5),
    ):
        b.set((x, y, z), MOSS_CARPET)

    # Flowering azalea creepers spilling over the roof edges.
    for pos in (
        (0, 5, 2),
        (0, 5, 3),
        (8, 5, 5),
        (8, 5, 6),
        (3, 6, 1),
        (5, 6, 7),
    ):
        b.set(pos, FLOWERING_LEAVES)

    # --- Interior furniture ------------------------------------------------
    # Clear two-wide entry patch x=4..5, z=5..6 stays open for the audit route.
    # North wall: hay-bale nests, egg/feed chest and feather barrel.
    b.set((2, 1, 2), HAY_BALE)
    b.set((3, 1, 2), HAY_BALE)
    b.container(
        (5, 1, 2),
        CHEST_NORTH,
        contents={
            0: item("minecraft:egg", count=12),
            1: item("minecraft:wheat_seeds", count=16),
            2: item("minecraft:wheat", count=20),
            3: item("minecraft:feather", count=8),
            4: item("minecraft:lead", count=2),
            5: item("minecraft:beetroot_seeds", count=8),
            6: item("minecraft:pumpkin_seeds", count=8),
        },
    )
    b.container(
        (6, 1, 2),
        BARREL,
        contents={
            0: item("minecraft:feather", count=16),
            1: item("minecraft:egg", count=6),
        },
    )

    # Fenced slab feed trough along the north-west side.
    b.table(
        (2, 1, 3),
        (3, 1, 3),
        top_block=SPRUCE_SLAB,
        leg_block=SPRUCE_FENCE,
        legs="perimeter",
        name="feed trough",
    )

    # Fenced slab perch along the north-east side.
    b.table(
        (5, 1, 3),
        (6, 1, 3),
        top_block=SPRUCE_SLAB,
        leg_block=SPRUCE_FENCE,
        legs="perimeter",
        name="perch",
    )

    # West wall: fresh-water basin, potted fern and seed/straw chest.
    b.set((2, 1, 4), WATER_CAULDRON)
    b.set((2, 1, 5), "minecraft:potted_fern")
    b.container(
        (2, 1, 6),
        CHEST_WEST,
        contents={
            0: item("minecraft:wheat_seeds", count=12),
            1: item("minecraft:wheat", count=16),
            2: item("minecraft:hay_block", count=3),
        },
    )

    # East wall: extra straw nest by the perch.
    b.set((6, 1, 5), HAY_BALE)

    # Two resident chickens on the open floor between the trough and perch.
    b.entity((4.5, 1.0, 4.5), "minecraft:chicken")
    b.entity((5.5, 1.0, 4.5), "minecraft:chicken")

    # Lighting and wall decoration.
    b.set((4, 3, 4), HANGING_LANTERN)
    b.item_frame(
        (4, 3, 2),
        facing="south",
        item=item("minecraft:egg", count=1),
    )

    # --- Overgrown coastal exterior ---------------------------------------
    # Corner bushes tucked under the roof overhang.
    for x, z in ((0, 8), (8, 8)):
        b.fill((x, 1, z), (x, 2, z), FLOWERING_LEAVES)
    for x, z in ((0, 0), (8, 0)):
        b.fill((x, 1, z), (x, 2, z), AZALEA_LEAVES)

    # Front lantern posts flanking the approach path, with a wall sign above
    # the door.
    for x in (2, 6):
        b.set((x, 1, 8), SPRUCE_FENCE)
        b.set((x, 2, 8), LANTERN)
    b.wall_sign(
        (4, 3, 8),
        facing="south",
        lines=["Tide Coop", "Fresh eggs"],
        block="minecraft:oak_wall_sign",
    )

    # Border ferns and coastal flowers on explicit grass/moss supports.
    border_plants = (
        ((0, 5), MOSS_BLOCK, FERN),
        ((0, 6), GRASS, OXEYE_DAISY),
        ((8, 3), GRASS, CORNFLOWER),
        ((8, 5), MOSS_BLOCK, FERN),
        ((3, 0), GRASS, AZURE_BLUET),
        ((5, 0), MOSS_BLOCK, FERN),
    )
    for (x, z), support, plant in border_plants:
        b.set((x, 0, z), support)
        b.set((x, 1, z), plant)

    return b
