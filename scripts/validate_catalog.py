#!/usr/bin/env python3
"""Schema and safety validation for index.json before signing/publishing.
Usage: validate_catalog.py index.json
Exit non-zero on structural errors; this prevents publishing malformed or oversized catalogs.
"""
import json, re, sys

MAX_ENTRIES = 2000
MAX_TEXT = 3000
URLS = ("preview_url", "source_url", "url", "file_url")
REQUIRED_TEXT = ("id", "title", "name", "author", "version", "description", "description_zh", "size_human")

def ctl(s):
    return any(ord(c) < 32 and c not in "\n\r\t" for c in s)

def check_url(v, field, eid):
    if not isinstance(v, str) or len(v) > 2048:
        raise ValueError(f"{eid}: bad {field} length/type")
    if v == "":
        return
    if not (v.startswith("https://") or v.startswith("http://")):
        raise ValueError(f"{eid}: bad {field} scheme")
    low = v.lower()
    if low.startswith("javascript:") or low.startswith("data:") or "\\" in v or any(ord(c) < 33 for c in v):
        raise ValueError(f"{eid}: unsafe {field}")

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "index.json"
    with open(path, "r", encoding="utf-8") as f:
        data = json.load(f)
    if not isinstance(data, dict) or data.get("schema") != 1 or not isinstance(data.get("entries"), list):
        raise SystemExit("invalid top-level schema")
    entries = data["entries"]
    if len(entries) > MAX_ENTRIES:
        raise SystemExit(f"too many entries: {len(entries)} > {MAX_ENTRIES}")
    seen = set()
    for i, e in enumerate(entries):
        if not isinstance(e, dict):
            raise SystemExit(f"entry {i}: not an object")
        eid = e.get("id")
        if not isinstance(eid, str) or not re.fullmatch(r"[0-9]{3,20}", eid) or eid in seen:
            raise SystemExit(f"entry {i}: invalid/duplicate id {eid!r}")
        seen.add(eid)
        for k in REQUIRED_TEXT:
            v = e.get(k, "")
            if not isinstance(v, str) or len(v) > MAX_TEXT or ctl(v):
                raise SystemExit(f"{eid}: bad text field {k}")
            if k in ("id", "title", "name") and not v:
                raise SystemExit(f"{eid}: empty {k}")
        for k in URLS:
            check_url(e.get(k, ""), k, eid)
        thumb = e.get("thumb_url", "")
        if thumb and not (thumb.startswith("thumbs/") or thumb.startswith("https://") or thumb.startswith("http://")):
            raise SystemExit(f"{eid}: bad thumb_url")
        tags = e.get("tags", [])
        if not isinstance(tags, list) or len(tags) > 20 or any((not isinstance(t, str)) or len(t) > 60 or ctl(t) for t in tags):
            raise SystemExit(f"{eid}: invalid tags")
        for k in ("subscriptions", "favorited", "time_updated", "time_created"):
            if k in e and (not isinstance(e[k], int) or isinstance(e[k], bool) or e[k] < 0):
                raise SystemExit(f"{eid}: invalid int {k}")
        if "size" in e and (not isinstance(e["size"], (int, float)) or e["size"] < -1):
            raise SystemExit(f"{eid}: invalid size")
        sha = e.get("sha256", "")
        if sha and (not isinstance(sha, str) or not re.fullmatch(r"[0-9a-fA-F]{64}", sha)):
            raise SystemExit(f"{eid}: invalid sha256")
        text = json.dumps(e, ensure_ascii=False).lower()
        if "<script" in text or "javascript:" in text:
            raise SystemExit(f"{eid}: unsafe script/javascript content")
    print("catalog schema OK:", len(entries), "entries")

if __name__ == "__main__":
    main()
