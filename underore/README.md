# Underore — pocket caves for Factorio

Place a Cave Entrance, walk into it, find a marked exit tile inside, walk back out. Each entrance leads to its own private surface (16×16 dirt floor + dithered halo entry markers + drop shadow).

Targets Factorio **2.0** base — no Space Age dependency required.

## Install (manual)

1. Drop folder `underore_0.1.0/` into `%APPDATA%\Factorio\mods\` (Windows) — same path on Linux/macOS adapted accordingly.
2. Enable in game: Mods → Underore → Confirm.
3. In sandbox: `/c game.player.insert{name="cave-entrance", count=1}` to grab the entrance item.
4. Place on the ground, walk over → teleports into a pocket cave.
5. Walk into the lit area on the floor → teleports back out.

## Files

- `info.json` — manifest (Factorio 2.0).
- `data.lua` — item + entity prototypes (cave-entrance + cave-exit, both 3×3, no collision).
- `control.lua` — runtime: builds pocket surface, registers entrance↔exit binding, handles teleports.
- `graphics/icons/` — pixel-art sprites (cave-entrance/exit at 192×192 with dithered halo + drop shadow; 64×64 inventory icon).
- `locale/en/underore.cfg` — UI strings.
- `scripts/` — image preprocessing (clean_alpha → dither_halo → add_drop_shadow → NEAREST resize) + deploy.sh (rsync to Factorio mods folder).

## Changelog

See [CHANGELOG.md](CHANGELOG.md).
