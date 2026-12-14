"""숫자(지표) 가져오기. 하나가 실패해도 나머지는 계속합니다."""
import datetime as dt

# (표시 이름, 야후 파이낸스 코드, 종류)  종류: yield=금리(bp 변화), pct=등락률, won=원화 변화
US = [
    ("미 10년물", "^TNX", "yield"),
    ("미 2년물", "2YY=F", "yield"),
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


def _foreign_flow():
    """국내 외국인/기관 순매수(코스피, 최근 5거래일). 실패하면 빈 값."""
    try:
        from pykrx import stock
        end = dt.date.today()
        start = end - dt.timedelta(days=14)
        df = stock.get_market_trading_value_by_date(start.strftime("%Y%m%d"), end.strftime("%Y%m%d"), "KOSPI")
        if df is None or df.empty:
            return []
        df = df.tail(5)
        f = df["외국인합계"] / 1e12
        g = df["기관합계"] / 1e12
        streak = 0
        sign = 1 if f.iloc[-1] > 0 else -1
        for v in reversed(f.tolist()):
            if (v > 0) == (sign > 0):
                streak += 1
            else:
                break
        word = "순매수" if sign > 0 else "순매도"
        return [
            f"외국인 {f.iloc[-1]:+.2f}조({streak}일 연속 {word}, {df.index[-1]:%m/%d} 기준)",
            f"기관 {g.iloc[-1]:+.2f}조",
        ]
    except Exception as e:
        print(f"  [지표 건너뜀] 외국인 수급: {type(e).__name__} {e}")
        return []


def get_indicators(which, mock=False):
    """which: 'us' 또는 'kr'. (지표 글 목록, 마지막 거래일 사전)을 돌려줍니다."""
    if mock:
        from .mockdata import INDICATORS
        return INDICATORS[which], {}
    if which == "us":
        return _yahoo(US)
    lines, dates = _yahoo(KR)
    return lines + _foreign_flow(), dates
