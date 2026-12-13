"""Generic example loot table for container contents.

This is deliberately build-agnostic: any recipe can reference
``builds:chests/supplies`` with ``b.container(..., loot_table=...)``.
"""

from tools.loot import EmptyEntry, ItemEntry, LootTable, Pool, SetCount, Uniform

TABLES = (
    LootTable(
        "chests/supplies",
        pools=(
            Pool(
                rolls=2,
                entries=(
                    ItemEntry(
                        "minecraft:bread",
                        weight=6,
                        modifiers=(SetCount(Uniform(1, 4)),),
                    ),
                    ItemEntry(
                        "minecraft:apple",
                        weight=3,
                        modifiers=(SetCount(Uniform(1, 3)),),
                    ),
                    EmptyEntry(weight=1),
                ),
            ),
        ),
    ),
)
