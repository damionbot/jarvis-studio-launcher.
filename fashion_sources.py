"""Independent image-search adapters for JARVIS Fashion.
Pixabay is the only optional API-key provider. Commonkite remains keyless.
"""
import concurrent.futures
import json
import os
import urllib.parse
import urllib.request

TIMEOUT = 14
USER_AGENT = "JARVISFashion/5.0 (+https://github.com/damionbot/jarvis-studio-launcher)"
_CACHE = {}
KEYLESS_PROVIDERS = {"Commonkite"}
PROVIDERS = (("Commonkite", ""), ("Pixabay", "PIXABAY_API_KEY"))

def configured_providers():
    return tuple(name for name, env in PROVIDERS
                 if name in KEYLESS_PROVIDERS or os.getenv(env, "").strip())

def _json(url, headers=None):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8", "replace"))

def _url(base, params):
    return base + ("&" if "?" in base else "?") + urllib.parse.urlencode(params)

def _pixabay(query):
    key = os.getenv("PIXABAY_API_KEY", "").strip()
    if not key:
        return []
    data = _json(_url("https://pixabay.com/api/", {
        "key": key, "q": query, "image_type": "photo", "safesearch": "true",
        "per_page": 50, "orientation": "vertical"
    }))
    return [{
        "source": "Pixabay",
        "image_url": p.get("largeImageURL") or p.get("webformatURL", ""),
        "title": p.get("tags", ""), "description": p.get("tags", ""),
        "author": p.get("user", ""), "page_url": p.get("pageURL", ""),
        "width": int(p.get("imageWidth") or 0), "height": int(p.get("imageHeight") or 0),
        "mime": "image/jpeg", "license": "Pixabay Content License"
    } for p in data.get("hits", [])]

def _commonkite(query):
    data = _json(_url("https://commonkite.cybermax-tools.workers.dev/api/search", {
        "q": query[:100], "license": "any", "orientation": "portrait", "limit": 12
    }))
    return [{
        "source": "Commonkite / " + str(p.get("source") or "open image index"),
        "image_url": p.get("imageUrl") or p.get("thumbnailUrl") or "",
        "title": p.get("title") or "",
        "description": p.get("description") or p.get("attributionText") or "",
        "author": p.get("creator") or p.get("author") or "",
        "page_url": p.get("sourceUrl") or p.get("pageUrl") or "",
        "width": int(p.get("width") or 1600), "height": int(p.get("height") or 1200),
        "mime": "image/jpeg",
        "license": p.get("licenseName") or p.get("license") or "rights not reported"
    } for p in data.get("results", [])]

_ADAPTERS = (("Commonkite", _commonkite), ("Pixabay", _pixabay))

def search_stock_sources(queries):
    """Search each configured provider in parallel and return unique candidates."""
    queries = tuple(dict.fromkeys(queries))
    pending = [q for q in queries if q not in _CACHE]
    jobs = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for name, adapter in _ADAPTERS:
            if name not in configured_providers():
                continue
            provider_queries = pending[:4] if name == "Commonkite" else pending
            for query in provider_queries:
                jobs.append((name, query, pool.submit(adapter, query)))
        for name, query, future in jobs:
            try:
                batch = future.result(timeout=TIMEOUT + 3)
                for item in batch:
                    item["search_query"] = query
                _CACHE.setdefault(query, []).extend(batch)
                print(f"[fashion] {name} returned {len(batch)} results for {query}", flush=True)
            except Exception as exc:
                _CACHE.setdefault(query, [])
                print(f"[fashion] {name} unavailable for {query}: {type(exc).__name__}: {str(exc)[:120]}", flush=True)
    seen, unique = set(), []
    for query in queries:
        for item in _CACHE.get(query, []):
            url = item.get("image_url")
            if url and url not in seen:
                seen.add(url)
                unique.append(item)
    return unique
