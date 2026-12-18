"""뉴스 모으기 (RSS). 실패한 출처는 건너뜁니다."""
import calendar
import datetime as dt
import html
import re

from .sources import FEEDS, MAX_PER_FEED, TOPIC_FEEDS

_TAG = re.compile(r"<[^>]+>")
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
GN_KW = {"finance": "증시", "economy": "경제", "international": "미국"}


def _clean(s, n=300):
    s = html.unescape(_TAG.sub(" ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:n]


def get_news(which, hours=20, mock=False, per_feed=MAX_PER_FEED):
    """which: 'us', 'kr', 'all'(둘 다), 'topics'(분야별). 최근 hours시간 기사 목록을 돌려줍니다."""
    if mock:
        from .mockdata import NEWS
        return NEWS["us"] + NEWS["kr"] if which == "all" else NEWS.get(which, NEWS["kr"])
    import feedparser
    import requests

    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)
    out, seen = [], set()
    for src, url, use in (TOPIC_FEEDS if which == "topics" else FEEDS):
        if which != "all" and use not in (which, "both"):
            continue
        if "when:1d" in url and hours > 24:  # 구글뉴스 검색 기간도 늘림
            url = url.replace("when:1d", f"when:{-(-hours // 24)}d")
        try:
            r = requests.get(url, timeout=20, headers=UA)
            if r.status_code == 429:  # 구글뉴스가 너무 잦다고 막으면 잠시 쉬고 한 번 더
                import time
                time.sleep(8)
                r = requests.get(url, timeout=20, headers=UA)
            if "news.google.com" in url:
                import time
                time.sleep(1.5)  # 구글뉴스 연속 요청 간격
            if r.status_code == 403 and "hankyung.com/feed/" in url:
                # 한경이 해외 서버(GitHub)를 막을 때: 구글뉴스에서 한경 기사 제목만 받음
                sec = url.rstrip("/").rsplit("/", 1)[-1]
                days = max(1, -(-hours // 24))
                url = (f"https://news.google.com/rss/search?q=site:hankyung.com/article+{GN_KW.get(sec, sec)}"
                       f"+when:{days}d&hl=ko&gl=KR&ceid=KR:ko")
                r = requests.get(url, timeout=20, headers=UA)
                print(f"  [뉴스] 한경 직접 접속 막힘 → 구글뉴스로 대신 받음 ({sec})")
            r.raise_for_status()
            feed = feedparser.parse(r.content)
            n = 0
            for e in feed.entries:
                t = e.get("published_parsed") or e.get("updated_parsed")
                when = dt.datetime.fromtimestamp(calendar.timegm(t), dt.timezone.utc) if t else None
                if when and when < cutoff:
                    continue
                title = _clean(e.get("title"), 200)
                title = re.sub(r"\s+-\s+(Reuters|Bloomberg(\.com)?|WSJ|The Wall Street Journal|Financial Times|FT|한국경제|한경닷컴|이데일리)$", "", title)
                s_ = src
                if use == "topics" and "news.google.com" in url:  # "제목 - 언론사" → 언론사를 출처로
                    m = re.search(r"\s+-\s+([^-]{1,25})$", title)
                    if m:
                        s_, title = m.group(1).strip(), title[:m.start()].strip()
                if not title or title in seen:
                    continue
                seen.add(title)
                summary = "" if "news.google.com" in url else _clean(e.get("summary"))
                out.append({"src": s_, "title": title, "summary": summary, "link": e.get("link", ""), "when": when})
                n += 1
                if n >= per_feed:
                    break
            print(f"  [뉴스] {src}: {n}건")
        except Exception as e:
            print(f"  [뉴스 건너뜀] {src} {url[:60]}: {type(e).__name__} {e}")
    return out
