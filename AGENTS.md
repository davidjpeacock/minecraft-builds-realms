# AGENTS.md

Read `README.md` for the workflow, the agent/user split and the upload loop.
The toolkit reference is the docstrings in `tools/`; each build documents
itself in its recipe docstring and generated preview.

## Non-negotiables

- Edit `builds/`, `sites/`, `loot_tables/`, `tools/` or `README.md`.
  Do not hand-edit generated `pack/`, `previews/` or
  `tools/mc_registry_26_4.json`.
- Use the Python standard library. Do not add third-party packages.
- Do not weaken the audit to make a build pass. Fix the layout instead.
- Never commit or upload worlds, saves, backups, logs, screenshots, player data,
  UUIDs, personal paths, server or Realm addresses, credentials or secrets.
- `tools/install.py` backs up to `backups/` in this repo. That path must stay
  gitignored; the installer refuses in-repo backup paths that git does not
  ignore.
- Review the staged list before committing. The hardened `.gitignore` covers
  Python caches, generated zips, local backups, logs, worlds, screenshots,
  archives and secrets. `git add -A` is allowed, but check `git status` and
  `git diff --cached --stat`; never force-add ignored world, player, backup or
  secret data.

## Checks after a recipe change

Run from the repo root:

```bash
python3 tools/build.py --preview
python3 tools/audit.py <build> --strict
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
  tools.test_docs \
  tools.test_install
```

`tools/server_smoke.py` is an optional 26.4 integration check. It tests a
synthetic probe, not the repository's builds.

## Registry updates

`tools/mc_registry_26_4.json` is generated from the 26.4 client jar:

```bash
python3 tools/generate_registry.py --jar <client.jar> --java <java>
python3 tools/generate_registry.py --check
```

Never hand-edit it.

## Working with the user

- If the user starts without a brief, ask one short multiple-choice round with
  the question tool: build type, scale, style, interior, setting and
  standalone vs site. Put the recommended option first, include "you decide",
  skip anything already stated, and never ask the user to type a brief.
  Generate the name yourself, show a compact brief, confirm once, then build
  and run the checks without further questions unless blocked.
- For a new build, write a short design brief first: footprint and height,
  floors, rooms, routes, palette, decorations, and whether it is standalone or
  a site. Keep it with the build: put the design intent, dimensions and origin
  in the recipe docstring, and the in-game placement note in the site's
  `placement_hint`.
- Read the existing recipes in `builds/` and site declarations in `sites/` for
  patterns, not dimensions or heights to copy.
- Run the build and audit loop until it is clean. Review the generated previews
  and report what you could not verify.
- The agent cannot upload to Java Realms. The user downloads, uploads and does
  the in-game visual check.
- Update `README.md` when toolkit behavior or workflow changes. Keep build
  dimensions, room lists and placement heights in the recipe docstring, site
  hint and generated previews. Do not add a build inventory to README;
  `/function builds:list` and `previews/` are the catalog.
