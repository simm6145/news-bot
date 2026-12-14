import re
from pykrx.website.comm import webio
from pykrx.website.comm.auth import get_auth_session
k = get_auth_session(); s = k.session
h = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd"}
t = s.get("https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201050302", headers=h).text
for m in re.finditer(r"menuId=(MDC\d+)'[^>]*><span class=\"menu-name\" data-menu-name=\"([^\"]*(?:예탁|신용|자금|융자|투자자별)[^\"]*)\" data-screen-no=\"(\d*)\"", t): print("MENU", m.groups())
i = t.find("SCREN_ID"); print("SRC", t[max(0,i-1500):i+600].replace("\n"," ")[:2100])
for n in list(range(125, 140)):
    u = f"https://data.krx.co.kr/contents/MDC/STAT/standard/MDCSTAT{n:03d}.jsp"
    x = s.get(u, headers=h).text
    title = re.findall(r"<h2[^>]*>([^<]{2,40})<|class=\"tit[^\"]*\"[^>]*>([^<]{2,40})<", x)[:2]
    blds = sorted(set(re.findall(r"MDCSTAT\d{5}", x)))
    print("JSP", n, len(x), title, blds)
