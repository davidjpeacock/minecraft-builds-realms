"""Hillburrow: a 33 x 13 x 34 one-floor hillside hobbit home.

Design brief
------------
Hillburrow is a standalone, cosy one-floor hobbit hole physically built into
a lush green sculpted hillside, occupied by an adventurer who studies cryptids.
It is 33 x 13 x 34 (x, y, z). The origin is the north-west bottom corner at
garden ground level (y=0 is the surface block; feet on the ground are at y=1).
The front garden and round teal-green door face south. In game, stand at the
north-west corner of the build footprint on level ground and place with
``/place template builds:buildings/dwellings/hillburrow ~ ~-1 ~``; then walk around to the south
garden and front door.

Floors (feet Y)
---------------
- ground: y=1, clear interior height 3 blocks (y=1..3), dark oak ceiling at
  y=4, sculpted turf hill crown y=5..11.

Rooms (7 small rooms, one floor)
--------------------------------
- entry hall: x 13..18, z 18..21 — red runner, coat cupboard, expedition chests
- sitting room/library: x 7..11, z 18..21 — stone hearth, armchairs, books, relics
- hearth kitchen: x 20..25, z 18..21 — range run, prep table, strange-brew shelf
- curio study: x 7..10, z 9..13 — bookshelves, bestiary lectern, relic shelves
- adventurer's bedroom: x 12..15, z 9..13 — bed, wardrobe, field-journal chest
- pantry: x 17..20, z 9..13 — barrel and chest stores, loot tables
- specimen/washroom nook: x 22..25, z 9..13 — brewing stand, cauldrons, odd shelves

Circulation
-----------
The 2-wide round warped-wood front door opens from the south garden into the
entry hall. Doorways connect the hall to the sitting room and kitchen, and a
2-wide opening leads north into the central corridor (z 15..16). The corridor
serves all four north rooms through 2-wide doorways. No stairs are needed.

Exterior and garden
-------------------
A low warm smooth-sandstone facade with dark oak timbers, red-brick arches
around the round door and two round windows sits under a thick grassy brow.
The hill is deliberately lush green: moss covers risers and cliff faces while
grass blocks cover flat tops, so no dirt sides show. Ferns, wildflowers,
flowering azaleas and a small oak tree soften the slopes. The front garden has
a flagstone path, flower beds, pots, two lantern posts and the original
white glowing dark oak welcome sign:

    Hillburrow
    Cryptozoology
    & Curiosities
    Mind the moss

Interior style
--------------
Stone-brick, polished andesite and deepslate-tile floors; warm cream plaster
(calcite) walls with dark oak timber and beams; hanging lanterns and ceiling
glowstone light every room and corridor despite the low 3-block ceilings.
Containers mix fixed named cryptid relics with custom loot tables
(builds:chests/cryptid_relics, builds:chests/expedition_supplies,
builds:chests/pantry_supplies, builds:chests/trophy_vault).
"""

from __future__ import annotations

import math

from tools.builder import Builder
from tools.items import item, text, written_book
from tools.loot import load_and_register, registered_tables

DESCRIPTION = (
    "A cosy one-floor hobbit home dug into a lush green hillside, its round "
    "teal door tucked beneath a grassy brow. Inside, a warm wood-and-plaster "
    "burrow holds a hearth kitchen, sitting room, curio study and a "
    "cryptozoologist's collection of strange relics."
)

SIZE = (33, 13, 34)

# Masonry, plaster and ground
CALCITE = "minecraft:calcite"
STONE_BRICK = "minecraft:stone_bricks"
STONE = "minecraft:stone"
TUFF = "minecraft:tuff"
TILE_DARK = "minecraft:deepslate_tiles"
POLISHED_ANDESITE = "minecraft:polished_andesite"
MUD_BRICK = "minecraft:mud_bricks"
MOSSY_COBBLE = "minecraft:mossy_cobblestone"
SMOOTH_SANDSTONE = "minecraft:smooth_sandstone"
BRICKS = "minecraft:bricks"
GRASS = "minecraft:grass_block[snowy=false]"
GRASS_ID = "minecraft:grass_block"
MOSS_BLOCK = "minecraft:moss_block"
MOSS_CARPET = "minecraft:moss_carpet"

# Timber
DARK_OAK = "minecraft:dark_oak_planks"
DARK_OAK_LOG = "minecraft:dark_oak_log[axis=y]"
DARK_OAK_BEAM = "minecraft:dark_oak_log[axis=x]"
DARK_OAK_SLAB = "minecraft:dark_oak_slab[type=bottom,waterlogged=false]"
DARK_OAK_FENCE = "minecraft:dark_oak_fence[waterlogged=false]"
DARK_OAK_STAIRS = "minecraft:dark_oak_stairs"
DARK_OAK_SIGN = "minecraft:dark_oak_sign"
WARPED_DOOR = "minecraft:warped_door"
OAK_LOG = "minecraft:oak_log[axis=y]"
OAK_LEAVES = (
    "minecraft:oak_leaves[distance=1,persistent=true,waterlogged=false]"
)

# Openings and light
GLASS = "minecraft:glass"
LANTERN = "minecraft:lantern[hanging=false,waterlogged=false]"
HANGING_LANTERN = "minecraft:lantern[hanging=true,waterlogged=false]"
HANGING_SOUL_LANTERN = (
    "minecraft:soul_lantern[hanging=true,waterlogged=false]"
)
CHAIN = "minecraft:iron_chain[axis=y,waterlogged=false]"
GLOWSTONE = "minecraft:glowstone"

# Fittings and containers
BARREL = "minecraft:barrel[facing=up,open=false]"
CRAFTING_TABLE = "minecraft:crafting_table"
FURNACE_S = "minecraft:furnace[facing=south,lit=false]"
SMOKER_S = "minecraft:smoker[facing=south,lit=false]"
CAULDRON = "minecraft:cauldron"
WATER_CAULDRON = "minecraft:water_cauldron[level=3]"
BREWING_STAND = "minecraft:brewing_stand"
CAMPFIRE = (
    "minecraft:campfire[facing=north,lit=true,signal_fire=false,"
    "waterlogged=false]"
)
DECORATED_POT = (
    "minecraft:decorated_pot[facing=north,cracked=false,waterlogged=false]"
)

# Textiles
RED_CARPET = "minecraft:red_carpet"
BROWN_CARPET = "minecraft:brown_carpet"
PURPLE_CARPET = "minecraft:purple_carpet"
CYAN_CARPET = "minecraft:cyan_carpet"

# Plants
SHORT_GRASS = "minecraft:short_grass"
FERN = "minecraft:fern"
LARGE_FERN = "minecraft:large_fern"
LILAC = "minecraft:lilac"
PEONY = "minecraft:peony"
ROSE_BUSH = "minecraft:rose_bush"
ALLIUM = "minecraft:allium"
OXEYE = "minecraft:oxeye_daisy"
AZURE = "minecraft:azure_bluet"
CORNFLOWER = "minecraft:cornflower"
FLOWERING_AZALEA = "minecraft:flowering_azalea"
AZALEA = "minecraft:azalea"
POTTED_FERN = "minecraft:potted_fern"
POTTED_RED_MUSHROOM = "minecraft:potted_red_mushroom"
POTTED_BROWN_MUSHROOM = "minecraft:potted_brown_mushroom"
POTTED_AZALEA = "minecraft:potted_flowering_azalea_bush"
POTTED_AZURE = "minecraft:potted_azure_bluet"
POTTED_CORNFLOWER = "minecraft:potted_cornflower"
POTTED_ALLIUM = "minecraft:potted_allium"
POTTED_SPRUCE = "minecraft:potted_spruce_sapling"

# Final layout landmarks.
HOUSE_X0, HOUSE_X1 = 6, 26
HOUSE_Z0, HOUSE_Z1 = 8, 22
VENEER_Z = 23
ENTRY_X, ENTRY_Z = 15, 16


def _hash(x: int, y: int, z: int) -> int:
    return ((x * 73856093) ^ (y * 19349663) ^ (z * 83492791)) & 0x7FFFFFFF


def tile_block(x: int, y: int, z: int) -> str:
    if x in (7, 25) or z in (9, 21):
        return TILE_DARK
    if (x + z) % 2 == 0:
        return POLISHED_ANDESITE
    return STONE_BRICK


def chest(facing: str) -> str:
    return f"minecraft:chest[facing={facing},type=single,waterlogged=false]"


def shelf(facing: str) -> str:
    return (
        f"minecraft:spruce_shelf[facing={facing},powered=false,"
        "side_chain=unconnected,waterlogged=false]"
    )


def relic(
    item_id: str,
    name: str,
    lore=None,
    *,
    rarity: str | None = None,
    count: int = 1,
    glint: bool = False,
) -> dict:
    components: dict = {"minecraft:custom_name": text(name)}
    if lore:
        components["minecraft:lore"] = [text(line) for line in lore]
    if rarity is not None:
        components["minecraft:rarity"] = rarity
    if glint:
        components["minecraft:enchantment_glint_override"] = True
    return item(item_id, count=count, components=components)


def hanging_lantern(
    b: Builder, x: int, y: int, z: int, block: str = HANGING_LANTERN
):
    # Mount directly to the ceiling cell above, keeping lower head space clear.
    b.set((x, y, z), block)


def roof_top(x: int, z: int) -> int:
    nx = (x - 16.0) / 11.0
    nz = (z - 16.0) / 8.5
    radius_sq = nx * nx + nz * nz
    dome = max(0.0, 1.0 - radius_sq)
    return 5 + int(round(6.0 * dome))


def face_top(x: int) -> int:
    return max(5, roof_top(x, HOUSE_Z1))


def overhang_top(x: int, z: int) -> int:
    ft = face_top(x)
    if z == 24:
        top = ft - 1
        return top if top >= 5 else 0
    if z == 25:
        top = ft - 2
        return top if top >= 6 else 0
    return 0


def terrain_height(x: int, z: int) -> int:
    if HOUSE_X0 <= x <= HOUSE_X1 and HOUSE_Z0 <= z <= HOUSE_Z1:
        return 0
    if HOUSE_X0 <= x <= HOUSE_X1 and z > HOUSE_Z1:
        return 0
    dx = 0.0
    if x < HOUSE_X0:
        dx = float(HOUSE_X0 - x)
    elif x > HOUSE_X1:
        dx = float(x - HOUSE_X1)
    if z < HOUSE_Z0:
        dz = float(HOUSE_Z0 - z)
        nx = (dx - 1.0) / 5.0 if dx > 0.0 else 0.0
        nz = (dz - 1.0) / 7.0
    elif z > HOUSE_Z1:
        dz = float(z - HOUSE_Z1)
        nx = (dx - 1.0) / 5.0 if dx > 0.0 else 0.0
        nz = (dz - 1.0) / 10.0
    else:
        nx = (dx - 1.0) / 5.0 if dx > 0.0 else 0.0
        nz = 0.0
    distance = min(1.0, math.hypot(max(0.0, nx), max(0.0, nz)))
    return max(1, int(round(1.0 + 4.0 * (1.0 - distance))))


def surface_top(x: int, z: int) -> int:
    if HOUSE_X0 <= x <= HOUSE_X1 and HOUSE_Z0 <= z <= HOUSE_Z1:
        return roof_top(x, z)
    if HOUSE_X0 <= x <= HOUSE_X1 and z == VENEER_Z:
        return face_top(x)
    if HOUSE_X0 <= x <= HOUSE_X1 and z in (24, 25):
        return overhang_top(x, z)
    if HOUSE_X0 <= x <= HOUSE_X1 and z > 25:
        return 0
    return terrain_height(x, z)


def top_solid_y(b: Builder, x: int, z: int) -> int:
    for y in range(SIZE[1] - 1, -1, -1):
        entry = b.get((x, y, z))
        if entry is not None and entry[0] != "minecraft:air":
            return y
    return -1


def place_on_surface(b: Builder, x: int, z: int, block: str) -> None:
    if not (0 <= x < SIZE[0] and 0 <= z < SIZE[2]):
        return
    top = top_solid_y(b, x, z)
    if top < 0 or top + 1 >= SIZE[1]:
        return
    entry = b.get((x, top, z))
    if entry is None or entry[0] not in (GRASS_ID, MOSS_BLOCK):
        return
    above = b.get((x, top + 1, z))
    if above is not None and above[0] != "minecraft:air":
        return
    b.set((x, top + 1, z), block)


def declare_rooms(b: Builder) -> None:
    b.floor("ground", 1)
    b.entrance((15, 1, 21))

    b.room(
        "entry hall",
        ((13, 1, 18), (18, 3, 21)),
        floor="ground",
        target=(16, 1, 19),
    )
    b.room(
        "sitting room/library",
        ((7, 1, 18), (11, 3, 21)),
        floor="ground",
        target=(10, 1, 20),
    )
    b.room(
        "hearth kitchen",
        ((20, 1, 18), (25, 3, 21)),
        floor="ground",
        target=(22, 1, 20),
    )
    b.room(
        "curio study",
        ((7, 1, 9), (10, 3, 13)),
        floor="ground",
        target=(8, 1, 11),
    )
    b.room(
        "adventurer's bedroom",
        ((12, 1, 9), (15, 3, 13)),
        floor="ground",
        target=(13, 1, 11),
    )
    b.room(
        "pantry",
        ((17, 1, 9), (20, 3, 13)),
        floor="ground",
        target=(18, 1, 11),
    )
    b.room(
        "specimen/washroom nook",
        ((22, 1, 9), (25, 3, 13)),
        floor="ground",
        target=(23, 1, 11),
    )


def build() -> Builder:
    # Keep the recipe loadable on its own: tools/build.py preloads loot tables.
    if "chests/cryptid_relics" not in registered_tables():
        load_and_register()

    b = Builder("buildings/dwellings/hillburrow", size=SIZE)
    declare_rooms(b)

    b.clear((0, 1, 0), (32, 12, 33))
    foundation(b)
    shell(b)
    facade(b)
    partitions(b)
    ceiling(b)
    lights(b)
    furnish(b)
    terrain_and_garden(b)
    return b


def foundation(b: Builder) -> None:
    b.fill((HOUSE_X0, 0, HOUSE_Z0), (HOUSE_X1, 0, HOUSE_Z1), STONE_BRICK)
    b.fill_fn((7, 0, 9), (25, 0, 21), tile_block)


def shell(b: Builder) -> None:
    # Outer walls: stone base, plaster upper, 4 blocks tall.
    for low, high in (
        ((HOUSE_X0, 1, HOUSE_Z0), (HOUSE_X1, 1, HOUSE_Z0)),
        ((HOUSE_X0, 1, HOUSE_Z1), (HOUSE_X1, 1, HOUSE_Z1)),
        ((HOUSE_X0, 1, HOUSE_Z0), (HOUSE_X0, 1, HOUSE_Z1)),
        ((HOUSE_X1, 1, HOUSE_Z0), (HOUSE_X1, 1, HOUSE_Z1)),
    ):
        b.fill(low, high, STONE_BRICK)
    for low, high in (
        ((HOUSE_X0, 2, HOUSE_Z0), (HOUSE_X1, 4, HOUSE_Z0)),
        ((HOUSE_X0, 2, HOUSE_Z1), (HOUSE_X1, 4, HOUSE_Z1)),
        ((HOUSE_X0, 2, HOUSE_Z0), (HOUSE_X0, 4, HOUSE_Z1)),
        ((HOUSE_X1, 2, HOUSE_Z0), (HOUSE_X1, 4, HOUSE_Z1)),
    ):
        b.fill(low, high, CALCITE)


def partitions(b: Builder) -> None:
    # South front rooms dividing walls.
    b.fill((12, 1, 18), (12, 3, 21), CALCITE)
    b.clear((12, 1, 19), (12, 2, 20))
    b.fill((19, 1, 18), (19, 3, 21), CALCITE)
    b.clear((19, 1, 19), (19, 2, 20))

    # Wall between front rooms/hall and central corridor (z=17).
    b.fill((7, 1, 17), (25, 3, 17), CALCITE)
    b.clear((15, 1, 17), (16, 2, 17))

    # Wall between corridor and four north rooms (z=14).
    b.fill((7, 1, 14), (25, 3, 14), CALCITE)
    for x0 in (8, 13, 18, 23):
        b.clear((x0, 1, 14), (x0 + 1, 2, 14))

    # Dividers between the four north rooms.
    for x in (11, 16, 21):
        b.fill((x, 1, 9), (x, 3, 13), CALCITE)


def ceiling(b: Builder) -> None:
    b.fill((7, 4, 9), (25, 4, 21), DARK_OAK)
    b.fill((7, 4, 14), (25, 4, 14), DARK_OAK_BEAM)
    b.fill((7, 4, 17), (25, 4, 17), DARK_OAK_BEAM)


def facade_window(b: Builder, cx: int) -> None:
    cy = 2
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            distance = abs(dx) + abs(dy)
            x = cx + dx
            y = cy + dy
            if y < 1 or y > 4:
                continue
            if distance <= 1:
                b.set((x, y, HOUSE_Z1), GLASS)
                b.clear((x, y, VENEER_Z), (x, y, VENEER_Z))
            elif distance == 2:
                b.set((x, y, HOUSE_Z1), BRICKS)
                b.set((x, y, VENEER_Z), BRICKS)


def facade(b: Builder) -> None:
    # Two round ground-floor windows at x=9 and x=22.
    facade_window(b, 9)
    facade_window(b, 22)

    # Round front door in the wall z=22, with fanlight.
    b.clear((15, 1, HOUSE_Z1), (16, 3, HOUSE_Z1))
    b.double_door(
        (15, 1, HOUSE_Z1),
        facing="south",
        block=WARPED_DOOR,
        name="round front door",
    )
    b.set((15, 3, HOUSE_Z1), GLASS)
    b.set((16, 3, HOUSE_Z1), GLASS)
    for x in (14, 17):
        b.fill((x, 1, HOUSE_Z1), (x, 3, HOUSE_Z1), DARK_OAK)
    b.fill((14, 4, HOUSE_Z1), (17, 4, HOUSE_Z1), DARK_OAK)

    # Warm exterior plaster veneer with dark oak timbers at z=23.
    b.fill((HOUSE_X0, 1, VENEER_Z), (HOUSE_X1, 4, VENEER_Z), SMOOTH_SANDSTONE)
    b.fill((HOUSE_X0, 1, VENEER_Z), (HOUSE_X1, 1, VENEER_Z), STONE_BRICK)
    b.fill((HOUSE_X0, 4, VENEER_Z), (HOUSE_X1, 4, VENEER_Z), DARK_OAK)
    for x in (6, 12, 19, 26):
        b.fill((x, 1, VENEER_Z), (x, 4, VENEER_Z), DARK_OAK_LOG)

    # Red brick arch frames for windows and doorway.
    facade_window(b, 9)
    facade_window(b, 22)
    b.fill((13, 1, VENEER_Z), (18, 4, VENEER_Z), BRICKS)
    b.clear((15, 1, VENEER_Z), (16, 3, VENEER_Z))


def lights(b: Builder) -> None:
    # Hanging lanterns (chain at y3, lantern at y2) in every room/corridor.
    hanging_lantern(b, 15, 3, 20)
    hanging_lantern(b, 9, 3, 20)
    hanging_lantern(b, 22, 3, 19)
    hanging_lantern(b, 9, 3, 12)
    hanging_lantern(b, 14, 3, 12)
    hanging_lantern(b, 19, 3, 12)
    hanging_lantern(b, 23, 3, 12)
    hanging_lantern(b, 9, 3, 15)
    hanging_lantern(b, 16, 3, 16)
    hanging_lantern(b, 23, 3, 15)

    # Ceiling glowstone inserts.
    for x, z in (
        (16, 20),
        (10, 21),
        (22, 20),
        (8, 11),
        (13, 11),
        (18, 11),
        (24, 11),
        (12, 16),
        (20, 15),
    ):
        b.set((x, 4, z), GLOWSTONE)


def furnish(b: Builder) -> None:
    # --- Entry hall -------------------------------------------------------
    for z in range(18, 22):
        b.set((15, 1, z), RED_CARPET)
        b.set((16, 1, z), RED_CARPET)
    b.container(
        (13, 1, 18),
        chest("east"),
        contents={
            0: relic(
                "minecraft:compass",
                "Wayfinder's Compass",
                ["Points toward the nearest unexplained noise."],
                rarity="uncommon",
            ),
            1: relic(
                "minecraft:paper",
                "Field Sketch: Marsh Light",
                ["A wobbly glowing orb over the bog."],
                count=4,
            ),
            2: relic(
                "minecraft:torch",
                "Pitch-Soaked Torch",
                ["Smells faintly of pine and sulfur."],
                count=6,
            ),
        },
    )
    b.container(
        (18, 1, 18),
        BARREL,
        loot_table="builds:chests/expedition_supplies",
        loot_seed=1001,
    )
    b.set((18, 2, 18), POTTED_FERN)
    b.container(
        (18, 1, 21),
        BARREL,
        loot_table="builds:chests/expedition_supplies",
        loot_seed=1002,
    )
    b.wall_banner(
        (13, 3, 18),
        facing="east",
        color="green",
        patterns=(("minecraft:border", "brown"), ("minecraft:skull", "lime")),
        name="hall sigil",
    )

    # --- Sitting room / library ------------------------------------------
    b.hearth(
        (7, 1, 18),
        (9, 3, 18),
        (7, 1, 18),
        (8, 2, 18),
        block=STONE_BRICK,
        fire=CAMPFIRE,
        mantel=None,
        name="sitting room hearth",
    )
    b.bookshelf_wall((10, 1, 18), (11, 2, 18), against="north")
    for x in (9, 10, 11):
        for z in (19, 20):
            b.set((x, 1, z), BROWN_CARPET)
    b.container(
        (7, 1, 19),
        chest("east"),
        loot_table="builds:chests/expedition_supplies",
        loot_seed=1201,
    )
    b.container(
        (7, 1, 20),
        shelf("east"),
        contents={
            0: relic(
                "minecraft:nautilus_shell",
                "Sea Bishop Shell",
                ["Hums when the tide turns."],
                rarity="uncommon",
            ),
            1: relic(
                "minecraft:ghast_tear",
                "Vial of Wraith Tears",
                ["Collected after a very cold night."],
                rarity="rare",
                glint=True,
            ),
            2: relic(
                "minecraft:prismarine_shard",
                "Lake Serpent Scale",
                ["Iridescent and faintly damp."],
            ),
        },
    )
    b.set((7, 1, 21), BARREL)
    b.set((7, 2, 21), POTTED_FERN)
    b.item_frame(
        (10, 3, 18),
        facing="south",
        item=relic(
            "minecraft:ghast_tear",
            "Bottled Wraith Tear",
            ["Lights the room with a pale glow."],
            rarity="rare",
        ),
        glow=True,
        name="sitting room glow frame",
    )
    b.wall_banner(
        (11, 3, 18),
        facing="west",
        color="purple",
        patterns=(("minecraft:border", "yellow"), ("minecraft:skull", "white")),
        name="library banner",
    )

    # --- Hearth kitchen ---------------------------------------------------
    b.kitchen_run(
        (20, 1, 18),
        direction="east",
        blocks=(
            FURNACE_S,
            SMOKER_S,
            CRAFTING_TABLE,
            CAULDRON,
            BARREL,
        ),
        name="kitchen run",
    )
    b.set((22, 2, 18), POTTED_RED_MUSHROOM)
    b.set((24, 2, 18), POTTED_FERN)
    b.container(
        (25, 1, 18),
        shelf("south"),
        contents={
            0: relic(
                "minecraft:fermented_spider_eye",
                "Bog Brew Yeast",
                ["Ferments anything if left alone."],
            ),
            1: relic(
                "minecraft:glow_berries",
                "Marsh Lights",
                ["A kitchen jar of faintly humming berries."],
            ),
            2: relic(
                "minecraft:spider_eye",
                "Preserved Cave Eye",
                ["It still tracks the door."],
                rarity="uncommon",
            ),
        },
    )
    b.container(
        (25, 1, 20),
        chest("west"),
        loot_table="builds:chests/pantry_supplies",
        loot_seed=1101,
    )
    b.set((25, 1, 21), BARREL)
    b.set((25, 2, 21), POTTED_ALLIUM)
    b.table(
        (23, 1, 21),
        (24, 1, 21),
        top_block=DARK_OAK_SLAB,
        leg_block=DARK_OAK_FENCE,
        legs="corners",
        name="kitchen prep table",
    )

    # --- Curio study ------------------------------------------------------
    b.bookshelf_wall((7, 1, 9), (10, 2, 9), against="north")
    bestiary = written_book(
        "Bestiary of the Hollow Stag",
        "A. Cobbleworth",
        [
            text(
                "Entry I: The Hollow Stag. Said to walk the mossy ridge at "
                "dusk. Its antlers chime like glass bottles."
            ),
            text(
                "Entry II: Bog Lights. Do not follow them past the third "
                "willow. Bring a lantern and a spare pair of socks."
            ),
            text(
                "Entry III: Sea Bishop. A shell that hums old tides. Keep "
                "away from the bathhouse drain."
            ),
        ],
    )
    b.lectern_book(
        (10, 1, 10),
        facing="west",
        book=bestiary,
        page=0,
        name="bestiary lectern",
    )
    b.container(
        (7, 1, 11),
        "minecraft:chiseled_bookshelf[facing=east]",
        contents={
            0: written_book(
                "Moss & Moonlight",
                "A. Cobbleworth",
                [text("A field guide to things that glow after rain.")],
            ),
            2: written_book(
                "On Bog Lights",
                "A. Cobbleworth",
                [text("Never whistle back at a bog light.")],
            ),
            5: item(
                "minecraft:book",
                components={
                    "minecraft:custom_name": text("Sketches: Ridge Tracks")
                },
            ),
        },
        last_interacted_slot=2,
    )
    b.container(
        (7, 1, 12),
        shelf("east"),
        contents={
            0: relic(
                "minecraft:phantom_membrane",
                "Moth Wing Membrane",
                ["Papery, iridescent, and far too large."],
            ),
            1: relic(
                "minecraft:echo_shard",
                "Echo of the Deep",
                ["Whispers in a language of dripping caves."],
                rarity="rare",
                glint=True,
            ),
            2: relic(
                "minecraft:rabbit_foot",
                "Lucky Bog-Hare Foot",
                ["Confiscated from a very confident hare."],
            ),
        },
    )
    b.container(
        (7, 1, 13),
        chest("east"),
        contents={
            0: relic(
                "minecraft:phantom_membrane",
                "Wyvern Wing Scrap",
                ["Or a very large bat. The debate continues."],
                rarity="uncommon",
            ),
            1: relic(
                "minecraft:ghast_tear",
                "Bottled Wraith Tear",
                ["Label faded. Smells like rain on stone."],
                rarity="rare",
                glint=True,
            ),
            2: relic(
                "minecraft:spyglass",
                "Cryptid Spotter",
                ["Brass, scratched, and oddly warm."],
                rarity="uncommon",
            ),
            3: relic(
                "minecraft:compass",
                "Ley-line Compass",
                ["Never points north. Usually points downhill."],
                rarity="uncommon",
            ),
            4: relic(
                "minecraft:lantern",
                "Odd Glow Lamp",
                ["Burns a colour that is not quite orange."],
            ),
        },
    )
    b.container(
        (10, 1, 13),
        BARREL,
        loot_table="builds:chests/cryptid_relics",
        loot_seed=4001,
    )
    b.item_frame(
        (10, 2, 11),
        facing="west",
        item=relic(
            "minecraft:phantom_membrane",
            "Wyvern Wing",
            ["Too big for any moth in the valley."],
            rarity="uncommon",
        ),
        glow=True,
        name="study wing frame",
    )
    b.item_frame(
        (10, 2, 12),
        facing="west",
        item=relic(
            "minecraft:glow_ink_sac",
            "Luminous Ink",
            ["Still glows on the page."],
        ),
        glow=True,
        name="study ink frame",
    )

    # --- Adventurer's bedroom --------------------------------------------
    b.bed(
        (12, 1, 10),
        facing="south",
        block="minecraft:red_bed",
        name="adventurer bed",
    )
    b.set((12, 1, 12), BARREL)
    b.set((12, 2, 12), POTTED_AZALEA)
    b.container(
        (12, 1, 13),
        chest("east"),
        contents={
            0: written_book(
                "Field Journal: The Hollow Stag",
                "A. Cobbleworth",
                [
                    text(
                        "Saw it again on the north ridge. Three knocks, then "
                        "silence. It left glass-smooth hoofprints."
                    ),
                    text("Tomorrow I take the spyglass and the long rope."),
                ],
            ),
            1: relic(
                "minecraft:spyglass",
                "Cryptid Spotter's Spyglass",
                ["Wrapped in oilcloth beside the bed."],
                rarity="uncommon",
            ),
            2: relic(
                "minecraft:compass",
                "Wayfinder's Compass",
                ["Points to the nearest adventure, allegedly."],
            ),
            3: relic(
                "minecraft:lantern",
                "Bedside Storm Lamp",
                ["For reading during thunder."],
            ),
        },
    )
    b.wardrobe(
        (15, 1, 10),
        facing="west",
        width=2,
        height=2,
        block=DARK_OAK,
        top_block=DARK_OAK_SLAB,
        name="travelling wardrobe",
    )
    b.container(
        (15, 1, 12),
        shelf("west"),
        contents={
            0: relic(
                "minecraft:glow_berries",
                "Glowshade Berries",
                ["A midnight snack that glows back."],
            ),
            1: relic(
                "minecraft:rabbit_foot",
                "Lucky Charm",
                ["Kept on the nightstand for obvious reasons."],
            ),
            2: relic(
                "minecraft:ghast_tear",
                "Tear of the Night Wind",
                ["Still cold from the upper air."],
                rarity="rare",
            ),
        },
    )
    b.container(
        (15, 1, 13),
        chest("west"),
        loot_table="builds:chests/expedition_supplies",
        loot_seed=6001,
    )
    b.item_frame(
        (15, 2, 12),
        facing="west",
        item=relic(
            "minecraft:phantom_membrane",
            "Moth Wing",
            ["Found on the windowsill after a storm."],
        ),
        glow=True,
        name="bedroom wing frame",
    )
    b.wall_banner(
        (12, 3, 13),
        facing="north",
        color="black",
        patterns=(("minecraft:border", "purple"), ("minecraft:skull", "white")),
        name="bedroom banner",
    )
    for x in (13, 14):
        b.set((x, 1, 12), BROWN_CARPET)
        b.set((x, 1, 13), BROWN_CARPET)

    # --- Pantry -----------------------------------------------------------
    for z in (9, 10, 11, 12, 13):
        if z in (9, 11):
            b.container(
                (17, 1, z),
                BARREL,
                loot_table="builds:chests/pantry_supplies",
                loot_seed=2000 + z,
            )
        elif z == 13:
            b.container(
                (17, 1, z),
                BARREL,
                loot_table="builds:chests/cryptid_relics",
                loot_seed=2013,
            )
        else:
            b.set((17, 1, z), BARREL)
    b.set((17, 2, 10), POTTED_ALLIUM)
    b.set((17, 2, 12), POTTED_CORNFLOWER)
    b.set((18, 1, 9), BARREL)
    b.set((19, 1, 9), BARREL)
    b.container(
        (20, 1, 9),
        chest("west"),
        loot_table="builds:chests/pantry_supplies",
        loot_seed=2101,
    )
    b.set((20, 1, 10), BARREL)
    b.container(
        (20, 1, 11),
        chest("west"),
        contents={
            0: relic("minecraft:bread", "Hearth Loaf", count=5),
            1: relic("minecraft:apple", "Orchard Apple", count=4),
            2: relic("minecraft:baked_potato", "Ember Potato", count=4),
            3: relic("minecraft:glow_berries", "Marsh Lights", count=3),
            4: relic("minecraft:honey_bottle", "Wildflower Honey", count=2),
            5: relic(
                "minecraft:suspicious_stew",
                "Bog Stew",
                ["A pantry favourite, best not asked about."],
                rarity="uncommon",
            ),
        },
    )
    b.set((20, 1, 12), BARREL)
    b.container(
        (20, 1, 13),
        shelf("west"),
        contents={
            0: relic(
                "minecraft:brown_mushroom",
                "Cave Cap",
                ["Dried and labelled 'do not eat'."],
                count=3,
            ),
            1: relic(
                "minecraft:fermented_spider_eye",
                "Pickled Cave Eye",
                ["Keeps for a hundred years."],
            ),
            2: relic(
                "minecraft:honey_bottle",
                "Bog Honey",
                ["Thick, dark and slightly luminous."],
            ),
        },
    )
    b.set((20, 2, 10), POTTED_FERN)
    b.set((20, 2, 12), POTTED_RED_MUSHROOM)

    # --- Specimen / washroom nook ----------------------------------------
    b.container(
        (22, 1, 9),
        shelf("east"),
        contents={
            0: relic(
                "minecraft:spider_eye",
                "Preserved Cave Spider Eye",
                ["Glows faintly under moonstone."],
            ),
            1: relic(
                "minecraft:fermented_spider_eye",
                "Bog Brew Essence",
                ["Three drops per cup. No more."],
            ),
            2: relic(
                "minecraft:magma_cream",
                "Wyrm Fire Gel",
                ["Warm enough to keep the kettle on."],
                rarity="uncommon",
            ),
        },
    )
    b.set((22, 1, 10), BREWING_STAND)
    b.set((22, 1, 11), CAULDRON)
    b.set((22, 1, 12), WATER_CAULDRON)
    b.container(
        (22, 1, 13),
        shelf("east"),
        contents={
            0: relic(
                "minecraft:glow_ink_sac",
                "Luminous Ink",
                ["Labels still glow after months."],
            ),
            1: relic(
                "minecraft:ink_sac",
                "Deep Lake Ink",
                ["Dark as a moonless pond."],
            ),
            2: relic(
                "minecraft:slime_ball",
                "Marsh Jelly",
                ["Kept in a jar. Mostly kept in the jar."],
            ),
        },
    )
    b.container(
        (25, 1, 9),
        chest("west"),
        loot_table="builds:chests/cryptid_relics",
        loot_seed=7001,
    )
    b.container(
        (25, 1, 10),
        chest("west"),
        contents={
            0: relic(
                "minecraft:ghast_tear",
                "Bottled Wraith Tear",
                ["One of the rarest specimens in the burrow."],
                rarity="rare",
                glint=True,
            ),
            1: relic(
                "minecraft:phantom_membrane",
                "Wyrm Membrane",
                ["Still smells of high mountain air."],
            ),
            2: relic(
                "minecraft:echo_shard",
                "Echo of the Deep",
                ["Sings when the cauldron bubbles."],
                rarity="rare",
            ),
            3: written_book(
                "Notes on the Hollow Stag",
                "A. Cobbleworth",
                [
                    text(
                        "Hypothesis: the stag is not a stag at all, but a "
                        "very old hill spirit wearing antlers."
                    ),
                    text(
                        "Counter-hypothesis: it is simply a large deer that "
                        "has learned to knock on doors."
                    ),
                ],
            ),
            4: relic(
                "minecraft:glass_bottle",
                "Specimen Jar (Empty)",
                ["Label reads 'Do Not Open'."],
            ),
        },
    )
    b.set((25, 1, 12), BARREL)
    b.set((25, 2, 12), POTTED_RED_MUSHROOM)
    b.set((25, 1, 13), DECORATED_POT)
    b.item_frame(
        (25, 2, 10),
        facing="west",
        item=relic(
            "minecraft:phantom_membrane",
            "Wyvern Wing Membrane",
            ["The prize of the collection."],
            rarity="rare",
        ),
        glow=True,
        name="specimen wing frame",
    )
    b.item_frame(
        (25, 2, 11),
        facing="west",
        item=relic(
            "minecraft:ghast_tear",
            "Bottled Wraith Tear",
            ["Lights the chamber with a pale glow."],
            rarity="rare",
        ),
        glow=True,
        name="specimen tear frame",
    )
    b.wall_banner(
        (24, 3, 9),
        facing="south",
        color="light_blue",
        patterns=(("minecraft:border", "white"), ("minecraft:flower", "white")),
        name="towel banner",
    )


def garden_ground_block(x: int, z: int) -> str:
    if x in (15, 16):
        return MUD_BRICK if (x + z) % 3 == 0 else STONE_BRICK
    if x in (14, 17):
        return TUFF if z % 2 == 0 else MOSSY_COBBLE
    value = _hash(x, 0, z)
    if value % 5 == 0:
        return MOSS_BLOCK
    return GRASS


def terrain_and_garden(b: Builder) -> None:
    # Ground layer across the full footprint.
    for x in range(SIZE[0]):
        for z in range(SIZE[2]):
            if HOUSE_X0 <= x <= HOUSE_X1 and HOUSE_Z0 <= z <= HOUSE_Z1:
                continue
            if z == VENEER_Z and HOUSE_X0 <= x <= HOUSE_X1:
                if x in (15, 16):
                    block = garden_ground_block(x, z)
                elif x in (14, 17):
                    block = TUFF if z % 2 == 0 else MOSSY_COBBLE
                else:
                    block = STONE_BRICK
            elif z > VENEER_Z and HOUSE_X0 <= x <= HOUSE_X1:
                block = garden_ground_block(x, z)
            else:
                if x in (0, SIZE[0] - 1) or z in (0, SIZE[2] - 1):
                    block = MOSS_BLOCK
                else:
                    block = garden_ground_block(x, z)
            b.set((x, 0, z), block)

    # Lush green hill: moss on all risers/edges, grass/moss on flat tops.
    for x in range(SIZE[0]):
        for z in range(SIZE[2]):
            top = surface_top(x, z)
            if top <= 0:
                continue
            inside_house = (
                HOUSE_X0 <= x <= HOUSE_X1 and HOUSE_Z0 <= z <= HOUSE_Z1
            )
            if inside_house:
                low = 5
            elif HOUSE_X0 <= x <= HOUSE_X1 and z == VENEER_Z:
                low = 5
            elif HOUSE_X0 <= x <= HOUSE_X1 and z == 24:
                low = 5
            elif HOUSE_X0 <= x <= HOUSE_X1 and z == 25:
                low = 6
            else:
                low = 1

            flat = True
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                nx, nz = x + dx, z + dz
                if not (0 <= nx < SIZE[0] and 0 <= nz < SIZE[2]):
                    flat = False
                    break
                if surface_top(nx, nz) < top:
                    flat = False
                    break
            if flat and _hash(x, top, z) % 4 != 0:
                top_block = GRASS
            else:
                top_block = MOSS_BLOCK
            for y in range(low, top + 1):
                b.set((x, y, z), top_block if y == top else MOSS_BLOCK)

    # Front garden pots, lantern posts and the original welcome sign.
    b.set((13, 1, 24), POTTED_AZALEA)
    b.set((18, 1, 24), POTTED_ALLIUM)
    b.standing_sign(
        (18, 1, 25),
        rotation=0,
        lines=["Hillburrow", "Cryptozoology", "& Curiosities", "Mind the moss"],
        block=DARK_OAK_SIGN,
        color="white",
        glowing=True,
        name="welcome sign",
    )
    for x in (13, 18):
        b.set((x, 1, 28), DARK_OAK_FENCE)
        b.set((x, 2, 28), DARK_OAK_FENCE)
        b.set((x, 3, 28), LANTERN)

    # Tall garden flowers.
    for x, z, block in (
        (8, 26, ROSE_BUSH),
        (11, 30, PEONY),
        (7, 31, LILAC),
        (9, 32, LARGE_FERN),
        (23, 27, ROSE_BUSH),
        (21, 30, PEONY),
        (25, 26, LILAC),
        (24, 31, LARGE_FERN),
    ):
        b.set((x, 1, z), f"{block}[half=lower]")
        b.set((x, 2, z), f"{block}[half=upper]")

    # Low garden flowers, ferns and grasses.
    for x, z, block in (
        (7, 25, ALLIUM), (8, 25, FERN), (9, 25, AZURE), (10, 25, OXEYE),
        (11, 26, CORNFLOWER), (12, 25, SHORT_GRASS), (12, 27, FERN),
        (10, 27, ALLIUM), (8, 28, OXEYE), (9, 28, FERN), (10, 29, AZURE),
        (12, 29, CORNFLOWER), (7, 29, FERN), (8, 30, SHORT_GRASS),
        (13, 30, ALLIUM), (13, 31, FERN), (10, 31, OXEYE),
        (11, 32, SHORT_GRASS), (12, 31, AZURE), (7, 32, FERN),
        (19, 25, FERN), (20, 25, AZURE), (21, 25, OXEYE),
        (22, 25, ALLIUM), (24, 25, SHORT_GRASS), (25, 25, FERN),
        (19, 26, CORNFLOWER), (20, 27, FERN), (22, 26, ALLIUM),
        (23, 26, OXEYE), (21, 27, SHORT_GRASS), (19, 29, AZURE),
        (20, 28, OXEYE), (21, 28, FERN), (22, 28, ALLIUM),
        (23, 29, CORNFLOWER), (25, 28, SHORT_GRASS), (19, 31, FERN),
        (20, 32, ALLIUM), (21, 31, AZURE), (22, 30, OXEYE),
        (23, 31, FERN), (25, 30, CORNFLOWER), (25, 32, SHORT_GRASS),
        (20, 30, FERN), (19, 32, OXEYE), (22, 32, FERN), (23, 32, AZURE),
    ):
        b.set((x, 1, z), block)

    # Flowers, ferns and azaleas on the roof crown and green slopes.
    for x, z, block in (
        (12, 10, ALLIUM), (20, 9, OXEYE), (15, 7, AZURE),
        (19, 11, CORNFLOWER), (8, 12, ALLIUM), (24, 12, FERN),
        (14, 18, FLOWERING_AZALEA), (18, 20, FERN), (9, 19, OXEYE),
        (23, 21, ALLIUM), (28, 12, FERN), (29, 20, FLOWERING_AZALEA),
        (30, 26, ALLIUM), (3, 12, FERN), (2, 20, ALLIUM),
        (4, 28, OXEYE), (15, 2, FERN), (21, 3, ALLIUM),
        (26, 4, FLOWERING_AZALEA), (12, 4, OXEYE), (28, 29, FERN),
        (31, 25, AZURE), (1, 27, FERN), (24, 5, CORNFLOWER),
        (7, 4, AZURE), (29, 7, OXEYE), (6, 29, ALLIUM),
    ):
        place_on_surface(b, x, z, block)

    # Small oak tree on the east slope.
    tx, tz = 28, 15
    base = top_solid_y(b, tx, tz)
    if base >= 0:
        trunk_top = min(base + 5, SIZE[1] - 4)
        for y in range(base + 1, trunk_top + 1):
            b.set((tx, y, tz), OAK_LOG)
        for y_off, radius in ((-1, 2), (0, 2), (1, 2), (2, 1)):
            y = trunk_top + y_off
            if y >= SIZE[1]:
                continue
            for dx in range(-radius, radius + 1):
                for dz in range(-radius, radius + 1):
                    if radius == 2 and abs(dx) == 2 and abs(dz) == 2:
                        continue
                    if radius == 2 and y_off == 1 and abs(dx) + abs(dz) > 3:
                        continue
                    px, pz = tx + dx, tz + dz
                    if not (0 <= px < SIZE[0] and 0 <= pz < SIZE[2]):
                        continue
                    existing = b.get((px, y, pz))
                    if existing is None or existing[0] == "minecraft:air":
                        b.set((px, y, pz), OAK_LEAVES)
