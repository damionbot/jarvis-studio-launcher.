"""Independent stock-photo API adapters for JARVIS Fashion.

Each adapter is isolated: a provider outage or rate limit cannot block peers.
Credentials are optional environment variables; never log key values.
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
PROVIDERS = (
    ("Commonkite", ""),
    ("Flickr", "FLICKR_API_KEY"),
    ("Pixabay", "PIXABAY_API_KEY"),
    ("Unsplash", "UNSPLASH_ACCESS_KEY"),
    ("Pexels", "PEXELS_API_KEY"),
)

def configured_providers():
    return tuple(name for name, env in PROVIDERS if name in KEYLESS_PROVIDERS or os.getenv(env, "").strip())

def _json(url, headers=None):
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
        return json.loads(response.read().decode("utf-8", "replace"))

def _url(base, params):
    return base + ("&" if "?" in base else "?") + urllib.parse.urlencode(params)

def _flickr(query):
    key = os.getenv("FLICKR_API_KEY", "").strip()
    if not key: return []
    data = _json(_url("https://www.flickr.com/services/rest/", {
        "method":"flickr.photos.search", "api_key":key, "text":query,
        "format":"json", "nojsoncallback":1, "per_page":40, "page":1,
        "content_type":1, "media":"photos", "sort":"relevance",
        "extras":"description,tags,license,url_o,url_l,url_c,owner_name"
    }))
    out=[]
    for p in (data.get("photos") or {}).get("photo",[]):
        image=p.get("url_o") or p.get("url_l") or p.get("url_c")
        if not image: continue
        desc=p.get("description") or {}
        out.append({"source":"Flickr","image_url":image,"title":p.get("title",""),
          "description":(desc.get("_content","") if isinstance(desc,dict) else str(desc))+" "+str(p.get("tags","")),
          "author":p.get("ownername",""),"page_url":f"https://www.flickr.com/photos/{p.get('owner','')}/{p.get('id','')}",
          "width":int(p.get("width_o") or p.get("width_l") or p.get("width_c") or 1600),
          "height":int(p.get("height_o") or p.get("height_l") or p.get("height_c") or 1200),
          "mime":"image/jpeg","license":str(p.get("license","unknown"))})
    return out

def _pixabay(query):
    key=os.getenv("PIXABAY_API_KEY","").strip()
    if not key: return []
    data=_json(_url("https://pixabay.com/api/",{"key":key,"q":query,"image_type":"photo","safesearch":"true","per_page":50,"orientation":"vertical"}))
    return [{"source":"Pixabay","image_url":p.get("largeImageURL") or p.get("webformatURL",""),
      "title":p.get("tags",""),"description":p.get("tags",""),"author":p.get("user",""),
      "page_url":p.get("pageURL",""),"width":int(p.get("imageWidth") or 0),
      "height":int(p.get("imageHeight") or 0),"mime":"image/jpeg",
      "license":"Pixabay Content License"} for p in data.get("hits",[])]

def _unsplash(query):
    key=os.getenv("UNSPLASH_ACCESS_KEY","").strip()
    if not key: return []
    data=_json(_url("https://api.unsplash.com/search/photos",{"query":query,"per_page":30,"orientation":"portrait"}),
      {"Authorization":"Client-ID "+key})
    out=[]
    for p in data.get("results",[]):
        user=p.get("user") or {}
        download_location=(p.get("links") or {}).get("download_location")
        if download_location:
            try: _json(download_location, {"Authorization":"Client-ID "+key})
            except Exception as exc: print(f"[fashion] Unsplash download tracking failed: {type(exc).__name__}",flush=True)
        out.append({"source":"Unsplash","image_url":(p.get("urls") or {}).get("regular",""),
          "title":p.get("alt_description") or p.get("description") or "",
          "description":p.get("description") or p.get("alt_description") or "",
          "author":user.get("name",""),"page_url":(p.get("links") or {}).get("html",""),
          "width":int(p.get("width") or 0),"height":int(p.get("height") or 0),
          "mime":"image/jpeg","license":"Unsplash License"})
    return out

def _pexels(query):
    key=os.getenv("PEXELS_API_KEY","").strip()
    if not key: return []
    data=_json(_url("https://api.pexels.com/v1/search",{"query":query,"per_page":40,"orientation":"portrait"}),
      {"Authorization":key})
    out=[]
    for p in data.get("photos",[]):
        src=p.get("src") or {}
        out.append({"source":"Pexels","image_url":src.get("large2x") or src.get("large") or "",
          "title":p.get("alt") or "","description":p.get("alt") or "",
          "author":p.get("photographer",""),"page_url":p.get("url",""),
          "width":int(p.get("width") or 0),"height":int(p.get("height") or 0),
          "mime":"image/jpeg","license":"Pexels License"})
    return out


def _commonkite(query):
    data=_json(_url("https://commonkite.cybermax-tools.workers.dev/api/search",
      {"q":query[:100],"license":"any","orientation":"portrait","limit":12}))
    out=[]
    for p in data.get("results",[]):
        out.append({"source":"Commonkite / "+str(p.get("source") or "open image index"),
          "image_url":p.get("imageUrl") or p.get("thumbnailUrl") or "",
          "title":p.get("title") or "","description":p.get("description") or p.get("attributionText") or "",
          "author":p.get("creator") or p.get("author") or "",
          "page_url":p.get("sourceUrl") or p.get("pageUrl") or "",
          "width":int(p.get("width") or 1600),"height":int(p.get("height") or 1200),
          "mime":"image/jpeg","license":p.get("licenseName") or p.get("license") or "rights not reported"})
    return out

_ADAPTERS = (("Commonkite",_commonkite),("Flickr",_flickr),("Pixabay",_pixabay),("Unsplash",_unsplash),("Pexels",_pexels))

def search_stock_sources(queries):
    """Search every configured stock provider in parallel; return normalized candidates."""
    queries=tuple(dict.fromkeys(queries))
    pending=[q for q in queries if q not in _CACHE]
    jobs=[]
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for name, adapter in _ADAPTERS:
            if name not in KEYLESS_PROVIDERS and not any(os.getenv(env,"").strip() for provider,env in PROVIDERS if provider==name):
                continue
            provider_queries=pending[:4] if name=="Commonkite" else pending
            for query in provider_queries:
                jobs.append((name,query,pool.submit(adapter,query)))
        for name,query,future in jobs:
            try:
                batch=future.result(timeout=TIMEOUT+3)
                for item in batch: item["search_query"]=query
                _CACHE.setdefault(query,[]).extend(batch)
                print(f"[fashion] {name} returned {len(batch)} results for {query}",flush=True)
            except Exception as exc:
                _CACHE.setdefault(query, [])
                print(f"[fashion] {name} unavailable for {query}: {type(exc).__name__}: {str(exc)[:120]}",flush=True)
    seen=set(); unique=[]
    for query in queries:
        for item in _CACHE.get(query,[]):
            url=item.get("image_url")
            if url and url not in seen:
                seen.add(url); unique.append(item)
    return unique
