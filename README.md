# Minecraft Builds for Realms

A toolkit for **AI-guided creative build sessions** in **Minecraft Java
Edition 26.4** and Java Realms.

You describe the build. An AI agent writes and iterates on the Python recipe.
The toolkit validates, audits and previews it. You review the plans, install
the pack, upload the world and confirm the result in-game.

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

## How the catalogue is organised

`builds/` holds one recipe per structure, filed by its primary kind. The
relative path is the build ID, so a recipe at
`builds/buildings/dwellings/<name>.py` is placed with
`/place template builds:buildings/dwellings/<name> ~ ~ ~`.

- `builds/buildings/dwellings/` — places to live.
- `builds/buildings/fortifications/` — keeps, towers, walls, gates.
- `builds/buildings/communal/` — halls, inns, markets, shrines.
- `builds/buildings/production/` — workshops, barns, farms, mills, storage.
- `builds/infrastructure/` — docks, bridges, roads, wells.
- `builds/terrain/` — islands, outcrops, trees and landforms.
- `builds/props/` — small standalone decorations.

Builds that deliberately go together are grouped by a site in `sites/`;
they keep their own category folders so each build can be reused. Each
recipe carries a short creative `DESCRIPTION`, shown at the top of its
generated preview and in the `builds:list` hover.

## Guided build session

The agent writes and iterates on the recipe, runs the build and audit, and
generates previews. You are the design owner: review the previews, install
the pack and upload the world. The agent cannot upload to Java Realms or
judge the in-game result for you.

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

Choose the category folder from my answers and generate a short lowercase
name, then show a one-paragraph brief: name, category, footprint, floors,
rooms, style, setting and placement. Ask once to start, change an answer, or
let you choose the rest. That is the last question.

After that, build without asking anything else unless you are blocked. Make
sensible assumptions and report them. Follow AGENTS.md: put the brief in the
build docstring, set the creative DESCRIPTION constant, use a site
placement_hint if this is a site, and never hand-edit pack/ or previews/.
Do not copy dimensions or heights from bundled builds. Run:
  python3 tools/build.py --preview
  python3 tools/audit.py <category>/<name> --strict
Fix every audit error, review the previews, run the full test suite listed in
AGENTS.md, and report files changed, dimensions, room list, audit output,
preview paths and anything you could not verify.
```

### Iterating

The first pass is a starting point. Review the generated previews and ask for
changes in plain language — rooms, palette, furniture, layout. The agent edits
the recipe, rebuilds and re-audits each time, and refreshes the previews. Ask
it to explain anything the plans do not show. You install and upload only when
the previews look right.

### Your part: install, upload, verify

The agent leaves `pack/` current and ready to install. Install it into a
world:

```bash
python3 tools/install.py
```

The installer lists worlds newest first, checks whether the world is open,
backs up the world's existing `datapacks/` into `backups/` in this repo
(gitignored), and replaces only `datapacks/minecraft-builds-realms`. Backups
are named `YYYY-MM-DD-HHMMSS_<world>` and recorded in `index.jsonl` alongside
them. An in-repo backup directory is refused unless git confirms it is
ignored; `--backup-dir` may point outside the repo. Old backups are left in
place; delete them manually when you no longer need the rollback.
It installs the `pack/` directory; the generated zip in `dist/` is for
sharing, not the installer input. Pass a world number, name or path to skip
the prompt:

```bash
python3 tools/install.py --list
python3 tools/install.py --latest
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
   downloaded, or use `--latest` (newest `level.dat` mtime; opening an old
   world first can change the pick).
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
/place template builds:<category>/<name> ~ ~ ~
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
