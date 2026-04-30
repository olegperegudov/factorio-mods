"""
gen_icon.py — одноразовая генерация иконки cave-entrance для мода underore.

Ходит на RouterAI (`routerai.ru/api/v1`) к модели nano-banana-2
(`google/gemini-3.1-flash-image-preview`), сохраняет ответ как 1024×1024 raw,
даунскейлит до 64×64 в формат, ожидаемый Factorio item icon.

Запускается вручную после правки промпта/параметров. Ключ читается из
`~/membeme/system/secrets/routerai.key` (chmod 600) — capability
in-memory: ключ держим только в HTTP-заголовке, не в env скрипта.
"""
import base64
import pathlib
import sys

import httpx
from PIL import Image

ROUTERAI_BASE = "https://routerai.ru/api/v1"
MODEL = "google/gemini-3.1-flash-image-preview"
TIMEOUT = 180  # картиночная генерация дольше текстовой

KEY_PATH = pathlib.Path.home() / "membeme/system/secrets/routerai.key"
MOD_ROOT = pathlib.Path(__file__).resolve().parent.parent
RAW_PATH = MOD_ROOT / "graphics/icons/cave-entrance-raw.png"
FINAL_PATH = MOD_ROOT / "graphics/icons/cave-entrance.png"

# Уроки 2026-04-30 по промпту для nano-banana-2:
# 1. Длинный тех-промпт ("painted realism, weathered industrial textures, 3/4
#    tilt") модель проигнорировала — выдала ржавый люк, не пещеру.
# 2. Короткий "thumbnail photo of cave entrance for factorio" — модель
#    подсунула скриншот игры с UI, а pixel-art пещеру засунула в окно.
#    Слова "thumbnail"/"photo"/"for factorio" триггерят композицию
#    "интерфейс игры", а не "объект в стиле игры".
# 3. Решение: явно "icon", "single object", "no UI/frame/window/screenshot"
#    + сохранить "factorio style pixelated".
PROMPT = (
    "pixel art icon of a cave entrance, factorio game style, "
    "dark rocky cave opening with pixelated stone walls, "
    "single centered object on plain solid background, "
    "no UI, no inventory window, no frame, no game screenshot, "
    "no interface elements — just the cave art itself, square 1:1"
)


def _extract_image_url(message: dict) -> str:
    """Вытащить URL картинки из RouterAI-ответа.

    Two shapes are seen in the wild on Gemini-image модели:
    1) `message.images[0].image_url.url`
    2) `message.content[i].type == "image_url"` → `image_url.url`
    Падаем явно если ни одного нет — это сигнал, что либо модель отказала,
    либо API сменил шейп; молчаливый плейсхолдер тут вреднее ошибки.
    """
    for img in message.get("images") or []:
        url = (img.get("image_url") or {}).get("url")
        if url:
            return url
    for part in message.get("content") or []:
        if isinstance(part, dict) and part.get("type") == "image_url":
            url = (part.get("image_url") or {}).get("url")
            if url:
                return url
    raise ValueError(
        f"RouterAI: в ответе нет картинки. message keys: {list(message.keys())}, "
        f"полный message: {message!r}"
    )


def main() -> None:
    api_key = KEY_PATH.read_text().strip()

    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": PROMPT}],
        "modalities": ["image", "text"],
        "image_config": {"aspect_ratio": "1:1"},
    }
    print(f"[gen_icon] POST {ROUTERAI_BASE}/chat/completions  model={MODEL}", flush=True)

    with httpx.Client(timeout=TIMEOUT) as client:
        resp = client.post(
            f"{ROUTERAI_BASE}/chat/completions",
            headers={"Authorization": f"Bearer {api_key}"},
            json=body,
        )
        resp.raise_for_status()
        data = resp.json()

        try:
            message = data["choices"][0]["message"]
        except (KeyError, IndexError) as exc:
            raise ValueError(f"RouterAI: неожиданный шейп ответа: {data!r}") from exc

        url = _extract_image_url(message)
        if url.startswith("data:"):
            _, _, b64 = url.partition(",")
            png_bytes = base64.b64decode(b64)
        else:
            print(f"[gen_icon] image returned as URL, fetching: {url[:80]}...", flush=True)
            r = client.get(url)
            r.raise_for_status()
            png_bytes = r.content

    RAW_PATH.parent.mkdir(parents=True, exist_ok=True)
    RAW_PATH.write_bytes(png_bytes)
    print(f"[gen_icon] raw saved: {RAW_PATH}  ({len(png_bytes):,} bytes)", flush=True)

    # Даунскейл до 64×64 LANCZOS — рекомендованный фильтр Pillow для downsample.
    img = Image.open(RAW_PATH)
    print(f"[gen_icon] raw size: {img.size}, mode: {img.mode}", flush=True)
    if img.mode != "RGBA":
        # Factorio ожидает alpha-канал; если модель отдала RGB — конвертим
        # (фон останется непрозрачным, но это лучше чем падение на загрузке мода).
        img = img.convert("RGBA")
    img.resize((64, 64), Image.LANCZOS).save(FINAL_PATH, "PNG", optimize=True)
    print(f"[gen_icon] final saved: {FINAL_PATH}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except httpx.HTTPStatusError as e:
        print(f"[gen_icon] HTTP {e.response.status_code}: {e.response.text[:500]}", file=sys.stderr)
        sys.exit(1)
