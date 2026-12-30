"""숫자(지표) 가져오기. 하나가 실패해도 나머지는 계속합니다."""
import datetime as dt
import re

# (표시 이름, 야후 파이낸스 코드, 종류)  종류: yield=금리(bp 변화), pct=등락률, won=원화 변화
US = [
    ("S&P500", "^GSPC", "pct"),  # 지수 먼저, 금리 다음 (사용자 12/23)
    ("나스닥", "^IXIC", "pct"),
    ("미 10년물", "^TNX", "yield"),
    ("SOX", "^SOX", "pct"),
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
    """마지막 값과 '직전 거래일' 종가로 등락을 계산합니다.

    12/24 미국 마감 정리에서 야후 일봉에 12/22 줄이 빠져 등락이 이틀치로 계산된 일이 있었음
    → 직전 종가는 야후 시세(quote)의 regularMarketPreviousClose를 먼저 쓰고,
      일봉은 같은 날짜 중복을 없앤 뒤 예비로만 씁니다. 둘이 다르면 로그에 남깁니다.
    """
    import yfinance as yf
    out, last_dates = [], {}
    for name, code, kind in items:
        try:
            t = yf.Ticker(code)
            h = t.history(period="10d", auto_adjust=False)["Close"].dropna()
            h = h[~h.index.normalize().duplicated(keep="last")]
            if len(h) < 2:
                raise ValueError("자료 부족")
            last, prev = float(h.iloc[-1]), float(h.iloc[-2])
            src = f"일봉 {h.index[-2].date()}→{h.index[-1].date()}"
            try:
                q = t.info or {}
                qp, ql = q.get("regularMarketPreviousClose"), q.get("regularMarketPrice")
                if qp and ql:
                    if abs(float(ql) / last - 1) > 0.0005 or abs(float(qp) / prev - 1) > 0.0005:
                        print(f"  [지표 차이] {name}: 일봉 {prev:.4f}→{last:.4f} / 시세 {float(qp):.4f}→{float(ql):.4f} ({src}) → 시세 사용")
                    last, prev, src = float(ql), float(qp), "시세"
            except Exception as e:
                print(f"  [시세 못 받음, 일봉 사용] {name}: {type(e).__name__} {e}")
            print(f"  {name}: {prev:.4f}→{last:.4f} ({src})")
            out.append(_fmt(name, last, prev, kind))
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


def _intraday_kospi():
    """코스피 장중 흐름(5분봉): 시가, 저점·고점 시각, 종가, 저점 대비 반등폭."""
    import yfinance as yf
    try:
        df = yf.Ticker("^KS11").history(period="1d", interval="5m")["Close"].dropna()
        if len(df) < 10:
            return []
        kst = dt.timezone(dt.timedelta(hours=9))
        idx = [t.tz_convert(kst) for t in df.index]
        vals = [float(v) for v in df]
        daily = yf.Ticker("^KS11").history(period="10d")["Close"].dropna()
        prev = float(daily.iloc[-2])
        vals[-1] = float(daily.iloc[-1])  # 5분봉 마지막 값은 동시호가 전이라 공식 종가로 바꿈
        lo = min(range(len(vals)), key=lambda i: vals[i])
        hi = max(range(len(vals)), key=lambda i: vals[i])
        p = lambda v: f"{(v / prev - 1) * 100:+.2f}%"
        line = (f"코스피 장중: 시가 {vals[0]:,.0f}({p(vals[0])}) → 저점 {vals[lo]:,.0f}({p(vals[lo])}, {idx[lo]:%H:%M})"
                f" / 고점 {vals[hi]:,.0f}({p(vals[hi])}, {idx[hi]:%H:%M}) → 종가 {vals[-1]:,.0f}({p(vals[-1])}),"
                f" 저점 대비 {(vals[-1] / vals[lo] - 1) * 100:+.2f}%")
        # 30분 단위 흐름 (어디서 급락·반등했는지)
        steps = []
        for i in range(0, len(vals), 6):
            steps.append(f"{idx[i]:%H:%M} {p(vals[i])}")
        return [line, "코스피 30분 흐름: " + " / ".join(steps)]
    except Exception as e:
        print(f"  [지표 건너뜀] 코스피 장중: {type(e).__name__} {e}")
        return []


def _sectors():
    """코스피 업종지수 등락 상위·하위 5개 (KRX)."""
    try:
        from pykrx import stock
        d = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y%m%d")
        df = stock.get_index_price_change(d, d, "KOSPI")
        if df is None or df.empty:
            return []
        col = "등락률"
        df = df[~df.index.astype(str).str.contains("코스피|KOSPI|대형|중형|소형")].sort_values(col)
        f = lambda r: ", ".join(f"{n} {v:+.2f}%" for n, v in r[col].items())
        return [f"업종 하락 상위: {f(df.head(5))}", f"업종 상승 상위: {f(df.tail(5).iloc[::-1])}"]
    except Exception as e:
        print(f"  [지표 건너뜀] 업종 등락: {type(e).__name__} {e}")
        return []


def _kr_yields():
    """국고채 금리와 장단기차 (KRX 장외 최종호가). 10년-3년, 10년-가장 짧은 만기(1년/CD 등)."""
    try:
        from pykrx import bond
        d = dt.datetime.now(dt.timezone(dt.timedelta(hours=9))).strftime("%Y%m%d")
        df = bond.get_otc_treasury_yields(d)
        print("  [국고채 표]", ", ".join(f"{i}={float(r.iloc[0])}" for i, r in df.iterrows()))
        def get(key):
            hit = [i for i in df.index if key in str(i)]
            if not hit:
                return None
            row = df.loc[hit[0]]
            return str(hit[0]), float(row.iloc[0]), float(row.iloc[1])
        y10, y3 = get("국고채 10년") or get("10년"), get("국고채 3년") or get("3년")
        shorts = [get(k) for k in ("국고채 1년", "CD", "통안")]
        short = next((x for x in shorts if x), None)
        sp = lambda a, b: f"{(a[1] - b[1]) * 100:+.1f}bp({'역전' if a[1] < b[1] else '정상'})"
        line = f"국고 3년 {y3[1]:.3f}%({y3[2] * 100:+.1f}bp), 10년 {y10[1]:.3f}%({y10[2] * 100:+.1f}bp), 10년-3년 {sp(y10, y3)}"
        if short:
            line += f", {short[0]} {short[1]:.3f}%, 10년-{short[0]} {sp(y10, short)}"
        return [line]
    except Exception as e:
        print(f"  [지표 건너뜀] 국고채 금리: {type(e).__name__} {e}")
        return []


def get_indicators(which, mock=False, detail=False):
    """which: 'us' 또는 'kr'. (지표 글 목록, 마지막 거래일 사전)을 돌려줍니다."""
    if mock:
        from .mockdata import INDICATORS
        return INDICATORS[which], {}
    if which == "us":
        lines, dates = _yahoo(US)
        i = next((k + 1 for k, ln in enumerate(lines) if ln.startswith("미 10년물")), len(lines))
        return lines[:i] + _us2y() + lines[i:], dates
    lines, dates = _yahoo(KR)
    extra = (_intraday_kospi() + _sectors() + _kr_yields()) if detail else []
    return lines + _flows() + extra, dates
