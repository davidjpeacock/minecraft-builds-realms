# minecraft-builds-realms

A toolkit for **AI-guided creative build sessions** in **Minecraft Java
Edition 26.4** and Java Realms.

You describe the build. An AI agent writes and iterates on the Python recipe.
The toolkit validates, audits and previews it. You review the plans, install
the pack, upload the world and confirm the result in-game.

```text
brief -> recipe -> validate + audit -> pack/ + previews/ -> install -> upload -> place
```

Recipes live in `builds/`, combined placements in `sites/`, custom loot in
`loot_tables/`. `tools/` compiles them into `pack/` and `previews/`, both
committed; `dist/` is generated and ignored. `AGENTS.md` carries the repo
rules for agents.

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
- Optional: a 26.4 client jar and Java 25 for the server smoke test and
  registry regeneration

No third-party Python packages are required. Registry regeneration is
documented in `tools/generate_registry.py`.

## Guided build session

The agent is the author and operator of the recipe. You are the design owner
and the person who installs and uploads the world.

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

### Start a session

Paste this into a new agent session. It asks a few click-through questions,
then builds. You do not need to write a brief up front.

```text
Let's create a Minecraft Java 26.4 build in this repo. Read README.md first.

Do not ask me to write a brief. Use your multiple-choice question dialog
(in OpenCode, the question tool; otherwise one compact numbered list) to ask
one round:
  1. Build type: cottage, tower, inn, workshop, ruin, or you decide
  2. Scale: small (~16x16), medium (~24x24), large (32x32+), or you decide
  3. Style: medieval timber, nordic stone, desert sandstone, overgrown, or you decide
  4. Interior: furnished, loot-filled, mostly empty, or you decide
  5. Setting: flat ground, coast, hillside, forest clearing, or you decide
  6. Placement: standalone, small site, or you decide

Put your recommended option first and include a "You decide" option in every
question. Skip anything I already answered in this message. If I say
"surprise me" or "you decide", skip the questions and start.

Generate a short lowercase name from my answers, then show a one-paragraph
brief: name, footprint, floors, rooms, style, setting and placement. Ask once
to start, change an answer, or let you choose the rest. That is the last
question.

After that, build without asking anything else unless you are blocked. Make
sensible assumptions and report them. Follow AGENTS.md: put the brief in the
build docstring, use a site placement_hint if this is a site, and never
hand-edit pack/ or previews/. Do not copy dimensions or heights from bundled
builds. Run:
  python3 tools/build.py --preview
  python3 tools/audit.py <name> --strict
Fix every audit error, review the previews, run the full test suite listed in
AGENTS.md, and report files changed, dimensions, room list, audit output,
preview paths and anything you could not verify.
```

### Write a design brief first

Before writing blocks, the agent turns your answers into a short brief:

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

Keep the brief with the build: the module docstring carries the design intent,
dimensions and origin; a site's `placement_hint` carries the in-game placement
note. The generated preview is the measured report you review.

### The iteration loop

The agent owns this loop and runs the commands. You review the previews when
they are ready, then do the steps under **Your part**.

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
7. The agent runs the full test suite listed in `AGENTS.md` before committing.

### A minimal recipe

A build is one Python file in `builds/`; the name in `Builder(...)` must match
the file name. This example has one room, a door, a ceiling, a lantern, a
crafting table and a chest.

```python
"""Example room: one floor, one room, door, light, table and chest."""

from tools.builder import Builder
from tools.items import item

DEEPSLATE = "minecraft:deepslate_bricks"


def build() -> Builder:
    b = Builder("example_room", size=(11, 5, 11))
    b.floor("ground", 1)
    b.entrance((5, 1, 1))
    b.room("main room", ((1, 1, 1), (9, 3, 9)), floor="ground", target=(5, 1, 5))

    # Floor, walls and explicit interior air. Corners are inclusive.
    b.fill((0, 0, 0), (10, 0, 10), DEEPSLATE)
    b.fill((0, 1, 0), (10, 3, 0), DEEPSLATE)
    b.fill((0, 1, 10), (10, 3, 10), DEEPSLATE)
    b.fill((0, 1, 0), (0, 3, 10), DEEPSLATE)
    b.fill((10, 1, 0), (10, 3, 10), DEEPSLATE)
    b.clear((1, 1, 1), (9, 3, 9))
    b.clear((5, 1, 0), (6, 2, 0))

    b.double_door((5, 1, 0), facing="south", block="minecraft:dark_oak_door")
    b.fill((0, 4, 0), (10, 4, 10), DEEPSLATE)
    b.set((5, 3, 5), "minecraft:lantern[hanging=true,waterlogged=false]")
    b.set((2, 1, 8), "minecraft:crafting_table")
    b.container(
        (2, 1, 2),
        "minecraft:chest[facing=south]",
        contents={0: item("minecraft:bread", count=6)},
    )
    return b
```

`x` grows east, `y` grows up, `z` grows south, and `(0, 0, 0)` is the
north-west-bottom corner. Every position must stay inside the declared size.
A position you never set is left alone when placed, so terrain can show
through; `b.clear(...)` writes explicit air. Sizes are `x × y × z`.

Containers, loot tables, entities, site declarations and the rest of the
helper API are documented in the `tools/` module docstrings. Read those before
reaching for `b.entity()` or the audit's edge cases.

### Acceptance checklist

The agent reports the build, audit and test results; you confirm the
previews, installation and in-game result.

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

### Your part: install, upload, verify

The agent leaves `pack/` current and ready to install. Install it into a
world:

```bash
python3 tools/install.py
```

The installer lists worlds, checks whether the world is open, backs up the
world's existing `datapacks/` outside this repo (by default under
`~/minecraft-builds-realms-backups/`), and replaces only
`datapacks/minecraft-builds-realms`. It installs the `pack/` directory; the
generated zip in `dist/` is for sharing, not the installer input. Pass a world
number, name or path to skip the prompt:

```bash
python3 tools/install.py --list
python3 tools/install.py "My World"
python3 tools/install.py --saves /path/to/saves "My World"
python3 tools/install.py --backup-dir /path/to/backups "My World"
```

Then upload that world to your Realm. Java Realms does not let you edit a
running world's files; the pack reaches the Realm only inside the uploaded
world.

1. **Download the latest world** from the Realm: Configure -> World Backups ->
   Download Latest.
2. **Quit the world** to the title screen. Do not install while Minecraft has
   it open.
3. **Install locally** with the command above. Pick the world you just
   downloaded.
4. **Upload the world**: Configure -> select the world slot -> Reset World ->
   Upload World -> choose the world you installed into -> Done.
5. **Verify in-game.**
   - `/datapack list` should show `file/minecraft-builds-realms (world)`.
   - `/function builds:list` should list the structures and sites.
   - Place the build and check the result before relying on it.
6. **Keep the downloaded world and the installer backup** until the upload is
   verified. The Realm's own World Backups are the rollback path.

In-game, click a name in `builds:list` to insert its placement command:

```text
/place template builds:<build> ~ ~ ~
```

or click a site to insert:

```text
/execute positioned ~ ~ ~ run function builds:<site>/place
```

Stand at the north-west bottom origin before you run it. `~` is relative to
the command origin, which is your feet, one block above the block you stand
on. A build whose `y=0` is the ground surface usually needs `~ ~-1 ~`. If a
build or site origin is below the surface, use the Y anchor in its recipe
docstring, placement hint or generated report. A plain number is an absolute
world coordinate.

Only operators can run these commands. On Java Realms the owner is an operator
automatically; op friends under Configure -> Players. During a Realms
minigame, nobody has command permission, including the owner; use a normal
world slot.

### If something goes wrong

- **Unknown function, or a build is missing from the list.** Run
  `/datapack list`. If `minecraft-builds-realms` is missing, the uploaded world
  did not contain the pack. Have the agent rebuild, then install into the
  world you will upload and upload that world. `/reload` cannot pull files
  from your PC into a Realm.
- **I changed a build but the game shows the old one.** Ask the agent to
  rebuild with `tools/build.py --preview`; then run `tools/install.py` and
  upload the world again. The repo's `pack/` being current does not update a
  world that was never reinstalled.
- **The site is too high, too low or flooded.** A site origin is its
  north-west bottom corner. Read the site's `placement_hint` or generated
  report. If the origin is below the surface, use
  `/execute positioned ~ <y> ~ run function builds:<site>/place`.
- **The structure-block preview is limited.** Preview stops at 48 blocks per
  axis. The build still works with `/place template` or its site function; the
  audit warns above 48 but does not fail.
- **A dimension looks wrong.** All tool output and reports use `x × y × z`:
  width, height, depth. A footprint is width × depth.

---

This project is licensed under the **GNU General Public License v3.0 only**
(`GPL-3.0-only`). See [LICENSE](LICENSE) for the full text.
