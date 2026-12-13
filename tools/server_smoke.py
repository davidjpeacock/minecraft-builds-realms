#!/usr/bin/env python3
"""Run a temporary 26.4 server smoke test for structure entities.

This is an optional integration check, not part of the standard unit suite.
It starts the vanilla 26.4 server from the client jar, installs a generated
probe structure in a temporary world, places it, probes every supported entity,
block entity and container inventory, and exits non-zero on a missing or
malformed probe.

The temporary world is deleted unless ``--keep`` is passed. No world data,
logs or screenshots are written into the repository.

Examples::

    python3 tools/server_smoke.py
    python3 tools/server_smoke.py --jar <client.jar> --java <java>
    python3 tools/server_smoke.py --classpath <extra-classpath> --keep
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from tools.builder import Builder
from tools.containers import container_item
from tools.generate_registry import (  # noqa: E402
    DEFAULT_PRISM_JAR,
    prism_classpath,
    resolve_java,
)
from tools.items import item, written_book
from tools.loot import (  # noqa: E402
    ItemEntry,
    LootTable,
    Pool,
    SetComponents,
    SetCount,
    SetName,
    Uniform,
    register_tables,
)

PROBE_NAME = "smoke_probe"
PROBE_SIZE = (16, 10, 16)
PROBE_PLACEMENT = (0, 100, 0)

SMOKE_TABLE = LootTable(
    "smoke/supplies",
    pools=(
        Pool(
            entries=(
                ItemEntry(
                    "minecraft:book",
                    modifiers=(
                        SetCount(Uniform(1, 2)),
                        SetName("Smoke Book"),
                        SetComponents(
                            {
                                "minecraft:custom_name": {
                                    "text": "Smoke Relic"
                                }
                            }
                        ),
                    ),
                ),
            ),
        ),
    ),
)

# Absolute positions of the block entities in the probe after placement.
BLOCK_ENTITY_POSITIONS = {
    "wall_sign": (1, 103, 1),
    "standing_sign": (2, 101, 3),
    "hanging_sign": (3, 103, 3),
    "wall_hanging_sign": (5, 103, 1),
    "lectern": (6, 101, 3),
    "standing_banner": (7, 101, 3),
    "wall_banner": (8, 103, 1),
    "chest": (1, 101, 7),
    "barrel": (2, 101, 7),
    "shelf": (3, 101, 7),
    "chiseled_bookshelf": (4, 101, 7),
    "shulker_box": (5, 101, 7),
    "loot_chest": (6, 101, 7),
    "custom_loot_chest": (7, 101, 7),
    "double_chest_left": (8, 101, 7),
    "double_chest_right": (9, 101, 7),
    "dispenser": (1, 101, 9),
    "dropper": (2, 101, 9),
    "hopper": (3, 101, 9),
    "furnace": (4, 101, 9),
    "blast_furnace": (5, 101, 9),
    "smoker": (6, 101, 9),
    "brewing_stand": (7, 101, 9),
    "crafter": (8, 101, 9),
    "decorated_pot": (9, 101, 9),
}

EXPECTED_ENTITY_DATA = (
    "Facing: 3b",
    "equipment:",
    "item:",
    "text:",
    "block_state:",
    'variant: "minecraft:kebab"',
    'variant: "minecraft:backyard"',
    'color: "blue"',
)

EXPECTED_BLOCK_DATA = (
    "front_text:",
    "back_text:",
    "Book:",
    "patterns:",
    "Items:",
    "LootTable:",
    "LootTableSeed:",
    "align_items_to_bottom:",
    "last_interacted_slot:",
    "minecraft:bread",
    "minecraft:enchanted_book",
    "minecraft:diamond",
    "minecraft:book",
    "Smoke Book",
    "Smoke Relic",
    "minecraft:container",
    "minecraft:apple",
    "minecraft:emerald",
    "minecraft:flint",
    "minecraft:beef",
    "minecraft:glass_bottle",
    "minecraft:oak_planks",
    "minecraft:redstone",
    'LootTable: "minecraft:chests/simple_dungeon"',
    'LootTable: "builds:smoke/supplies"',
)


class SmokeError(RuntimeError):
    """The temporary server smoke test did not produce the expected probes."""


def build_probe() -> Builder:
    """Build the generic entity/block-entity probe used by the smoke test."""

    b = Builder(PROBE_NAME, size=PROBE_SIZE)
    floor = "minecraft:polished_deepslate"
    wall = "minecraft:deepslate_bricks"
    b.fill((0, 0, 0), (15, 0, 15), floor)
    b.fill((0, 1, 0), (15, 4, 0), wall)

    b.item_frame(
        (2, 2, 1),
        facing="south",
        item=item("minecraft:diamond"),
        rotation=2,
        name="wall frame",
    )
    b.item_frame(
        (9, 2, 1),
        facing="south",
        item=item("minecraft:filled_map", components={"minecraft:map_id": 1}),
        glow=True,
        name="glow frame",
    )
    b.set((9, 4, 1), wall)
    b.item_frame((9, 3, 1), facing="down", name="ceiling frame")
    b.armor_stand(
        (4, 1, 4),
        rotation=90,
        equipment={
            "head": item("minecraft:iron_helmet"),
            "chest": item("minecraft:iron_chestplate"),
            "mainhand": item("minecraft:iron_sword"),
        },
        pose={"right_arm": (10, 20, 30)},
        arms=True,
    )
    b.item_display(
        (6.5, 2.5, 5.5),
        item=item("minecraft:diamond"),
        billboard="center",
        scale=(1.5, 1.5, 1.5),
    )
    b.text_display(
        (7.5, 2.5, 5.5),
        text={"text": "Probe", "color": "gold"},
        alignment="center",
    )
    b.block_display(
        (8.5, 2.5, 5.5),
        block=(
            "minecraft:oak_stairs[facing=east,half=top,"
            "shape=straight,waterlogged=false]"
        ),
        translation=(0.0, 0.5, 0.0),
    )
    b.painting((10, 2, 1), facing="south", variant="minecraft:kebab")
    b.painting((13, 2, 1), facing="south", variant="minecraft:backyard")
    b.cushion((11, 0, 5), color="blue")
    b.mannequin(
        (12, 1, 7),
        rotation=180,
        equipment={"head": item("minecraft:iron_helmet")},
        pose="crouching",
        main_hand="left",
        hidden_layers=3,
        description="Probe figure",
    )

    b.wall_sign(
        (1, 3, 1),
        facing="south",
        lines=["Probe", "front"],
        back_lines=["Back"],
        glowing=True,
    )
    b.standing_sign((2, 1, 3), rotation=0, lines=["Standing"])
    b.set((3, 4, 3), wall)
    b.hanging_sign((3, 3, 3), rotation=0, attached=True, lines=["Hanging"])
    b.wall_hanging_sign((5, 3, 1), facing="south", lines=["Wall hanging"])
    b.lectern_book(
        (6, 1, 3),
        facing="north",
        book=written_book("Probe Book", "Tester", ["Page one", "Page two"]),
        page=0,
    )
    b.standing_banner(
        (7, 1, 3),
        color="red",
        rotation=0,
        patterns=[("border", "yellow"), ("cross", "black")],
    )
    b.wall_banner(
        (8, 3, 1),
        facing="south",
        color="blue",
        patterns=[("triangle_top", "white")],
    )

    b.container(
        (1, 1, 7),
        "minecraft:chest[facing=south]",
        contents={
            0: item("minecraft:bread", count=6),
            1: container_item(
                "minecraft:shulker_box",
                contents={0: item("minecraft:emerald")},
            ),
            26: item("minecraft:iron_ingot", count=12),
        },
    )
    b.container(
        (2, 1, 7),
        "minecraft:barrel[facing=up]",
        contents={0: item("minecraft:apple", count=3)},
    )
    b.container(
        (3, 1, 7),
        "minecraft:dark_oak_shelf[facing=south]",
        contents={
            0: item("minecraft:book"),
            2: item("minecraft:lantern"),
        },
        align_items_to_bottom=True,
    )
    b.container(
        (4, 1, 7),
        "minecraft:chiseled_bookshelf[facing=south]",
        contents={
            0: item("minecraft:book"),
            5: item("minecraft:enchanted_book"),
        },
        last_interacted_slot=5,
    )
    b.container(
        (5, 1, 7),
        "minecraft:shulker_box[facing=up]",
        contents={0: item("minecraft:diamond", count=3)},
    )
    b.container(
        (6, 1, 7),
        "minecraft:chest[facing=west]",
        loot_table="minecraft:chests/simple_dungeon",
        loot_seed=12345,
    )
    b.container(
        (7, 1, 7),
        "minecraft:chest[facing=north]",
        loot_table=SMOKE_TABLE.id,
    )
    b.double_chest(
        (8, 1, 7),
        facing="north",
        contents={
            0: item("minecraft:bread", count=2),
            27: item("minecraft:apple", count=3),
        },
    )
    b.container(
        (1, 1, 9),
        "minecraft:dispenser[facing=south]",
        contents={0: item("minecraft:arrow", count=8)},
    )
    b.container(
        (2, 1, 9),
        "minecraft:dropper[facing=south]",
        contents={0: item("minecraft:flint")},
    )
    b.container(
        (3, 1, 9),
        "minecraft:hopper[facing=down]",
        contents={0: item("minecraft:iron_ore")},
    )
    b.container(
        (4, 1, 9),
        "minecraft:furnace[facing=south]",
        contents={
            0: item("minecraft:redstone"),
            1: item("minecraft:coal"),
        },
    )
    b.container(
        (5, 1, 9),
        "minecraft:blast_furnace[facing=south]",
        contents={0: item("minecraft:iron_ore")},
    )
    b.container(
        (6, 1, 9),
        "minecraft:smoker[facing=south]",
        contents={0: item("minecraft:beef")},
    )
    b.container(
        (7, 1, 9),
        "minecraft:brewing_stand[has_bottle_0=true]",
        contents={
            0: item("minecraft:glass_bottle"),
            3: item("minecraft:nether_wart"),
            4: item("minecraft:blaze_powder"),
        },
    )
    b.container(
        (8, 1, 9),
        "minecraft:crafter",
        contents={0: item("minecraft:oak_planks", count=4)},
    )
    b.container(
        (9, 1, 9),
        "minecraft:decorated_pot",
        contents={0: item("minecraft:emerald")},
    )
    return b


def prepare_world(
    base: Path, probe: Builder, loot_tables: tuple[LootTable, ...] = ()
) -> None:
    world = base / "world"
    datapack = world / "datapacks" / "smoke_probe"
    (datapack / "data" / "builds" / "structure").mkdir(parents=True)
    probe.save(datapack / "data" / "builds" / "structure")
    for table in loot_tables:
        path = datapack / "data" / "builds" / "loot_table" / f"{table.name}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(table.to_json_text(), encoding="utf-8")
    (datapack / "pack.mcmeta").write_text(
        json.dumps(
            {
                "pack": {
                    "description": "minecraft-builds-realms server smoke probe",
                    "min_format": [129, 0],
                    "max_format": 129,
                }
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    (base / "eula.txt").write_text("eula=true\n", encoding="utf-8")
    (base / "server.properties").write_text(
        "\n".join(
            [
                "online-mode=false",
                "level-type=minecraft:flat",
                "generate-structures=false",
                "spawn-monsters=false",
                "enable-command-block=true",
                "max-tick-time=-1",
                "view-distance=4",
                "simulation-distance=4",
                "sync-chunk-writes=false",
                "motd=minecraft-builds-realms smoke test",
            ]
        )
        + "\n",
        encoding="utf-8",
    )


class ServerLog:
    def __init__(self) -> None:
        self.lines: list[str] = []
        self.lock = threading.Lock()
        self.ready = threading.Event()
        self.done = threading.Event()

    def reader(self, stream) -> None:
        for line in stream:
            text = line.rstrip()
            with self.lock:
                self.lines.append(text)
            if "Done (" in text:
                self.ready.set()
            if "Stopping server" in text:
                self.done.set()

    def text(self) -> str:
        with self.lock:
            return "\n".join(self.lines)


def run_server(
    base: Path,
    *,
    jar: Path,
    java: str,
    classpath: str | None,
    timeout: int,
) -> str:
    cp = classpath or prism_classpath(jar)
    process = subprocess.Popen(
        [java, "-Xmx2G", "-cp", cp, "net.minecraft.server.Main", "--nogui"],
        cwd=base,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
        env=dict(os.environ),
    )
    assert process.stdin is not None
    assert process.stdout is not None
    log = ServerLog()
    thread = threading.Thread(target=log.reader, args=(process.stdout,), daemon=True)
    thread.start()

    def send(command: str, wait: float = 1.0) -> None:
        process.stdin.write(command + "\n")
        process.stdin.flush()
        time.sleep(wait)

    try:
        if not log.ready.wait(timeout):
            raise SmokeError("server did not reach the Done state")
        x, y, z = PROBE_PLACEMENT
        send("forceload add 0 0 31 31")
        send(f"place template builds:{PROBE_NAME} {x} {y} {z}", 3)
        for kind in (
            "item_frame",
            "glow_item_frame",
            "armor_stand",
            "item_display",
            "text_display",
            "block_display",
            "painting",
            "cushion",
            "mannequin",
        ):
            send(
                "execute as @e[type=minecraft:%s] run data get entity @s"
                % kind
            )
        for pos in BLOCK_ENTITY_POSITIONS.values():
            send(f"data get block {pos[0]} {pos[1]} {pos[2]}")
        send("loot spawn 0 105 0 loot builds:smoke/supplies", 2)
        send("data get entity @e[type=minecraft:item,limit=1]", 1)
        send("stop", 3)
        try:
            process.wait(timeout=30)
        except subprocess.TimeoutExpired:
            process.kill()
        thread.join(timeout=5)
        return log.text()
    finally:
        if process.poll() is None:
            process.kill()
            process.wait(timeout=10)
        try:
            process.stdin.close()
        except OSError:
            pass


def check_log(text: str) -> None:
    failures = []
    for line in text.splitlines():
        if "Block-attached entity at invalid position" in line:
            failures.append(line)
        if "Server thread/ERROR" in line and "No key layers" not in line:
            failures.append(line)
        if "Test failed" in line:
            failures.append(line)
    for needle in EXPECTED_ENTITY_DATA + EXPECTED_BLOCK_DATA:
        if needle not in text:
            failures.append(f"missing probe output: {needle}")
    if failures:
        raise SmokeError("\n".join(failures[:20]))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jar", type=Path, default=DEFAULT_PRISM_JAR)
    parser.add_argument("--java", default=None)
    parser.add_argument("--classpath", default=None)
    parser.add_argument("--timeout", type=int, default=180)
    parser.add_argument("--keep", action="store_true", help="Keep the temporary world")
    args = parser.parse_args(argv)

    if not args.jar.is_file():
        raise SystemExit(f"Client jar not found: {args.jar}")
    java = resolve_java(args.java)
    base = Path(tempfile.mkdtemp(prefix="minecraft-builds-realms-smoke-"))
    try:
        register_tables([SMOKE_TABLE])
        probe = build_probe()
        prepare_world(base, probe, (SMOKE_TABLE,))
        text = run_server(
            base,
            jar=args.jar,
            java=java,
            classpath=args.classpath,
            timeout=args.timeout,
        )
        check_log(text)
        print(f"Server smoke test passed ({probe.entity_count} entities).")
        if args.keep:
            print(f"Temporary world kept at {base}")
        return 0
    except (SmokeError, OSError, subprocess.SubprocessError) as exc:
        print(f"Server smoke test failed: {exc}", file=sys.stderr)
        print(f"Temporary world: {base}", file=sys.stderr)
        return 1
    finally:
        if not args.keep:
            shutil.rmtree(base, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
