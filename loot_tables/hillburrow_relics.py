"""Custom loot tables for the hillburrow cryptozoologist's home.

These tables stock the pantry, larder and trophy vaults with a mix of
ordinary expedition supplies and odd, named cryptid relics.
"""

from tools.loot import (
    EmptyEntry,
    ItemEntry,
    LootTable,
    Pool,
    SetCount,
    SetName,
    Uniform,
)

TABLES = (
    LootTable(
        "chests/cryptid_relics",
        pools=(
            Pool(
                rolls=Uniform(2, 4),
                entries=(
                    ItemEntry(
                        "minecraft:phantom_membrane",
                        weight=5,
                        modifiers=(
                            SetName("Moth Wing Membrane"),
                            SetCount(Uniform(1, 2)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:ghast_tear",
                        weight=4,
                        modifiers=(
                            SetName("Bottled Wraith Tear"),
                            SetCount(Uniform(1, 2)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:prismarine_shard",
                        weight=4,
                        modifiers=(
                            SetName("Lake Serpent Scale"),
                            SetCount(Uniform(1, 3)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:nautilus_shell",
                        weight=3,
                        modifiers=(
                            SetName("Sea Bishop Shell"),
                            SetCount(Uniform(1, 2)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:echo_shard",
                        weight=2,
                        modifiers=(
                            SetName("Echo of the Deep"),
                            SetCount(Uniform(1, 2)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:amethyst_shard",
                        weight=3,
                        modifiers=(
                            SetName("Singing Crystal"),
                            SetCount(Uniform(1, 3)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:turtle_scute",
                        weight=3,
                        modifiers=(
                            SetName("Bog Turtle Shell"),
                            SetCount(Uniform(1, 2)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:rabbit_foot",
                        weight=2,
                        modifiers=(
                            SetName("Lucky Bog-Hare Foot"),
                            SetCount(Uniform(1, 1)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:glow_ink_sac",
                        weight=3,
                        modifiers=(
                            SetName("Luminous Ink"),
                            SetCount(Uniform(1, 3)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:fermented_spider_eye",
                        weight=2,
                        modifiers=(
                            SetName("Pickled Cave Eye"),
                            SetCount(Uniform(1, 2)),
                        ),
                    ),
                    EmptyEntry(weight=2),
                ),
            ),
        ),
    ),
    LootTable(
        "chests/expedition_supplies",
        pools=(
            Pool(
                rolls=Uniform(2, 4),
                entries=(
                    ItemEntry(
                        "minecraft:bread",
                        weight=6,
                        modifiers=(SetCount(Uniform(2, 5)),),
                    ),
                    ItemEntry(
                        "minecraft:cooked_beef",
                        weight=4,
                        modifiers=(SetCount(Uniform(2, 4)),),
                    ),
                    ItemEntry(
                        "minecraft:torch",
                        weight=6,
                        modifiers=(SetCount(Uniform(4, 10)),),
                    ),
                    ItemEntry(
                        "minecraft:arrow",
                        weight=4,
                        modifiers=(SetCount(Uniform(4, 12)),),
                    ),
                    ItemEntry(
                        "minecraft:lead",
                        weight=2,
                        modifiers=(SetCount(Uniform(1, 1)),),
                    ),
                    ItemEntry(
                        "minecraft:lantern",
                        weight=2,
                        modifiers=(
                            SetName("Storm Lantern"),
                            SetCount(Uniform(1, 2)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:compass",
                        weight=1,
                        modifiers=(SetName("Ley-line Compass"),),
                    ),
                    ItemEntry(
                        "minecraft:spyglass",
                        weight=1,
                        modifiers=(SetName("Cryptid Spotter"),),
                    ),
                    EmptyEntry(weight=1),
                ),
            ),
        ),
    ),
    LootTable(
        "chests/pantry_supplies",
        pools=(
            Pool(
                rolls=Uniform(2, 5),
                entries=(
                    ItemEntry(
                        "minecraft:bread",
                        weight=6,
                        modifiers=(SetCount(Uniform(2, 6)),),
                    ),
                    ItemEntry(
                        "minecraft:apple",
                        weight=4,
                        modifiers=(SetCount(Uniform(1, 4)),),
                    ),
                    ItemEntry(
                        "minecraft:baked_potato",
                        weight=4,
                        modifiers=(SetCount(Uniform(2, 5)),),
                    ),
                    ItemEntry(
                        "minecraft:carrot",
                        weight=4,
                        modifiers=(SetCount(Uniform(2, 6)),),
                    ),
                    ItemEntry(
                        "minecraft:glow_berries",
                        weight=3,
                        modifiers=(
                            SetName("Marsh Lights"),
                            SetCount(Uniform(1, 5)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:sweet_berries",
                        weight=3,
                        modifiers=(SetCount(Uniform(1, 5)),),
                    ),
                    ItemEntry(
                        "minecraft:honey_bottle",
                        weight=2,
                        modifiers=(SetCount(Uniform(1, 2)),),
                    ),
                    ItemEntry(
                        "minecraft:suspicious_stew",
                        weight=1,
                        modifiers=(SetName("Bog Stew"),),
                    ),
                    EmptyEntry(weight=1),
                ),
            ),
        ),
    ),
    LootTable(
        "chests/trophy_vault",
        pools=(
            Pool(
                rolls=1,
                entries=(
                    ItemEntry(
                        "minecraft:heart_of_the_sea",
                        weight=2,
                        modifiers=(SetName("Tidecaller's Heart"),),
                    ),
                    ItemEntry(
                        "minecraft:echo_shard",
                        weight=3,
                        modifiers=(
                            SetName("Echo of the Deep"),
                            SetCount(Uniform(1, 2)),
                        ),
                    ),
                    ItemEntry(
                        "minecraft:nautilus_shell",
                        weight=4,
                        modifiers=(SetName("Sea Serpent Scale"),),
                    ),
                    ItemEntry(
                        "minecraft:disc_fragment_5",
                        weight=2,
                        modifiers=(SetName("Disc of Distant Howls"),),
                    ),
                    ItemEntry(
                        "minecraft:spyglass",
                        weight=2,
                        modifiers=(SetName("Seer's Spyglass"),),
                    ),
                    ItemEntry(
                        "minecraft:dragon_breath",
                        weight=2,
                        modifiers=(
                            SetName("Bottled Wyrm Breath"),
                            SetCount(Uniform(1, 2)),
                        ),
                    ),
                    EmptyEntry(weight=1),
                ),
            ),
        ),
    ),
)
