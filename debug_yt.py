import re, requests, feedparser
h={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36","Accept-Language":"ko-KR,ko;q=0.9"}
vids=[]
for handle in ["futuresnow","mkmedia_live"]:
    t=requests.get(f"https://www.youtube.com/@{handle}",headers=h,timeout=20).text
    cid=(re.findall(r'"externalId":"(UC[\w-]{22})"',t) or re.findall(r'channel_id=(UC[\w-]{22})',t) or [None])[0]
    print("CH",handle,cid)
    f=feedparser.parse(requests.get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}",headers=h,timeout=20).content)
    for e in f.entries[:8]:
        print("  V",e.published,e.yt_videoid,e.title)
    vids += [(handle,e.yt_videoid,e.title) for e in f.entries[:8]]
from youtube_transcript_api import YouTubeTranscriptApi
api=YouTubeTranscriptApi()
tested=0
for handle,vid,title in vids:
    if handle=="mkmedia_live" and "홍장원" not in title: continue
    try:
        tr=api.fetch(vid, languages=["ko","en"])
        txt=" ".join(s.text for s in tr)
        print("TR OK",handle,vid,len(txt),txt[:200])
    except Exception as e:
        print("TR FAIL",handle,vid,type(e).__name__,str(e)[:300])
    tested+=1
    if tested>=4: break
