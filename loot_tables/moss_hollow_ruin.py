"""Loot for the overgrown hillside ruin at Moss Hollow.

The cache is the kind of kit an abandoned watch post leaves behind: food,
torches, arrows and a little metal. The vault is the sealed cellar store,
weighted toward valuables and one rare armour template.
"""

from tools.loot import (
    EmptyEntry,
    EnchantRandomly,
    ItemEntry,
    LootTable,
    Pool,
    SetCount,
    Uniform,
)

TABLES = (
    LootTable(
        "chests/moss_hollow_cache",
        pools=(
            Pool(
                rolls=Uniform(2, 4),
                entries=(
                    ItemEntry(
                        "minecraft:bread",
                        weight=6,
                        modifiers=(SetCount(Uniform(1, 3)),),
                    ),
                    ItemEntry(
                        "minecraft:torch",
                        weight=5,
                        modifiers=(SetCount(Uniform(2, 6)),),
                    ),
                    ItemEntry(
                        "minecraft:arrow",
                        weight=4,
                        modifiers=(SetCount(Uniform(3, 10)),),
                    ),
                    ItemEntry(
                        "minecraft:iron_ingot",
                        weight=3,
                        modifiers=(SetCount(Uniform(1, 3)),),
                    ),
                    ItemEntry(
                        "minecraft:copper_ingot",
                        weight=3,
                        modifiers=(SetCount(Uniform(1, 4)),),
                    ),
                    ItemEntry(
                        "minecraft:bone",
                        weight=3,
                        modifiers=(SetCount(Uniform(1, 4)),),
                    ),
                    ItemEntry(
                        "minecraft:string",
                        weight=3,
                        modifiers=(SetCount(Uniform(1, 3)),),
                    ),
                    ItemEntry(
                        "minecraft:coal",
                        weight=2,
                        modifiers=(SetCount(Uniform(1, 4)),),
                    ),
                    ItemEntry(
                        "minecraft:leather",
                        weight=2,
                        modifiers=(SetCount(Uniform(1, 3)),),
                    ),
                    ItemEntry(
                        "minecraft:gold_nugget",
                        weight=2,
                        modifiers=(SetCount(Uniform(2, 8)),),
                    ),
                    EmptyEntry(weight=2),
                ),
            ),
            Pool(
                rolls=1,
                entries=(
                    ItemEntry("minecraft:emerald", weight=2),
                    ItemEntry(
                        "minecraft:amethyst_shard",
                        weight=2,
                        modifiers=(SetCount(Uniform(1, 3)),),
                    ),
                    ItemEntry("minecraft:name_tag", weight=1),
                    ItemEntry(
                        "minecraft:book",
                        weight=1,
                        modifiers=(EnchantRandomly(),),
                    ),
                    EmptyEntry(weight=4),
                ),
            ),
        ),
    ),
    LootTable(
        "chests/moss_hollow_vault",
        pools=(
            Pool(
                rolls=Uniform(1, 2),
                entries=(
                    ItemEntry(
                        "minecraft:iron_ingot",
                        weight=5,
                        modifiers=(SetCount(Uniform(2, 5)),),
                    ),
                    ItemEntry(
                        "minecraft:gold_ingot",
                        weight=3,
                        modifiers=(SetCount(Uniform(1, 2)),),
                    ),
                    ItemEntry(
                        "minecraft:emerald",
                        weight=3,
                        modifiers=(SetCount(Uniform(1, 3)),),
                    ),
                    ItemEntry("minecraft:diamond", weight=1),
                    ItemEntry(
                        "minecraft:lapis_lazuli",
                        weight=2,
                        modifiers=(SetCount(Uniform(2, 6)),),
                    ),
                    ItemEntry(
                        "minecraft:redstone",
                        weight=2,
                        modifiers=(SetCount(Uniform(2, 8)),),
                    ),
                    ItemEntry("minecraft:golden_apple", weight=1),
                    ItemEntry(
                        "minecraft:sentry_armor_trim_smithing_template",
                        weight=1,
                    ),
                    EmptyEntry(weight=3),
                ),
            ),
        ),
    ),
)
