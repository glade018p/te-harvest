import os, json, hashlib, time
import requests

urls = [u.strip() for u in os.environ.get("URLS", "").split(",") if u.strip()]
os.makedirs("out", exist_ok=True)
s = requests.Session()
s.headers["User-Agent"] = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
s.headers["Accept-Language"] = "en-US,en;q=0.9,zh-CN;q=0.8"
ok = 0
for i, u in enumerate(urls):
    key = hashlib.md5(u.encode()).hexdigest()[:12]
    for attempt in range(3):
        try:
            r = s.get(u, timeout=60)
            open(f"out/{key}.html", "w", encoding="utf-8", errors="ignore").write(r.text)
            json.dump({"url": u, "status": r.status_code, "bytes": len(r.text.encode()), "key": key},
                      open(f"out/{key}.json", "w", encoding="utf-8"), ensure_ascii=False)
            print(i, r.status_code, len(r.text), u)
            ok += 1
            break
        except Exception as e:
            print("FAIL", attempt, u, repr(e)[:120])
            time.sleep(3)
print("DONE ok=%d / %d" % (ok, len(urls)))
