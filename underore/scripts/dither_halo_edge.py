"""
dither_halo_edge.py — pixel-art halo, прилегающий к edge'у pixel-art content'а
(любой формы — не circle clip). Pixel-art content сохраняется ЦЕЛИКОМ.

Отличие от dither_halo.py: тот делает circle-mask (`dist <= R_inner`),
обрезая углы pixel-art. Этот — Euclidean distance transform от alpha-mask
самого pixel-art, halo расширяет силуэт content'а наружу.

Алгоритм:
  1. opaque_mask = arr[..., 3] > 128 — где есть pixel-art content.
  2. distance = distance_transform_edt(~opaque_mask) — distance до nearest
     opaque pixel для каждого transparent pixel; на opaque pixels = 0.
  3. halo_zone = (0 < distance <= halo_width) — кольцо вокруг pixel-art shape.
  4. probability = 1 - distance/halo_width в halo_zone (плотнее у edge'а).
  5. random per pixel → бинарный halo dot or transparent.
  6. Цвет dot'а: nearest opaque pixel → edge color (точечно, per dot, через
     return_indices=True от distance transform), lerp к dirt_color по distance.
  7. Финальная alpha: pixel-art content keep полный + halo dots = 255.

Pixel-art не обрезается circle'ом, halo прилегает к любой форме content'а.
"""
import sys
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt


def dither_halo_edge(input_path: str, output_path: str,
                     halo_width: int = 100,
                     dirt_color: tuple = (110, 74, 40),
                     sharpness: float = 2.5,
                     seed: int = 42) -> None:
    img = Image.open(input_path).convert("RGBA")
    arr = np.array(img)
    H, W = arr.shape[:2]

    opaque_mask = arr[..., 3] > 128

    # Distance + индексы nearest opaque pixel'а (для color sampling).
    dist, indices = distance_transform_edt(~opaque_mask, return_indices=True)
    nearest_y, nearest_x = indices[0], indices[1]

    rng  = np.random.default_rng(seed)
    rand = rng.random((H, W))

    halo_zone = (dist > 0) & (dist <= halo_width)
    prob = np.zeros_like(dist, dtype=np.float64)
    prob[halo_zone] = 1.0 - dist[halo_zone] / halo_width
    keep_halo = halo_zone & (rand < prob)

    # Финальная alpha: ВЕСЬ pixel-art content + halo dots.
    new_alpha = arr[..., 3].copy()                 # keep full content alpha
    new_alpha[keep_halo] = 255

    # Цвет halo dots: nearest opaque pixel (per dot) → lerp к dirt по distance.
    dirt_rgb  = np.array(dirt_color, dtype=np.float64)
    new_rgb   = arr[..., :3].copy()
    if keep_halo.any():
        local_edge_rgb = arr[nearest_y, nearest_x, :3].astype(np.float64)[keep_halo]
        d_norm = (dist[keep_halo] / halo_width).clip(0, 1)
        t = d_norm ** (1.0 / sharpness)
        mixed = (local_edge_rgb * (1.0 - t[:, None])
                 + dirt_rgb[None, :] * t[:, None]).clip(0, 255).astype(np.uint8)
        new_rgb[keep_halo] = mixed

    out_arr = np.dstack([new_rgb, new_alpha]).astype(np.uint8)
    Image.fromarray(out_arr, "RGBA").save(output_path, "PNG", optimize=True)

    n_content = int(opaque_mask.sum())
    n_halo    = int(keep_halo.sum())
    print(f"{input_path} → {output_path}  content={n_content} halo_dots={n_halo} "
          f"halo_width={halo_width}px")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: dither_halo_edge.py <input> <output> [halo_width=100]", file=sys.stderr)
        sys.exit(2)
    hw = int(sys.argv[3]) if len(sys.argv) > 3 else 100
    dither_halo_edge(sys.argv[1], sys.argv[2], hw)
