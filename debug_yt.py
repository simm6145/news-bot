import re, requests, feedparser
h={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36","Accept-Language":"ko-KR,ko;q=0.9"}
vids=[]
for handle in ["futuresnow","mkmedia_live"]:
    t=requests.get(f"https://www.youtube.com/@{handle}",headers=h,timeout=20).text
    cid=(re.findall(r'"externalId":"(UC[\w-]{22})"',t) or re.findall(r'channel_id=(UC[\w-]{22})',t) or [None])[0]
    print("CH",handle,cid)
    r=requests.get(f"https://www.youtube.com/feeds/videos.xml?channel_id={cid}",headers=h,timeout=20)
    print("  FEED",r.status_code,len(r.content))
    for tab in ["streams","videos"]:
        t=requests.get(f"https://www.youtube.com/@{handle}/{tab}",headers=h,timeout=20).text
        items=re.findall(r'"videoId":"([\w-]{11})".{0,400}?"title":\{"runs":\[\{"text":"([^"]+)"',t)
        seen=set()
        for vid,title in items:
            if vid in seen: continue
            seen.add(vid); print("  V",tab,vid,title[:80]); vids.append((handle,vid,title))
            if len(seen)>=6: break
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
