"""유튜브 시황 영상 요약 → 텔레그램 뉴스방 (집 PC에서 실행)

  python yt_summary.py          새 영상을 찾아 요약해서 보냄 (예약 작업이 매시간 실행)
  python yt_summary.py --test   가짜 자막으로 AI·텔레그램 연결만 시험
  python yt_summary.py --video 영상주소   그 영상 하나만 요약해서 보냄 (예: 지난 라이브 다시 받기)

설정은 같은 폴더의 config.txt 에 적습니다.
"""
import datetime as dt
import html
import json
import re
import sys
import time
from pathlib import Path

import requests

HERE = Path(__file__).resolve().parent
DONE = HERE / "done.json"
KST = dt.timezone(dt.timedelta(hours=9))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
      "Accept-Language": "ko-KR,ko;q=0.9"}

# (보여줄 이름, 채널 ID, 제목에 꼭 들어가야 하는 글자 또는 None, 요약 방식)
CHANNELS = [
    ("오선 미국 증시 라이브", "UC_JJ_NhRqPKcIOj5Ko3W_3w", None, "live"),
    ("매경 홍장원", "UCPTy0BNqiv-0SdAvFgrXvXg", "홍장원", "talk"),
]
LOOKBACK_HOURS = 30          # 최근 몇 시간 안에 올라온 영상만
MODEL = "claude-haiku-5-5"   # 가장 싼 모델. 더 깊게 원하면 "claude-sonnet-5-5"

PROMPTS = {
    "live": """아래는 미국 증시 라이브 방송의 자동 자막이다(앞의 [시:분:초]는 방송 경과 시간).
한국 개인 투자자가 방송을 안 보고도 흐름을 알 수 있게 정리한다. 가장 중요한 것은 "지수와 주요 종목이 크게 움직인 변곡점마다 무슨 일이 있었는지"다.

형식: 소제목 줄은 "## 소제목", 그 아래 내용 줄은 "- "로 시작(명사형으로 짧게). 소제목은 아래 순서 그대로.
## 한줄 요약
- 오늘 미국장을 한 문장으로
## 마감
- 방송에서 언급된 주요 지수·금리·달러·유가 마감 숫자 (언급된 것만)
## 변곡점
- 3~8개, 시간 순서. 각 줄은 "[방송 시각] 무엇이 어떻게 움직였나 → 원인(뉴스·발언·지표·수급)" 형태
## 주요 종목
- 크게 움직인 종목과 이유 (3~8개, 한 줄에 하나)
## 이슈
- 방송에서 강조한 주제 2~4개
## 다음 체크포인트
- 방송에서 언급한 앞으로의 일정·변수
규칙: 자막에 없는 숫자나 사실은 쓰지 않는다. 자동 자막의 오타(종목명 등)는 문맥상 확실할 때만 고친다. 매수·매도 권유 표현은 쓰지 않는다. 2,500자 이내.""",
    "talk": """아래는 시황 해설 영상의 자동 자막이다(앞의 [시:분:초]는 영상 경과 시간).
한국 개인 투자자가 영상을 안 보고도 핵심을 알 수 있게 정리한다.

형식: 소제목 줄은 "## 소제목", 그 아래 내용 줄은 "- "로 시작(명사형으로 짧게). 소제목은 아래 순서 그대로.
## 한줄 요약
- 영상 핵심을 한 문장으로
## 핵심 주장
- 3~6개 (근거 숫자·사례 포함)
## 언급한 업종·종목
- 이유와 함께
## 시장 판단
- 진행자의 시각(낙관/경계 등)과 그 이유
## 다음 체크포인트
- 앞으로의 일정·변수
규칙: 자막에 없는 숫자나 사실은 쓰지 않는다. 매수·매도 권유 표현은 쓰지 않는다. 2,000자 이내.""",
}


def log(*a):
    print(f"[{dt.datetime.now(KST):%m-%d %H:%M}]", *a, flush=True)


def load_config():
    cfg = {}
    p = HERE / "config.txt"
    if not p.exists():
        sys.exit("config.txt 가 없습니다. config_example.txt 를 복사해 config.txt 로 만들고 값을 넣어 주세요.")
    for line in p.read_text(encoding="utf-8-sig").splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            cfg[k.strip()] = v.strip()
    for k in ("ANTHROPIC_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID"):
        if not cfg.get(k):
            sys.exit(f"config.txt 에 {k} 값이 비어 있습니다.")
    return cfg


def recent_videos(channel_id, must):
    """최근 영상 목록 [(video_id, 제목, 올린 시각)]. RSS 먼저, 안 되면 채널 페이지."""
    import feedparser
    cutoff = dt.datetime.now(dt.timezone.utc) - dt.timedelta(hours=LOOKBACK_HOURS)
    out = []
    try:
        r = requests.get(f"https://www.youtube.com/feeds/videos.xml?channel_id={channel_id}", headers=UA, timeout=20)
        r.raise_for_status()
        for e in feedparser.parse(r.content).entries:
            when = dt.datetime(*e.published_parsed[:6], tzinfo=dt.timezone.utc)
            if when >= cutoff and (not must or must in e.title):
                out.append((e.yt_videoid, e.title, when))
        return out
    except Exception as ex:
        log("  RSS 실패, 채널 페이지로 시도:", type(ex).__name__, ex)
    for tab in ("streams", "videos"):  # 날짜를 모르므로 각 탭 맨 위 1개만
        try:
            t = requests.get(f"https://www.youtube.com/channel/{channel_id}/{tab}", headers=UA, timeout=20).text
            for vid, title in re.findall(r'"videoId":"([\w-]{11})".{0,400}?"title":\{"runs":\[\{"text":"([^"]+)"', t):
                if not must or must in title:
                    out.append((vid, title, None))
                    break
        except Exception as ex:
            log("  채널 페이지 실패:", tab, ex)
    return out


def transcript(video_id):
    """자동 자막을 [시:분:초] 붙여 30초 단위로 묶어서 돌려줌. 아직 없으면 None."""
    from youtube_transcript_api import YouTubeTranscriptApi
    try:
        tr = YouTubeTranscriptApi().fetch(video_id, languages=["ko", "en"])
    except Exception as ex:
        log("  자막 없음(아직 생성 전이거나 라이브 중):", type(ex).__name__)
        return None
    lines, cur, start = [], [], None
    for s in tr:
        if start is None:
            start = s.start
        cur.append(s.text.replace("\n", " "))
        if s.start - start >= 30:
            lines.append(f"[{time.strftime('%H:%M:%S', time.gmtime(start))}] " + " ".join(cur))
            cur, start = [], None
    if cur:
        lines.append(f"[{time.strftime('%H:%M:%S', time.gmtime(start or 0))}] " + " ".join(cur))
    return "\n".join(lines)


def summarize(cfg, kind, title, text):
    import anthropic
    client = anthropic.Anthropic(api_key=cfg["ANTHROPIC_API_KEY"])
    resp = client.messages.create(
        model=cfg.get("CLAUDE_MODEL") or MODEL,
        max_tokens=8000,
        system=PROMPTS[kind],
        messages=[{"role": "user", "content": f"영상 제목: {title}\n\n[자막]\n{text}"}],
        output_config={"effort": "medium"},
    )
    if resp.stop_reason == "refusal":
        return None
    log(f"  AI 입력 {resp.usage.input_tokens:,} / 출력 {resp.usage.output_tokens:,} 토큰")
    body = next((b.text for b in resp.content if b.type == "text"), "").strip()
    return format_body(body)


def esc(t):
    return t.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def format_body(body):
    """'## 소제목'은 굵은 글씨 제목으로, 나머지 줄은 '- ' 항목으로 (텔레그램 HTML)."""
    out = []
    for l in body.splitlines():
        l = l.strip()
        if not l:
            continue
        if l.startswith("#"):
            if out:
                out.append("")
            out.append(f"<b>▪️ {esc(l.lstrip('#').strip().strip('*'))}</b>")
        else:
            out.append("- " + esc(l.lstrip("-•·* ").strip()))
    return "\n".join(out)


def send(cfg, text):
    chunks, cur = [], ""
    for line in text.split("\n"):
        if len(cur) + len(line) > 3800:
            chunks.append(cur)
            cur = ""
        cur += line + "\n"
    chunks.append(cur)
    for c in chunks:
        if c.strip():
            r = requests.post(f"https://api.telegram.org/bot{cfg['TELEGRAM_BOT_TOKEN']}/sendMessage",
                              data={"chat_id": cfg["TELEGRAM_CHAT_ID"], "text": c, "parse_mode": "HTML",
                                    "disable_web_page_preview": "true"},
                              timeout=30)
            r.raise_for_status()


def main():
    cfg = load_config()
    if "--test" in sys.argv:
        fake = "[00:00:00] 가짜 자막입니다. 나스닥이 개장 직후 1% 하락했습니다.\n[01:10:00] 엔비디아가 보도 이후 반등하며 지수도 낙폭을 줄였습니다."
        s = summarize(cfg, "live", "가짜 영상", fake) or "(AI 응답 없음)"
        send(cfg, "⚠️ [가짜 데이터 시험] 유튜브 요약 연결 확인용입니다\n\n🎥 [시험] 가짜 영상\n" + s)
        log("시험 완료: 뉴스방을 확인하세요.")
        return
    if "--video" in sys.argv:
        arg = sys.argv[sys.argv.index("--video") + 1]
        m = re.search(r"(?:v=|youtu\.be/|live/|shorts/)([\w-]{11})", arg)
        vid = m.group(1) if m else arg[-11:]
        name, kind, title = "유튜브", "live", vid
        try:  # 제목과 채널 알아내기
            page = requests.get(f"https://www.youtube.com/watch?v={vid}", headers=UA, timeout=20).text
            title = html.unescape((re.findall(r'<meta name="title" content="([^"]+)"', page) or [vid])[0])
            for n, cid, must, k in CHANNELS:
                if cid in page:
                    name, kind = n, k
                    break
        except Exception as ex:
            log("  제목 확인 실패:", ex)
        log("지정 영상:", title)
        text = transcript(vid)
        if not text:
            log("  자막을 받지 못했습니다.")
            return
        s = summarize(cfg, kind, title, text)
        send(cfg, f"🎥 <b>[{esc(name)}] {esc(title)}</b>\nhttps://youtu.be/{vid}\n\n{s}")
        log("  보냄")
        return
    done = json.loads(DONE.read_text(encoding="utf-8")) if DONE.exists() else {}
    for name, cid, must, kind in CHANNELS:
        log(f"{name} 확인")
        for vid, title, when in recent_videos(cid, must):
            if vid in done:
                continue
            log("  새 영상:", title)
            text = transcript(vid)
            if not text:
                continue  # 다음 시간에 다시 시도
            s = summarize(cfg, kind, title, text)
            if not s:
                log("  요약 실패")
                continue
            when_s = f" ({when.astimezone(KST):%m/%d %H:%M})" if when else ""
            send(cfg, f"🎥 <b>[{esc(name)}] {esc(title)}</b>{esc(when_s)}\nhttps://youtu.be/{vid}\n\n{s}")
            done[vid] = dt.datetime.now(KST).isoformat(timespec="minutes")
            DONE.write_text(json.dumps(done, ensure_ascii=False, indent=1), encoding="utf-8")
            log("  보냄")


if __name__ == "__main__":
    main()
