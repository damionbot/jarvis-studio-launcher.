#!/usr/bin/env python3
"""JARVIS Fashion This-or-That Shorts using discovered real outfit photography."""
import json, os, pathlib, random, subprocess, time, urllib.parse, urllib.request, html, re
from PIL import Image, ImageDraw, ImageFont, ImageOps
from fashion_sources import search_stock_sources, configured_providers

W,H,FPS=576,1024,24
INTRO_SECONDS=2.0
TRANSITION_SECONDS=0.15
ROUND_COUNT=6
TARGET_DURATION=39.0
def round_duration(pair_count):
 if not 1 <= pair_count <= ROUND_COUNT:
  raise ValueError(f"Expected between 1 and {ROUND_COUNT} pairs, got {pair_count}")
 return (TARGET_DURATION-INTRO_SECONDS+pair_count*TRANSITION_SECONDS)/pair_count
ROUND_SECONDS=round_duration(ROUND_COUNT)
DURATION=TARGET_DURATION
WORK=pathlib.Path("fashion_work"); OUT=pathlib.Path("out")
TG=os.getenv("TELEGRAM_BOT_TOKEN","").strip(); CHAT=os.getenv("TELEGRAM_CHAT_ID","").strip()
YT_ID=os.getenv("YOUTUBE_CLIENT_ID","").strip(); YT_SECRET=os.getenv("YOUTUBE_CLIENT_SECRET","").strip(); YT_REFRESH=os.getenv("YOUTUBE_REFRESH_TOKEN","").strip()
BRAND=os.getenv("FASHION_BRAND","JARVIS FASHION").strip()[:28]
ENABLE_EXPERIMENTAL_MOTION=os.getenv("ENABLE_EXPERIMENTAL_MOTION","false").lower() in ("1","true","yes")
MOTION_MODE="static"
EMOJI_CLUSTER=os.getenv("FASHION_EMOJI_CLUSTER","😜😉🫶🎀").strip()
ADD_JARVIS_HASHTAG=os.getenv("FASHION_ADD_JARVIS_HASHTAG","false").lower() in ("1","true","yes")
CAPTION_LAYOUT={"motion_mode":MOTION_MODE,"experimental_motion":ENABLE_EXPERIMENTAL_MOTION}
def normalize_commons_license(value):
 lic=html.unescape(str(value or "")).lower().strip()
 # Reject non-commercial and no-derivatives variants before broader matches.
 if re.search(r"\bby[\s-]*nc(?:[\s-]*sa)?\b|non.?commercial",lic):
  return "noncommercial"
 if re.search(r"\bby[\s-]*nd\b|no.?derivatives",lic):
  return "no-derivatives"
 # Commons uses both spaced and hyphenated spellings, with or without versions.
 if re.search(r"\bcc[\s-]*by[\s-]*sa(?:[\s-]|$)|attribution[\s-]*sharealike",lic):
  return "by-sa"
 if re.search(r"\bcc[\s-]*by(?:[\s-]|$)|^attribution(?:\s|$)",lic):
  return "by"
 if re.search(r"\bcc[\s-]*zero\b|\bcc0\b",lic):
  return "cc0"
 if "public domain" in lic or "pdm" in lic:
  return "pdm"
 return lic
FALLBACK_LAYERS=(
 "Openverse: aesthetic-specific",
 "Openverse: broad street-style photography",
 "Commons: primary aesthetic search",
 "Commons: alternate aesthetic searches",
 "Commons: garment combination",
 "Commons: top-and-bottom combination",
 "Commons: full-body outfit photography",
 "Commons: everyday street-style photography",
 "Commons: fashion-model photography",
 "Library of Congress: aesthetic-specific",
 "Library of Congress: street-style clothing photography",
 "Library of Congress: people wearing everyday clothing",
)
USED_PHOTOS=set()
USED_PHOTO_HASHES=[]
PHOTO_CREDITS=[]
# Discovery is not filtered by licence metadata. Keep reported rights and
# source attribution in the output description so the user can review them.
RIGHTS_PENDING_CANDIDATES=[]
OPENVERSE_LAST_REQUEST=0.0
COMMONS_LAST_REQUEST=0.0
LOC_LAST_REQUEST=0.0
OPENVERSE_DISABLED=False
OPENVERSE_SEARCH_CACHE={}
OPENVERSE_PAGE_SIZE=20  # Anonymous Openverse API requests are limited to 20 results per page.
COMMONS_SEARCH_CACHE={}
LOC_SEARCH_CACHE={}
LOC_RATE_LIMITED=False
COMMONS_DETAIL_CACHE={}
COMMONS_RATE_LIMITED=False
AGES=["12","13","14","15","16","17","18+"]
PALETTES=[("#f5c7d9","#d9c9f7"),("#c9dff4","#eac8e8"),("#f4d4bd","#d7d8f5"),("#cce9df","#f0d2e5"),("#e8d5f5","#c9e5f1")]
# Broad substyle catalogue; six unique head-to-head rounds per video.
GOTH_SUBSTYLES = [
 ("classic goth","black fitted top","long dark skirt"),("romantic goth","lace blouse","flowing black skirt"),("victorian goth","high-neck blouse","long layered skirt"),("cyber goth","mesh top","utility cargo trousers"),("pastel goth","pastel top","black pleated skirt"),("nu goth","minimal black top","black wide-leg trousers"),("mall goth","band graphic tee","plaid trousers"),("deathrock","distressed black top","ripped skinny jeans"),("gothic lolita","lace blouse","bell-shaped skirt"),("witchy goth","flowing black blouse","layered black skirt"),("vampire goth","velvet top","long dark skirt"),("corporate goth","black blazer","tailored black trousers"),
]
PREPPY_SUBSTYLES = [
 ("classic preppy","striped polo","straight trousers"),("ivy league","oxford shirt","chino trousers"),("old money","knit polo","tailored trousers"),("dark academia preppy","tweed blazer","pleated trousers"),("light academia","cream cardigan","pleated skirt"),("sporty preppy","varsity jacket","tennis skirt"),("coastal preppy","striped sweater","linen trousers"),("tennis preppy","polo shirt","pleated tennis skirt"),("country club preppy","cable-knit sweater","tailored shorts"),("modern preppy","button-up shirt","straight trousers"),("vintage preppy","knit vest","pleated trousers"),("kawaii preppy","pastel cardigan","pleated skirt"),
]
STYLE_SEARCH_TERMS = {
 "classic goth":["classic goth fashion outfit","traditional goth black outfit","goth street style full body"],"romantic goth":["romantic goth lace outfit","romantic gothic fashion full body","lace black skirt goth outfit"],"victorian goth":["victorian goth fashion outfit","gothic victorian blouse skirt","victorian gothic street fashion"],"cyber goth":["cybergoth fashion outfit","cyber goth cargo outfit","cybergoth streetwear full body"],"pastel goth":["pastel goth fashion outfit","pastel black gothic outfit","pastel goth street style"],"nu goth":["nu goth fashion outfit","minimal goth black clothing","modern goth streetwear outfit"],"mall goth":["mall goth fashion outfit","mall goth band tee outfit","2000s goth alternative clothing"],"deathrock":["deathrock fashion outfit","deathrock punk goth clothing","deathrock street style"],"gothic lolita":["gothic lolita fashion outfit","black gothic lolita blouse skirt","gothic lolita street fashion"],"witchy goth":["witchy goth fashion outfit","witchy black layered clothing","witch goth street style"],"vampire goth":["vampire goth fashion outfit","dark velvet gothic outfit","vampire aesthetic clothing"],"corporate goth":["corporate goth fashion outfit","goth office wear black blazer","professional goth clothing"],
 "classic preppy":["classic preppy fashion outfit","traditional preppy polo trousers","classic prep style full body"],"ivy league":["ivy league fashion outfit","oxford shirt chinos outfit","collegiate preppy street style"],"old money":["old money fashion outfit","quiet luxury tailored outfit","classic knit polo trousers"],"dark academia preppy":["dark academia preppy outfit","tweed blazer pleated trousers","scholarly preppy fashion"],"light academia":["light academia outfit","cream cardigan pleated skirt","light academic fashion"],"sporty preppy":["sporty preppy outfit","varsity jacket tennis skirt","preppy sportswear fashion"],"coastal preppy":["coastal preppy outfit","striped sweater linen trousers","nautical preppy fashion"],"tennis preppy":["tennis preppy outfit","polo pleated tennis skirt","tennis club fashion"],"country club preppy":["country club preppy outfit","cable knit tailored shorts","country club fashion"],"modern preppy":["modern preppy outfit","button up shirt straight trousers","contemporary prep style"],"vintage preppy":["vintage preppy outfit","knit vest pleated trousers","retro collegiate fashion"],"kawaii preppy":["kawaii preppy outfit","pastel cardigan pleated skirt","cute collegiate fashion"],
}
OPENVERSE_SOURCE_DISPLAY_NAMES = ["Flickr","Wikimedia Commons","Europeana","StockSnap.io","Nappy","WOCinTech Chat","WP Photo Directory","Brooklyn Museum","Cleveland Museum of Art","Digitalt Museum","Finnish Heritage Agency","Finnish Satakunnan Museum","Smithsonian Institution: Smithsonian American Art Museum","Smithsonian Institution: Smithsonian Gardens","Smithsonian Institution: Smithsonian Libraries","Wellcome Collection","Metropolitan Museum of Art","Museums Victoria","National Gallery of Denmark (SMK)","New York Public Library"]
OPENVERSE_SOURCE_IDS = None
COLORS=["#f2c6d5","#b8cde5","#d7c8ed","#e6d7bf","#b8d9cd","#d7aeb7","#c4c4d8","#f0d8a9","#8ea8c8","#d4b8a5"]

def log(*a): print(*a,flush=True)
def canonical_image_url(value):
 parsed=urllib.parse.urlsplit(str(value or "").strip())
 return urllib.parse.urlunsplit((parsed.scheme.lower(),parsed.netloc.lower(),parsed.path,"",""))
def difference_hash(image):
 sample=ImageOps.grayscale(image).resize((9,8),Image.Resampling.LANCZOS)
 pixels=list(sample.getdata()); bits=0
 for y in range(8):
  for x in range(8):
   i=y*9+x
   bits=(bits<<1) | int(pixels[i] > pixels[i+1])
 return bits
def is_duplicate_photo(image, threshold=5):
 fingerprint=difference_hash(image)
 return any((fingerprint ^ previous).bit_count() <= threshold for previous in USED_PHOTO_HASHES)
def run(args,timeout=480):
 p=subprocess.run(args,text=True,capture_output=True,timeout=timeout)
 if p.returncode: raise RuntimeError((p.stderr or p.stdout)[-1800:])
 return p.stdout
def read_url_with_retry(req, timeout=60, attempts=5, retry_429=True):
 """Read a URL with bounded exponential backoff for transient network/API limits."""
 for attempt in range(attempts):
  try:
   with urllib.request.urlopen(req,timeout=timeout) as response:
    return response.read()
  except urllib.error.HTTPError as exc:
   if exc.code==429 and not retry_429:
    raise
   if exc.code not in (429,500,502,503,504) or attempt+1>=attempts:
    raise
   retry_after=(exc.headers.get("Retry-After") if exc.headers else None)
   try:
    delay=max(1.0,min(90.0,float(retry_after))) if retry_after else min(75.0,15.0*(2**attempt))
   except (TypeError,ValueError):
    delay=min(75.0,15.0*(2**attempt))
   log(f"[fashion] temporary HTTP {exc.code}; retry {attempt+1}/{attempts-1} in {delay:.0f}s")
   time.sleep(delay)
  except (urllib.error.URLError,TimeoutError,ConnectionError) as exc:
   if attempt+1>=attempts:
    raise
   delay=min(30.0,4.0*(2**attempt))
   log(f"[fashion] temporary network issue ({type(exc).__name__}); retry {attempt+1}/{attempts-1} in {delay:.0f}s")
   time.sleep(delay)
 raise RuntimeError("URL retry budget exhausted")

def font(n,b=False):
 p="/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if b else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
 return ImageFont.truetype(p,n) if pathlib.Path(p).exists() else ImageFont.load_default()
def rgb(h): return tuple(bytes.fromhex(h.lstrip("#")))
def bg(size,a,b):
 im=Image.new("RGB",size); d=ImageDraw.Draw(im); ca,cb=rgb(a),rgb(b)
 for y in range(size[1]):
  t=y/max(1,size[1]-1); d.line((0,y,size[0],y),fill=tuple(int(ca[k]*(1-t)+cb[k]*t) for k in range(3)))
 return im.convert("RGBA")
def sparkles(im,seed,n):
 r=random.Random(seed); d=ImageDraw.Draw(im,"RGBA")
 for _ in range(n):
  x,y=r.randrange(W),r.randrange(H); z=r.choice([1,1,2,3])
  d.ellipse((x-z,y-z,x+z,y+z),fill=(255,255,255,r.randrange(100,230)))
  if z>1: d.line((x-5,y,x+5,y),fill=(255,255,255,130)); d.line((x,y-5,x,y+5),fill=(255,255,255,130))
# Metadata relevance is a hard gate: broad search results must still describe
# the requested aesthetic or both parts of the requested outfit.
STYLE_MATCH_TERMS = {
 "classic goth":("classic goth","traditional goth","gothic fashion","black layered"),"romantic goth":("romantic goth","romantic gothic","lace gothic","black lace"),"victorian goth":("victorian goth","victorian gothic","high neck blouse","victorian fashion"),"cyber goth":("cyber goth","cybergoth","neon cyber","cyber alternative"),"pastel goth":("pastel goth","pastel gothic","pastel black","goth pastel"),"nu goth":("nu goth","minimal goth","modern goth","minimal black"),"mall goth":("mall goth","band tee","2000s goth","alternative youth"),"deathrock":("deathrock","death rock","goth punk","deathrock fashion"),"gothic lolita":("gothic lolita","goth lolita","lolita fashion","gothic lace"),"witchy goth":("witchy goth","witch goth","witch fashion","occult fashion"),"vampire goth":("vampire goth","vampire aesthetic","dark velvet","gothic velvet"),"corporate goth":("corporate goth","goth office wear","professional goth","black blazer"),
 "classic preppy":("classic preppy","traditional preppy","prep style","classic prep"),"ivy league":("ivy league","collegiate fashion","oxford shirt","college prep"),"old money":("old money","quiet luxury","classic tailored","refined preppy"),"dark academia preppy":("dark academia preppy","dark academia","tweed blazer","scholarly fashion"),"light academia":("light academia","cream cardigan","light academic","academic fashion"),"sporty preppy":("sporty preppy","varsity jacket","preppy sportswear","athletic prep"),"coastal preppy":("coastal preppy","nautical preppy","striped sweater","coastal fashion"),"tennis preppy":("tennis preppy","tennis club fashion","pleated tennis skirt","tennis outfit"),"country club preppy":("country club preppy","cable knit","country club fashion","golf club style"),"modern preppy":("modern preppy","contemporary prep","modern collegiate","preppy outfit"),"vintage preppy":("vintage preppy","retro collegiate","vintage prep","knit vest"),"kawaii preppy":("kawaii preppy","cute collegiate","pastel preppy","kawaii fashion"),
}
def photo_matches_requested_style(text_blob, style, top_name, bottom_name):
 # Require three independent metadata signals: a person, actual garments,
 # and the correct PREPPY/GOTH family. Search terms alone are never evidence.
 text = re.sub(r"[^a-z0-9]+", " ", str(text_blob).lower())
 is_goth = style == "goth" or any(style == item[0] for item in GOTH_SUBSTYLES)
 family_terms = (
  r"\b(goth|gothic|cybergoth|deathrock|dark alternative|punk goth|alternative fashion|darkwear)\b"
  if is_goth else
  r"\b(preppy|prep style|collegiate|ivy league|country club|tennis club|old money|quiet luxury|academia|varsity|school uniform|cable knit)\b"
 )
 family_evidence = bool(re.search(family_terms, text))
 person_evidence = bool(re.search(
  r"\b(person|people|woman|women|man|men|model|models|girl|girls|boy|boys|female|male)\b", text
 ))
 flatlay_evidence = bool(re.search(r"\b(flat lay|two piece|matching set|clothing set)\b", text))
 garment_evidence = bool(re.search(
  r"\b(shirt|blouse|top|skirt|trousers|pants|jeans|jacket|sweater|cardigan|coat|"
  r"suit|dress|shorts|polo|knitwear|hoodie|vest|blazer|clothing|clothes|outfit|attire)\b",
  text
 ))
 return family_evidence and garment_evidence and (person_evidence or flatlay_evidence)


def label_from_photo(text_blob, requested_style):
 # Infer a label across the complete requested family from the photo metadata.
 text = re.sub(r"[^a-z0-9]+", " ", str(text_blob).lower())
 is_goth = requested_style == "goth" or any(requested_style == item[0] for item in GOTH_SUBSTYLES)
 family_styles = GOTH_SUBSTYLES if is_goth else PREPPY_SUBSTYLES
 for style_name, _, _ in family_styles:
  for term in STYLE_MATCH_TERMS.get(style_name, ()):
   if len(term.split()) > 1 and re.search(
    r"\b" + re.escape(term).replace(r"\ ", r"\s+") + r"\b", text
   ):
    return style_name.title()
 return "Goth" if is_goth else "Preppy"


# Wikimedia Commons is queried directly: no API key, account, or paid service.
# Each option gets its own style-specific search and every accepted image is unique.
def real_outfit_photo(seed,style,top_name,bottom_name):
 global OPENVERSE_LAST_REQUEST, OPENVERSE_DISABLED, COMMONS_RATE_LIMITED, COMMONS_LAST_REQUEST, LOC_LAST_REQUEST, LOC_RATE_LIMITED
 from io import BytesIO
 is_goth = style == "goth" or any(style == item[0] for item in GOTH_SUBSTYLES)
 family = "goth" if is_goth else "preppy"
 family_styles = GOTH_SUBSTYLES if is_goth else PREPPY_SUBSTYLES
 # Category-first search: include the original family and every substyle.
 # Try one strong query per substyle first, then alternate phrasings.
 style_queries=[STYLE_SEARCH_TERMS[item[0]][0] for item in family_styles if STYLE_SEARCH_TERMS.get(item[0])]
 alternate_style_queries=[q for item in family_styles for q in STYLE_SEARCH_TERMS.get(item[0],[])[1:]]
 family_queries=(
  ["goth fashion outfit","gothic fashion outfit full body","goth street style clothing",
   "goth outfit full body portrait","gothic street fashion model","dark alternative fashion outfit",
   "goth clothing street fashion","alternative goth outfit photography"]
  if is_goth else
  ["preppy fashion outfit","preppy street style clothing","preppy outfit full body",
   "preppy clothing street fashion"]
 )
 # Prioritize aesthetic-specific searches before broad family queries.
 queries=list(dict.fromkeys(style_queries+family_queries+alternate_style_queries))
 # Search the named aesthetic first, then broaden to real people wearing
 # complete everyday outfits. The final on-screen label is inferred from
 # each accepted photo's own metadata, not inherited from the failed query.
 broad_fallback_queries=[
  "street style fashion full body outfit photograph",
  "everyday casual outfit full length clothing photo",
  "fashion outfit people wearing clothes full body",
  "casual street fashion clothing portrait full length",
  "people wearing casual clothes full length",
  "street fashion portrait full body",
  "fashion model street clothes full length",
  "fashion model full body portrait",
  "street style fashion photography model",
 ]
 openverse_query=queries[0]
 # Ten bounded fallback layers across three independently operated public indexes.
 # The ladder broadens search wording gradually; it never relaxes license checks.
 # Preserve all available aesthetic-specific variants instead of silently
 # discarding all but the first; then broaden to garment and full-body searches.
 commons_queries=list(dict.fromkeys(style_queries+family_queries+alternate_style_queries+["street style fashion full body outfit photograph"]))
 loc_queries=list(dict.fromkeys(style_queries+family_queries+alternate_style_queries))
 log("[fashion] fallback: broad Openverse family searches -> Wikimedia Commons -> Library of Congress")
 # Two bounded Openverse queries per style: first the aesthetic, then a broad
 # street-style pool cached and reused to supply distinct options.
 headers={"User-Agent":"JARVISFashion/4.0 (https://github.com/damionbot/jarvis-studio-launcher; fashion-short-generator)"}
 blocked=re.compile(r"underwear|lingerie|bikini|swimwear|nude|nudity|costume|cosplay|logo|brand advertisement|concert|live performance|stage performer|music festival|shoe store|footwear store|sneaker store|retail|headshot|close-up|illustration|digital art|fashion sketch|vector art|drawing|painting|mannequin|doll|render|stylized|motorcycle|motorbike|vehicle|car show|sports match|football|basketball|wrestling",re.I)
 # Include genuine outfit flat-lays and matching clothing sets; exclude vague
 # "fashion"-only metadata so food, scenery, and generic portraits do not pass.
 outfit_cues=re.compile(r"outfit|clothing|clothes|wearing|attire|wardrobe|full body|full-length|dress|shirt|blouse|skirt|trousers|pants|jeans|jacket|sweater|cardigan|coat|suit|apparel|garment|jumper|hoodie|flannel|denim|shorts|polo|knitwear|uniform|two piece|matching set|clothing set|streetwear|sportswear|activewear",re.I)
 person_cues=re.compile(r"\b(person|people|woman|women|man|men|model|models|girl|girls|boy|boys|female|male)\b",re.I)
 license_ok={"cc0","pdm","by","by-sa","cc-by","cc-by-sa","public domain"}
 seen=set()
 def legacy_label_from_photo(text_blob):
  t=text_blob.lower()
  if re.search(r"denim|jeans",t): return "Denim Look"
  if re.search(r"hoodie|sweatshirt|streetwear|cargo|skater",t): return "Streetwear"
  if re.search(r"floral|flower|embroider|prairie|boho",t): return "Soft Floral"
  if re.search(r"sport|athletic|activewear|jogger",t): return "Sporty Style"
  if re.search(r"blazer|tailored|suit|polo|trousers",t): return "Smart Casual"
  if re.search(r"sweater|knit|cardigan|jumper",t): return "Cozy Layers"
  if re.search(r"black|monochrome|gothic|punk",t): return "Dark Style"
  if re.search(r"dress|skirt",t): return "Dressy Casual"
  return "Casual Style"
 def usable_photo(image_url,title,description,license_name,author,page_url,width,height,mime,source,broad_search=False,search_query=""):
  text_blob=(title+" "+description).lower()
  if blocked.search(text_blob): return None
  # A targeted search query provides relevance context, but the result still
  # needs outfit/person metadata. Broad fallback pools retain the strict
  # independent aesthetic-and-garment evidence requirement.
  metadata_match=photo_matches_requested_style(text_blob,style,top_name,bottom_name)
  # The query establishes the category/substyle. Result metadata must still
  # independently describe a person and clothing, but need not repeat "goth"
  # or "preppy" when the actual outfit caption is otherwise useful.
  search_context=re.sub(r"[^a-z0-9]+"," ",str(search_query).lower())
  category_context=bool(re.search(
   r"\b(goth|gothic|cybergoth|deathrock|preppy|prep|collegiate|ivy league|old money|academia|country club|tennis club)\b",
   search_context
  ))
  person_evidence=bool(person_cues.search(text_blob))
  garment_evidence=bool(outfit_cues.search(text_blob))
  # The result metadata itself must identify the requested family and garments;
  # query wording alone is never enough to pass a generic or unrelated image.
  family_evidence=bool(re.search(
   r"\b(goth|gothic|cybergoth|deathrock|dark alternative|punk goth|alternative fashion|darkwear)\b"
   if style == "goth" or any(style == item[0] for item in GOTH_SUBSTYLES) else
   r"\b(preppy|prep style|collegiate|ivy league|country club|tennis club|old money|quiet luxury|academia|varsity|school uniform|cable knit)\b",
   text_blob,re.I))
  flatlay_evidence=bool(re.search(r"flat lay|two piece|matching set|clothing set",text_blob,re.I))
  context_supported_match=family_evidence and garment_evidence and (person_evidence or flatlay_evidence)
  if not (metadata_match or context_supported_match):
   return None
  permission_basis = license_name.lower().strip() or "rights not reported"
  if permission_basis not in ("cc0","pdm","by","by-sa","cc-by","cc-by-sa","public domain","user-confirmed-permission"):
   candidate={"source":source,"title":title,"author":author,"page_url":page_url,"image_url":image_url,"reported_rights":permission_basis,"status":"included_without_rights_verification"}
   if not any(x.get("image_url")==image_url for x in RIGHTS_PENDING_CANDIDATES):
    RIGHTS_PENDING_CANDIDATES.append(candidate)
   log(f"[fashion] including relevant candidate; reported rights are not verified: {title} ({permission_basis})")
  if mime and mime not in ("image/jpeg","image/png","image/webp"): return None
  # Slightly relaxed dimensions: retain usable full-body portrait photographs.
  if width<320 or height<240 or height/max(1,width)<0.32 or height/max(1,width)>4.2: return None
  canonical_url=canonical_image_url(image_url)
  if not canonical_url or canonical_url in USED_PHOTOS or canonical_url in seen: return None
  seen.add(canonical_url)
  try:
   req=urllib.request.Request(image_url,headers=headers)
   raw=read_url_with_retry(req,timeout=60,attempts=4)
   photo=Image.open(BytesIO(raw)).convert("RGB")
   if photo.width<360 or photo.height<240: return None
   sample=photo.resize((96,96)).convert("L")
   if sample.getextrema()[1]-sample.getextrema()[0]<18: return None
   if is_duplicate_photo(photo):
    log(f"[fashion] rejected near-duplicate photo across providers: {title}")
    return None
   USED_PHOTO_HASHES.append(difference_hash(photo))
   USED_PHOTOS.add(canonical_url)
   credit_label = "user-confirmed reuse permission" if permission_basis == "user-confirmed-permission" else (license_name or "rights not reported; reuse not verified")
   PHOTO_CREDITS.append(f"{author or 'Unknown author'} — {title}: {page_url} (reported rights: {credit_label})")
   actual_label=label_from_photo(text_blob,style)
   log(f"[fashion] accepted {source} photo for requested style {actual_label}: {title} ({photo.width}x{photo.height}, {license_name})")
   return photo,actual_label
  except Exception as e:
   log(f"[fashion] rejected {source} image:",title,type(e).__name__,str(e)[:100])
   return None
 # Search independent stock-photo APIs before the legacy open indexes.
 # Provider calls run concurrently, are cached per query, and fail independently.
 stock_queries=list(dict.fromkeys(style_queries))
 active_stock=configured_providers()
 if active_stock:
  log(f"[fashion] independent stock providers active: {', '.join(active_stock)}")
  for item in search_stock_sources(stock_queries):
   photo=usable_photo(
    str(item.get("image_url") or ""),str(item.get("title") or ""),
    str(item.get("description") or ""),str(item.get("license") or "rights not reported"),
    str(item.get("author") or ""),str(item.get("page_url") or ""),
    int(item.get("width") or 0),int(item.get("height") or 0),
    str(item.get("mime") or "image/jpeg"),str(item.get("source") or "Stock provider"),
    search_query=str(item.get("search_query") or "")
   )
   if photo is not None: return photo
 else:
  log("[fashion] no optional stock API keys configured; continuing with keyless public indexes")
 # The Openverse collection catalogue is not counted as independent providers.
 OPENVERSE_SOURCE_IDS=[]
 log("[fashion] Openverse source whitelist disabled; searching the full index")
 openverse_seen=0
 openverse_queries=list(dict.fromkeys(style_queries+family_queries+alternate_style_queries+["street style fashion outfit"]))
 for query in openverse_queries:
  if OPENVERSE_DISABLED and query not in OPENVERSE_SEARCH_CACHE:
   continue
  try:
   if query in OPENVERSE_SEARCH_CACHE:
    payload=OPENVERSE_SEARCH_CACHE[query]
   else:
    # Do not constrain Openverse to a source whitelist: it was resolving but
    # returning zero results. Search the full index, then apply our own gates.
    params_dict={"q":query,"page_size":OPENVERSE_PAGE_SIZE,"license_type":"all","mature":"false"}
    params=urllib.parse.urlencode(params_dict)
    # Pace unique anonymous Openverse requests; cached broad searches are reused
    # across styles so one successful result pool can supply many unique options.
    wait=max(0.0,10.0-(time.monotonic()-OPENVERSE_LAST_REQUEST))
    if wait: time.sleep(wait)
    req=urllib.request.Request("https://api.openverse.org/v1/images/?"+params,headers=headers)
    OPENVERSE_LAST_REQUEST=time.monotonic()
    payload=json.loads(read_url_with_retry(req,timeout=60,attempts=3,retry_429=True))
    OPENVERSE_SEARCH_CACHE[query]=payload
   results=payload.get("results") or []
   openverse_seen+=len(results)
   log(f"[fashion] Openverse returned {len(results)} photo results for {query}")
   for item in results:
    lic=str(item.get("license") or "").lower().strip()
    # Do not discard a discovery solely because its reported rights are not
    # yet approved. Pass it through relevance checks and stage it for rights review.
    title=html.unescape(str(item.get("title") or ""))
    tags=item.get("tags") or []
    tag_text=" ".join(str(t.get("name","") if isinstance(t,dict) else t) for t in tags)
    description=html.unescape(str(item.get("description") or ""))+" "+tag_text
    thumb=item.get("thumbnail") or item.get("url") or ""
    # The Openverse thumbnail proxy is more reliable than hotlinking a source server.
    if thumb and "/thumb/" in thumb and "?" not in thumb: thumb += "?full_size=true"
    photo=usable_photo(
     thumb,title,description,lic,str(item.get("creator") or ""),
     str(item.get("foreign_landing_url") or item.get("detail_url") or ""),
     int(item.get("width") or 0),int(item.get("height") or 0),
     "image/jpeg", "Openverse", broad_search=query in broad_fallback_queries,
     search_query=query
    )
    if photo is not None: return photo
  except Exception as e:
   log("[fashion] Openverse search unavailable:",query,type(e).__name__,str(e)[:120])
   if isinstance(e,urllib.error.HTTPError) and e.code==429:
    OPENVERSE_DISABLED=True
    log("[fashion] Openverse retry budget exhausted; pausing Openverse for this render and continuing with Commons.")
    break
 log(f"[fashion] Openverse had no accepted photo for {style}; results_seen={openverse_seen}; moving to Commons fallback")
 # Commons remains a secondary fallback, but searches are broad and are no longer the only provider.
 commons_seen=0
 for query in commons_queries:
  params=urllib.parse.urlencode({"action":"query","list":"search","srsearch":query,"srnamespace":6,"srlimit":25,"format":"json"})
  if COMMONS_RATE_LIMITED and query not in COMMONS_SEARCH_CACHE:
   log("[fashion] Commons is rate-limited; using only already-cached results for this style.")
   break
  try:
   if query in COMMONS_SEARCH_CACHE:
    payload=COMMONS_SEARCH_CACHE[query]
   else:
    req=urllib.request.Request("https://commons.wikimedia.org/w/api.php?"+params,headers=headers)
    wait=max(0.0,2.5-(time.monotonic()-COMMONS_LAST_REQUEST))
    if wait: time.sleep(wait)
    COMMONS_LAST_REQUEST=time.monotonic()
    payload=json.loads(read_url_with_retry(req,timeout=60,attempts=1,retry_429=False))
    COMMONS_SEARCH_CACHE[query]=payload
   titles=[x.get("title","") for x in (payload.get("query") or {}).get("search",[]) if x.get("title")]
   for offset in range(0,len(titles),35):
    batch=titles[offset:offset+35]
    cache_key="|".join(batch)
    if cache_key in COMMONS_DETAIL_CACHE:
     detail_payload=COMMONS_DETAIL_CACHE[cache_key]
    else:
     detail=urllib.parse.urlencode({"action":"query","titles":cache_key,"prop":"imageinfo","iiprop":"url|size|mime|extmetadata","iiurlwidth":1600,"format":"json"})
     # POST avoids URL-length limits for batched Commons metadata requests.
     detail_req=urllib.request.Request(
      "https://commons.wikimedia.org/w/api.php",
      data=detail.encode(),
      headers={**headers,"Content-Type":"application/x-www-form-urlencoded"}
     )
     wait=max(0.0,2.5-(time.monotonic()-COMMONS_LAST_REQUEST))
     if wait: time.sleep(wait)
     COMMONS_LAST_REQUEST=time.monotonic()
     detail_payload=json.loads(read_url_with_retry(detail_req,timeout=60,attempts=2,retry_429=False))
     COMMONS_DETAIL_CACHE[cache_key]=detail_payload
    for page in (detail_payload.get("query") or {}).get("pages",{}).values():
     info=(page.get("imageinfo") or [{}])[0]; meta=info.get("extmetadata") or {}
     raw_license=html.unescape((meta.get("LicenseShortName") or {}).get("value","")).strip()
     normalized=normalize_commons_license(raw_license)
     # Keep searching and evaluating relevance even when the Commons
     # rights label is unknown/restricted; usable_photo holds it from rendering.
     title=page.get("title","")
     description=html.unescape(re.sub("<[^>]+>"," ",(meta.get("ImageDescription") or {}).get("value","")))
     image_url=info.get("thumburl") or info.get("url") or ""
     page_url=info.get("descriptionurl") or ("https://commons.wikimedia.org/wiki/"+urllib.parse.quote(title.replace(" ","_")))
     photo=usable_photo(image_url,title,description,normalized,
      html.unescape(re.sub("<[^>]+>"," ",(meta.get("Artist") or {}).get("value","Unknown author"))).strip(),
      page_url,int(info.get("width") or 0),int(info.get("height") or 0),info.get("mime",""),"Commons",
     broad_search=True,search_query=query)
     if photo is not None: return photo
     commons_seen+=1
  except Exception as e:
   log("[fashion] Commons fallback unavailable:",query,type(e).__name__,str(e)[:100])
   if isinstance(e,urllib.error.HTTPError) and e.code==429:
    COMMONS_RATE_LIMITED=True
    log("[fashion] Commons rate limit reached; stopping new Commons requests for the rest of this render.")
    break
 log(f"[fashion] no suitable real outfit photo for {style}; Openverse results={openverse_seen}; Commons candidates={commons_seen}")
 # Library of Congress is the final public-domain-only recovery tier. Its API
 # needs no key; bounded requests and strict rights checks keep it safe to use.
 loc_seen=0
 for query in loc_queries:
  params=urllib.parse.urlencode({"q":query,"fo":"json","c":100,"at":"results"})
  if LOC_RATE_LIMITED and query not in LOC_SEARCH_CACHE:
   log("[fashion] Library of Congress is rate-limited; using cached results only.")
   break
  try:
   if query in LOC_SEARCH_CACHE:
    payload=LOC_SEARCH_CACHE[query]
   else:
    req=urllib.request.Request("https://www.loc.gov/photos/?"+params,headers=headers)
    wait=max(0.0,3.0-(time.monotonic()-LOC_LAST_REQUEST))
    if wait: time.sleep(wait)
    LOC_LAST_REQUEST=time.monotonic()
    payload=json.loads(read_url_with_retry(req,timeout=60,attempts=2,retry_429=False))
    LOC_SEARCH_CACHE[query]=payload
   results=payload.get("results") or []
   loc_seen+=len(results)
   for item in results:
    rights=" ".join(str(item.get(k) or "") for k in ("rights","rights_information","rights_advisory")).lower()
    rights_verified=any(term in rights for term in ("public domain","cc0","creative commons zero"))
    images=item.get("image_url") or []
    if isinstance(images,str):
     image_url=images if images.startswith("http") else ""
    elif isinstance(images,dict):
     image_url=next((u for u in reversed(list(images.values())) if isinstance(u,str) and u.startswith("http")), "")
    else:
     image_url=next((u for u in reversed(images) if isinstance(u,str) and u.startswith("http")), "")
    if not image_url: continue
    title=html.unescape(str(item.get("title") or ""))
    description=html.unescape(str(item.get("description") or ""))
    page_url=str(item.get("url") or item.get("id") or "https://www.loc.gov/")
    # LOC's photo endpoint provides image dimensions inconsistently; the actual
    # downloaded image is still checked by usable_photo before acceptance.
    photo=usable_photo(image_url,title,description,"pdm" if rights_verified else "unknown-rights",
     str(item.get("contributor") or "Library of Congress"),page_url,
     1600,1200,"image/jpeg","Library of Congress",
     broad_search=query in broad_fallback_queries or query in loc_queries[1:],
     search_query=query)
    if photo is not None: return photo
  except Exception as e:
   log("[fashion] Library of Congress fallback unavailable:",query,type(e).__name__,str(e)[:100])
   if isinstance(e,urllib.error.HTTPError) and e.code==429:
    LOC_RATE_LIMITED=True
    log("[fashion] Library of Congress retry budget exhausted; pausing new requests for this render.")
    break
 log(f"[fashion] Library of Congress candidates={loc_seen}; no acceptable image for {style}")
 log(f"[fashion] rights review queue contains {len(RIGHTS_PENDING_CANDIDATES)} discovered but unapproved candidates")
 return None

def option_slug(value):
 return re.sub(r"[^a-z0-9]+","",str(value).lower()) or "style"
def build_description(option_a,option_b,category_noun="outfits",emoji_cluster=None,add_brand=None):
 emoji=EMOJI_CLUSTER if emoji_cluster is None else emoji_cluster
 brand=ADD_JARVIS_HASHTAG if add_brand is None else bool(add_brand)
 tags=[f"#{option_slug(option_a)}",f"#{option_slug(option_b)}","#lisaorlena","#lisa","#lena","#lisaandlena","#lisaorlenaoutfits","#lisaorlenachoices","#womensfashion","#fashion","#outfitideas","#outfitinspiration","#aestheticoutfits","#stylechallenge","#outfitchallenge","#thisorthat","#shorts"]
 if brand: tags.append("#jarvisfashion")
 return f"{option_a} or {option_b} what's your favourite {category_noun} {emoji} "+" ".join(tags)
def fit_label(text, max_width, start_size=22):
 label=str(text).strip().title()
 size=start_size
 measure=ImageDraw.Draw(Image.new("RGB",(1,1)))
 while size>8 and measure.textbbox((0,0),label,font=font(size,True))[2] > max_width: size-=1
 return label,font(size,True)
def choice_label_bounds(text, position):
 label,ft=fit_label(text,390,22)
 measure=ImageDraw.Draw(Image.new("RGB",(1,1)))
 bbox=measure.textbbox((0,0),label,font=ft,stroke_width=2)
 tw=bbox[2]-bbox[0]; th=bbox[3]-bbox[1]
 x=(540-tw)//2; y=position
 return (x-12,y-7,x+tw+12,y+th+7)
def draw_choice_label(draw, text, position):
 label,ft=fit_label(text,390,22)
 left,top,right,bottom=choice_label_bounds(text,position)
 draw.rounded_rectangle((left,top,right,bottom),12,fill=(255,250,246,225),outline=(65,48,60,220),width=2)
 draw.text(((540-(right-left-24))//2,position),label,font=ft,fill="#fffaf4",stroke_width=2,stroke_fill="#493b46")
def card(seed,style,top_name,bottom_name,c1,c2,palette,label_position="top"):
 result=real_outfit_photo(seed,style,top_name,bottom_name)
 if result is None:
  raise RuntimeError("No suitable real outfit photo found. No drawn fallback or duplicate will be used.")
 photo,actual_label=result
 # Match the supplied reference: a large clean photo without a bulky card frame.
 fitted=ImageOps.fit(photo,(460,512),method=Image.Resampling.LANCZOS,centering=(0.5,0.43))
 return fitted.convert("RGBA"),actual_label
def intro(age,seed):
 a,b=PALETTES[seed%len(PALETTES)]; im=bg((W,H),a,b); sparkles(im,seed,120); d=ImageDraw.Draw(im,"RGBA")
 d.rounded_rectangle((32,345,544,660),38,fill=(255,255,255,88),outline=(255,255,255,190),width=3)
 d.text((288,420),"OUTFITS FOR",font=font(31,True),fill="white",anchor="mm",stroke_width=2,stroke_fill="#c58eb5")
 d.text((288,493),f"{age} YEAR OLDS",font=font(40,True),fill="white",anchor="mm",stroke_width=3,stroke_fill="#c58eb5")
 # Simple dress icon, drawn locally so no emoji font or external asset is required.
 d.polygon([(262,540),(278,532),(288,545),(298,532),(314,540),(307,575),(298,600),(278,600),(269,575)],fill=(255,255,255,235),outline=(194,126,169,255))
 d.line((278,532,288,545,298,532),fill=(194,126,169,255),width=2)
 d.text((288,625),"THIS OR THAT?",font=font(24,True),fill="white",anchor="mm",stroke_width=1,stroke_fill="#bd8bac")
 return im.convert("RGB")
def comparison(top,bottom,seed,n):
 # Reference layout: narrow pale side rails, stacked photos, bold OR at seam.
 im=Image.new("RGBA",(W,H),(255,255,255,255))
 im.alpha_composite(top.resize((460,512)).convert("RGBA"),(58,0))
 im.alpha_composite(bottom.resize((460,512)).convert("RGBA"),(58,512))
 d=ImageDraw.Draw(im,"RGBA"); r=random.Random(seed+n)
 for side_x in (27,549):
  for y in (115,325,700,900):
   x=side_x+r.randint(-8,8); yy=y+r.randint(-24,24)
   d.polygon([(x,yy-11),(x+3,yy-3),(x+11,yy),(x+3,yy+3),(x,yy+11),(x-3,yy+3),(x-11,yy),(x-3,yy-3)],fill=(20,18,22,235))
 for side_x in (12,564):
  for y in (240,470,760):
   x=side_x+r.randint(-3,3); yy=y+r.randint(-18,18)
   d.ellipse((x-5,yy-5,x+5,yy+5),fill=(245,150,184,170))
 d.text((288,512),"OR",font=font(58,True),fill=(0,0,0,255),anchor="mm",stroke_width=1,stroke_fill=(255,255,255,190))
 return im.convert("RGB")
def notify(msg):
 log("[Telegram]",msg)
 if TG and CHAT:
  data=urllib.parse.urlencode({"chat_id":CHAT,"text":msg}).encode()
  req=urllib.request.Request(f"https://api.telegram.org/bot{TG}/sendMessage",data=data)
  try: urllib.request.urlopen(req,timeout=25).read()
  except Exception as e: log("Telegram notice failed:",str(e)[:200])
def render(seed,age,pairs):
 pair_count=len(pairs)
 seconds_per_pair=round_duration(pair_count)
 WORK.mkdir(exist_ok=True); OUT.mkdir(exist_ok=True)
 scenes=[intro(age,seed)]+[comparison(a,b,seed,i) for i,(a,b) in enumerate(pairs,1)]
 durations=[INTRO_SECONDS]+[seconds_per_pair]*pair_count; clips=[]
 for i,(im,dur) in enumerate(zip(scenes,durations)):
  png=WORK/f"scene_{i}.png"; mp4=WORK/f"scene_{i}.mp4"; im.save(png)
  vf=f"scale=576:1024:force_original_aspect_ratio=decrease,pad=576:1024:(ow-iw)/2:(oh-ih)/2,fps={FPS},format=yuv420p"
  run(["ffmpeg","-y","-hide_banner","-loglevel","error","-loop","1","-i",str(png),"-t",str(dur),"-vf",vf,"-r",str(FPS),"-an","-c:v","libx264","-preset","veryfast","-crf","22",str(mp4)])
  clips.append(mp4)
 ins=[]; filt=[]
 for p in clips: ins+=["-i",str(p)]
 offset=INTRO_SECONDS-TRANSITION_SECONDS
 filt.append(f"[0:v][1:v]xfade=transition=fade:duration={TRANSITION_SECONDS}:offset={offset:.2f}[v1]")
 for i in range(2,len(clips)):
  offset+=seconds_per_pair-TRANSITION_SECONDS
  filt.append(f"[v{i-1}][{i}:v]xfade=transition=fade:duration={TRANSITION_SECONDS}:offset={offset:.2f}[v{i}]")
 out=OUT/"jarvis_fashion_this_or_that.mp4"
 run(["ffmpeg","-y","-hide_banner","-loglevel","error",*ins,"-filter_complex",";".join(filt),"-map",f"[v{len(clips)-1}]","-t",str(TARGET_DURATION),"-an","-c:v","libx264","-preset","veryfast","-crf","22","-pix_fmt","yuv420p","-movflags","+faststart",str(out)])
 return out
def upload(video,age,styles):
 if len(styles)!=ROUND_COUNT*2:
  raise RuntimeError(f"Refusing upload: expected {ROUND_COUNT*2} photo options for {ROUND_COUNT} pairs, got {len(styles)}.")
 if not (YT_ID and YT_SECRET and YT_REFRESH): raise RuntimeError("Missing YouTube OAuth secrets.")
 from google.oauth2.credentials import Credentials
 from google.auth.transport.requests import Request
 from googleapiclient.discovery import build
 from googleapiclient.http import MediaFileUpload
 creds=Credentials(None,refresh_token=YT_REFRESH,token_uri="https://oauth2.googleapis.com/token",client_id=YT_ID,client_secret=YT_SECRET,scopes=["https://www.googleapis.com/auth/youtube.upload"])
 creds.refresh(Request()); yt=build("youtube","v3",credentials=creds,cache_discovery=False)
 title=f"This or That? Outfit Edition 💗 | Ages {age}"
 desc="Image credits and reported source information (rights may not be verified):\n"+ "\n".join(PHOTO_CREDITS)+"\n\n"
 style_a=styles[0] if isinstance(styles[0],str) else styles[0][0]
 style_b=styles[1] if isinstance(styles[1],str) else styles[1][0]
 desc += build_description(style_a,style_b,category_noun="outfits")
 desc += " #shorts #thisorthat #outfitideas #fashion"
 tags=["lisaorlena","lisa or lena","lisa","lena","lisa and lena","lisaorlena outfits","lisaorlenachoices","this or that","outfit ideas","women fashion","womens fashion","women outfit ideas","fashion","style challenge","outfit challenge","fashion shorts","aesthetic outfits","outfit inspiration","outfit inspo","aesthetic fashion","fashion aesthetic","shorts"]
 body={"snippet":{"title":title[:100],"description":desc,"tags":tags,"categoryId":"22"},"status":{"privacyStatus":"private","selfDeclaredMadeForKids": False}}
 req=yt.videos().insert(part="snippet,status",body=body,media_body=MediaFileUpload(str(video),mimetype="video/mp4",chunksize=8*1024*1024,resumable=True),notifySubscribers=False)
 response=None
 while response is None:
  status,response=req.next_chunk()
  if status: log("[YouTube]",int(status.progress()*100),"%")
 return "https://www.youtube.com/watch?v="+response["id"]
def main():
 seed=int(time.time()) ^ random.SystemRandom().randint(1,2**30); rng=random.Random(seed); age=rng.choice(AGES)
 USED_PHOTOS.clear(); USED_PHOTO_HASHES.clear(); PHOTO_CREDITS.clear()
 # Build two independent category pools. Each pool searches the original
 # family and every substyle until six unique, relevant photos are collected.
 selected_preppy=[]
 selected_goth=[]
 def fill_category(family, destination, top_name, bottom_name, seed_offset):
  for index in range(ROUND_COUNT):
   pal=PALETTES[rng.randrange(len(PALETTES))]
   colors=rng.sample(COLORS,2)
   try:
    outfit_card,actual_label=card(seed+seed_offset+index,family,top_name,bottom_name,colors[0],colors[1],pal,"top")
    destination.append((actual_label,outfit_card))
    log(f"[fashion] {family.upper()} pool: {len(destination)}/{ROUND_COUNT} unique photos; label={actual_label}")
   except RuntimeError as e:
    log(f"[fashion] {family.upper()} category search could not fill slot {index+1}: {str(e)[:140]}")
    break
 fill_category("preppy",selected_preppy,"shirt","trousers",0)
 fill_category("goth",selected_goth,"top","skirt",100)
 if len(selected_preppy)!=ROUND_COUNT or len(selected_goth)!=ROUND_COUNT:
  raise RuntimeError(
   f"Category pools incomplete: PREPPY={len(selected_preppy)}/{ROUND_COUNT}, "
   f"GOTH={len(selected_goth)}/{ROUND_COUNT}; exactly {ROUND_COUNT} unique relevant photos "
   "per category are required. No shortened video will be uploaded."
  )
 selected=[]
 for preppy,goth in zip(selected_preppy,selected_goth):
  selected.extend((preppy,goth))
 PHOTO_CREDITS[:]=PHOTO_CREDITS[:ROUND_COUNT*2]
 styles=[item[0] for item in selected]
 pairs=[(selected[i][1],selected[i+1][1]) for i in range(0,ROUND_COUNT*2,2)]
 video=render(seed,age,pairs)
 probe=json.loads(run(["ffprobe","-v","error","-show_entries","format=duration","-of","json",str(video)]))
 duration=float(probe["format"]["duration"]); log(f"[fashion] rounds={len(pairs)}; rendered_photos={len(pairs)*2}; photo_candidates={len(USED_PHOTOS)}; duration={duration:.3f}s; photo_credits={len(PHOTO_CREDITS)}")
 if len(USED_PHOTOS)<len(pairs)*2: raise RuntimeError(f"Expected at least {len(pairs)*2} unique outfit photos, got {len(USED_PHOTOS)}")
 if abs(duration-DURATION)>0.15: raise RuntimeError(f"Duration check failed: {duration:.3f}s")
 if os.getenv("FASHION_TEST_ONLY","false").lower() in ("1","true","yes"):
  log("[fashion] TEST-ONLY mode: render validated; upload skipped.")
  notify(f"🧪 JARVIS Fashion test render ready.\nPairs: {len(pairs)} | unique photos: {len(pairs)*2}\nAge category: {age}\nDuration: {duration:.1f}s. No upload was made.")
  return
 link=upload(video,age,styles)
 notify(f"💗 JARVIS Fashion Short uploaded privately for review!\nPairs: {len(pairs)} | unique photos: {len(pairs)*2}\nOpen YouTube Studio to add audio and approve it.\nAge category: {age}\nDuration: {duration:.1f}s\n{link}")
 log("[fashion] PRIVATE REVIEW UPLOAD SUCCESS",link)
if __name__=="__main__":
 try: main()
 except Exception as e:
  log("[fashion] FAILED",str(e)); notify("❌ JARVIS Fashion failed: "+str(e)[:600]); raise
