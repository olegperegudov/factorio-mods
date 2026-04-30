"""
dither_halo.py — pixel-art "stippled" halo вокруг круглой области:
    - inside R_inner: исходный pixel-art content
    - R_inner < d <= R_outer: чёрные пиксели с вероятностью linearly fading
      от 1.0 на R_inner до 0.0 на R_outer. Решение бинарное (alpha 0 или 255),
      выбирается случайным сэмплом — это и даёт "точечный" эффект.
    - d > R_outer: полностью прозрачно.

В отличие от Gaussian blur (плавная alpha), здесь alpha двоичная — каждая
точка либо чёрная либо прозрачная. Это и есть pixel-art "ambient occlusion".

Дополнительно круглый clip: всё что за circle (incl. квадратные углы
оригинального pixel-art) обрезается до круга — отсюда уходят квадратные
edges, силуэт становится круглым.

Применяется на 1024×1024 → NEAREST до 192×192 — так halo сохраняет
pixel-art стиль (ступенчатые точки, не сглаженные).
"""
import sys
import numpy as np
from PIL import Image

def _sample_edge_color(arr: np.ndarray, dist: np.ndarray, r_inner: float, ring_thickness: float = 20) -> np.ndarray:
    """Усреднённый цвет pixel-art content'а на edge'е (узкое кольцо чуть
    внутри R_inner). Используется как base color для halo-точек, чтобы
    halo выглядел "пылью" того же камня что край пещеры, а не чёрной заливкой.
    """
    edge_ring = (dist >= r_inner - ring_thickness) & (dist <= r_inner) & (arr[..., 3] > 128)
    if not edge_ring.any():
        return np.array([60, 50, 45], dtype=np.float64)  # fallback dark stone
    rgb = arr[..., :3][edge_ring].astype(np.float64)
    return rgb.mean(axis=0)


def _auto_r_inner(arr: np.ndarray, percentile: float = 96.0) -> float:
    """Auto-detect где заканчивается pixel-art content по alpha-каналу.
    Берём `percentile`-th distance opaque пикселей от центра — даёт стабильный
    boundary даже если pixel-art имеет чуть-чуть зазубренные края (отдельные
    "камни" торчат за основной контур).
    """
    H, W = arr.shape[:2]
    cy, cx = H / 2.0, W / 2.0
    y, x = np.ogrid[:H, :W]
    d = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)
    opaque = arr[..., 3] > 128
    if not opaque.any():
        return min(H, W) * 0.4
    return float(np.percentile(d[opaque], percentile))


def dither_halo(input_path: str, output_path: str,
                r_inner_frac: float = 0.0, r_outer_frac: float = 0.0,
                halo_width_frac: float = 0.09,
                dirt_color: tuple = (110, 74, 40),
                sharpness: float = 2.5,
                seed: int = 42) -> None:
    """Colored dithered halo с auto-detect R_inner по alpha pixel-art content'а.

    Если r_inner_frac=0 → авто-определение через _auto_r_inner (96-percentile
    distance opaque пикселей). Halo прилегает прямо к content'у, без gap.

    Если r_outer_frac=0 → R_outer = R_inner + halo_width_frac * side.

    sharpness > 1 — sharper transition cave→dirt (быстрее уходим в dirt-color
    от cave-color по радиусу).
    """
    img = Image.open(input_path).convert("RGBA")
    arr = np.array(img)
    H, W = arr.shape[:2]
    cy, cx = H / 2.0, W / 2.0
    side = min(H, W)

    if r_inner_frac > 0:
        R_inner = side * r_inner_frac
    else:
        R_inner = _auto_r_inner(arr)
        print(f"[auto] R_inner detected = {R_inner:.0f} px (= {R_inner/side:.3f} of side)")

    if r_outer_frac > 0:
        R_outer = side * r_outer_frac
    else:
        R_outer = R_inner + side * halo_width_frac
        print(f"[auto] R_outer = {R_outer:.0f} px (R_inner + {halo_width_frac:.2%} of side)")

    y, x = np.ogrid[:H, :W]
    dist = np.sqrt((x - cx) ** 2 + (y - cy) ** 2)

    rng  = np.random.default_rng(seed)
    rand = rng.random((H, W))

    new_alpha = np.zeros((H, W), dtype=np.uint8)
    new_rgb   = arr[..., :3].copy()

    # Внутри R_inner — исходный content и альфа.
    inner = dist <= R_inner
    new_alpha[inner] = arr[..., 3][inner]

    # Edge color — средний цвет pixel-art content'а у границы (камни пещеры).
    edge_color = _sample_edge_color(arr, dist, R_inner)
    dirt_rgb = np.array(dirt_color, dtype=np.float64)

    # Halo ring: вероятность точки = (R_outer - dist) / (R_outer - R_inner).
    halo_zone = (dist > R_inner) & (dist <= R_outer)
    prob = np.zeros_like(dist, dtype=np.float64)
    prob[halo_zone] = (R_outer - dist[halo_zone]) / (R_outer - R_inner)

    keep_halo = halo_zone & (rand < prob)
    new_alpha[keep_halo] = 255

    # Color: lerp от edge (cave stones) к dirt color по радиусу.
    # sharpness > 1 → t = d_norm ** (1/sharpness) — early transition,
    # быстрее уходим в dirt color от cave color (sharper переход).
    if keep_halo.any():
        d = dist[keep_halo]
        d_norm = (d - R_inner) / (R_outer - R_inner)              # 0..1
        t = d_norm ** (1.0 / sharpness)                            # 0..1, скошенный
        colored = (edge_color[None, :] * (1.0 - t[:, None])
                   + dirt_rgb[None, :] * t[:, None]).clip(0, 255).astype(np.uint8)
        new_rgb[keep_halo] = colored

    out_arr = np.dstack([new_rgb, new_alpha])
    Image.fromarray(out_arr, "RGBA").save(output_path, "PNG", optimize=True)

    inside_n = int(inner.sum())
    halo_n   = int(keep_halo.sum())
    total    = H * W
    print(f"{input_path} → {output_path}  inner={inside_n} ({100*inside_n/total:.1f}%) "
          f"halo_dots={halo_n} ({100*halo_n/total:.1f}%) "
          f"R_inner={R_inner:.0f} R_outer={R_outer:.0f}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: dither_halo.py <input> <output> [r_inner=auto] [r_outer=auto]", file=sys.stderr)
        sys.exit(2)
    ri = float(sys.argv[3]) if len(sys.argv) > 3 else 0.0
    ro = float(sys.argv[4]) if len(sys.argv) > 4 else 0.0
    dither_halo(sys.argv[1], sys.argv[2], ri, ro)
