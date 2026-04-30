# Underore — pocket caves for Factorio

Place a Cave Entrance cliff, walk up to the south-facing doorway to enter. Find the exit cliff inside, walk into its doorway to leave. Each entrance leads to its own private surface (32×32 dirt floor).

Targets Factorio **2.0** base — no Space Age dependency required.

## Install (manual)

1. Drop folder `underore_0.2.1/` into `%APPDATA%\Factorio\mods\` (Windows) — same path on Linux/macOS adapted accordingly. `scripts/deploy.sh` does this automatically when run from a WSL/Linux host.
2. Enable in game: Mods → Underore → Confirm.
3. In sandbox: `/c game.player.insert{name="cave-entrance", count=1}` to grab the entrance item.
4. Place on the ground. The cliff is solid — try walking around it.
5. Approach the south-facing doorway from below → teleports into a pocket cave.
6. Inside the cave, walk north up to the exit cliff doorway → teleports back out.

## Files

- `info.json` — manifest (Factorio 2.0).
- `data.lua` — item + entity prototypes (cave-entrance + cave-exit, both 13×5 cliff with default collision).
- `control.lua` — runtime: builds pocket surface, registers entrance↔exit binding, doorway-band detection, handles teleports.
- `graphics/icons/cave-{entrance,exit}-cliff.png` — 832×384 HD sprites used in the world. `cave-{entrance,exit}.png` are the 64×64 inventory icons (entrance is also the item icon).
- `locale/en/underore.cfg` — UI strings.
- `scripts/build_cliff_assets.py` — builds cliff sprites from raw desktop renders. `scripts/deploy.sh` rsyncs the mod into Factorio's mods folder.

## Changelog

See [CHANGELOG.md](CHANGELOG.md).
