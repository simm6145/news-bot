"""유튜브 시황 영상 요약 → 텔레그램 뉴스방 (집 PC에서 실행)

  python yt_summary.py          새 영상을 찾아 요약해서 보냄 (예약 작업이 매시간 실행)
  python yt_summary.py --test   가짜 자막으로 AI·텔레그램 연결만 시험
  python yt_summary.py --video 영상주소   그 영상 하나만 요약해서 보냄 (예: 지난 라이브 다시 받기)
  python yt_summary.py --video 영상주소 --pivots   AI·전송 없이 나스닥 변곡점만 화면에 표시 (비용 0원)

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
    ("오선 미국 증시 라이브", "UC_JJ_NhRqPKcIOj5Ko3W_3w", None, "live"),   # 라이브 + 아침 '오늘의 요약' 짧은 영상 둘 다 (재욱 12/16)
    ("매경 홍장원", "UCPTy0BNqiv-0SdAvFgrXvXg", "홍장원", "talk"),
]
LOOKBACK_HOURS = 30          # 최근 몇 시간 안에 올라온 영상만
MODEL = "claude-haiku-5-5"   # 가장 싼 모델. 더 깊게 원하면 "claude-sonnet-5-5"

PROMPTS = {
    "live": """아래는 미국 증시 라이브 방송의 자동 자막이다(앞의 [시각]은 한국 시각 HH:MM, 방송 시작 시각을 모르면 방송 경과 시간).
한국 개인 투자자가 방송을 안 보고도 흐름을 알 수 있게 정리한다. 가장 중요한 것은 "지수와 주요 종목이 크게 움직인 변곡점마다 무슨 일이 있었는지"다.

형식: 소제목 줄은 "## 소제목", 그 아래 내용 줄은 "- "로 시작(명사형으로 짧게). 소제목은 아래 순서 그대로.
## 한줄 요약
- 오늘 미국장을 한 문장으로
## 마감
- 방송에서 언급된 주요 지수·금리·달러·유가 마감 숫자 (언급된 것만)
## 변곡점
- 사용자 메시지에 [나스닥100 선물 변곡점] 목록이 있으면: 목록의 시각마다 한 줄씩, 시간 순서로 "[HH:MM] 나스닥 상승 가속(+x.x%): 원인" 형태(방향 자리에는 목록의 상승 시작/하락 전환/상승 가속/상승 둔화 등을 그대로, %는 '이후 구간 변화'). 시각·방향·%는 목록 값을 그대로 쓰고, 원인은 그 시각 전후 약 20분 자막(뉴스 속보·발언·지표·수급)에서 찾는다. 자막에서 원인을 못 찾으면 "원인: 방송 언급 없음". 목록에 '같은 구간' 줄이 있는 변곡점만, 그 줄 바로 아래에 "  ↳ " 로 시작하는 줄 하나(없으면 쓰지 않음): 목록의 '같은 구간' 숫자(달러·금·WTI·10년·2년)를 그대로 쓰고, 나스닥과 같이 움직인 의미를 짧게 해석(예: "→ 위험회피, 달러·금리 하락 동반" / "→ 금리 급등이 나스닥 하락 주도" / "→ 다른 자산 반응 작음, 종목 이슈"). 숫자는 바꾸지 않는다
- 목록이 없으면: 3~8개, 시간 순서. "[방송 시각] 무엇이 어떻게 움직였나 → 원인" 형태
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


def transcript(video_id, start_at=None):
    """자동 자막을 30초 단위로 묶어 [시각]을 붙여 돌려줌. 아직 없으면 None.
    start_at(방송 시작 시각)을 알면 [한국 시각 HH:MM], 모르면 [경과 시:분:초]."""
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
            lines.append(f"[{stamp(start, start_at)}] " + " ".join(cur))
            cur, start = [], None
    if cur:
        lines.append(f"[{stamp(start or 0, start_at)}] " + " ".join(cur))
    return "\n".join(lines)


def stamp(sec, start_at):
    if start_at:
        return (start_at + dt.timedelta(seconds=sec)).astimezone(KST).strftime("%H:%M")
    return time.strftime("%H:%M:%S", time.gmtime(sec))


def video_info(vid):
    """(제목, 채널 페이지 텍스트, 방송 시작 시각 UTC 또는 None, 길이 초)"""
    page = requests.get(f"https://www.youtube.com/watch?v={vid}", headers=UA, timeout=20).text
    title = html.unescape((re.findall(r'<meta name="title" content="([^"]+)"', page) or [vid])[0])
    start_at = None
    m = re.search(r'"startTimestamp":"([^"]+)"', page) or re.search(r'itemprop="startDate" content="([^"]+)"', page)
    if m:
        try:
            start_at = dt.datetime.fromisoformat(m.group(1).replace("Z", "+00:00")).astimezone(dt.timezone.utc)
        except ValueError:
            pass
    m = re.search(r'"lengthSeconds":"(\d+)"', page)
    return title, page, start_at, int(m.group(1)) if m else 0


# 변곡점 기준: 그날 방송 시간 동안 (최고-최저) 폭의 PIVOT_SHARE 만큼 흐름에서 벗어나면 변곡점.
# 조용한 날은 작게, 크게 흔들린 날은 크게 자동 조정. 단 MIN~MAX % 사이로 제한.
# 방향 전환(상승→하락)뿐 아니라 같은 방향의 가속·둔화(1% 오르다 새 재료로 3%까지)도 잡음.
PIVOT_SHARE = 0.2
PIVOT_MIN, PIVOT_MAX = 0.15, 1.0
MAX_PIVOTS = 10

# 변곡점 구간마다 같이 보여줄 자산 (이름, 야후 코드, 표시 방식)
#  pct = 가격 변화 %, bp = 금리 변화(bp), bp2y = 2년 국채선물 가격으로 2년 금리 변화를 어림(가격 1% ≈ 금리 -53bp)
CROSS = [("달러", "DX-Y.NYB", "pct"), ("금", "GC=F", "pct"), ("WTI", "CL=F", "pct"),
         ("10년", "^TNX", "bp"), ("2년", "ZT=F", "bp2y")]


def cross_moves(yf, start, end):
    """같은 시간대 다른 자산 5분봉 {이름: [(시각, 값)]}. 못 받은 자산은 빠짐."""
    out = {}
    for name, code, how in CROSS:
        try:
            df = yf.Ticker(code).history(start=start, end=end, interval="5m")
            if df is not None and len(df) > 5:
                out[name] = [(i.tz_convert(KST), float(c)) for i, c in df["Close"].items()]
        except Exception as ex:
            log(f"  {name} 데이터 실패:", type(ex).__name__)
    return out


def _at(series, t):
    v = None
    for ts, c in series:
        if ts > t:
            break
        v = c
    return v if v is not None else series[0][1]


CROSS_SHARE = 0.3   # 그 자산의 방송 시간 전체 폭 대비 이 비율 이상 움직였을 때만 표시
CROSS_MIN = {"pct": 0.1, "bp": 1.5, "bp2y": 1.5}   # 너무 작은 움직임은 제외 (%, bp)


def cross_text(cross, t0, t1):
    """변곡점 구간에서 눈에 띄게 같이 움직인 자산만 글로. 없으면 ""."""
    parts = []
    for name, code, how in CROSS:
        if name not in cross:
            continue
        vals = [c for _, c in cross[name]]
        a, b = _at(cross[name], t0), _at(cross[name], t1)
        if how == "pct":
            mv, full, txt = (b / a - 1) * 100, (max(vals) / min(vals) - 1) * 100, "{:+.1f}%"
        elif how == "bp":
            mv, full, txt = (b - a) * 100, (max(vals) - min(vals)) * 100, "{:+.0f}bp"
        else:
            mv, full, txt = -(b / a - 1) * 100 * 53, (max(vals) / min(vals) - 1) * 100 * 53, "약{:+.0f}bp"
        if abs(mv) >= CROSS_MIN[how] and abs(mv) >= full * CROSS_SHARE:
            parts.append(f"{name} " + txt.format(mv))
    return " · ".join(parts)


def nasdaq_pivots(start_at, seconds):
    """방송 시간 동안 나스닥100 선물(NQ=F) 5분봉에서 변곡점을 찾아 글로 돌려줌. 실패하면 ""."""
    try:
        import yfinance as yf
        end = start_at + dt.timedelta(seconds=max(seconds, 3600))
        df = yf.Ticker("NQ=F").history(start=start_at - dt.timedelta(minutes=10), end=end, interval="5m")
        if df is None or len(df) < 10:
            log("  나스닥 선물 데이터 없음")
            return ""
        closes = [(i.tz_convert(KST), float(c)) for i, c in df["Close"].items()]
        cross = cross_moves(yf, start_at - dt.timedelta(minutes=10), end)
    except Exception as ex:
        log("  나스닥 선물 데이터 실패:", type(ex).__name__, ex)
        return ""
    base = closes[0][1]
    ys = [(c / base - 1) * 100 for _, c in closes]       # 시작 대비 %
    day_range = max(ys) - min(ys)
    th = min(PIVOT_MAX, max(PIVOT_MIN, day_range * PIVOT_SHARE))
    log(f"  나스닥 변동폭 {day_range:.2f}% → 변곡점 기준 {th:.2f}%")
    # 꺾은선 근사: 가격을 직선 구간들로 나누고, 직선에서 th 이상 벗어나는 곳을 새 꺾임점으로 추가
    idx = [0, len(ys) - 1]
    while len(idx) - 2 < MAX_PIVOTS:
        best, at = 0.0, None
        for a, b in zip(idx, idx[1:]):
            for k in range(a + 1, b):
                line = ys[a] + (ys[b] - ys[a]) * (k - a) / (b - a)
                d = abs(ys[k] - line)
                if d > best:
                    best, at = d, k
        if at is None or best < th:
            break
        idx = sorted(idx + [at])
    segs = [(ys[b] - ys[a], (b - a) * 5) for a, b in zip(idx, idx[1:])]  # (구간 변화 %, 분)
    lines = []
    for j, k in enumerate(idx[:-1]):
        chg, mins = segs[j]
        if j == 0:
            kind = "상승 시작" if chg > 0 else "하락 시작"
        else:
            prev, pm = segs[j - 1]
            if (prev > 0) != (chg > 0):
                kind = "상승 전환" if chg > 0 else "하락 전환"
            else:
                faster = abs(chg) / mins > abs(prev) / pm
                kind = ("상승" if chg > 0 else "하락") + (" 가속" if faster else " 둔화")
        lines.append(f"- [{closes[k][0]:%H:%M}] {kind} (이후 {mins}분간 {chg:+.1f}%, 시작 대비 {ys[k]:+.1f}%)")
        ct = cross_text(cross, closes[k][0], closes[idx[j + 1]][0]) if cross else ""
        if ct:
            lines.append(f"    같은 구간: {ct}")
    log(f"  나스닥 변곡점 {len(idx) - 1}개")
    return (f"[나스닥100 선물 변곡점] (5분봉, 한국 시각, 기준 {th:.2f}%, '같은 구간'은 그 변곡점부터 다음 변곡점까지 눈에 띄게 같이 움직인 다른 자산만)\n"
            + "\n".join(lines))


def summarize(cfg, kind, title, text):
    import anthropic
    client = anthropic.Anthropic(api_key=cfg["ANTHROPIC_API_KEY"])
    with client.messages.stream(  # 한도가 커서 나눠 받는 방식(stream) 필요
        model=cfg.get("CLAUDE_MODEL") or MODEL,
        max_tokens=32000,  # AI가 속으로 생각하는 분량도 여기 포함됨 (긴 라이브는 넉넉히)
        system=PROMPTS[kind],
        messages=[{"role": "user", "content": f"영상 제목: {title}\n\n{text}"}],
        output_config={"effort": "medium"},
    ) as stream:
        resp = stream.get_final_message()
    if resp.stop_reason == "refusal":
        return None
    log(f"  AI 입력 {resp.usage.input_tokens:,} / 출력 {resp.usage.output_tokens:,} 토큰 (끝난 이유: {resp.stop_reason})")
    if resp.stop_reason == "max_tokens":
        log("  주의: 글자 수 한도에 걸려 요약이 끊겼을 수 있음")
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
        elif l.startswith("↳"):
            out.append("   " + esc(l))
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
            url = f"https://api.telegram.org/bot{cfg['TELEGRAM_BOT_TOKEN']}/sendMessage"
            data = {"chat_id": cfg["TELEGRAM_CHAT_ID"], "text": c, "parse_mode": "HTML",
                    "disable_web_page_preview": "true"}
            r = requests.post(url, data=data, timeout=30)
            if not r.ok:  # 서식 오류 등으로 실패하면 서식 없이 다시 보냄
                log(f"  텔레그램 전송 실패 {r.status_code}: {r.text[:200]} → 서식 없이 다시 보냄")
                plain = html.unescape(re.sub(r"</?b>", "", c))
                r = requests.post(url, data={"chat_id": cfg["TELEGRAM_CHAT_ID"], "text": plain,
                                             "disable_web_page_preview": "true"}, timeout=30)
            r.raise_for_status()


def main():
    cfg = load_config()
    if "--test" in sys.argv:
        fake = "[00:00:00] 가짜 자막입니다. 나스닥이 개장 직후 1% 하락했습니다.\n[01:10:00] 엔비디아가 보도 이후 반등하며 지수도 낙폭을 줄였습니다."
        s = summarize(cfg, "live", "가짜 영상", "[자막]\n" + fake) or "(AI 응답 없음)"
        send(cfg, "⚠️ [가짜 데이터 시험] 유튜브 요약 연결 확인용입니다\n\n🎥 [시험] 가짜 영상\n" + s)
        log("시험 완료: 뉴스방을 확인하세요.")
        return
    if "--video" in sys.argv:
        arg = sys.argv[sys.argv.index("--video") + 1]
        m = re.search(r"(?:v=|youtu\.be/|live/|shorts/)([\w-]{11})", arg)
        vid = m.group(1) if m else arg[-11:]
        name, kind, title, start_at, secs = "유튜브", "live", vid, None, 0
        try:  # 제목·채널·방송 시작 시각 알아내기
            title, page, start_at, secs = video_info(vid)
            for n, cid, must, k in CHANNELS:
                if cid in page:
                    name, kind = n, k
                    break
        except Exception as ex:
            log("  제목 확인 실패:", ex)
        log("지정 영상:", title, f"(방송 시작 {start_at.astimezone(KST):%m/%d %H:%M})" if start_at else "")
        text = transcript(vid, start_at)
        if not text:
            log("  자막을 받지 못했습니다.")
            return
        pv = nasdaq_pivots(start_at, secs) if (kind == "live" and start_at) else ""
        if "--pivots" in sys.argv:  # 비용 없이 변곡점만 확인
            print(pv or "(변곡점 없음)")
            return
        s = summarize(cfg, kind, title, (pv + "\n\n" if pv else "") + "[자막]\n" + text)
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
            start_at, secs = None, 0
            if kind == "live":
                try:
                    _, _, start_at, secs = video_info(vid)
                except Exception as ex:
                    log("  방송 시각 확인 실패:", ex)
            if kind == "live" and (start_at is None or secs < 1800):
                kind = "talk"  # 아침 '오늘의 요약' 같은 짧은 영상: 변곡점 없이 일반 요약
            text = transcript(vid, start_at)
            if not text:
                continue  # 다음 시간에 다시 시도
            pv = nasdaq_pivots(start_at, secs) if start_at else ""
            s = summarize(cfg, kind, title, (pv + "\n\n" if pv else "") + "[자막]\n" + text)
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
