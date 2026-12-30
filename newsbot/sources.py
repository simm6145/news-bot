"""뉴스 출처 목록. 주소가 바뀌면 여기만 고치면 됩니다.
'kr'은 국내 글, 'us'는 미국 글에 씁니다."""

# (출처 이름, 주소, 용도)
FEEDS = [
    # 국내 신문 (기사 제목 + 요약 제공)
    ("한경", "https://www.hankyung.com/feed/finance", "kr"),
    ("한경", "https://www.hankyung.com/feed/economy", "kr"),
    ("매경", "https://www.mk.co.kr/rss/50200011/", "kr"),   # 증권
    ("매경", "https://www.mk.co.kr/rss/30100041/", "kr"),   # 경제
    ("연합인포맥스", "https://news.einfomax.co.kr/rss/allArticle.xml", "kr"),
    # 미국 마감 정리('us')는 미국 언론사만 씀 (사용자 12/16)
    # 이데일리는 RSS가 해외 서버 접속을 끊어서 구글뉴스로 제목만
    ("이데일리", "https://news.google.com/rss/search?q=site:edaily.co.kr+(증시+OR+코스피+OR+특징주+OR+수급)+when:1d&hl=ko&gl=KR&ceid=KR:ko", "kr"),
    ("이데일리", "https://news.google.com/rss/search?q=site:edaily.co.kr+(경제+OR+금리+OR+환율+OR+정책)+when:1d&hl=ko&gl=KR&ceid=KR:ko", "kr"),
    # CNBC (무료, 제목+요약)
    ("CNBC", "https://www.cnbc.com/id/100003114/device/rss/rss.html", "us"),   # 주요 뉴스
    # 해외 (본문 유료라 제목만. 구글뉴스 검색으로 최근 1일 제목을 모읍니다)
    ("로이터", "https://news.google.com/rss/search?q=site:reuters.com+(markets+OR+Fed+OR+stocks+OR+Treasury)+when:1d&hl=en-US&gl=US&ceid=US:en", "us"),
    ("블룸버그", "https://news.google.com/rss/search?q=site:bloomberg.com+(markets+OR+Fed+OR+stocks+OR+bonds)+when:1d&hl=en-US&gl=US&ceid=US:en", "us"),
    ("WSJ", "https://news.google.com/rss/search?q=site:wsj.com+(markets+OR+Fed+OR+stocks+OR+Treasury+OR+economy)+when:1d&hl=en-US&gl=US&ceid=US:en", "us"),
    ("FT", "https://news.google.com/rss/search?q=site:ft.com+(markets+OR+Fed+OR+stocks+OR+bonds+OR+economy)+when:1d&hl=en-US&gl=US&ceid=US:en", "us"),
]

# 분야별 뉴스('topics', 평일 07:30·일요일 밤). 시황(증시) 말고 산업·정치·경제·사회.
# 구글뉴스 '주요 뉴스' 묶음은 여러 언론사 기사가 섞여 와서 "많이 다룬 소식"을 세는 데 씀.
TOPIC_FEEDS = [
    ("연합뉴스", "https://www.yna.co.kr/rss/politics.xml", "topics"),
    ("연합뉴스", "https://www.yna.co.kr/rss/industry.xml", "topics"),
    ("연합뉴스", "https://www.yna.co.kr/rss/economy.xml", "topics"),
    ("연합뉴스", "https://www.yna.co.kr/rss/society.xml", "topics"),
    ("구글뉴스", "https://news.google.com/rss/headlines/section/topic/NATION?hl=ko&gl=KR&ceid=KR:ko", "topics"),
    ("구글뉴스", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=ko&gl=KR&ceid=KR:ko", "topics"),
    ("구글뉴스", "https://news.google.com/rss/search?q=(정치+OR+국회+OR+대통령실)+when:1d&hl=ko&gl=KR&ceid=KR:ko", "topics"),
    ("구글뉴스", "https://news.google.com/rss/search?q=(산업+OR+수주+OR+공장+OR+투자)+when:1d&hl=ko&gl=KR&ceid=KR:ko", "topics"),
    ("구글뉴스", "https://news.google.com/rss/search?q=(사회+OR+사건+OR+노동+OR+교육)+when:1d&hl=ko&gl=KR&ceid=KR:ko", "topics"),
]

# 한 출처당 최대 몇 건을 AI에게 넘길지
MAX_PER_FEED = 20   # 출처가 늘어서 25→20 (비용 유지)
