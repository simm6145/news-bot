"""숫자(지표) 가져오기. 하나가 실패해도 나머지는 계속합니다."""
import datetime as dt
import re

# (표시 이름, 야후 파이낸스 코드, 종류)  종류: yield=금리(bp 변화), pct=등락률, won=원화 변화
US = [
    ("미 10년물", "^TNX", "yield"),
    ("S&P500", "^GSPC", "pct"),
    ("나스닥", "^IXIC", "pct"),
    ("SOX", "^SOX", "pct"),
    ("NVDA", "NVDA", "usd"),
    ("구리", "HG=F", "usd"),
    ("WTI", "CL=F", "usd"),
    ("VIX", "^VIX", "pct"),
    ("DXY", "DX-Y.NYB", "pct"),
]
KR = [
    ("코스피", "^KS11", "pct"),
    ("코스닥", "^KQ11", "pct"),
    ("원/달러", "KRW=X", "won"),
    ("나스닥100 선물", "NQ=F", "pct"),
]


def _fmt(name, last, prev, kind):
    chg = last - prev
    if kind == "yield":
        return f"{name} {last:.3f}%({chg*100:+.1f}bp)"
    if kind == "won":
        return f"{name} {last:,.1f}({chg:+.1f}원)"
    pct = chg / prev * 100 if prev else 0
    if kind == "usd":
        return f"{name} ${last:,.2f}({pct:+.2f}%)"
    return f"{name} {last:,.2f}({pct:+.2f}%)"


def _yahoo(items):
    import yfinance as yf
    out, last_dates = [], {}
    for name, code, kind in items:
        try:
            h = yf.Ticker(code).history(period="10d", auto_adjust=False)["Close"].dropna()
            if len(h) < 2:
                raise ValueError("자료 부족")
            out.append(_fmt(name, float(h.iloc[-1]), float(h.iloc[-2]), kind))
            last_dates[name] = h.index[-1].date()
        except Exception as e:
            print(f"  [지표 건너뜀] {name}: {type(e).__name__} {e}")
    return out, last_dates


def _us2y():
    """미 2년물 금리. CNBC에서 먼저, 안 되면 FRED(하루 늦음)."""
    import requests
    try:
        r = requests.get(
            "https://quote.cnbc.com/quote-html-webservice/restQuote/symbolType/symbol",
            params={"symbols": "US2Y", "requestMethod": "itv", "noform": "1", "partnerId": "2",
                    "fund": "1", "exthrs": "1", "output": "json"},
            headers={"User-Agent": "Mozilla/5.0"}, timeout=20,
        )
        q = r.json()["FormattedQuoteResult"]["FormattedQuote"][0]
        last = float(str(q["last"]).replace("%", ""))
        chg = float(str(q["change"]).replace("%", "").replace("UNCH", "0"))
        return [f"미 2년물 {last:.3f}%({chg*100:+.1f}bp)"]
    except Exception as e:
        print(f"  [지표] 미 2년물 CNBC 실패, FRED로 시도: {type(e).__name__} {e}")
    try:
        import io
        import pandas as pd
        r = requests.get("https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2", timeout=20)
        df = pd.read_csv(io.StringIO(r.text))
        df = df[pd.to_numeric(df.iloc[:, 1], errors="coerce").notna()]
        last, prev = float(df.iloc[-1, 1]), float(df.iloc[-2, 1])
        d = pd.Timestamp(df.iloc[-1, 0])
        return [f"미 2년물 {last:.2f}%({(last-prev)*100:+.0f}bp, {d:%m/%d})"]
    except Exception as e:
        print(f"  [지표 건너뜀] 미 2년물: {type(e).__name__} {e}")
        return []


def _krx_drv_flow(prod, start, end):
    """KRX [15007] 파생상품 투자자별 거래실적 일별 순매수(거래대금). 로그인 필요.
    prod: KR___FUK2I(코스피200 선물), KR___FUEQU(주식선물). {날짜: (기관, 외국인)} 단위 조원."""
    from pykrx.website.comm import webio  # noqa: F401  (KRX 로그인 세션 준비)
    from pykrx.website.comm.auth import get_auth_session
    s = get_auth_session().session
    r = s.post(
        "https://data.krx.co.kr/comm/bldAttendant/getJsonData.cmd",
        data={"bld": "dbms/MDC/STAT/standard/MDCSTAT13102", "locale": "ko_KR", "prodId": prod, "isuCd": prod,
              "isuCd2": "", "strtDd": start, "endDd": end, "inqTpCd": "2", "prtType": "AMT", "prtCheck": "SUN",
              "isuOpt": "ALL", "aggBasTpCd": "", "money": "1", "share": "1", "csvxls_isNo": "false"},
        headers={"User-Agent": "Mozilla/5.0", "X-Requested-With": "XMLHttpRequest",
                 "Referer": "https://data.krx.co.kr/contents/MDC/MDI/mdiLoader/index.cmd?menuId=MDC0201050302"},
        timeout=30,
    )
    num = lambda v: float(str(v).replace(",", "") or 0) / 1e12
    return {row["TRD_DD"].replace("/", ""): (num(row["A07"]), num(row["A12"])) for row in r.json()["output"]}


def _flows():
    """외국인·기관 수급.
    - 코스피 현물 (연속 매수/매도 일수 포함)
    - 3개 합산 = 코스피 현물 + 코스피200 선물 + 주식선물 (같은 날짜 기준)"""
    lines = []
    try:
        from pykrx import stock
        end = dt.date.today()
        start = end - dt.timedelta(days=14)
        s_, e_ = start.strftime("%Y%m%d"), end.strftime("%Y%m%d")
        df = stock.get_market_trading_value_by_date(s_, e_, "KOSPI")
        if df is None or df.empty:
            return []
        df = df.tail(5)
        f = df["외국인합계"] / 1e12
        g = df["기관합계"] / 1e12
        streak, sign = 0, (1 if f.iloc[-1] > 0 else -1)
        for v in reversed(f.tolist()):
            if (v > 0) == (sign > 0):
                streak += 1
            else:
                break
        word = "순매수" if sign > 0 else "순매도"
        day = df.index[-1].strftime("%Y%m%d")
        lines.append(f"코스피 현물: 외국인 {f.iloc[-1]:+.2f}조({streak}일 연속 {word}), 기관 {g.iloc[-1]:+.2f}조 ({day[4:6]}/{day[6:]})")
        try:
            k2 = _krx_drv_flow("KR___FUK2I", s_, e_).get(day, (0.0, 0.0))
            eq = _krx_drv_flow("KR___FUEQU", s_, e_).get(day, (0.0, 0.0))
            for name, spot, i in (("외국인", f.iloc[-1], 1), ("기관", g.iloc[-1], 0)):
                tot = spot + k2[i] + eq[i]
                lines.append(f"{name} 3개 합산 {tot:+.2f}조 (코스피 {spot:+.2f} / 코스피200선물 {k2[i]:+.2f} / 주식선물 {eq[i]:+.2f})")
        except Exception as e:
            print(f"  [지표 건너뜀] 선물 수급: {type(e).__name__} {e}")
    except Exception as e:
        print(f"  [지표 건너뜀] 외국인 수급: {type(e).__name__} {e}")
    return lines


def _deposit_credit():
    """고객예탁금·신용잔고 추이 (네이버 증시자금동향, 금융투자협회 자료, 1~2일 늦음). 단위 조원."""
    import io
    import pandas as pd
    import requests
    try:
        r = requests.get("https://finance.naver.com/sise/sise_deposit.naver",
                         headers={"User-Agent": "Mozilla/5.0"}, timeout=20)
        r.encoding = "euc-kr"
        tables = pd.read_html(io.StringIO(r.text))
        t = next(t for t in tables if "고객예탁금" in str(t.columns) or "고객예탁금" in t.to_string())
        rows = []
        for _, row in t.iterrows():
            vals = [str(v) for v in row.tolist()]
            if not re.match(r"\d{2}\.\d{2}\.\d{2}", vals[0]):
                continue
            nums = [float(v.replace(",", "")) for v in vals[1:5]]
            rows.append((vals[0], nums[0], nums[2]))  # 날짜, 고객예탁금(억), 신용잔고(억)
        if len(rows) < 2:
            raise ValueError(f"자료 부족: {t.head(3).to_string()}")
        d0, dep0, cr0 = rows[0]
        _, dep1, cr1 = rows[1]
        _, dep5, cr5 = rows[min(5, len(rows) - 1)]
        f = lambda x: x / 10000  # 억 → 조
        return [
            f"고객예탁금 {f(dep0):.1f}조(전일 {f(dep0-dep1):+.2f}조, 5일 {f(dep0-dep5):+.2f}조, {d0[3:]})",
            f"신용잔고 {f(cr0):.1f}조(전일 {f(cr0-cr1):+.2f}조, 5일 {f(cr0-cr5):+.2f}조, {d0[3:]})",
        ]
    except Exception as e:
        print(f"  [지표 건너뜀] 고객예탁금/신용잔고: {type(e).__name__} {e}")
        return []


def get_indicators(which, mock=False):
    """which: 'us' 또는 'kr'. (지표 글 목록, 마지막 거래일 사전)을 돌려줍니다."""
    if mock:
        from .mockdata import INDICATORS
        return INDICATORS[which], {}
    if which == "us":
        lines, dates = _yahoo(US)
        return lines[:1] + _us2y() + lines[1:], dates
    lines, dates = _yahoo(KR)
    return lines + _flows(), dates
