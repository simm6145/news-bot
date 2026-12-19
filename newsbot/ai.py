"""Claude(AI)에게 기사와 지표를 주고 시황 글을 받아 옵니다."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# 쓰는 AI 모델. 가장 싼 Haiku 5.5 (한 달 약 300~500원).
# 해석이 아쉬우면 "claude-sonnet-5-5"(월 약 6천원)나 "claude-opus-5-5"(월 약 1.2만원)로 바꾸세요.
MODEL = os.environ.get("CLAUDE_MODEL") or "claude-haiku-5-5"

FORMATS = {
    "us": """제목 줄은 쓰지 마라(프로그램이 붙인다). 아래 순서로 쓴다.
- 지표: (주어진 미국 지표를 / 와 , 로 이어 한 줄로)
- 주요 변화: ...
- 변곡점: [나스닥100 선물 변곡점] 목록이 있으면 항목 맨 앞에 "(기준: 밤사이 나스닥 변동폭 x.xx% × 20% = y.yy%, 이만큼 흐름과 반대로 움직이면 변곡점)" 한 줄(숫자는 목록 머리말 그대로). 그다음 목록 시각마다 두 줄 이상으로 쓴다. 첫 줄은 "[HH:MM] 나스닥 <목록의 방향 말 그대로> (이후 N분 +x.x%)" 형태(예: "[23:55] 나스닥 상승 전환 (이후 95분 +1.9%)"). 방향 말(상승 시작/상승 전환/하락 전환/상승 가속/하락 둔화/상승 강화/하락 강화/일시 반등/일시 하락 등)과 분·%는 목록에서 그대로 베낀다(바꾸지 마라). 강화·일시 항목은 "(이후 N분" 대신 목록처럼 "(N분 +x.x%)"로 쓰고, 원인은 그 구간에 왜 갑자기 가팔라졌는지(속보·발언·지표·대형주)를 "가장 가파른 때" 전후 기사에서 찾는다. 첫 줄에는 "가장 가파른 때"를 쓰지 않는다. 첫 줄에는 원인을 쓰지 않는다. 바로 아래 줄에 "↳ 원인" 한 줄: 그 시각 전후 약 30분 안에 나온 [기사](기사 앞 시각 참고)에서 찾는다. 못 찾으면 "↳ 기사 미확인". "원인:" 같은 말머리와 기사 번호(괄호 숫자)는 쓰지 마라. 목록에 '같은 구간' 줄이 있는 변곡점만 그 아래 "↳ 숫자 → 짧은 해석" 줄을 하나 더 붙인다(예: "↳ 달러 -0.2% · 10년 -3bp → 위험회피"). 숫자는 바꾸지 않는다. 목록이 없으면 이 항목은 쓰지 않는다
- 이벤트(KST): 앞으로 1~2주 미국 일정
- (주제별 불릿 4~8개: 연준, 신용, 반도체, 실적, 정책 등 미국 시장 중심)
- 금리: ...
- 판단: ...""",
    "kr_morning": """제목 줄은 쓰지 마라(프로그램이 붙인다). 오늘 국내 장 시작 전 체크포인트를 아래 순서로 쓴다. "지표" 줄은 쓰지 마라(전날 마감 글과 겹침). 주어진 지표는 참고만 한다.
- 오늘 포인트: 밤사이 미국 결과가 오늘 국내 장에 주는 의미 1~2문장
- 이벤트(KST): 오늘~1주 국내 일정 (만기, 실적, 정책, 수급 이벤트)
- 미국 영향 업종: ...
- (국내 주제별 불릿 2~5개: 수급, 업종, 정책, 특징주)
- 관심: 오늘 지켜볼 업종/주제
- 판단: ...""",
    "kr_close": """제목 줄은 쓰지 마라(프로그램이 붙인다). 오늘 국내 장 마감 시황을 아래 순서로 쓴다.
- 지표: (주어진 국내 지표 중 지수·환율·선물만 한 줄로. 장중·업종·국고채 줄은 아래 항목에서 쓴다)
- 장중 흐름: [코스피 장중]·[30분 흐름] 숫자로 "시가 → 급락/저점(시각) → 반등/고점(시각) → 종가"를 쓰고, 급락과 반등 각각의 계기와 주도 주체(외국인·기관·개인, 현물/선물, 프로그램)를 기사에서 찾아 붙인다. 기사에 주체가 없으면 "주체 기사 미확인"
- 주요 변화: ...
- 이벤트(KST): 오늘 밤~1주 일정
- 수급: 외국인 3개 합산(코스피+코스피200선물+주식선물) 얼마, 기관 3개 합산 얼마를 먼저 쓰고, 현물·선물 구성과 의미를 짧게
- 업종: [업종 하락/상승 상위] 숫자를 쓰고, 크게 움직인 업종마다 이유(금리·환율·정책·뉴스)를 붙인다. 특히 국고채 장단기차(역전 여부)가 은행·보험 등 금융주에 준 영향이 있으면 반드시 쓴다
- 특징주: ...
- (그 밖의 주제별 불릿 2~4개)
- 금리: ...
- 판단: ...""",
    "weekend": """제목 줄은 쓰지 마라(프로그램이 붙인다). 장이 쉬는 주말(금요일 미국 마감 이후~일요일 저녁) 사이 나온 뉴스를 월요일 장 준비용으로 간단히 정리한다. 아래 순서로 쓴다.
- 한줄 요약: 주말 사이 가장 중요한 변화 한 문장
- (미국·글로벌 주제별 불릿 3~6개: 정책·지정학·연준·기업·원자재 등, "주제: 내용")
- 국내: 주말 사이 국내 뉴스 2~4개를 한 줄씩 (정책, 기업, 업종)
- 이벤트(KST): 다음 주 주요 일정 (국내·미국)
- 월요일 체크포인트: 월요일 장에서 확인할 것 1~3개
- 판단: ...
주말 기사에 없는 숫자·사실은 쓰지 않는다. 지난 금요일 이전 일은 맥락으로만 짧게.""",
}
FORMATS["topics"] = """제목 줄은 쓰지 마라(프로그램이 붙인다). 이 글은 시황이 아니라 분야별 주요 뉴스 정리다. 지표·주요 변화·이벤트·금리·판단 항목은 쓰지 않는다. 증시·종목 시세 기사(코스피, 특징주, 수급, 마감 시황)는 빼라.
[기사] 제목 앞 "(N곳)"은 같은 소식을 다룬 언론사 수다. 많이 다룬 소식을 우선하되, 같은 소식은 한 번만 쓴다.
아래 순서로 쓴다. 분야 줄은 "- 산업:" 처럼 콜론으로 끝내고 내용은 비운다.
- 산업:
- [업종이나 주제 2~6글자] 한 줄 내용 (N곳)   ← 2~5개, 회사명·숫자 포함, 명사형으로 짧게
- 정치:
- [주제] 한 줄 내용 (N곳)   ← 2~5개
- 경제:
- [주제] 한 줄 내용 (N곳)   ← 2~5개 (물가·고용·부동산·정책·무역 등, 증시 제외)
- 사회:
- [주제] 한 줄 내용 (N곳)   ← 2~4개
- 한 줄 정리: 오늘 가장 중요한 흐름 한 문장 (월요일이면 주말 사이 포함)
항목 줄에는 "주제: 내용" 형태를 쓰지 말고 반드시 "[주제] 내용" 형태로 쓴다. (N곳)은 기사 제목 앞 숫자 그대로. 기사에 없는 사실은 쓰지 않는다."""
FORMATS["weekend_topics"] = FORMATS["topics"].replace("오늘 가장 중요한", "주말 사이 가장 중요한")

SCHEMA = {
    "type": "object",
    "properties": {
        "body": {"type": "string"},
        "headline_ids": {"type": "array", "items": {"type": "integer"}},
        "headlines_ko": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["body", "headline_ids", "headlines_ko"],
    "additionalProperties": False,
}


def _read(p):
    p = ROOT / p
    return p.read_text(encoding="utf-8") if p.exists() else ""


def write_note(kind, indicators, articles, prev_note, today_kst, extra=""):
    """kind: us / kr_morning / kr_close. (본문, 고른 기사 번호 목록)을 돌려줍니다.
    API 키가 없거나 실패하면 (None, [])."""
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("[AI 키 없음: 요약 없이 숫자와 헤드라인만 보냅니다]")
        return None, [], {}
    import anthropic

    import datetime as _dt
    _k = _dt.timezone(_dt.timedelta(hours=9))
    arts = "\n".join(
        f"[{i}] ({a['src']}" + (f", {a['when'].astimezone(_k):%m/%d %H:%M}" if a.get("when") else "") + f") {a['title']}"
        + (f" | {a['summary']}" if a["summary"] else "")
        for i, a in enumerate(articles)
    ) or "(기사 없음)"
    user = f"""오늘(한국시간): {today_kst}

[형식]
{FORMATS[kind]}

[지표]
{chr(10).join(indicators) or '(지표 없음)'}

{extra}

[지난 글]
{prev_note or '(없음)'}

[기사]
{arts}
"""
    system = _read("prompts/instructions.txt") + "\n\n[문체 예시]\n" + _read("prompts/style_example.txt")

    client = anthropic.Anthropic()
    try:
        resp = client.messages.create(
            model=MODEL,
            max_tokens=16000,
            system=system,
            messages=[{"role": "user", "content": user}],
            output_config={"effort": "low" if kind.endswith("topics") else "medium", "format": {"type": "json_schema", "schema": SCHEMA}},
        )
    except anthropic.AuthenticationError:
        print("[AI 오류] API 키가 틀렸습니다. GitHub 비밀값 ANTHROPIC_API_KEY를 확인하세요.")
        return None, [], {}
    except anthropic.PermissionDeniedError as e:
        print(f"[AI 오류] 권한/결제 문제일 수 있습니다(크레딧 충전 확인): {e}")
        return None, [], {}
    except anthropic.APIStatusError as e:
        print(f"[AI 오류] {e.status_code}: {e}")
        return None, [], {}
    except anthropic.APIConnectionError as e:
        print(f"[AI 오류] 연결 실패: {e}")
        return None, [], {}

    if resp.stop_reason == "refusal":
        print("[AI 거절] 이번 회차는 요약 없이 보냅니다.")
        return None, [], {}
    text = next((b.text for b in resp.content if b.type == "text"), "")
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        print(f"[AI 응답 해석 실패] stop_reason={resp.stop_reason}")
        return None, [], {}
    u = resp.usage
    print(f"  [AI] 입력 {u.input_tokens:,} / 출력 {u.output_tokens:,} 토큰")
    raw = data.get("headline_ids", [])
    kos = data.get("headlines_ko", [])
    ko = {}
    for n, i in enumerate(raw):
        if isinstance(i, int) and 0 <= i < len(articles) and n < len(kos) and kos[n].strip():
            ko[articles[i]["title"]] = kos[n].strip()
    ids = [i for i in raw if isinstance(i, int) and 0 <= i < len(articles)]
    return data["body"].strip(), ids[:5], ko
