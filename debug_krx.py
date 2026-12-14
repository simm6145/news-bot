import re
from pykrx.website.comm import webio
from pykrx.website.comm.auth import get_auth_session
s = get_auth_session().session
h = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd"}
for n in range(125, 175):
    x = s.get(f"https://data.krx.co.kr/contents/MDC/STAT/standard/MDCSTAT{n:03d}.jsp", headers=h).text
    if "투자자" in x or "15007" in x:
        print("HIT", n, sorted(set(re.findall(r"MDCSTAT\d{5}", x))))
        for m in re.finditer(r"bld[^\n]{0,120}|name=\"(\w+)\"[^>]{0,80}value=\"([^\"]*)\"|data:\s*\{[^}]{0,400}\}|\.serialize[^\n]{0,80}|<option[^>]*value=\"([^\"]*)\"[^>]*>([^<]{1,25})<", x):
            print("  ", m.group(0)[:300].replace("\n"," "))
