"""
gen_icon_from_ref.py — image-to-image вариант: берём референс-картинку
(`oleg-source.png` — pixel-art пещера, окружённая UI Factorio из прошлой
генерации) и просим nano-banana-2 пересоздать только содержимое окна
как чистую иконку без интерфейса вокруг.

Зачем отдельный скрипт: text-only `gen_icon.py` посылает только текст;
здесь добавляем image part в `messages[0].content` (OpenAI-multimodal-формат).
"""
import base64
import pathlib
import sys

import httpx
from PIL import Image

ROUTERAI_BASE = "https://routerai.ru/api/v1"
MODEL = "google/gemini-3.1-flash-image-preview"
TIMEOUT = 180

KEY_PATH = pathlib.Path.home() / "membeme/system/secrets/routerai.key"
MOD_ROOT = pathlib.Path(__file__).resolve().parent.parent
REF_PATH = MOD_ROOT / "graphics/icons/oleg-source-cropped.png"
RAW_PATH = MOD_ROOT / "graphics/icons/cave-entrance-ref-raw.png"
FINAL_PATH = MOD_ROOT / "graphics/icons/cave-entrance-ref.png"

PROMPT = (
    "Recreate this pixel-art cave entrance as a clean Factorio item icon. "
    "Keep the exact same rocky pixelated style, dark cave opening, "
    "and color palette as the reference. "
    "Output a single centered cave entrance on plain solid background, "
    "square 1:1, no border, no UI, no frame."
)


def _extract_image_url(message: dict) -> str:
    for img in message.get("images") or []:
        url = (img.get("image_url") or {}).get("url")
        if url:
            return url
    for part in message.get("content") or []:
        if isinstance(part, dict) and part.get("type") == "image_url":
            url = (part.get("image_url") or {}).get("url")
            if url:
                return url
    raise ValueError(f"no image in response: keys={list(message.keys())}")


def main() -> None:
    api_key = KEY_PATH.read_text().strip()
    ref_b64 = base64.b64encode(REF_PATH.read_bytes()).decode("ascii")
    ref_data_uri = f"data:image/png;base64,{ref_b64}"

    body = {
        "model": MODEL,
        "messages": [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": PROMPT},
                    {"type": "image_url", "image_url": {"url": ref_data_uri}},
                ],
            }
        ],
        "modalities": ["image", "text"],
        "image_config": {"aspect_ratio": "1:1"},
    }
    print(f"[gen_icon_ref] POST {ROUTERAI_BASE}/chat/completions  ref={REF_PATH.name}", flush=True)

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
            raise ValueError(f"bad response shape: {data!r}") from exc

        url = _extract_image_url(message)
        if url.startswith("data:"):
            _, _, b64 = url.partition(",")
            png_bytes = base64.b64decode(b64)
        else:
            print(f"[gen_icon_ref] fetching URL: {url[:80]}...", flush=True)
            r = client.get(url)
            r.raise_for_status()
            png_bytes = r.content

    RAW_PATH.write_bytes(png_bytes)
    print(f"[gen_icon_ref] raw saved: {RAW_PATH}  ({len(png_bytes):,} bytes)", flush=True)

    img = Image.open(RAW_PATH)
    print(f"[gen_icon_ref] raw size: {img.size}, mode: {img.mode}", flush=True)
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    img.resize((64, 64), Image.LANCZOS).save(FINAL_PATH, "PNG", optimize=True)
    print(f"[gen_icon_ref] final saved: {FINAL_PATH}", flush=True)


if __name__ == "__main__":
    try:
        main()
    except httpx.HTTPStatusError as e:
        print(f"[gen_icon_ref] HTTP {e.response.status_code}: {e.response.text[:500]}", file=sys.stderr)
        sys.exit(1)
