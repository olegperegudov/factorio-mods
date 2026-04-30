# factorio-mods

Monorepo для Factorio модов. Каждый мод — отдельная папка верхнего уровня со своими `info.json`, `data.lua`, `control.lua`, `README.md`, `CHANGELOG.md`.

Targets Factorio **2.0** base. Some mods may optionally depend on Space Age — check each mod's `info.json` `dependencies`.

## Mods

- [underore/](underore/) — pocket caves. Place a Cave Entrance, walk into it, find the marked exit area, walk back out. Each entrance generates its own private surface.

## Layout per mod

```
<mod_name>/
├── info.json           # Factorio mod manifest
├── data.lua            # data stage prototypes
├── control.lua         # runtime / events
├── locale/<lang>/*.cfg # UI strings
├── graphics/           # icons, sprites
├── README.md           # what + install + files
├── CHANGELOG.md        # keep-a-changelog format, SemVer
└── scripts/            # mod-specific helpers (image pipeline, deploy.sh, …)
```

## Workflow

- Each mod's `scripts/deploy.sh` rsyncs the mod folder into the local Factorio mods directory (`%APPDATA%\Factorio\mods\<mod_name>_<version>` on Windows / equivalent on Linux/macOS).
- Image generation utilities (`gen_icon.py`, `gen_icon_from_ref.py`) read API keys from a path **outside the repo** — keys are never committed.
- Intermediate graphics produced by the image pipeline are gitignored; only finals (the PNGs referenced from `data.lua`) are tracked.

## Authoring notes

Captured patterns/gotchas across mods are kept in private notes (not in this repo) — see project owner.
