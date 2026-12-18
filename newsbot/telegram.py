"""텔레그램 보내기. 토큰이 없으면 화면에만 출력합니다."""
import os
import requests

TOKEN = os.environ.get("TELEGRAM_BOT_TOKEN", "")
CHAT = os.environ.get("TELEGRAM_CHAT_ID", "")


def send_text(text, html=False):
    print("=" * 60)
    print(text)
    print("=" * 60)
    if os.environ.get("DRY") == "1":
        print("[시험 모드: 텔레그램으로 보내지 않았습니다]")
        return
    if not TOKEN or not CHAT:
        print("[텔레그램 설정 없음: 화면에만 출력했습니다]")
        return
    chunks, cur = [], ""
    for line in text.split("\n"):  # 텔레그램 한 번에 4096자 제한
        if len(cur) + len(line) > 3800:
            chunks.append(cur)
            cur = ""
        cur += line + "\n"
    chunks.append(cur)
    for c in chunks:
        if not c.strip():
            continue
        data = {"chat_id": CHAT, "text": c, "disable_web_page_preview": "true"}
        if html:
            data["parse_mode"] = "HTML"
        r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=data, timeout=30)
        if not r.ok and html:  # 서식 오류면 서식 없이 다시
            print(f"[텔레그램 서식 오류, 서식 없이 다시 보냄] {r.text[:200]}")
            import html as _h, re as _re
            data.pop("parse_mode")
            data["text"] = _h.unescape(_re.sub(r"</?b>", "", c))
            r = requests.post(f"https://api.telegram.org/bot{TOKEN}/sendMessage", data=data, timeout=30)
        r.raise_for_status()
