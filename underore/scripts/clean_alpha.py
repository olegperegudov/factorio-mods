"""
clean_alpha.py — убирает однородный фон (серую рамку) у image-gen картинок,
оставляя только foreground с alpha-channel'ом.

Алгоритм: flood fill from each corner. Берём цвет угла как reference,
заливаем все connected pixels того же цвета (в пределах tolerance)
маркерной краской, потом для marker pixels ставим alpha = 0.

Connected — значит "острова" того же серого внутри pixel-art content'а
НЕ затрагиваются (они отделены границей рисунка от внешнего фона).

Вход: путь к raw image (RGB or RGBA).
Выход: PNG с alpha — фон прозрачный, content нетронут.

Использование:
    python3 clean_alpha.py <input> <output> [tolerance=40]
"""
import sys
from PIL import Image, ImageDraw

MARKER = (255, 0, 255, 255)  # magenta — точно не встречается в cave-art

def clean(input_path: str, output_path: str, tolerance: int = 40) -> None:
    img = Image.open(input_path).convert("RGBA")
    w, h = img.size

    # Marker-копия для flood fill — заливаем magenta'ой все 4 угла.
    marker = img.copy()
    for corner in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1)):
        ImageDraw.floodfill(marker, corner, MARKER, thresh=tolerance)

    # Применяем: где marker == MARKER, ставим alpha=0 в исходнике.
    src_pixels    = list(img.getdata())
    marker_pixels = list(marker.getdata())
    out_pixels = [
        (r, g, b, 0) if marker_pixels[i] == MARKER else (r, g, b, a)
        for i, (r, g, b, a) in enumerate(src_pixels)
    ]
    img.putdata(out_pixels)
    img.save(output_path, "PNG", optimize=True)
    cleared = sum(1 for p in marker_pixels if p == MARKER)
    print(f"{input_path} → {output_path}  cleared {cleared}/{w*h} px ({100*cleared/(w*h):.1f}%)")


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("usage: clean_alpha.py <input> <output> [tolerance=40]", file=sys.stderr)
        sys.exit(2)
    tol = int(sys.argv[3]) if len(sys.argv) > 3 else 40
    clean(sys.argv[1], sys.argv[2], tol)
