"""뉴스 출처 목록. 주소가 바뀌면 여기만 고치면 됩니다.
'kr'은 국내 글, 'us'는 미국 글에 씁니다."""

# (출처 이름, 주소, 용도)
FEEDS = [
    # 국내 신문 (기사 제목 + 요약 제공)
    ("한경", "https://www.hankyung.com/feed/finance", "kr"),
    ("한경", "https://www.hankyung.com/feed/economy", "kr"),
    ("한경", "https://www.hankyung.com/feed/international", "us"),
    ("매경", "https://www.mk.co.kr/rss/50200011/", "kr"),   # 증권
    ("매경", "https://www.mk.co.kr/rss/30100041/", "kr"),   # 경제
    ("매경", "https://www.mk.co.kr/rss/30300018/", "us"),   # 국제
    ("연합인포맥스", "https://news.einfomax.co.kr/rss/allArticle.xml", "both"),
    ("이데일리", "https://rss.edaily.co.kr/stock_news.xml", "kr"),     # 증권
    ("이데일리", "https://rss.edaily.co.kr/economy_news.xml", "kr"),   # 경제
    # CNBC (무료, 제목+요약)
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "us"),   # 주요 뉴스
    ("CNBC", "https://www.cnbc.com/id/20910258/device/rss/rss.html", "us"),    # 경제
    ("CNBC", "https://www.cnbc.com/id/10000664/device/rss/rss.html", "us"),    # 금융·시장
    # 해외 (본문 유료라 제목만. 구글뉴스 검색으로 최근 1일 제목을 모읍니다)
    ("로이터", "https://news.google.com/rss/search?q=site:reuters.com+(markets+OR+Fed+OR+stocks+OR+Treasury)+when:1d&hl=en-US&gl=US&ceid=US:en", "us"),
    ("블룸버그", "https://news.google.com/rss/search?q=site:bloomberg.com+(markets+OR+Fed+OR+stocks+OR+bonds)+when:1d&hl=en-US&gl=US&ceid=US:en", "us"),
    ("WSJ", "https://news.google.com/rss/search?q=site:wsj.com+(markets+OR+Fed+OR+stocks+OR+Treasury+OR+economy)+when:1d&hl=en-US&gl=US&ceid=US:en", "us"),
    ("FT", "https://news.google.com/rss/search?q=site:ft.com+(markets+OR+Fed+OR+stocks+OR+bonds+OR+economy)+when:1d&hl=en-US&gl=US&ceid=US:en", "us"),
]

# 한 출처당 최대 몇 건을 AI에게 넘길지
MAX_PER_FEED = 20   # 출처가 늘어서 25→20 (비용 유지)
