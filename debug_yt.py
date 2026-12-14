import re, requests
h={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36","Accept-Language":"ko-KR,ko;q=0.9"}
t=requests.get("https://www.youtube.com/@futuresnow/streams",headers=h,timeout=20)
print("PAGE", t.status_code, t.url, len(t.text), re.findall(r"<title>([^<]*)",t.text)[:1], t.text.count('"videoId"'))
ids=list(dict.fromkeys(re.findall(r'"videoId":"([\w-]{11})"',t.text)))[:3]
print("IDS", ids)
from youtube_transcript_api import YouTubeTranscriptApi
for v in ids:
    try:
        tr=YouTubeTranscriptApi().fetch(v, languages=["ko"]); txt=" ".join(s.text for s in tr); print("TR OK",v,len(txt),txt[:150])
    except Exception as e: print("TR FAIL",v,type(e).__name__,str(e)[:400].replace("\n"," "))
