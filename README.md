# minecraft-builds-realms

A toolkit for **AI-guided creative build sessions** in **Minecraft Java
Edition 26.4** and Java Realms.

You describe the build. An AI agent writes and iterates on the Python recipe.
The toolkit validates, audits and previews it. You review the plans, install
the pack, upload the world and confirm the result in-game.

This repo does two jobs:

1. It gives you and an agent a repeatable way to brief, author, validate,
   preview and package new structures.
2. It ships a generated data pack and example builds as a working starting
   point.

The workflow is:

```text
brief -> recipe -> validate + audit -> pack/ + dist/ + previews/ -> install -> upload -> place
```

`builds/` contains Python recipes. `sites/` contains combined placements.
`tools/` turns them into a data pack. `pack/` and `previews/` are generated and
committed; `dist/` is generated and ignored by git.

This README documents the toolkit. It deliberately does not enumerate the
bundled builds: build-specific dimensions, rooms, materials and placement
notes live in the recipe docstring and the generated `previews/` report.
Adding or removing a build does not require editing this README.

## Contents

- [What this is not](#what-this-is-not)
- [Requirements](#requirements)
- [Quick start: install and place](#quick-start-install-and-place)
- [What is in the pack](#what-is-in-the-pack)
- [Bundled builds and build docs](#bundled-builds-and-build-docs)
- [Guided build session](#guided-build-session)
- [Make a new build](#make-a-new-build)
- [Builder cheat sheet](#builder-cheat-sheet)
- [Audit, tests and previews](#audit-tests-and-previews)
- [Containers, loot and decoration](#containers-loot-and-decoration)
- [Sites](#sites)
- [Realm upload and rollback](#realm-upload-and-rollback)
- [Troubleshooting](#troubleshooting)
- [Repo map](#repo-map)
- [Version updates](#version-updates)
- [Repository safety](#repository-safety)
- [License](#license)

## What this is not

- It is not a live Realm uploader. Realms has no data-pack upload button; the
  pack travels inside an uploaded world.
- It is not an in-game editor or a no-code builder. Builds are Python recipes.
- It is not a fixed catalog of prebuilt builds. The bundled recipes are
  examples and starting points; the pack contains whatever is in `builds/`
  and `sites/` when you run `tools/build.py`.
- It does not generate terrain or worldgen. A recipe is a self-contained
  structure placed into the world.
- The audit checks function and safety, not beauty. A build can pass every
  check and still need a human eye on the previews and in-game result.

## Requirements

- **Minecraft Java Edition 26.4** (data pack format `129`, data version `5136`)
- **Python 3.10 or newer**
- A world you can upload to Java Realms, if you want to use the pack there
- Optional: a 26.4 client jar and Java 25 for the server smoke test and registry
  regeneration

No third-party Python packages are required.

## Quick start: install and place

The committed `pack/` is already generated. You can rebuild it first if you
want to be certain it matches the recipes:

```bash
python3 tools/build.py --preview
```

Then install it into a world:

```bash
python3 tools/install.py
```

The installer lists worlds, checks whether the world is open, backs up the
world's existing `datapacks/` outside this repo, and replaces only
`datapacks/minecraft-builds-realms`. It installs the `pack/` directory; the
generated zip in `dist/` is for sharing, not the installer input. You can also
pass a world number, name or path:

```bash
python3 tools/install.py --list
python3 tools/install.py "My World"
python3 tools/install.py --saves /path/to/saves "My World"
```

Upload that world to your Realm through the Realms UI. The full loop is in
[Realm upload and rollback](#realm-upload-and-rollback).

In-game, run:

```text
/function builds:list
```

The list shows every build and site currently in the pack. Click a build name
to insert its placement command:

```text
/place template builds:<build> ~ ~ ~
```

or click a site to insert:

```text
/execute positioned ~ ~ ~ run function builds:<site>/place
```

Stand at the north-west bottom origin before you run it. The command origin is
your feet, so a build whose `y=0` is the ground surface usually needs
`~ ~-1 ~`. If a build or site origin is below the surface, use the Y anchor
stated in its recipe docstring, placement hint or generated report.

### Relative coordinates

`~` means "relative to the command origin" on that axis. In these commands the
origin is your feet, one block above the block you stand on. `~ ~ ~` is that
position, `~ ~-1 ~` is one block down, and `~2 ~ ~` is two blocks east; a plain
number is an absolute world coordinate. `/place template` puts the structure's
north-west bottom origin at the position you give it.

Only operators can run these commands. On Java Realms the owner is an operator
automatically. To let a friend place builds, op them under
**Configure -> Players**.

## What is in the pack

`pack/` is generated from the recipes and contains:

- one structure per `builds/<name>.py`
- a `builds:place/<name>` function per build
- a `builds:<site>/place` function per site in `sites/`
- `builds:list`, the clickable in-game index
- custom loot tables from `loot_tables/`
- `pack.mcmeta`

The exact inventory changes with the recipe files, so this README does not
mirror it. Run `/function builds:list` in-game, or read `previews/`, for the
current set.

Each structure gets a generated report at `previews/<name>.md` with its size,
floors, rooms, materials, openings and audit result. Each site gets
`previews/<site>-site.md` with its members, offsets, bounds and placement
command.

Structure-block preview stops at 48 blocks per axis. A structure above that
limit still works with `/place template`; a combined site can exceed the limit
and is placed with its site function.

## Bundled builds and build docs

The repository ships example builds in `builds/` and `sites/`. They give you
something to place and show the recipe patterns; they are not a fixed catalog.
Add, rename or remove recipes and rebuild. This README stays unchanged.

Build-specific documentation lives with the build:

- **Recipe docstring** — design intent, dimensions and origin notes.
- **`previews/<name>.md`** — generated size, floors, rooms, materials,
  openings and audit summary.
- **`previews/<name>-iso.svg`** — isometric massing.
- **`previews/<name>-floor-<level>.svg`** — one plan per declared floor, or
  `<name>-plan.svg` for a build without floors.
- **`previews/<site>-site.md`** — members, offsets, bounds, placement command
  and hint for a combined site.

Use those reports when you need a build's size or placement height. Do not copy
a bundled build's dimensions or Y levels into an unrelated build.

The in-game catalog is `/function builds:list`. It is rebuilt from the recipes
on every `tools/build.py` run, so it never goes stale.

## Guided build session

The agent is the author and operator of the recipe. You are the design owner
and the person who uploads the world.

### What the agent can do

- write and edit `builds/*.py`, `sites/*.py` and `loot_tables/*.py`
- run `tools/build.py`, `tools/audit.py` and the test suite
- inspect generated reports and SVG plans
- install the pack into a local world
- iterate until the audit is clean

### What the agent cannot do

- upload a world to Java Realms for you
- see the final in-game render or judge aesthetics reliably
- generate surrounding terrain or worldgen
- guarantee that a natural-language description is complete

### A prompt template

```text
You are working in the minecraft-builds-realms repo.
Read README.md first. Inspect the existing recipes in builds/ and site
declarations in sites/ for patterns, but do not copy their dimensions or
placement heights.

Build a <theme> structure for Minecraft Java 26.4.
Name: <name>
Footprint: at most <x> x <z>; height at most <y>
Floors and rooms: <list>
Required features: <doors, stairs, furniture, containers, decorations>
Palette: <blocks>
Placement: standalone / combined site

Add builds/<name>.py, and sites/<name>.py if a combined placement is needed.
Put the design brief in the build module docstring. If this is a site, put the
placement origin in the site's placement_hint.
Run:
  python3 tools/build.py --preview
  python3 tools/audit.py <name> --strict
Fix every audit error. Do not edit pack/ or previews/ by hand.
Do not add the build to README.md; the generated preview and builds:list are
the catalog.
Do not add worlds, backups, logs or private data to the repo.
Report: files changed, dimensions, room list, audit output, preview paths,
and anything you could not verify.
```

### Write a design brief first

Before writing blocks, have the agent turn the prompt into a short brief:

- name and purpose
- footprint and height in `x × y × z`
- floor levels as feet Y values
- room list with bounds and targets
- entrance and circulation route
- stair flights, doors and gates
- palette
- furniture, containers, loot and decorations
- whether it is standalone or part of a site
- placement origin and Y anchor, if it is not at the player's feet

This catches most ambiguity before the audit starts reporting coordinates.
Keep the brief with the build: the module docstring carries the design intent,
dimensions and origin; a site's `placement_hint` carries the in-game placement
note. The generated preview is the measured report you review.

### The iteration loop

1. Write the design brief.
2. Author or edit the recipe.
3. Run:

   ```bash
   python3 tools/build.py --preview
   python3 tools/audit.py <name> --strict
   ```

4. Read the first audit error, fix that coordinate, and repeat. Do not weaken
   the audit to hide a route problem.
5. Review `previews/<name>.md`, the floor plans and the isometric view.
6. Ask the agent to explain anything the previews do not show.
7. When the build is clean, install it into a local world.

### Acceptance checklist

- `tools/build.py --preview` succeeds.
- `tools/audit.py <name> --strict` reports no errors, and ideally no warnings.
- The full test suite passes.
- The generated previews have been reviewed by a human.
- The dimensions and placement origin are documented in the recipe docstring
  or site hint, and reflected in the generated report.
- README.md was not edited to add a build inventory.
- The pack is installed into the intended world.
- The world is uploaded and the placement command verified in-game.

Agents should report what they actually ran and what they could not verify.
"The audit passed" is not the same as "the build looks good."

## Make a new build

A build is one Python file in `builds/`, named after the structure. The name in
`Builder(...)` must match the file name. Names use lowercase letters, numbers,
`_`, `-` and `.`.

```text
builds/
  example_room.py
sites/
  example_site.py
```

### A complete small example

This example is deliberately small. It has one room, a two-wide entrance, a
ceiling, a lantern, a crafting table, a barrel and a chest with contents. It
passes the current audit.

```python
"""A small example room used by the README walkthrough."""

from tools.builder import Builder
from tools.items import item

DEEPSLATE = "minecraft:deepslate_bricks"


def build() -> Builder:
    b = Builder("example_room", size=(11, 5, 11))
    b.floor("ground", 1)
    b.entrance((5, 1, 1))
    b.room(
        "main room",
        ((1, 1, 1), (9, 3, 9)),
        floor="ground",
        target=(5, 1, 5),
    )

    # Floor and walls. Corners are inclusive.
    b.fill((0, 0, 0), (10, 0, 10), DEEPSLATE)
    b.fill((0, 1, 0), (10, 3, 0), DEEPSLATE)
    b.fill((0, 1, 10), (10, 3, 10), DEEPSLATE)
    b.fill((0, 1, 0), (0, 3, 10), DEEPSLATE)
    b.fill((10, 1, 0), (10, 3, 10), DEEPSLATE)

    # Explicit air inside the room and through the door opening.
    b.clear((1, 1, 1), (9, 3, 9))
    b.clear((5, 1, 0), (6, 2, 0))

    b.double_door(
        (5, 1, 0),
        facing="south",
        block="minecraft:dark_oak_door",
        name="front door",
    )

    # Ceiling, light and furniture.
    b.fill((0, 4, 0), (10, 4, 10), DEEPSLATE)
    b.set((5, 3, 5), "minecraft:lantern[hanging=true,waterlogged=false]")
    b.set((2, 1, 8), "minecraft:crafting_table")
    b.set((8, 1, 8), "minecraft:barrel[facing=up,open=false]")
    b.container(
        (2, 1, 2),
        "minecraft:chest[facing=south]",
        contents={0: item("minecraft:bread", count=6)},
    )
    return b
```

Then:

```bash
python3 tools/build.py --preview example_room
python3 tools/audit.py example_room --strict
```

`build.py` validates block ids and states, runs the audit, writes the structure
NBT, generates the placement function, rebuilds `/function builds:list`,
updates `pack/` and `dist/`, and refreshes previews. If validation or the audit
fails, `pack/` is left untouched.

### Add a combined site

```python
from tools.site import Site

SITE = Site(
    "example_site",
    label="Example site",
    placement_hint="Stand at the north-west bottom corner of the room.",
    members=(("example_room", (0, 0, 0)),),
)
```

Then rebuild:

```bash
python3 tools/build.py --preview example_site
```

The site function is `builds:example_site/place`, and the clickable list gains
an **Example site** entry. The generic placement command is:

```text
/execute positioned ~ ~ ~ run function builds:example_site/place
```

Sites can place the same build more than once at different offsets, and a site
name does not need to match a build name. Members are placed in order.

### Coordinates and air

- `x` grows east.
- `y` grows up.
- `z` grows south.
- `(0, 0, 0)` is the north-west-bottom corner.
- Sizes and report dimensions are `x × y × z`.
- A position you never set is left alone when placed, so terrain can show
  through.
- `b.clear(...)` writes explicit air. Use it for interiors and door openings.
- Corners in `fill`, `clear` and room bounds are inclusive.
- Every position must stay inside the declared `size`.

A build that clears a large interior saves a lot of explicit air and produces
a larger NBT file. That is normal.

## Builder cheat sheet

The source docstrings are the detailed reference; this table is the working
index.

### Layout metadata

| Call | Purpose |
| --- | --- |
| `Builder(name, size=(x, y, z))` | Create a build and fix its bounds |
| `b.floor(name, feet_y)` | Name a feet level for reports and audit |
| `b.room(name, bounds, floor=..., target=...)` | Declare a room; bounds are inclusive boxes |
| `b.entrance(pos)` | Feet cell just inside the main entrance |
| `b.anchor(name, pos)` | Record a named position |
| `b.exterior()` | Structural checks only; no room walkability |

### Blocks and shapes

| Call | Purpose |
| --- | --- |
| `b.set(pos, block, nbt=None)` | One block, with optional block-entity NBT |
| `b.fill(a, b, block)` | Solid box, both corners inclusive |
| `b.fill_fn(a, b, fn)` | Call `fn(x, y, z)` for every cell |
| `b.clear(a, b)` | Fill a box with explicit air |
| `b.disc(cx, cz, y, radius, block)` | Flat circle |
| `b.cylinder(cx, cz, y0, y1, radius, block)` | Vertical cylinder |
| `b.line(a, b, block)` | Line between two points |

### Building helpers

| Call | Purpose |
| --- | --- |
| `b.door(pos, facing=..., block=...)` | Single two-high door |
| `b.double_door(pos, facing=..., block=...)` | Two leaves with outer hinges |
| `b.gate(pos, facing=..., block=...)` | Fence gate, open by default |
| `b.window(pos, facing=..., height=2, width=1, block=...)` | Wall window with sill |
| `b.stair_flight(start, direction=..., steps=..., width=2, ...)` | Straight checked flight |
| `b.railing(cells, block=...)` | Fence or wall run around an opening |
| `b.table(low, high, ...)` | Waist-high table |
| `b.chair(pos, facing=..., block=...)` | Single stair used as a chair |
| `b.bed(pos, facing=..., block=...)` | Foot/head pair |
| `b.wardrobe(pos, facing=..., ...)` | Wall-backed cabinet |
| `b.kitchen_run(start, direction=..., blocks=[...])` | Line of appliances or counters |
| `b.bookshelf_wall(low, high, against=..., ...)` | Shelves against a solid wall |
| `b.hearth(low, high, opening_low, opening_high, ...)` | Fireplace surround and firebox |

### Contents and decoration

| Call | Purpose |
| --- | --- |
| `b.container(pos, block, contents=..., loot_table=..., loot_seed=...)` | Validated container inventory or loot |
| `b.double_chest(left_pos, facing=..., contents=..., loot_table=...)` | Both halves with logical slots |
| `b.wall_banner(pos, facing=..., color=..., patterns=...)` | Wall banner |
| `b.standing_banner(pos, color=..., rotation=..., patterns=...)` | Standing banner |
| `b.wall_sign(pos, facing=..., lines=[...], block=...)` | Wall sign |
| `b.standing_sign(pos, rotation=..., lines=[...], block=...)` | Standing sign |
| `b.hanging_sign(pos, rotation=..., lines=[...], block=...)` | Hanging sign |
| `b.wall_hanging_sign(pos, facing=..., lines=[...], block=...)` | Wall hanging sign |
| `b.lectern_book(pos, facing=..., book=...)` | Lectern with a written or writable book |
| `b.item_frame(pos, facing=..., item=..., glow=False, ...)` | Item frame |
| `b.painting(pos, facing=..., variant=...)` | Painting |
| `b.cushion(pos, color=..., rotation=...)` | Cushion on a supporting block |
| `b.mannequin(pos, rotation=..., equipment=..., pose=...)` | Decorative mannequin |
| `b.armor_stand(pos, rotation=..., equipment=..., pose=...)` | Armour stand |
| `b.item_display(pos, item=..., ...)` | Item display entity |
| `b.text_display(pos, text=..., ...)` | Text display entity |
| `b.block_display(pos, block=..., ...)` | Block display entity |
| `b.entity(pos, entity_id, nbt=...)` | Raw structure entity escape hatch |

Fences, walls, glass panes and iron bars get their connection states computed
automatically. Missing block-state properties resolve to vanilla defaults, but
be explicit for stairs, slabs, doors, beds and anything with a facing.

## Audit, tests and previews

### Build and audit

```bash
python3 tools/build.py                   # validate, audit, write pack/ and dist/
python3 tools/build.py --preview         # also regenerate previews and reports
python3 tools/build.py --preview <name>  # refresh one build or site
python3 tools/audit.py                   # audit only, write nothing
python3 tools/audit.py <name>            # one build
python3 tools/audit.py --strict          # warnings become failures
python3 tools/audit.py --json            # machine-readable report
python3 tools/audit.py --verbose         # notes and details
```

`build.py` audits before it clears or writes `pack/`. A failed build leaves the
previous generated pack intact.

The audit checks, among other things:

- block ids, properties and values against the committed 26.4 registry
- support for doors, beds, pots, banners, signs, lecterns, torches, campfires,
  lanterns and chains
- fluid sources and leaks; falling blocks without support
- room targets reachable from the entrance
- two-block headroom and two-wide main routes
- stair width, headroom, landings and stairwell railings
- entity support, backing, headroom, item ids, components and painting variants
- sign, banner and lectern payloads
- container slots, stack limits, double-chest pairing and loot tables
- custom loot-table declarations, references and cycles
- named openings and stair flights against the real blocks

Exterior builds declared with `b.exterior()` skip room walkability but still
get support, fluid, falling-block and size checks.

An axis above 48 is a warning because structure-block preview stops there.
`/place template` still works.

### Tests

```bash
python3 -m unittest \
  tools.test_validation \
  tools.test_audit \
  tools.test_builder \
  tools.test_sites \
  tools.test_preview \
  tools.test_nbt \
  tools.test_items \
  tools.test_entities \
  tools.test_server_smoke \
  tools.test_containers \
  tools.test_loot \
  tools.test_docs
```

The preview tests regenerate every preview in memory and compare it with the
committed `previews/` tree. If a recipe or the preview generator changes, run
`python3 tools/build.py --preview` before committing. The docs test keeps
README from turning back into a build catalog.

### Optional server smoke test

```bash
python3 tools/server_smoke.py
python3 tools/server_smoke.py --jar <client.jar> --java <java>
```

The harness starts a temporary 26.4 server, builds a synthetic probe, places it
and verifies entities, block entities and containers. It does **not** place the
repository's builds. It is an integration check for the generic feature set,
not a substitute for placing an actual build.

### Previews

`previews/` is generated from the recipes and audit data, not from a world
save. Never hand-edit it. For each build you get:

- `<name>.md` — materials, floors, rooms, openings and audit summary
- `<name>-iso.svg` — isometric massing
- `<name>-floor-<level>.svg` — one plan per declared floor
- `<name>-plan.svg` — whole-build plan when there are no floors

For each site:

- `<name>-site.md` — members, offsets, bounds and commands
- `<name>-site-iso.svg` — combined massing
- `<name>-site-plan.svg` — combined footprint

Naming a build for `--preview` also refreshes every site that contains it.
Preview rendering happens before `pack/` is written, so a rendering failure
leaves both generated trees untouched.

## Containers, loot and decoration

### Containers

Supported container families include chests, trapped chests, copper chests,
barrels, shulker boxes, shelves, chiselled bookshelves, dispensers, droppers,
hoppers, furnaces, blast furnaces, smokers, brewing stands, crafters and
decorated pots. Use `b.container()` with a normal block-state string:

```python
from tools.items import item

b.container(
    (2, 1, 2),
    "minecraft:chest[facing=south]",
    contents={
        0: item("minecraft:bread", count=6),
        1: item("minecraft:iron_ingot", count=16),
    },
)
```

A container can carry a vanilla or custom loot table instead of fixed contents:

```python
b.container(
    (3, 1, 2),
    "minecraft:chest[facing=south]",
    loot_table="minecraft:chests/simple_dungeon",
    loot_seed=12345,
)
```

`b.container()` validates slots, stack limits and the block-entity shape.
`b.double_chest()` places both halves and splits logical slots 0-26 and 27-53.
`tools.containers.container_item()` builds item-form container contents, such
as a filled shulker box.

Container support is a toolkit feature exercised by tests and the smoke probe.
Individual builds decide whether their containers are empty, filled or
loot-driven.

### Custom loot tables

A custom table lives in `loot_tables/<name>.py` and exports `TABLES`. The
example in this repo is `loot_tables/supplies.py`:

```python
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
                    EmptyEntry(weight=1),
                ),
            ),
        ),
    ),
)
```

The table id is `builds:chests/supplies`. Reference it as:

```python
b.container(
    (4, 1, 2),
    "minecraft:chest[facing=south]",
    loot_table="builds:chests/supplies",
)
```

The supported subset includes pools, fixed or uniform rolls, item/empty/nested
entries, weights, `set_count`, `set_name`, `set_components`,
`enchant_randomly`, `explosion_decay`, `random_chance`, `survives_explosion`
and nested vanilla or `builds:` tables with cycle detection. The audit rejects
unsupported types and references rather than emitting unchecked JSON.

### Items, text and entities

```python
from tools.items import item, text, written_book

book = written_book(
    title="Ledger",
    author="Steward",
    pages=[text("A page of text."), "Another page."],
)
paper = item(
    "minecraft:paper",
    components={"minecraft:custom_name": text("Note")},
)
```

Decorative structure entities have Builder helpers for item frames, paintings,
cushions, mannequins, armour stands, displays, signs, banners and lectern
books. Use `b.entity()` only for an entity the helpers do not cover. Entity ids,
item ids, component keys, support and headroom are validated by the audit.
Do not put player names, UUIDs or custom player profiles in entity NBT.

## Sites

A combined placement lives in `sites/<name>.py` and exports `SITE`:

```python
from tools.site import Site

SITE = Site(
    "harbor",
    label="Harbor site",
    placement_hint="Stand at the north-west corner of the quay.",
    members=(
        ("watchtower", (0, 0, 0)),
        ("warehouse", (6, 0, 4)),
        ("pier", (-3, 0, 12)),
    ),
)
```

- The site name must match the file name.
- Members are `(build_name, offset)` or `(build_name, offset, label)`.
- Members are placed in order; later members overwrite earlier ones.
- The site is not a structure. It generates `builds:<site>/place`, a clickable
  line in `builds:list`, and standalone site previews.
- The general placement command is `~ ~ ~`; stand at the site's north-west
  bottom origin. The command origin is your feet; see
  [Relative coordinates](#relative-coordinates).
- If a site's origin is below the surface, state the Y anchor in
  `placement_hint` and the site docstring. The generated site report and
  `builds:list` hover show the hint.
- Use an explicit `execute positioned ~ <y> ~ run function ...` command when
  the origin is buried.

After adding or changing a site:

```bash
python3 tools/build.py --preview
python3 tools/audit.py <member-build> --strict
```

## Realm upload and rollback

Java Realms does not let you edit a running world's files. There is no data-pack
manager and no upload-a-pack button. The pack reaches the Realm only inside an
uploaded world's `datapacks/` directory.

The loop is:

1. **Download the latest world** from the Realm.
   - Minecraft Realms -> your Realm -> Configure -> World Backups ->
     Download Latest.
   - The newest download is the one to install into.
2. **Quit the world** to the title screen. Do not install while Minecraft has
   it open.
3. **Build and install locally.**
   ```bash
   python3 tools/build.py --preview
   python3 tools/install.py
   ```
   Pick the world you just downloaded. The installer backs up its existing
   `datapacks/` to `~/minecraft-builds-realms-backups/` outside this repo, then
   replaces only `datapacks/minecraft-builds-realms`. Use
   `--backup-dir <path>` to choose another backup location.
4. **Upload the world.**
   - Minecraft Realms -> your Realm -> Configure.
   - Select the world slot, choose **Reset World**, then **Upload World**.
   - Select the world you installed into, upload, then choose **Done**.
5. **Verify in-game.**
   - `/datapack list` should show `file/minecraft-builds-realms (world)`.
   - `/function builds:list` should list the structures and sites.
   - Place the build and check the result before relying on it.
6. **Keep the downloaded world and the installer backup** until the upload is
   verified. The Realm's own World Backups are the rollback path.

Data packs travel with uploaded worlds. `/reload` cannot pull files from your
PC into a Realm. If the pack is missing, the uploaded world did not contain the
current `datapacks/minecraft-builds-realms` folder.

On Java Realms the owner is an operator automatically. Friends need to be
opped under Configure -> Players. During a Realms minigame, nobody has command
permission, including the owner; use a normal world slot.

The exact upload size limit can change between game versions. This pack is very
small; the practical limit is the size of the world you upload.

## Troubleshooting

**Unknown function**

Run `/datapack list`. If `minecraft-builds-realms` is missing, the uploaded
world does not contain the pack. Build, install into the world you will upload,
and upload that world. Check that
`datapacks/minecraft-builds-realms/pack.mcmeta` exists.

**A build or site is missing from the list**

`builds:list` is generated by `tools/build.py` from `builds/` and `sites/`.
Rebuild, install the pack into the world you will upload, and upload that world
again.

**The site is too high, too low or flooded**

The site origin is the north-west bottom corner. Read the site's
`placement_hint`, the recipe docstring or `previews/<site>-site.md` for its
origin. If the origin is below the surface, use the stated Y anchor:

```text
/execute positioned ~ <y> ~ run function builds:<site>/place
```

If your terrain uses different heights, resize the recipe or place at a
different origin. Do not hand-edit generated NBT.

**I changed a build but the game shows the old one**

Run `python3 tools/build.py --preview`, then `python3 tools/install.py`, then
upload the world again. A local world can contain an older copy of the pack;
the repo's `pack/` being current does not update a world that was never
reinstalled.

**`build.py` stopped with a block-state or audit error**

Read the first `error:` line. It names the build and coordinate. `pack/` was
not modified. Fix the recipe and rerun. Do not weaken the audit to hide a route
or support problem.

**A dimension looks wrong**

All tool output and preview reports use `x × y × z`: width, height, depth. If
you see a footprint, it is width × depth.

**The structure block preview is limited**

Structure-block preview stops at 48 blocks per axis. Check the size in
`previews/<name>.md`. If any axis exceeds 48, use `/place template` or the site
function for a combined placement.

**Doors do not open outward**

Check the door's `facing`, `hinge`, `half` and `open` states. The audit checks
support and headroom but cannot judge whether the hinges look right in context.

**Previews are stale**

Do not edit them. Run:

```bash
python3 tools/build.py --preview
```

The preview test fails when committed previews do not match the recipes.

**A Realm has no data-pack menu**

That is expected. The pack must be inside the world before upload. There is no
live data-pack manager on Java Realms.

## Repo map

```text
builds/                 structure recipes and design-brief docstrings
sites/                  combined site declarations, offsets and placement hints
loot_tables/            custom loot-table declarations
tools/                  Builder, audit, build, preview, install, registry and tests
pack/                   generated data pack (committed; do not hand-edit)
previews/               generated reports, plans and isometrics (committed)
dist/                   generated zip (gitignored)
README.md               this guide
AGENTS.md               short agent pointer and guardrails
```

## Version updates

Minecraft 26.4 uses data pack format `129` and data version `5136`. When a
future drop changes the registry, update the constants in `tools/registry.py`,
regenerate the committed registry, then rebuild and retest.

```bash
python3 tools/generate_registry.py \
  --jar <26.x-client.jar> \
  --java <java>

python3 tools/generate_registry.py --check
```

You can also convert vanilla data-generator reports:

```bash
python3 tools/generate_registry.py --reports /path/to/reports
```

The registry includes blocks, items, entities, data components, banner
patterns, painting variants, loot tables, bookshelf books, enchantments and
enchantment tags. Builds do not need Java; the registry is committed. Never
hand-edit `tools/mc_registry_26_4.json`.

## Repository safety

This is a public-facing project repo. It contains recipes, generated builds,
generated previews, tooling, tests and docs.

Never commit or upload:

- Minecraft worlds, saves, region files, `level.dat`, player data,
  advancements, stats or `session.lock`
- world or datapack backups, logs, screenshots or crash reports
- personal computer paths, world names, player identifiers, UUIDs, server or
  Realm addresses, credentials, tokens or secrets

`tools/install.py` backups live outside the repo by default under
`~/minecraft-builds-realms-backups/`. The committed `.gitignore` covers Python
caches, generated zips, local backups, logs, worlds, screenshots, archives and
secrets, so `git add -A` is usable. Still review what is staged before
committing:

```bash
git add -A
git status --short
git diff --cached --stat
```

Never force-add ignored world, player, backup, log or secret data. If an
intentionally public image or archive is ever needed, force-add that exact
path after reviewing it.

Do not hand-edit generated `pack/`, `previews/` or the registry. Do not upload a
world without verifying it contains the current pack. Do not replace a world or
Realm slot without a backup.

## License

This project is licensed under the **GNU General Public License v3.0 only**
(`GPL-3.0-only`). See [LICENSE](LICENSE) for the full text.
