"""
add_halo.py — добавляет мягкий drop-shadow / halo вокруг pixel-art спрайта,
чтобы края не торчали резким силуэтом, а растворялись в террайне.

Алгоритм: берём alpha-канал (резкий силуэт), делаем Gaussian blur с
радиусом ~6-10 px, опускаем opacity blurred-копии до ~50%. Накладываем
ПОД оригинал. Получаем: содержимое в центре чёткое, по краю растворяется.

Применяется ПОСЛЕ NEAREST-resize до целевого размера (192/64), на нём
blur не убивает pixel-art чёткость centre'а — только смягчает периметр.
"""
import sys
from PIL import Image, ImageFilter

def add_halo(input_path: str, output_path: str, blur_radius: float = 6.0, halo_opacity: float = 0.6) -> None:
    img = Image.open(input_path).convert("RGBA")
    # Берём альфу, расширяем blur'ом — это даёт soft-halo "тень" вокруг силуэта.
    alpha = img.getchannel("A")
    blurred = alpha.filter(ImageFilter.GaussianBlur(radius=blur_radius))

    # Halo-слой: чёрный с альфой = blurred * halo_opacity. Растворённая тень.
    halo_alpha = blurred.point(lambda v: int(v * halo_opacity))
    halo = Image.new("RGBA", img.size, (0, 0, 0, 0))
    halo.putalpha(halo_alpha)

    # Композит: halo снизу, оригинал сверху.
    out = Image.alpha_composite(halo, img)
    out.save(output_path, "PNG", optimize=True)
    print(f"{input_path} → {output_path}  blur={blur_radius} opacity={halo_opacity}")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: add_halo.py <input> <output> [blur=6.0] [opacity=0.6]", file=sys.stderr)
        sys.exit(2)
    blur    = float(sys.argv[3]) if len(sys.argv) > 3 else 6.0
    opacity = float(sys.argv[4]) if len(sys.argv) > 4 else 0.6
    add_halo(sys.argv[1], sys.argv[2], blur, opacity)
