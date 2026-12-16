#!/usr/bin/env python3
"""Optional online metadata update hook for the catalog workflow.
If CATALOG_SOURCE_URL is configured (repository variable), fetch a JSON document
from it and use it as index.json when it is a valid catalog object. Otherwise
leave the checked-in index.json untouched. This keeps the workflow harmless
until a concrete public metadata source is configured.
Usage: update_catalog.py <index.json path>
"""
import json, os, sys, urllib.request
path = sys.argv[1] if len(sys.argv) > 1 else "index.json"
src = os.environ.get("CATALOG_SOURCE_URL", "").strip()
if not src:
    print("CATALOG_SOURCE_URL not set; keeping existing index.json")
    sys.exit(0)
with urllib.request.urlopen(src, timeout=30) as r:
    raw = r.read(2 * 1024 * 1024 + 1)
if len(raw) > 2 * 1024 * 1024:
    raise SystemExit("source catalog exceeds 2MB limit")
obj = json.loads(raw.decode("utf-8"))
if not isinstance(obj, dict) or not isinstance(obj.get("entries"), list):
    raise SystemExit("source catalog missing entries")
with open(path, "w", encoding="utf-8") as f:
    json.dump(obj, f, ensure_ascii=False, indent=2)
print("updated", path, "entries", len(obj["entries"]))
