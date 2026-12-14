import re
from pykrx.website.comm import webio
from pykrx.website.comm.auth import get_auth_session
s = get_auth_session().session
x = s.get("https://data.krx.co.kr/contents/MDC/STAT/standard/MDCSTAT131.jsp", headers={"User-Agent":"Mozilla/5.0"}).text
x = re.sub(r"\s+", " ", x)
i = x.find("bld: 'dbms/MDC/STAT/standard/MDCSTAT13101'")
print("JS1", x[i-3000:i+600])
f = x.find("<form"); print("FORM", x[f:f+3500])
