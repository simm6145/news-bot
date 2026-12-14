import re
from pykrx.website.comm import webio
from pykrx.website.comm.auth import get_auth_session
s = get_auth_session().session
h = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201050302", "X-Requested-With": "XMLHttpRequest"}
r = s.get("https://data.krx.co.kr/comm/bldAttendant/executeForResourceBundle.cmd", params={"baseName":"krx.mdc.i18n.component","key":"B173.bld","locale":"ko"}, headers=h)
print("OPTS", r.text[:1500])
x = re.sub(r"\s+"," ", s.get("https://data.krx.co.kr/contents/MDC/STAT/standard/MDCSTAT131.jsp", headers={"User-Agent":"Mozilla/5.0"}).text)
i = x.find('jsGrid_MDCSTAT131_1'); print("HEAD", x[i:i+1800])
for prod in ["KRDRVFUEQU","KRDRVFUK2I"]:
    d = {"bld":"dbms/MDC/STAT/standard/MDCSTAT13102","locale":"ko_KR","prodId":prod,"isuCd":prod,"isuCd2":"","strtDd":"20261208","endDd":"20261214",
         "inqTpCd":"2","prtType":"AMT","prtCheck":"SUN","isuOpt":"ALL","aggBasTpCd":"","money":"3","share":"1","csvxls_isNo":"false"}
    r = s.post("https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd", data=d, headers=h)
    print("RES", prod, r.text[:1500])
