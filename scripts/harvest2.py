#!/usr/bin/env python3
"""境外佛典采集器 v2：在 GitHub Actions 上跑，绕过本机被墙。
输入环境变量:
  QUERIES  archive.org 查询词，用 | 分隔
  PAGES    额外页面 URL，用 , 分隔（HTML/JSON 文本抓取）
  MAXMB     总下载上限（默认 400）
输出 out/ 目录：pdf/epub/txt/json/html
"""
import os, re, json, hashlib, time
from concurrent.futures import ThreadPoolExecutor
import requests

UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
      "Accept-Language": "en,zh;q=0.8"}
OUT = "out"
os.makedirs(OUT, exist_ok=True)
MAXMB = int(os.environ.get("MAXMB", "400"))
budget = {"bytes": 0, "lock": None}
import threading
budget["lock"] = threading.Lock()
manifest = []

def slug(s, n=100):
    s = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff._-]+", "_", s).strip("_")
    return (s or "x")[-n:] + "_" + hashlib.md5(s.encode()).hexdigest()[:6]

def budget_ok(size):
    with budget["lock"]:
        if size and budget["bytes"] + size > MAXMB * 1024 * 1024:
            return False
        if size:
            budget["bytes"] += size
        return True

def save(name, data, mode="wb"):
    p = os.path.join(OUT, slug(name))
    with open(p, mode) as f:
        f.write(data)
    ext = os.path.splitext(name)[1].lstrip(".")[:8] or "bin"
    p2 = p + "." + ext
    os.rename(p, p2)
    n = len(data) if isinstance(data, bytes) else len(data.encode())
    manifest.append({"file": os.path.basename(p2), "bytes": n, "src": name})
    print("SAVED", os.path.basename(p2), n)
    return n

def get(u, timeout=90):
    for a in range(3):
        try:
            r = requests.get(u, headers=UA, timeout=timeout, allow_redirects=True)
            return r
        except Exception as e:
            print("ERR", u, a, repr(e)[:120])
            time.sleep(2 + a * 3)
    return None

def archive_one(q):
    """搜索 archive.org 并下载该词命中的可用文本/PDF"""
    url = ("https://archive.org/advancedsearch.php?q=" + requests.utils.quote(q) +
           "&fl%5B%5D=identifier&fl%5B%5D=title&rows=20&output=json")
    r = get(url)
    if not r or r.status_code != 200:
        print("SEARCH_FAIL", q)
        return
    try:
        docs = r.json()["response"]["docs"]
    except Exception:
        print("SEARCH_BADJSON", q, r.text[:100])
        return
    print("SEARCH", q, "hits", len(docs))
    for d in docs[:12]:
        ident = d.get("identifier")
        if not ident:
            continue
        m = get("https://archive.org/metadata/" + ident)
        if not m or m.status_code != 200:
            continue
        try:
            meta = m.json()
        except Exception:
            continue
        files = meta.get("files") or []
        # 优先 _djvu.txt（纯文本）> pdf > epub
        texts = [f for f in files if f.get("name", "").endswith("_djvu.txt")]
        pdfs = [f for f in files if f.get("name", "").lower().endswith(".pdf")]
        epubs = [f for f in files if f.get("name", "").lower().endswith(".epub")]
        picks = texts[:1] + pdfs[:1] + epubs[:1]
        for f in picks:
            name = f["name"]
            size = int(f.get("size") or 0)
            if size and not budget_ok(size):
                print("SKIP_BUDGET", name, size)
                continue
            if not size:
                budget_ok(0)
            rr = get("https://archive.org/download/%s/%s" % (ident, requests.utils.quote(name)), timeout=180)
            if not rr or rr.status_code != 200:
                print("DL_FAIL", name)
                continue
            save(ident + "__" + name, rr.content)

def fetch_page(u):
    r = get(u, timeout=60)
    if not r or r.status_code != 200:
        print("PAGE_FAIL", u)
        return
    save(u.split("//")[-1] + ".txt", r.text.encode(), "wb")

qs = [x.strip() for x in os.environ.get("QUERIES", "").split("|") if x.strip()]
pages = [x.strip() for x in os.environ.get("PAGES", "").split(",") if x.strip()]
print("QUERIES", len(qs), "PAGES", len(pages), "MAXMB", MAXMB)

with ThreadPoolExecutor(max_workers=3) as ex:
    list(ex.map(archive_one, qs))
for p in pages:
    fetch_page(p)

json.dump(manifest, open(os.path.join(OUT, "_manifest.json"), "w"), ensure_ascii=False, indent=1)
print("TOTAL_SAVED", len(manifest), "BYTES", budget["bytes"])