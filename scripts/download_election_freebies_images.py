#!/usr/bin/env python3
"""Download and optimise rights-cleared editorial photographs for the Vridhi feature."""
import io
import json
import sys
import urllib.request
from pathlib import Path
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "assets" / "election-freebies-image-sources.json"
OUT = ROOT / "assets" / "election-freebies"
OUT.mkdir(parents=True, exist_ok=True)

data = json.loads(MANIFEST.read_text(encoding="utf-8"))
for item in data["assets"]:
    target = OUT / item["file"]
    if target.exists() and target.stat().st_size > 10_000:
        print(f"Already present: {target.name}")
        continue
    request = urllib.request.Request(
        item["url"],
        headers={
            "User-Agent": "Mozilla/5.0 (compatible; VridhiEditorialAssetFetcher/1.0; +https://vridhi.ink/)",
            "Accept": "image/avif,image/webp,image/apng,image/jpeg,image/png,*/*;q=0.8",
        },
    )
    with urllib.request.urlopen(request, timeout=60) as response:
        raw = response.read(30 * 1024 * 1024 + 1)
    if len(raw) > 30 * 1024 * 1024:
        raise RuntimeError(f"Image exceeds 30 MB limit: {item['file']}")
    image = Image.open(io.BytesIO(raw))
    image = ImageOps.exif_transpose(image).convert("RGB")
    image.thumbnail((1800, 1400), Image.Resampling.LANCZOS)
    image.save(target, format="JPEG", quality=84, optimize=True, progressive=True)
    if target.stat().st_size < 10_000:
        raise RuntimeError(f"Downloaded image appears invalid: {item['file']}")
    print(f"Saved {target.relative_to(ROOT)} ({target.stat().st_size} bytes)")
print("All six editorial photographs are ready.")
