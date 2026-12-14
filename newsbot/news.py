"""뉴스 모으기 (RSS). 실패한 출처는 건너뜁니다."""
import calendar
import datetime as dt
import html
import re

from .sources import FEEDS, MAX_PER_FEED

_TAG = re.compile(r"<[^>]+>")


def _clean(s, n=300):
    s = html.unescape(_TAG.sub(" ", s or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s[:n]


def get_news(which, hours=20, mock=False):
    """which: 'us' 또는 'kr'. 최근 hours시간 기사 목록을 돌려줍니다."""
    if mock:
        from .mockdata import NEWS
        return NEWS[which]
    import feedparser
    import requests

    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=hours)
    out, seen = [], set()
    for src, url, use in FEEDS:
        if use not in (which, "both"):
            continue
        try:
            r = requests.get(url, timeout=20, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"})
            r.raise_for_status()
            feed = feedparser.parse(r.content)
            n = 0
            for e in feed.entries:
                t = e.get("published_parsed") or e.get("updated_parsed")
                when = dt.datetime.fromtimestamp(calendar.timegm(t), dt.timezone.utc) if t else None
                if when and when < cutoff:
                    continue
                title = _clean(e.get("title"), 200)
                title = re.sub(r"\s+-\s+(Reuters|Bloomberg(\.com)?)$", "", title)
                if not title or title in seen:
                    continue
                seen.add(title)
                summary = "" if "news.google.com" in url else _clean(e.get("summary"))
                out.append({"src": src, "title": title, "summary": summary, "link": e.get("link", "")})
                n += 1
                if n >= MAX_PER_FEED:
                    break
            print(f"  [뉴스] {src}: {n}건")
        except Exception as e:
            print(f"  [뉴스 건너뜀] {src} {url[:60]}: {type(e).__name__} {e}")
    return out
