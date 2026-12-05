import os, json, hashlib, time, re
from concurrent.futures import ThreadPoolExecutor
import requests

urls = [u.strip() for u in os.environ.get("URLS", "").split(",") if u.strip()]
lf = os.environ.get("LIST", "").strip()
if lf and os.path.exists(lf):
    for l in open(lf, encoding="utf-8"):
        l = l.strip()
        if l and not l.startswith("#"):
            urls.append(l)
urls = list(dict.fromkeys(urls))
print("TOTAL", len(urls))
os.makedirs("out", exist_ok=True)

def slug(u):
    p = re.sub(r"^https?://[^/]+", "", u).strip("/")
    p = re.sub(r"[^0-9A-Za-z\u4e00-\u9fff._-]+", "_", p)
    return (p or "root")[-120:] + "_" + hashlib.md5(u.encode()).hexdigest()[:6]

def fetch(u):
    s = requests.Session()
    s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
    s.headers["Accept-Language"] = "zh-CN,zh;q=0.9,en;q=0.8"
    k = slug(u)
    for attempt in range(3):
        try:
            r = s.get(u, timeout=60)
            open(f"out/{k}.html", "w", encoding="utf-8", errors="ignore").write(r.text)
            json.dump({"url": u, "status": r.status_code, "bytes": len(r.text.encode()), "key": k},
                      open(f"out/{k}.json", "w", encoding="utf-8"), ensure_ascii=False)
            return r.status_code
        except Exception as e:
            time.sleep(2 + attempt * 3)
    return 0

with ThreadPoolExecutor(max_workers=4) as ex:
    res = list(ex.map(fetch, urls))
ok = sum(1 for c in res if c == 200)
print("DONE ok=%d / %d" % (ok, len(urls)))
