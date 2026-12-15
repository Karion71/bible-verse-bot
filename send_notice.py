"""지역장 아침 브리핑 같은 알림 글을 텔레그램 NoticeBot 메모 창으로 보낸다.

repository_dispatch(event_type: send-notice)의 client_payload.text 를 받아
NOTICE_CHAT_ID 로 그대로 전송한다. 성구 단톡방(TELEGRAM_CHAT_ID)으로는 절대 보내지 않는다.
"""
import os
import sys

import requests

MAX_LEN = 4000  # 텔레그램 한 메시지 한도 4096자보다 조금 여유 있게


def split_text(text: str, limit: int = MAX_LEN) -> list[str]:
    """줄 단위로 끊어 limit 이하 조각으로 나눈다."""
    parts, buf = [], ""
    for line in text.splitlines(keepends=True):
        while len(line) > limit:
            if buf:
                parts.append(buf)
                buf = ""
            parts.append(line[:limit])
            line = line[limit:]
        if len(buf) + len(line) > limit:
            parts.append(buf)
            buf = ""
        buf += line
    if buf.strip():
        parts.append(buf)
    return parts


def main() -> int:
    token = os.environ.get("NOTICE_BOT_TOKEN") or os.environ.get("TELEGRAM_BOT_TOKEN")
    chat_ids = [c.strip() for c in os.environ.get("NOTICE_CHAT_ID", "").split(",") if c.strip()]
    text = os.environ.get("NOTICE_TEXT", "").strip()

    if not token:
        print("NOTICE_BOT_TOKEN 시크릿이 없습니다.", file=sys.stderr)
        return 1
    if not chat_ids:
        print("NOTICE_CHAT_ID 시크릿이 없습니다.", file=sys.stderr)
        return 1
    if not text:
        print("보낼 내용(client_payload.text)이 비어 있습니다.", file=sys.stderr)
        return 1

    url = f"https://api.telegram.org/bot{token}/sendMessage"
    ok = True
    for chat_id in chat_ids:
        for part in split_text(text):
            r = requests.post(
                url,
                json={"chat_id": chat_id, "text": part, "disable_web_page_preview": True},
                timeout=30,
            )
            if r.status_code != 200:
                ok = False
                print(f"전송 실패 {chat_id}: {r.status_code} {r.text}", file=sys.stderr)
    print("전송 완료" if ok else "일부 전송 실패")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
