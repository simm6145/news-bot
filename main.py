"""뉴스·시황 봇 실행 파일.

  python main.py morning   → ① 미국 마감 정리 ② 국내 체크포인트 (아침)
  python main.py close     → 국내 마감 시황 (오후)
  python main.py weekend   → 주말 뉴스 정리 (일요일 저녁)
  python main.py topics    → 분야별 뉴스 (평일 07:30)

MOCK=1 이면 가짜 데이터로 시험, FORCE=1 이면 휴장일 검사를 건너뜁니다.
"""
import datetime as dt
import os
import re
import sys
from pathlib import Path

from newsbot import ai, telegram
from newsbot.markets import get_indicators
from newsbot.news import get_news

ROOT = Path(__file__).resolve().parent
NOTES = ROOT / "notes"
KST = dt.timezone(dt.timedelta(hours=9))
MOCK = os.environ.get("MOCK") == "1"
FORCE = os.environ.get("FORCE") == "1"

TITLES = {
    "us": "🇺🇸 {t} 미국 마감 정리",
    "kr_morning": "🇰🇷 {t} 국내 체크포인트",
    "kr_close": "🇰🇷 {t} 시황 (국내 마감)",
    "weekend": "🗞️ {t} 주말 뉴스 정리",
    "topics": "🗂️ {t} 분야별 뉴스",
    "weekend_topics": "🗂️ {t} 주말 분야별 뉴스",
}
TOPIC_KINDS = ("topics", "weekend_topics")


def _count_outlets(articles):
    """같은 소식을 다룬 언론사 수를 세어 제목 앞에 (N곳)을 붙임."""
    out = []
    for a in articles:
        srcs = {b["src"] for b in articles if b is a or _similar(a["title"], b["title"])}
        out.append({**a, "title": f"({len(srcs)}곳) {a['title']}"})
    out.sort(key=lambda a: -int(a["title"][1:a["title"].index("곳")]))
    return out


def _prev(kind):
    p = NOTES / f"latest_{kind}.txt"
    return p.read_text(encoding="utf-8") if p.exists() else ""


def _save(kind, text, now):
    if MOCK:
        return
    NOTES.mkdir(exist_ok=True)
    (NOTES / f"latest_{kind}.txt").write_text(text, encoding="utf-8")
    d = NOTES / now.strftime("%Y")
    d.mkdir(exist_ok=True)
    (d / f"{now:%m%d}_{kind}.txt").write_text(text, encoding="utf-8")


def _similar(a, b):
    """두 제목이 같은 소식인지 대략 판단 (글자 2개씩 묶은 조각이 많이 겹치면 같은 소식)."""
    import re as _re
    def grams(t):
        t = _re.sub(r"\[[^\]]*\]|[^0-9A-Za-z가-힣]", "", t.lower())
        return {t[i:i + 2] for i in range(len(t) - 1)}
    wrap = ("마감시황", "증시-마감", "오후 시황", "오전 시황", "장마감", "코스피 마감")
    if any(w in a for w in wrap) and any(w in b for w in wrap):  # 시황 종합 기사는 하나만
        return True
    ga, gb = grams(a), grams(b)
    return bool(ga and gb) and len(ga & gb) / min(len(ga), len(gb)) >= 0.45


def _esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


_SUB = re.compile(r"^(?![\[(])([^:\[\]]{1,15}?):\s*(.*)$")


def _to_html(body):
    """'- 소제목: 내용' 줄을 굵은 소제목 + '- 내용' 으로 (유튜브 요약과 같은 모양)."""
    out = []
    for ln in body.splitlines():
        s = ln.strip()
        if s.startswith("- "):
            m = _SUB.match(s[2:])
            if m and not re.search(r"\d$", m.group(1)):
                if out:
                    out.append("")
                out.append(f"<b>▪️ {_esc(m.group(1).strip())}</b>")
                rest = m.group(2).strip()
                parts = ([x.strip() for x in rest.split(", ")] if m.group(1).strip() == "지표"
                         else re.split(r"(?<=[^\d\s])\. +", rest))  # 문장마다 한 줄
                out += ["- " + _esc(x) for x in parts if x]
                continue
        out.append(_esc(ln))
    return "\n".join(out)


def _headlines(articles, ids, n_default=8, ko=None):
    picks = []
    for a in ([articles[i] for i in ids] if ids else articles[:n_default]):
        if not any(_similar(a["title"], p["title"]) for p in picks):  # 같은 소식은 하나만
            picks.append(a)
    if not picks:
        return ""
    lines = ["", "", "📰 헤드라인"]
    ko = ko or {}
    for k, a in enumerate(picks, 1):  # 링크는 넣지 않음 (사용자 12/16)
        lines.append(f"{k}. [{a['src']}] {ko.get(a['title'], a['title'])}")
    return "\n".join(lines)


def make(kind, ind_kind, news_kind, hours, per_feed=None):
    now = dt.datetime.now(KST)
    print(f"\n### {kind} 만들기 ({now:%Y-%m-%d %H:%M} KST)")
    indicators, dates = get_indicators(ind_kind, mock=MOCK, detail=(kind == "kr_close")) if ind_kind else ([], {})
    articles = get_news(news_kind, hours=hours, mock=MOCK, **({"per_feed": per_feed} if per_feed else {}))
    print(f"  지표 {len(indicators)}개, 기사 {len(articles)}건")
    if kind in TOPIC_KINDS:
        articles = _count_outlets(articles)

    extra = ""
    # 미국 마감 정리에서 변곡점 제외 (사용자 12/23: 변곡점은 PC 속보가 맡음)
    body, ids, ko = ai.write_note(kind, indicators, articles, _prev(kind), f"{now:%Y-%m-%d %H:%M}", extra)
    if body is None:
        if MOCK:
            from newsbot.mockdata import NOTES as MN
            body = MN.get(kind, "- (가짜) 요약 없음")
        else:
            body = "- (AI 요약을 만들지 못해 숫자와 헤드라인만 보냅니다)"
        if indicators:
            body = "- 지표: " + ", ".join(indicators) + "\n" + body

    # 모든 줄을 "- "로 시작하게 맞춤
    body = "\n".join(
        ("   " + ln.strip()) if ln.strip().startswith("↳") else
        ("- " + ln.lstrip("-•· ").strip()) if ln.strip() else ""
        for ln in body.splitlines()
    ).strip()
    head = TITLES[kind].format(t=f"{now:%y%m%d %H:%M}")
    if MOCK:
        head = "⚠️ [가짜 데이터 시험] 숫자와 뉴스는 모두 지어낸 것입니다\n\n" + head
    text = _esc(head) + "\n" + _to_html(body) + ("" if kind in TOPIC_KINDS else _esc(_headlines(articles, ids, ko=ko)))
    telegram.send_text(text, html=True)
    _save(kind, body, now)
    return dates


def korea_open_today():
    """오늘 국내 장이 열렸는지 (코스피 마지막 자료 날짜로 판단). 모르면 True."""
    try:
        _, dates = get_indicators("kr")
        d = dates.get("코스피")
        return d is None or d == dt.datetime.now(KST).date()
    except Exception:
        return True


def already_sent(kind):
    """GitHub 예약이 늦어지는 것에 대비해 여러 번 예약해 둠 → 오늘 이미 보냈으면 건너뜀."""
    if MOCK or FORCE or os.environ.get("DRY") == "1":
        return False
    now = dt.datetime.now(KST)
    if (NOTES / now.strftime("%Y") / f"{now:%m%d}_{kind}.txt").exists():
        print(f"오늘 {kind} 글은 이미 보냈습니다. 건너뜁니다.")
        return True
    return False


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "morning"
    if mode == "check":  # 지표 숫자만 확인 (AI·텔레그램 없음, 비용 0원)
        for w in ("us", "kr"):
            lines, dates = get_indicators(w, mock=MOCK)
            print(w, dates, *lines, sep="\n  ")
        return
    if already_sent({"morning": "kr_morning" if dt.datetime.now(KST).weekday() < 5 else "us", "close": "kr_close"}.get(mode, mode)):
        return
    if mode == "morning":
        wd = dt.datetime.now(KST).weekday()
        if wd != 0:  # 월요일 아침엔 밤사이 미국장이 없음 (토요일 아침에 이미 보냄)
            make("us", "us", "us", hours=16)
        if wd < 5:  # 토요일 아침은 미국 마감 정리만 (국내 장 없음)
            make("kr_morning", "kr", "kr", hours=16)
    elif mode == "close":
        if not (MOCK or FORCE) and not korea_open_today():
            print("오늘은 국내 휴장일로 보여 보내지 않습니다.")
            return
        make("kr_close", "kr", "kr", hours=9, per_feed=35)
    elif mode == "weekend":
        # 금요일 미국 마감(토 06시 KST) 이후 ~ 지금(일 21시). 여유 있게 40시간.
        make("weekend", None, "all", hours=40, per_feed=30)
    elif mode == "topics":
        # 평일 07:30. 월요일은 주말 포함(금 07:30 이후 72시간, 사용자 12/18), 나머지는 24시간
        monday = dt.datetime.now(KST).weekday() == 0
        make("topics", None, "topics", hours=72 if monday else 24, per_feed=25 if monday else 15)
    else:
        print("사용법: python main.py morning | close | weekend | topics")
        sys.exit(1)


if __name__ == "__main__":
    main()
