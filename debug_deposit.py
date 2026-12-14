import io, requests, pandas as pd
r = requests.get("https://finance.naver.com/sise/sise_deposit.naver", headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
print("STATUS", r.status_code, len(r.content), r.url)
r.encoding = "euc-kr"
print(r.text[:300].replace("\n"," "))
import re
print("HAS", "예탁금" in r.text, re.findall(r"<table[^>]*>", r.text)[:5])
try:
    ts = pd.read_html(io.StringIO(r.text))
    for t in ts[:6]: print("TABLE", t.shape, list(t.columns)[:8]); print(t.head(4).to_string()[:600])
except Exception as e: print("ERR", e)
