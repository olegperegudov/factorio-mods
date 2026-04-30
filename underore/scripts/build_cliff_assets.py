"""
build_cliff_assets.py — пайплайн для cliff-варианта cave-entrance/exit (v0.2.x).

Берёт два исходника с desktop'а (1024×1024 RGB, светлый фон), прогоняет
clean_alpha (flood fill из углов → реальная альфа), кропает по bbox
foreground'а, ресайзит так чтобы ширина = 832 px (= 13 game-tile в HD),
кладёт в canvas высотой кратной 64 px (целое число tile'ов) с bottom-align —
визуальное основание cliff'а ровно в нижней границе спрайта.

Выход:
- graphics/icons/cave-entrance-cliff.png    (полноразмер, для data.lua picture)
- graphics/icons/cave-exit-cliff.png         (то же)
- graphics/icons/cave-entrance.png           (64×64 inventory icon, перегенерён)

Параметры sprite'а для data.lua печатаются в stdout: width, height, shift_y.

Использование: python3 scripts/build_cliff_assets.py
"""
from pathlib import Path
import shutil
import sys

import numpy as np
from PIL import Image, ImageDraw

REPO_ROOT = Path(__file__).resolve().parent.parent
ICONS_DIR = REPO_ROOT / "graphics" / "icons"
DESKTOP   = Path("/mnt/c/Users/olegp/OneDrive/Desktop")

TILE_PX_HD       = 64           # 1 game tile = 64 px в HD спрайтах Factorio 2.0
TARGET_TILES_W   = 13           # ширина cliff в game tiles (collision footprint)
TARGET_W_PX      = TARGET_TILES_W * TILE_PX_HD  # 832
COLLISION_TILES_H = 5           # высота collision_box в game tiles

# Background-strip — flood-fill из 4 углов с tolerance'ом достаточным
# чтоб пробить checker-pattern (две полосы серого ~228 и ~254, нужно >25
# diff между ними) и заодно поймать AA-fringe пиксели (RGB ~180-220
# в зоне сглаживания между bg и контентом).
#
# Чем хорош flood-fill vs "all-channels > N": не убивает изолированные
# светло-серые highlight'ы внутри контента (highlight'ы на скалах могут
# быть нейтрально-серыми — threshold-based detection их съедает,
# flood-fill оставляет, так как они отрезаны от corner-bg тёмными скалами).
BG_FLOOD_TOLERANCE = 120    # 80 не пробивает у cave-exit (там checker
                            # ярче — 222 vs 252, шире разлёт), 120 ловит обе
                            # картинки и не цепляет content (изолирован от
                            # corners тёмной кромкой mound'а)
# Marker — заведомо отсутствующий цвет в исходниках для пометки bg-пикселей.
BG_MARKER = (255, 0, 255, 255)
# Сколько пикселей слепо расширить bg_mask после flood-fill. Минимально,
# чтоб не съесть мелкие debris-блобы — основная работа ляжет на guided
# dilation ниже.
EDGE_ERODE_PX = 1
# Параметры guided dilation: расширяем bg-маску ИТЕРАТИВНО, но только
# через пиксели, которые "достаточно яркие и серые" — это и есть AA-fringe
# вокруг контента. Любой bright+grey пиксель, граничащий с уже-помеченным
# bg, помечается тоже. Распространяется по AA-rim'у вокруг каждого debris-
# блоба отдельно. ВАЖНО: интерьерные bright-grey пиксели (тени внутри cliff'а)
# изолированы от bg тёмным content'ом, так что не цепляются.
HALO_BRIGHT_MIN = 100   # max(RGB) > этого — кандидат на halo
HALO_SAT_MAX    = 30    # max-min(RGB) < этого — пиксель серый, не цветной
HALO_DILATE_ITERS = 8   # сколько итераций — до сходимости в практике 4-6


def process(name: str, raw_filename: str) -> dict:
    """name — 'cave-entrance' / 'cave-exit'. Возвращает метаданные для data.lua."""
    raw_src = DESKTOP / raw_filename
    if not raw_src.exists():
        raise FileNotFoundError(f"missing source: {raw_src}")

    raw_dst   = ICONS_DIR / f"{name}-cliff-raw.png"
    clean_dst = ICONS_DIR / f"{name}-cliff-clean.png"
    final_dst = ICONS_DIR / f"{name}-cliff.png"
    icon_dst  = ICONS_DIR / f"{name}.png"  # 64×64 inventory icon

    shutil.copyfile(raw_src, raw_dst)

    src = Image.open(raw_dst).convert("RGBA")
    w, h = src.size
    # Step 1. Flood-fill BG_MARKER из всех 4 углов: tolerance'а 120 хватает
    # пробить checker-pattern (две полосы серого ~222 и ~252) и захватить
    # большую часть AA-fringe пикселей вокруг контента и debris-блобов.
    marker = src.copy()
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        ImageDraw.floodfill(marker, corner, BG_MARKER, thresh=BG_FLOOD_TOLERANCE)
    marker_arr = np.array(marker)
    bg_mask = (marker_arr == BG_MARKER).all(axis=2)

    # Step 2a. Слепое расширение bg_mask на EDGE_ERODE_PX пикселей —
    # дешёвый sanity-расширение чтоб поймать самые яркие AA-пиксели. Реализация:
    # повторный binary dilation через np.roll OR.
    for _ in range(EDGE_ERODE_PX):
        bg_mask = (bg_mask
                   | np.roll(bg_mask, 1, axis=0) | np.roll(bg_mask, -1, axis=0)
                   | np.roll(bg_mask, 1, axis=1) | np.roll(bg_mask, -1, axis=1))

    # Step 2b. Guided dilation: расширяем bg_mask только через пиксели,
    # которые яркие И ненасыщенные ("серый halo"). Это съедает AA-rim
    # вокруг каждого debris-блоба до тех пор пока есть подходящие
    # пиксели — тогда останавливаемся. Изолированные интерьерные
    # bright-grey пиксели не затрагиваются (не граничат с bg-маской
    # через bright-grey соседей).
    src_arr = np.array(src).astype(np.int16)
    rgb_int = src_arr[:, :, :3]
    brightness = rgb_int.max(axis=2)
    sat        = rgb_int.max(axis=2) - rgb_int.min(axis=2)
    halo_candidate = (brightness > HALO_BRIGHT_MIN) & (sat < HALO_SAT_MAX)
    for _ in range(HALO_DILATE_ITERS):
        dilated = (bg_mask
                   | np.roll(bg_mask, 1, axis=0) | np.roll(bg_mask, -1, axis=0)
                   | np.roll(bg_mask, 1, axis=1) | np.roll(bg_mask, -1, axis=1))
        new_bg = dilated & halo_candidate & ~bg_mask
        if not new_bg.any():
            break
        bg_mask |= new_bg

    # Step 3. Применяем mask: alpha=0 и RGB=0 на bg-пикселях.
    arr = np.array(src)
    arr[bg_mask, 3]  = 0
    # Critical: обнуляем RGB прозрачных пикселей. Иначе LANCZOS resize ниже
    # натянет их яркие значения (~254) на полу-прозрачные edge-пиксели —
    # это и был бледный halo. Чёрный безопасен: cliff content тёмный, edge
    # AA blend'ится с тёмным и выглядит как естественная граница mound'а.
    arr[bg_mask, :3] = 0
    img = Image.fromarray(arr, mode="RGBA")
    img.save(clean_dst, "PNG", optimize=True)
    print(f"{raw_dst.name} → {clean_dst.name}  bg→alpha=0: "
          f"{bg_mask.sum()}/{bg_mask.size} px ({100*bg_mask.sum()/bg_mask.size:.1f}%) "
          f"(after {EDGE_ERODE_PX}px edge erode)")

    bbox = img.getbbox()
    if bbox is None:
        raise RuntimeError(f"{name}: empty after clean_alpha (everything became transparent)")
    cropped = img.crop(bbox)
    cw, ch = cropped.size

    # Масштабируем под TARGET_W_PX по ширине, сохраняя пропорции.
    scale = TARGET_W_PX / cw
    new_w = TARGET_W_PX
    new_h = max(1, round(ch * scale))
    scaled = cropped.resize((new_w, new_h), Image.LANCZOS)

    # Поднимаем высоту до кратной TILE_PX_HD (целое число tile'ов).
    canvas_tiles_h = max(1, -(-new_h // TILE_PX_HD))   # ceil
    canvas_h = canvas_tiles_h * TILE_PX_HD
    canvas = Image.new("RGBA", (TARGET_W_PX, canvas_h), (0, 0, 0, 0))
    # bottom-align: визуальное дно cliff'а у нижней кромки canvas'а.
    canvas.paste(scaled, (0, canvas_h - new_h), scaled)
    canvas.save(final_dst, "PNG", optimize=True)

    # 64×64 inventory icon — берём масштабированный crop'нутый foreground
    # без bottom-align padding (для inventory не нужно). Square crop по
    # большей стороне, чтобы entrance/exit смотрелись как иконка.
    side = max(cropped.size)
    icon_canvas = Image.new("RGBA", (side, side), (0, 0, 0, 0))
    icon_canvas.paste(cropped, ((side - cropped.size[0]) // 2,
                                (side - cropped.size[1]) // 2), cropped)
    icon = icon_canvas.resize((64, 64), Image.LANCZOS)
    icon.save(icon_dst, "PNG", optimize=True)

    # Параметры для data.lua:
    # collision_box центрирован в (0,0), 13×5: y-границы [-2.5, +2.5].
    # Sprite высотой canvas_tiles_h tile'ов, рисуем так чтобы низ sprite'а
    # совпадал с южной кромкой collision'а (+2.5).
    # Sprite center.y по умолчанию = entity.y. shift.y = (sprite center в game-tiles
    # относительно entity.y) = +2.5 - canvas_tiles_h / 2.
    shift_y = 2.5 - canvas_tiles_h / 2.0

    return {
        "name": name,
        "final_path": str(final_dst.relative_to(REPO_ROOT)),
        "sprite_w_px": TARGET_W_PX,
        "sprite_h_px": canvas_h,
        "sprite_w_tiles": TARGET_TILES_W,
        "sprite_h_tiles": canvas_tiles_h,
        "shift_y_tiles": shift_y,
    }


def main() -> None:
    results = [
        process("cave-entrance", "cave_entrance.png"),
        process("cave-exit",     "cave_exit.png"),
    ]
    print()
    print("=" * 70)
    print("data.lua sprite parameters (use these in picture = {...}):")
    print("=" * 70)
    for r in results:
        print(f"  {r['name']}:")
        print(f"    filename = '__underore__/{r['final_path']}'")
        print(f"    width    = {r['sprite_w_px']}    -- {r['sprite_w_tiles']} tiles HD")
        print(f"    height   = {r['sprite_h_px']}    -- {r['sprite_h_tiles']} tiles HD")
        print(f"    scale    = 0.5  -- HD asset → game scale")
        print(f"    shift    = {{ 0, {r['shift_y_tiles']:+.2f} }}  "
              f"-- bottom edge of sprite at south edge of collision (+2.5)")
        print()
    print(f"  collision_box   = {{{{-{TARGET_TILES_W/2}, -{COLLISION_TILES_H/2}}}, "
          f"{{{TARGET_TILES_W/2}, {COLLISION_TILES_H/2}}}}}")


if __name__ == "__main__":
    main()
