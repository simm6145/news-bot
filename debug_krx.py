import re, json
from pykrx.website.comm import webio
from pykrx.website.comm.auth import get_auth_session
s = get_auth_session().session
x = s.get("https://data.krx.co.kr/contents/MDC/STAT/standard/MDCSTAT131.jsp", headers={"User-Agent":"Mozilla/5.0"}).text
i = x.find("MDCSTAT13101"); print("JS", x[max(0,i-2500):i+300].replace("\n"," ")[:2800])
h = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201050302", "X-Requested-With": "XMLHttpRequest"}
for bld, inq in [("MDCSTAT13101","1"),("MDCSTAT13102","2")]:
    for prod in ["KRDRVFUEQU","KRDRVFUK2I"]:
        d = {"bld": f"dbms/MDC/STAT/standard/{bld}", "locale":"ko_KR", "prodId": prod, "strtDd":"20261208", "endDd":"20261214",
             "inqTpCd": inq, "trdVolVal":"2", "askBid":"3", "isuOpt":"ALL", "money":"3", "csvxls_isNo":"false"}
        r = s.post("https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd", data=d, headers=h)
        print("RES", bld, prod, r.status_code, r.text[:900])
