# Changelog

All notable changes to **underore**. Format follows Keep-a-Changelog. Versions follow SemVer.

## [Unreleased]

## [0.2.1] — 2026-04-30

### Fixed
- Teleport spawn positions: player now lands **3 tiles west + 4.5 tiles south** of the cliff (was: 14.5 tiles south on entry, 1.5 tiles south on exit, both centered under the doorway by X). The west offset puts the player directly below the cliff *body* (the solid wall), not below the doorway opening — running north after a teleport now bumps into the wall instead of re-entering the doorway band, so the accidental double-teleport when sprinting through is gone. Cave-side spawn also no longer feels distant from the exit cliff.

## [0.2.0] — 2026-04-30

Cliff redesign. Entrance is no longer a flat hole-in-the-ground sprite — it's a chunky 3D mound that blocks the player like a vanilla cliff, with a south-facing doorway. Walk up to the doorway from the south to enter; bump into it from any other direction and you're blocked.

### Changed
- `cave-entrance` and `cave-exit` entities: 13×5 collision footprint (was 3×3, no collision). Default `simple-entity-with-owner` collision mask — blocks player, units, and adjacent building placement, similar to vanilla cliffs.
- Sprite: 832×384 HD (13 wide × 6 tall game tiles), `shift = {0, -0.5}` so the bottom edge aligns with the south edge of the collision and the mound visually rises 1 tile above the cliff body. Source images were the 1024×1024 cliff renders on desktop, processed by `scripts/build_cliff_assets.py` (threshold-based bg→alpha → bbox crop → resize → bottom-align).
- Teleport trigger: doorway band check replaces radius-around-entity. Player must be in a 3-tile-wide × 1-tile-deep band immediately south of the cliff (where the visible doorway sits) to trigger teleport. Other approaches are physically blocked by collision.
- Cave floor enlarged 16×16 → 32×32 to fit the in-cave exit cliff with breathing room.
- Cave layout: exit cliff at `(0, -8)` (north side), player spawn on entry at `(0, 10)` (south side), so the natural movement is "walk north, bump into exit doorway, leave".
- Return offset on exit: 5.0 tiles south of entrance (was 2.5) — well clear of the doorway band, no immediate re-trigger.

### Added
- `scripts/build_cliff_assets.py` — builds cliff sprites from raw desktop renders; prints `data.lua` parameters (sprite dims + shift) on completion. Supersedes the old halo/dither pipeline for the new asset style.

### Removed
- Halo + drop shadow processing for entrance/exit sprites — the new 3D-rendered source images already include their own lighting and rim shadows. The old scripts (`dither_halo*.py`, `add_drop_shadow.py`) stay in `scripts/` for any future top-down asset.

### Known issues / scope cuts (carryover from 0.1.0)
- Mining the cave-entrance entity orphans its surface in `storage.caves` (no cleanup hook).
- All caves still visually identical (same map_gen seed, fixed dirt floor).
- No ore / loot inside caves.
- Multiplayer not tested.

## [0.1.0] — 2026-04-30

First playable iteration. Built end-to-end in one session as a Factorio modding tutorial — flow from empty folder to working in-game.

### Added
- Cave Entrance item (cheat-given via `/c game.player.insert{name="cave-entrance", count=1}`).
- 3×3 simple-entity-with-owner with no collision (player walks through; trigger on tile).
- Pocket-surface generation per entrance: dedicated `underore-cave-N` surface, 16×16 dirt-3 floor surrounded by `out-of-map` walls.
- Cave Exit entity (3×3, single 192×192 sprite, no collision) spawned at (3, 0) inside each cave — teleports player back to entry-side surface.
- Map-gen sync: `force_generate_chunk_requests` blocks until biome generation completes; decoratives + entities in cave bbox cleared explicitly so dirt floor stays clean.
- Anti-loop: return position is 2.5 tiles south of entry entity, beyond detection radius.
- Force-neutral on built entrance: bitters ignore the entry pad as if it were natural terrain.

### Graphics
- Image-gen pipeline via RouterAI + nano-banana-2 (gemini-3.1-flash-image-preview).
- Background flood-fill alpha cleanup (corners → transparent, content preserved).
- Circular clip + dithered halo around pixel-art content (dots dense at edge, sparse outward).
- Halo color: edge dots sampled from pixel-art stone tones, outer dots transition to dirt brown `(110, 74, 40)` (sampled from in-game dirt-5 screenshot). Sharper transition (`t = d_norm^(1/2.5)`) so most dots are dirt-colored — only a thin band at the cave edge looks like stone.
- Sprite canvas padded 1024 → 1280 before halo step, then NEAREST resize to 320×320; entity `picture` is 320×320 with `scale = 0.5` (renders 5×5 tiles on screen). Collision and selection boxes stay 3×3. The extra ring around the collision area is the halo space — without it halo dots got clipped to a square boundary (visible as straight horizontal/vertical edges on light terrain like snow).

### Known issues / scope cuts
- All caves are visually identical (same map_gen seed) — no random shape yet.
- Cave shape is a fixed square — no random rooms.
- No ore / loot inside caves (just dirt floor).
- Mining the cave-entrance entity orphans its surface (still present in `storage.caves`, not cleaned up).
- Multiplayer not tested.
- Item icon (64×64) does not include halo / shadow — only inventory entity sprite.

### Tooling
- `scripts/clean_alpha.py` — flood-fill from corners → strip uniform background.
- `scripts/dither_halo.py` — circular clip + colored dithered halo + brightness gradient.
- `scripts/add_drop_shadow.py` — half-moon Gaussian-softened drop shadow on the right.
- `scripts/gen_icon.py`, `scripts/gen_icon_from_ref.py` — RouterAI text2image / image2image pipelines.
- `scripts/deploy.sh` — rsync the mod into Factorio mods folder, excludes intermediate artefacts.
