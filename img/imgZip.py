import os
import io
import re
import base64
from PIL import Image


def imgZip(src, target_kb=100, step=10, compress_gif=False):
    """压缩图片到 target_kb 以内，返回 base64 字符串。

    参数:
        src: 图片路径，或路径列表（批量）
        target_kb: 目标大小，默认 100 KB
        step: 每次质量递减步长，默认 10
        compress_gif: 是否压缩 GIF，默认 False

    返回:
        单张路径 -> base64 字符串
        路径列表 -> base64 字符串列表
    """
    if isinstance(src, (list, tuple)):
        return [imgZip(s, target_kb, step, compress_gif) for s in src]

    img = Image.open(src)
    if img.format == "GIF":
        if not compress_gif:
            with open(src, "rb") as f:
                data = f.read()
            return "data:image/gif;base64," + base64.b64encode(data).decode("utf-8")
        return _zip_gif(img, target_kb)

    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    target_bytes = target_kb * 1024
    quality = 95
    ratio = 1.0

    while True:
        buffer = io.BytesIO()
        size = img.size
        if ratio < 1.0:
            img_resized = img.resize(
                (int(size[0] * ratio), int(size[1] * ratio)), Image.LANCZOS
            )
        else:
            img_resized = img

        img_resized.save(buffer, format="JPEG", quality=quality, optimize=True)
        data = buffer.getvalue()

        if len(data) <= target_bytes or (quality <= 10 and ratio <= 0.1):
            break

        if quality > 20:
            quality -= step
        else:
            ratio -= 0.1
            if ratio < 0.1:
                ratio = 0.1

    print(f"Compressed size: {len(data)/1024:.2f} KB")
    return "data:image/jpeg;base64," + base64.b64encode(data).decode("utf-8")


def _zip_gif(img: Image.Image, target_kb: int) -> str:
    target_bytes = target_kb * 1024
    ratio = 1.0

    while True:
        buffer = io.BytesIO()
        size = img.size
        if ratio < 1.0:
            img_resized = img.resize(
                (int(size[0] * ratio), int(size[1] * ratio)), Image.LANCZOS
            )
        else:
            img_resized = img.copy()

        if img_resized.mode not in ("P", "L"):
            img_resized = img_resized.quantize(colors=256)

        img_resized.save(buffer, format="GIF", optimize=True)
        data = buffer.getvalue()

        if len(data) <= target_bytes or ratio <= 0.1:
            break

        ratio -= 0.1
        if ratio < 0.1:
            ratio = 0.1

    print(f"Compressed size: {len(data)/1024:.2f} KB")
    return "data:image/gif;base64," + base64.b64encode(data).decode("utf-8")


# ---------- FastAPI ----------
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from typing import List
import httpx

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class ZipRequest(BaseModel):
    paths: List[str]
    target_kb: int = 100
    compress_gif: bool = False


class UrlRequest(BaseModel):
    urls: List[str]
    target_kb: int = 100
    compress_gif: bool = False


def _zip_buffer(img: Image.Image, target_kb: int) -> str:
    if img.mode in ("RGBA", "P"):
        img = img.convert("RGB")

    target_bytes = target_kb * 1024
    quality = 95
    ratio = 1.0

    while True:
        buffer = io.BytesIO()
        size = img.size
        if ratio < 1.0:
            img_resized = img.resize(
                (int(size[0] * ratio), int(size[1] * ratio)), Image.LANCZOS
            )
        else:
            img_resized = img

        img_resized.save(buffer, format="JPEG", quality=quality, optimize=True)
        data = buffer.getvalue()

        if len(data) <= target_bytes or (quality <= 10 and ratio <= 0.1):
            break

        if quality > 20:
            quality -= 10
        else:
            ratio -= 0.1
            if ratio < 0.1:
                ratio = 0.1

    print(f"Compressed size: {len(data)/1024:.2f} KB")
    return "data:image/jpeg;base64," + base64.b64encode(data).decode("utf-8")


@app.post("/zip")
def zip_local(req: ZipRequest):
    return {"results": imgZip(req.paths, req.target_kb, compress_gif=req.compress_gif)}


@app.post("/zip_url")
async def zip_url(req: UrlRequest):
    results = []
    async with httpx.AsyncClient(trust_env=False, timeout=30.0) as client:
        for url in req.urls:
            try:
                resp = await client.get(url)
                resp.raise_for_status()
            except httpx.RequestError as exc:
                results.append({"url": url, "error": f"Request failed: {exc}"})
                continue
            except httpx.HTTPStatusError as exc:
                results.append({"url": url, "error": f"HTTP error: {exc.response.status_code}"})
                continue
            content_type = resp.headers.get("content-type", "")
            if not content_type.startswith("image/"):
                results.append({"url": url, "error": f"Not an image, content-type: {content_type}"})
                continue
            if content_type.startswith("image/svg+xml"):
                svg = re.sub(r">\s+<", "><", resp.text)
                results.append(svg.strip())
                continue
            try:
                img = Image.open(io.BytesIO(resp.content))
            except Exception:
                results.append({"url": url, "error": "Cannot identify image file"})
                continue
            print(img.format)
            if img.format == "GIF":
                print(url)
                results.append(url)
            else:
                results.append(_zip_buffer(img, req.target_kb))
    # print(results)
    return {"results": results}

# uvicorn imgZip:app --reload