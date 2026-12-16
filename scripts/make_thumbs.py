#!/usr/bin/env python3
"""Download preview images and generate small 480x270 JPEG thumbnails for catalog cards.
Requires Pillow (installed by the workflow). Existing thumbs are reused. Missing/failed
images are skipped; the catalog remains valid and the app falls back to the original URL.
Usage: make_thumbs.py [index.json]
"""
import concurrent.futures, io, json, os, sys, urllib.parse, urllib.request
from PIL import Image, ImageOps

index_path = sys.argv[1] if len(sys.argv) > 1 else "index.json"
UA = "Mozilla/5.0 (compatible; L4D2CatalogBot/1.0)"
os.makedirs("thumbs", exist_ok=True)

def fetch_one(entry):
    eid = str(entry.get("id") or "")
    url = entry.get("preview_url") or ""
    if not eid or not url.startswith(("http://", "https://")):
        return eid, False
    out = os.path.join("thumbs", eid + ".jpg")
    if os.path.isfile(out) and os.path.getsize(out) > 512:
        return eid, True
    try:
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "image/*"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            raw = resp.read(8 * 1024 * 1024 + 1)
        if len(raw) > 8 * 1024 * 1024:
            return eid, False
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im = ImageOps.fit(im, (480, 270), method=Image.Resampling.LANCZOS)
        tmp = out + ".tmp"
        im.save(tmp, "JPEG", quality=78, optimize=True)
        os.replace(tmp, out)
        return eid, True
    except Exception as ex:
        print("WARN thumb", eid, ex)
        return eid, False

def main():
    with open(index_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    entries = data.get("entries") or []
    ok = 0
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as ex:
        for eid, good in ex.map(fetch_one, entries):
            if good: ok += 1
    print("thumbnails ready", ok, "of", len(entries))

if __name__ == "__main__":
    main()
