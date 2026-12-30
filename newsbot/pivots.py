"""밤사이 나스닥100 선물(NQ=F) 5분봉 변곡점 + 같은 구간 다른 자산 움직임 (야후)."""
import datetime as dt

KST = dt.timezone(dt.timedelta(hours=9))
# 변곡점 기준: 그 시간 동안 (최고-최저) 폭의 PIVOT_SHARE 만큼 흐름에서 벗어나면 변곡점 (0.15~1.0%)
# 방향 전환뿐 아니라 같은 방향의 가속·둔화도 잡음
PIVOT_SHARE = 0.2
PIVOT_MIN, PIVOT_MAX = 0.15, 1.0
MAX_PIVOTS = 10
CROSS = [("달러", "DX-Y.NYB", "pct"), ("금", "GC=F", "pct"), ("WTI", "CL=F", "pct"),
         ("10년", "^TNX", "bp"), ("2년", "ZT=F", "bp2y")]
CROSS_SHARE = 0.3
CROSS_MIN = {"pct": 0.1, "bp": 1.5, "bp2y": 1.5}


def _series(yf, code, start, end):
    df = yf.Ticker(code).history(start=start, end=end, interval="5m")
    if df is None or len(df) < 5:
        return []
    return [(i.tz_convert(KST), float(c)) for i, c in df["Close"].dropna().items()]


def _at(series, t):
    v = None
    for ts, c in series:
        if ts > t:
            break
        v = c
    return v


def _cross_text(cross, t0, t1):
    parts = []
    for name, code, how in CROSS:
        ser = cross.get(name)
        if not ser:
            continue
        a, b = _at(ser, t0), _at(ser, t1)
        if a is None or b is None or (t1 - ser[-1][0]) > dt.timedelta(minutes=30):
            continue  # 장이 닫혀 값이 없는 시간대(예: 10년물 장외)는 뺌
        vals = [c for _, c in ser]
        if how == "pct":
            mv, full, txt = (b / a - 1) * 100, (max(vals) / min(vals) - 1) * 100, "{:+.1f}%"
        elif how == "bp":
            mv, full, txt = (b - a) * 100, (max(vals) - min(vals)) * 100, "{:+.0f}bp"
        else:
            mv, full, txt = -(b / a - 1) * 100 * 53, (max(vals) / min(vals) - 1) * 100 * 53, "약{:+.0f}bp"
        if abs(mv) >= CROSS_MIN[how] and abs(mv) >= full * CROSS_SHARE:
            parts.append(f"{name} " + txt.format(mv))
    return " · ".join(parts)


ACCEL_SHARE, ACCEL_MIN, MAX_ACCEL = 0.8, 0.20, 4  # 강화 구간: 15분 변화가 기준×0.8 이상, 최대 4개


def overnight_pivots(now=None):
    """어젯밤 21:00 ~ 오늘 06:15(KST) 나스닥100 선물 변곡점 글. 실패하면 ""."""
    now = now or dt.datetime.now(KST)
    end = now.replace(hour=6, minute=15, second=0, microsecond=0)
    if now < end:
        end = now
    start = (end - dt.timedelta(days=1)).replace(hour=21, minute=0)
    try:
        import yfinance as yf
        closes = _series(yf, "NQ=F", start, end)
        if len(closes) < 20:
            print("  [변곡점] 나스닥 선물 자료 부족")
            return ""
        cross = {}
        for name, code, how in CROSS:
            try:
                cross[name] = _series(yf, code, start, end)
            except Exception as e:
                print(f"  [변곡점] {name} 실패: {type(e).__name__}")
    except Exception as e:
        print(f"  [변곡점] 실패: {type(e).__name__} {e}")
        return ""
    base = closes[0][1]
    ys = [(c / base - 1) * 100 for _, c in closes]
    rng = max(ys) - min(ys)
    th = min(PIVOT_MAX, max(PIVOT_MIN, rng * PIVOT_SHARE))
    idx = [0, len(ys) - 1]
    while len(idx) - 2 < MAX_PIVOTS:
        best, at = 0.0, None
        for a, b in zip(idx, idx[1:]):
            for k in range(a + 1, b):
                d = abs(ys[k] - (ys[a] + (ys[b] - ys[a]) * (k - a) / (b - a)))
                if d > best:
                    best, at = d, k
        if at is None or best < th:
            break
        idx = sorted(idx + [at])
    segs = [(ys[b] - ys[a], max(5, int((closes[b][0] - closes[a][0]).total_seconds() // 60))) for a, b in zip(idx, idx[1:])]
    items = []  # (봉 번호, 글, 구간 끝 봉 번호)
    for j, k in enumerate(idx[:-1]):
        chg, mins = segs[j]
        if j == 0:
            kind = "상승 시작" if chg > 0 else "하락 시작"
        else:
            prev, pm = segs[j - 1]
            if (prev > 0) != (chg > 0):
                kind = "상승 전환" if chg > 0 else "하락 전환"
            else:
                kind = ("상승" if chg > 0 else "하락") + (" 가속" if abs(chg) / mins > abs(prev) / pm else " 둔화")
        items.append((k, f"- [{closes[k][0]:%H:%M}] {kind} (이후 {mins}분간 {chg:+.1f}%)", idx[j + 1]))
    # 강화 구간: 큰 흐름 안에서 15분(3봉) 동안 기준의 80% 이상 움직인 곳 (사용자 12/19)
    ath = max(ACCEL_SHARE * th, ACCEL_MIN)
    hot = [t for t in range(3, len(ys)) if abs(ys[t] - ys[t - 3]) >= ath]
    groups, cur = [], []
    for t in hot:
        if cur and (t - cur[-1] > 1 or (ys[t] - ys[t - 3] > 0) != (ys[cur[-1]] - ys[cur[-1] - 3] > 0)):
            groups.append(cur)
            cur = []
        cur.append(t)
    if cur:
        groups.append(cur)
    acc = []
    for g in groups:
        a, b = g[0] - 3, g[-1]
        if any(abs((closes[a][0] - closes[k][0]).total_seconds()) <= 900 for k in idx[1:-1]):
            continue
        chg = ys[b] - ys[a]
        seg = next((segs[j][0] for j, (x, y) in enumerate(zip(idx, idx[1:])) if x <= a < y), chg)
        if (chg > 0) == (seg > 0):
            kind = "상승 강화" if chg > 0 else "하락 강화"
        else:
            kind = "일시 반등" if chg > 0 else "일시 하락"
        mins = int((closes[b][0] - closes[a][0]).total_seconds() // 60)
        st = max(range(a + 1, b + 1), key=lambda t: abs(ys[t] - ys[t - 1]))  # 가장 가파른 5분
        acc.append((abs(chg), (a, f"- [{closes[a][0]:%H:%M}] {kind} ({mins}분 {chg:+.1f}%, 가장 가파른 때 {closes[st - 1][0]:%H:%M})", b)))
    acc = [x for _, x in sorted(acc, reverse=True)[:min(MAX_ACCEL, max(0, 10 - len(items)))]]
    lines = []
    for k, text, e in sorted(items + acc):
        lines.append(text)
        ct = _cross_text(cross, closes[k][0], closes[e][0])
        if ct:
            lines.append(f"    같은 구간: {ct}")
    print(f"  [변곡점] 변동폭 {rng:.2f}% → 기준 {th:.2f}%, {len(idx) - 1}개")
    return (f"[나스닥100 선물 변곡점] (5분봉, 한국 시각, 밤사이 변동폭 {rng:.2f}% × 0.2 = 기준 {th:.2f}%, '강화/일시'는 큰 흐름 안의 15분 급변 구간(기준×0.8 이상), '같은 구간'은 그 구간 동안 눈에 띄게 같이 움직인 자산만)\n"
            + "\n".join(lines))
