"""Dark-oak dock for the keep site.

Origin is the north-west bottom corner. Placed at +11, -9 relative to the
island origin. Deck sits at the water surface (Y=62); the island terrace is one
block higher.
"""

from tools.builder import Builder

DESCRIPTION = (
    "A dark-oak dock reaching out from the keep's island, lantern-lit and "
    "weathered at the edges. Barrels and crates wait for a boat that may "
    "never come back."
)

SIZE = (7, 14, 10)
DECK_Y = 11

DARK_OAK_PLANKS = "minecraft:dark_oak_planks"
DARK_OAK_LOG = "minecraft:dark_oak_log[axis=y]"
DARK_OAK_FENCE = "minecraft:dark_oak_fence[waterlogged=false]"
LANTERN = "minecraft:lantern[hanging=false,waterlogged=false]"
BARREL = "minecraft:barrel[facing=up,open=false]"


def build() -> Builder:
    b = Builder("infrastructure/keep_dock", size=SIZE)
    b.exterior()

    b.fill((1, DECK_Y, 0), (5, DECK_Y, 9), DARK_OAK_PLANKS)

    for x in (1, 5):
        for z in (1, 4, 7, 9):
            b.fill((x, 0, z), (x, DECK_Y - 1, z), DARK_OAK_LOG)

    for x in (1, 5):
        b.fill((x, DECK_Y + 1, 0), (x, DECK_Y + 1, 8), DARK_OAK_FENCE)

    for x in (1, 5):
        for z in (0, 5):
            b.set((x, DECK_Y + 2, z), LANTERN)

    b.set((2, DECK_Y + 1, 1), BARREL)
    b.set(
        (4, DECK_Y + 1, 1),
        "minecraft:chest[facing=south,type=single,waterlogged=false]",
    )

    return b
