# Changelog

All notable changes to **underore**. Format follows Keep-a-Changelog. Versions follow SemVer.

## [Unreleased]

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
