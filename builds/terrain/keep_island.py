"""Keep island: 28 x 15 x 26 structure (28 x 14 terrain plus wall lanterns).

Water surface Y=62, lakebed Y=53. Island top/terrace Y=63, beach Y=62,
island bottom Y=51. The keep is placed at Y=62 so its floor is flush with the
terrace; the low crenellated edge sits one block above the terrace and the
beach is one block below it.
"""

from tools.builder import Builder

DESCRIPTION = (
    "A low mushroom island rising from the lake, ringed by a blackstone wall "
    "and dotted with lanterns, ferns and a quiet well. The terrace is just "
    "wide enough for a keep and the narrow garden paths around it."
)

SIZE = (28, 15, 26)
AIR = "minecraft:air"
ISLAND_BOTTOM_Y = 51
TOP_LAYER = 12
WATER_SURFACE_Y = 62
LAKEBED_Y = 53

DEEPSLATE = "minecraft:deepslate"
COBBLED = "minecraft:cobbled_deepslate"
BLACKSTONE = "minecraft:blackstone"
BLACKSTONE_BRICK = "minecraft:polished_blackstone_bricks"
TUFF = "minecraft:tuff"
MOSSY = "minecraft:mossy_cobblestone"
MOSS = "minecraft:moss_block"
MYCELIUM = "minecraft:mycelium"
COARSE = "minecraft:coarse_dirt"
PODZOL = "minecraft:podzol[snowy=false]"
GRAVEL = "minecraft:gravel"
SAND = "minecraft:sand"
STONE = "minecraft:stone"
ANDESITE = "minecraft:andesite"
POLISHED_BLACKSTONE = "minecraft:polished_blackstone"
BLACKSTONE_STAIRS = (
    "minecraft:polished_blackstone_stairs[facing=south,half=bottom,"
    "shape=straight,waterlogged=false]"
)
LANTERN = "minecraft:lantern[hanging=false,waterlogged=false]"
FERN = "minecraft:fern"
AZURE_BLUET = "minecraft:azure_bluet"
OXEYE_DAISY = "minecraft:oxeye_daisy"


def _hash(x: int, y: int, z: int) -> int:
    return ((x * 73856093) ^ (y * 19349663) ^ (z * 83492791)) & 0x7FFFFFFF


def top_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 23 == 0:
        return MOSS
    if value % 17 == 0:
        return COARSE
    if value % 13 == 0:
        return PODZOL
    return MYCELIUM


def beach_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 11 == 0:
        return SAND
    if value % 7 == 0:
        return GRAVEL
    if value % 5 == 0:
        return MYCELIUM
    return COARSE


def side_block(x: int, y: int, z: int) -> str:
    value = _hash(x, y, z)
    if value % 29 == 0:
        return MOSSY
    if value % 19 == 0:
        return TUFF
    if value % 17 == 0:
        return GRAVEL
    if value % 13 == 0:
        return COBBLED
    if value % 11 == 0:
        return ANDESITE
    return DEEPSLATE


def build() -> Builder:
    b = Builder("terrain/keep_island", size=SIZE)
    b.exterior()

    # Tapered base; full at the top two layers.
    for y in range(0, TOP_LAYER):
        inset = 0 if y >= TOP_LAYER - 2 else (TOP_LAYER - 2 - y)
        x0, x1 = inset, SIZE[0] - 1 - inset
        z0, z1 = inset, SIZE[2] - 1 - inset
        if x0 > x1 or z0 > z1:
            break
        b.fill_fn((x0, y, z0), (x1, y, z1), side_block)

    # Terrace top.
    b.fill_fn((0, TOP_LAYER, 0), (27, TOP_LAYER, 25), top_block)

    # Outer beach ring: one block below the terrace, at the waterline.
    for x in range(28):
        for z in range(26):
            if x in (0, 27) or z in (0, 25):
                b.set((x, TOP_LAYER, z), AIR)
    b.fill_fn((0, TOP_LAYER - 1, 0), (27, TOP_LAYER - 1, 25), beach_block)

    # Low crenellated edge at x=1/26, z=1/24, with a gap at the north path.
    for x in range(1, 27):
        if x % 2 == 1 and not 12 <= x <= 16:
            b.set((x, TOP_LAYER + 1, 1), BLACKSTONE_BRICK)
        if x % 2 == 1:
            b.set((x, TOP_LAYER + 1, 24), BLACKSTONE_BRICK)
    for z in range(1, 25):
        if z % 2 == 1:
            b.set((1, TOP_LAYER + 1, z), BLACKSTONE_BRICK)
            b.set((26, TOP_LAYER + 1, z), BLACKSTONE_BRICK)

    # A few lanterns on the low wall.
    for x, z in ((5, 1), (23, 1), (1, 5), (26, 5), (5, 24), (23, 24)):
        b.set((x, TOP_LAYER + 2, z), LANTERN)

    # Well on the west terrace (2x2).
    b.fill((2, TOP_LAYER, 6), (3, TOP_LAYER, 7), BLACKSTONE_BRICK)
    b.set((3, TOP_LAYER, 7), "minecraft:water[level=0]")
    b.set((2, TOP_LAYER + 1, 6), LANTERN)

    # Garden strip on the east terrace; no mushrooms.
    for x in (24, 25):
        for z in range(6, 16):
            value = (x * 7 + z * 11) % 9
            if value == 0:
                b.set((x, TOP_LAYER + 1, z), FERN)
            elif value == 1:
                b.set((x, TOP_LAYER + 1, z), AZURE_BLUET)
            elif value == 2:
                b.set((x, TOP_LAYER + 1, z), OXEYE_DAISY)
            elif value == 3:
                b.set((x, TOP_LAYER + 1, z), MOSS)
            else:
                b.set((x, TOP_LAYER + 1, z), "minecraft:moss_carpet")

    # Path and step from the dock to the keep door. The dock is north of the
    # island and the keep is south, so the step must rise toward the south.
    b.fill((13, TOP_LAYER, 1), (14, TOP_LAYER, 1), BLACKSTONE_STAIRS)
    b.fill((13, TOP_LAYER, 2), (14, TOP_LAYER, 3), POLISHED_BLACKSTONE)

    return b
