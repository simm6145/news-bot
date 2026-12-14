import re, requests, json
h={"User-Agent": "Mozilla/5.0"}
r = requests.get("https://stock.naver.com/market/stock/kr/deposit", headers=h, timeout=20)
t=r.text
print("NEXT", "__NEXT_DATA__" in t)
for m in sorted(set(re.findall(r'https?://[a-zA-Z0-9.\-]*(?:api|stock)[a-zA-Z0-9.\-/]*', t)))[:40]: print("URL", m)
i=t.find("deposit"); 
for m in re.finditer(r'.{0,120}(?:eposit|예탁).{0,200}', t): print("CTX", m.group(0)[:320]); 
js=[s for s in re.findall(r'src="([^"]+\.js)"', t)]
print("JS", js[:30])
hits=set()
for s in js:
    u = s if s.startswith("http") else "https://stock.naver.com"+s
    try:
        c=requests.get(u,headers=h,timeout=20).text
        for m in re.findall(r'["\'`]([^"\'`]{0,80}[Dd]eposit[^"\'`]{0,80})["\'`]', c): hits.add(m)
    except Exception as e: pass
for x in sorted(hits)[:60]: print("JSHIT", x)
