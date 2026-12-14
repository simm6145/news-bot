from pykrx.website.comm import webio
from pykrx.website.comm.auth import get_auth_session
s = get_auth_session().session
h = {"User-Agent": "Mozilla/5.0", "Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201050302", "X-Requested-With": "XMLHttpRequest"}
for prod in ["KR___FUEQU","KR___FUK2I"]:
    for extra in [{"prodId":prod,"isuCd":prod},{"prodId":"","isuCd":prod}]:
        d = {"bld":"dbms/MDC/STAT/standard/MDCSTAT13102","locale":"ko_KR","isuCd2":"","strtDd":"20261208","endDd":"20261214",
             "inqTpCd":"2","prtType":"AMT","prtCheck":"SUN","isuOpt":"ALL","aggBasTpCd":"","money":"3","share":"1","csvxls_isNo":"false", **extra}
        r = s.post("https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd", data=d, headers=h)
        print("RES", extra, r.text[:700])
