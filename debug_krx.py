import re
from pykrx.website.comm import webio
from pykrx.website.comm.auth import get_auth_session
k = get_auth_session()
s = k.session if hasattr(k, "session") else k
print("AUTH", getattr(k, "is_authenticated", None))
h = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.krx.co.kr/contents/MDC/MAIN/main/index.cmd"}
t = s.get("https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201050302", headers=h).text
print("TITLE", re.findall(r"<title>([^<]*)", t))
cmds = sorted(set(re.findall(r"/contents/MDC/[A-Za-z/]+/MDCSTAT\d+[_A-Z0-9]*\.cmd", t)))
print("CMDS", cmds)
for m in re.finditer(r".{0,100}(?:MDCSTAT|screen|15007|bld).{0,150}", t): print("CTX", m.group(0)[:260])
for c in cmds[:5]:
    u = "https://data.krx.co.kr" + c
    x = s.get(u, headers=h).text
    print("PAGE", c, len(x))
    for m in sorted(set(re.findall(r"dbms/MDC/STAT/[A-Za-z/]+/MDCSTAT\d+", x))): print("  BLD", m)
    for m in re.finditer(r"name=\"([a-zA-Z_]+)\"[^>]*value=\"([^\"]*)\"", x): print("  PARAM", m.group(1), m.group(2)[:30])
    for m in re.finditer(r"<option[^>]*value=\"([^\"]*)\"[^>]*>([^<]{1,30})<", x): print("  OPT", m.group(1), m.group(2))
