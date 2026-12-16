#!/usr/bin/env python3
"""Automatic catalog sync from the public L4D2 workshop metadata API.

Default source: https://zhrradiant.com/wp-json/l4d2-workshop/v1
The source exposes L4D2 Workshop query/detail JSON without a private API key.
This script discovers trending/recent/top-rated/most-subscribed items, enriches
new items with detail records (description, author, tags, preview, file link),
keeps existing entries as cache, and writes signed-ready index.json.
If the source is unreachable it keeps the previous index.json so the workflow
never publishes an empty/broken catalog.
"""
import datetime, html, json, os, re, sys, time, urllib.parse, urllib.request

API_BASE = os.environ.get("CATALOG_API_BASE", "https://zhrradiant.com/wp-json/l4d2-workshop/v1").rstrip("/")
PER_QUERY = int(os.environ.get("CATALOG_PER_QUERY", "48"))
MAX_NEW = int(os.environ.get("CATALOG_MAX_NEW_ITEMS", "64"))
QUERY_PAGES = int(os.environ.get("CATALOG_QUERY_PAGES", "2"))
MAX_ENTRIES = int(os.environ.get("CATALOG_MAX_ENTRIES", "2000"))
INDEX = sys.argv[1] if len(sys.argv) > 1 else "index.json"
UA = "Mozilla/5.0 (compatible; L4D2CatalogBot/1.0; +https://github.com/a3080499571-cell/l4d2-workshop-catalog)"

def fetch_json(url, timeout=25):
    last = None
    for i in range(3):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return json.loads(resp.read().decode("utf-8", "replace"))
        except Exception as e:
            last = e
            time.sleep(1 + i)
    raise RuntimeError(f"fetch failed: {url}: {last}")

def clean_text(s):
    if not isinstance(s, str):
        return ""
    s = s.replace("\r\n", "\n").replace("\r", "\n")
    s = re.sub(r"\[/?[a-zA-Z0-9_=*#;\"' /.-]+\]", "", s)
    s = re.sub(r"<br\s*/?>", "\n", s, flags=re.I)
    s = re.sub(r"<[^>]+>", "", s)
    s = html.unescape(s)
    s = re.sub(r"\n{3,}", "\n\n", s).strip()
    return s[:2000]

def clean_preview(url):
    if not isinstance(url, str) or not url:
        return ""
    try:
        u = urllib.parse.urlparse(url)
        qs = urllib.parse.parse_qs(u.query)
        if "url" in qs and qs["url"]:
            url = urllib.parse.unquote(qs["url"][0])
    except Exception:
        pass
    return url if url.startswith(("https://", "http://")) else ""

def translate_text(text, max_len=800):
    text = (text or "").strip()
    if not text:
        return ""
    if len(text) > max_len:
        text = text[:max_len]
    if not re.search(r"[A-Za-z]", text):
        return text
    params = urllib.parse.urlencode({"client": "gtx", "sl": "auto", "tl": "zh-CN", "dt": "t", "q": text})
    url = "https://translate.googleapis.com/translate_a/single?" + params
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=20) as resp:
        data = json.loads(resp.read().decode("utf-8", "replace"))
    parts = []
    for seg in data[0]:
        if isinstance(seg, list) and seg and isinstance(seg[0], str):
            parts.append(seg[0])
    return "".join(parts).strip()

def tag_names(raw):
    out = []
    if isinstance(raw, list):
        for t in raw:
            if isinstance(t, dict):
                v = t.get("display_name") or t.get("tag") or ""
            else:
                v = str(t)
            if v and v not in out:
                out.append(v)
    return out[:20]

def base_entry(query_item):
    q = query_item or {}
    qid = str(q.get("id") or "")
    if not qid:
        return None
    return {
        "id": qid,
        "title": clean_text(q.get("title")) or qid,
        "name": clean_text(q.get("title")) or qid,
        "version": "",
        "author": clean_text(q.get("creator_name") or q.get("author_name") or ""),
        "creator": str(q.get("creator") or ""),
        "preview_url": clean_preview(q.get("preview") or ""),
        "source_url": "https://steamcommunity.com/sharedfiles/filedetails/?id=" + qid,
        "subscriptions": int(q.get("subscriptions") or 0),
        "favorited": int(q.get("favorited") or 0),
        "tags": tag_names(q.get("tags")),
        "time_updated": int(q.get("time_updated") or 0),
        "updated_at": datetime.datetime.fromtimestamp(int(q.get("time_updated") or 0), datetime.timezone.utc).isoformat() if q.get("time_updated") else "",
    }

def detail_entry(detail, base):
    e = dict(base)
    if not isinstance(detail, dict) or detail.get("is_unavailable"):
        return e
    e["title"] = clean_text(detail.get("title")) or e.get("title") or e["id"]
    e["name"] = e["title"]
    e["author"] = clean_text(detail.get("author_name") or detail.get("creator_name") or e.get("author") or "")
    e["creator"] = str(detail.get("creator") or e.get("creator") or "")
    e["preview_url"] = clean_preview(detail.get("preview") or ((detail.get("previews") or [None])[0] if isinstance(detail.get("previews"), list) else "") or e.get("preview_url") or "")
    e["description"] = clean_text(detail.get("description") or "")
    e["tags"] = tag_names(detail.get("tags")) or e.get("tags", [])
    e["source_url"] = detail.get("steam_url") or e.get("source_url") or ("https://steamcommunity.com/sharedfiles/filedetails/?id=" + e["id"])
    e["file_url"] = detail.get("file_url") or ""
    e["url"] = e["file_url"]
    e["size"] = -1  # exact byte size is not exposed consistently by metadata source
    e["size_human"] = detail.get("file_size_human") or ""
    e["sha256"] = ""  # unknown until the actual VPK is downloaded and hashed
    e["subscriptions"] = int(detail.get("subscriptions") or e.get("subscriptions") or 0)
    e["favorited"] = int(detail.get("favorited") or e.get("favorited") or 0)
    e["score"] = detail.get("score")
    e["votes_up"] = detail.get("votes_up")
    e["votes_down"] = detail.get("votes_down")
    for k in ("time_created", "time_updated"):
        if detail.get(k): e[k] = int(detail[k])
    if e.get("time_updated"):
        e["updated_at"] = datetime.datetime.fromtimestamp(int(e["time_updated"]), datetime.timezone.utc).isoformat()
    return e

def main():
    path = INDEX
    try:
        with open(path, "r", encoding="utf-8") as f:
            old = json.load(f)
        if not isinstance(old, dict): old = {}
    except Exception:
        old = {}
    old_entries = [e for e in (old.get("entries") or []) if isinstance(e, dict) and e.get("id")]
    old_by_id = {str(e.get("id")): e for e in old_entries}

    queries = [
        ("trend", {"days": "7"}),
        ("mostrecent", {}),
        ("toprated", {}),
        ("totaluniquesubscribers", {}),
    ]
    order, basics = [], {}
    failures = 0
    source_total = 0
    for sort, extra in queries:
        for page_no in range(1, QUERY_PAGES + 1):
            params = {"page": str(page_no), "num": str(PER_QUERY), "sort": sort}
            params.update(extra)
            url = API_BASE + "/query?" + urllib.parse.urlencode(params)
            try:
                data = fetch_json(url)
            except Exception as e:
                failures += 1
                print("WARN query", sort, "page", page_no, e)
                break
            try:
                tval = int(data.get("total") or 0)
                if tval > source_total:
                    source_total = tval
            except Exception:
                pass
            items = data.get("items") or []
            if not items:
                break
            for q in items:
                qid = str(q.get("id") or "")
                if not qid or qid in basics:
                    continue
                b = base_entry(q)
                if b:
                    basics[qid] = b
                    order.append(qid)
            if len(items) < PER_QUERY:
                break
    if not basics and failures:
        print("WARN all queries failed; keeping existing index.json")
        return

    new_count = 0
    entries = []
    seen = set()
    for qid in order:
        prev = old_by_id.get(qid)
        if prev:
            e = dict(prev)
            b = basics[qid]
            for k in ("title", "name", "author", "creator", "preview_url", "subscriptions", "favorited", "tags", "time_updated", "updated_at", "source_url"):
                if b.get(k): e[k] = b[k]
            if e.get("title") and not e.get("name"): e["name"] = e["title"]
            entries.append(e); seen.add(qid)
            continue
        if new_count >= MAX_NEW:
            continue
        try:
            detail = fetch_json(API_BASE + "/detail?" + urllib.parse.urlencode({"id": qid}))
        except Exception as e:
            print("WARN detail", qid, e)
            continue
        e = detail_entry(detail, basics[qid])
        entries.append(e); seen.add(qid); new_count += 1
        print("new", qid, e.get("title", "")[:60])
        time.sleep(0.12)

    # Keep previously cached entries not in this query window.
    for e in old_entries:
        qid = str(e.get("id"))
        if qid not in seen:
            entries.append(e); seen.add(qid)
    entries = entries[:MAX_ENTRIES]
    for e in entries:
        e["thumb_url"] = ("thumbs/" + str(e.get("id")) + ".jpg") if e.get("preview_url") else ""
    # Cache Chinese translations in the manifest; transliteration failures are non-fatal.
    max_tr = int(os.environ.get("CATALOG_MAX_TRANSLATIONS", "80"))
    tr_calls = 0
    for e in entries:
        if tr_calls >= max_tr:
            break
        if e.get("title") and not e.get("title_zh"):
            try:
                e["title_zh"] = translate_text(e["title"], 180)
                tr_calls += 1
                time.sleep(0.08)
            except Exception as ex:
                print("WARN translate title", e.get("id"), ex)
        if tr_calls >= max_tr:
            break
        if e.get("description") and not e.get("description_zh"):
            try:
                e["description_zh"] = translate_text(e["description"], 900)
                tr_calls += 1
                time.sleep(0.08)
            except Exception as ex:
                print("WARN translate description", e.get("id"), ex)
    print("translation calls", tr_calls)
    if source_total <= 0:
        try: source_total = int(old.get("source_total") or 0)
        except Exception: source_total = 0
    out = {
        "schema": 1,
        "version": int(old.get("version") or 0) + 1,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat(),
        "source": API_BASE,
        "source_total": source_total,
        "indexed_count": len(entries),
        "entries": entries,
    }
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    print("wrote", path, "entries", len(entries), "new", new_count, "query_failures", failures)

if __name__ == "__main__":
    main()
