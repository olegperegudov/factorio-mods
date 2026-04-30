"""
add_drop_shadow.py — добавляет half-moon drop shadow справа от объекта.

Имитирует canonical Factorio building shadow (свет сверху-слева → тень
расходится вправо-вниз). Сделана как elliptical чёрный shape со смягчёнными
краями (Gaussian blur по альфе), смещённый правее центра, накладывается
ПОД основное содержимое.

Применяется ПОСЛЕ dither_halo на 1024 raw, перед NEAREST-resize до 192.
"""
import sys
import numpy as np
from PIL import Image, ImageDraw, ImageFilter


def add_drop_shadow(input_path: str, output_path: str,
                    offset_x_frac: float = 0.18,
                    offset_y_frac: float = 0.05,
                    radius_x_frac: float = 0.45,
                    radius_y_frac: float = 0.30,
                    blur_frac:     float = 0.06,
                    opacity:       float = 0.55) -> None:
    img = Image.open(input_path).convert("RGBA")
    W, H = img.size
    side = min(W, H)

    # Чёрный эллипс на отдельном слое.
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    cx = W / 2 + side * offset_x_frac
    cy = H / 2 + side * offset_y_frac
    rx = side * radius_x_frac
    ry = side * radius_y_frac
    sd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=(0, 0, 0, int(255 * opacity)))

    # Размытие альфы → soft edges.
    alpha = shadow.getchannel("A").filter(ImageFilter.GaussianBlur(radius=side * blur_frac))
    shadow.putalpha(alpha)

    # Половинка справа: маска покрывает только x > center, чтобы тень не
    # лезла под левый бок объекта (свет с упирающего верх-лево).
    half_mask = np.zeros((H, W), dtype=np.uint8)
    half_mask[:, W // 2:] = 255
    # smooth transition по mask границе
    half_img = Image.fromarray(half_mask, "L").filter(ImageFilter.GaussianBlur(radius=side * 0.03))
    shadow_arr = np.array(shadow)
    shadow_arr[..., 3] = (shadow_arr[..., 3].astype(np.float64) * np.array(half_img).astype(np.float64) / 255.0).astype(np.uint8)
    shadow = Image.fromarray(shadow_arr, "RGBA")

    # Композит: shadow снизу, original сверху.
    out = Image.alpha_composite(shadow, img)
    out.save(output_path, "PNG", optimize=True)
    print(f"{input_path} → {output_path}  shadow_offset=({offset_x_frac},{offset_y_frac}) "
          f"radius=({radius_x_frac},{radius_y_frac}) opacity={opacity}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: add_drop_shadow.py <input> <output>", file=sys.stderr)
        sys.exit(2)
    add_drop_shadow(sys.argv[1], sys.argv[2])
