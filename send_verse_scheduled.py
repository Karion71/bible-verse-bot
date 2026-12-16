"""
GitHub Actions 등 '매일 1회 실행 후 종료'되는 환경에서 쓰는 버전.
실행될 때마다 프로세스가 새로 뜨므로(상태 파일을 유지할 수 없으므로),
"기준일로부터 며칠째인지"를 계산해서 그 날짜에 해당하는 성구를 순서대로 보낸다.
목록 끝까지 가면 처음부터 순환한다.
"""

import csv
import io
import os
from datetime import date, datetime
import time
from zoneinfo import ZoneInfo

import requests

KST = ZoneInfo("Asia/Seoul")

BOT_TOKEN = os.environ["TELEGRAM_BOT_TOKEN"]
# 여러 그룹에 보내려면 TELEGRAM_CHAT_ID 값에 쉼표로 구분해서 여러 chat_id를 넣는다.
# 예: -1003998809133,-1003775402640
CHAT_IDS = [c.strip() for c in os.environ["TELEGRAM_CHAT_ID"].split(",") if c.strip()]
# 수동 실행에서 특정 방에만 다시 보내고 싶을 때(예: 오늘 전송이 실패한 방) 쉼표로 chat_id를 넣는다.
ONLY_CHAT_IDS = [c.strip() for c in os.environ.get("ONLY_CHAT_IDS", "").split(",") if c.strip()]
if ONLY_CHAT_IDS:
    CHAT_IDS = ONLY_CHAT_IDS
SHEET_ID = os.environ["GOOGLE_SHEET_ID"]
SHEET_GID = os.environ.get("GOOGLE_SHEET_GID", "0")
# 이 날짜를 1번째(순서상 첫 줄) 성구가 나가는 날로 고정한다.
START_DATE = date.fromisoformat(os.environ.get("START_DATE", "2026-09-15"))


def today_kst():
    # GitHub Actions 등 실행 서버는 UTC로 동작하므로, date.today()를 그대로 쓰면
    # 한국시간 00:00~08:59 구간에는 날짜가 하루 전으로 잘못 계산된다.
    return datetime.now(KST).date()

CSV_URL = f"https://docs.google.com/spreadsheets/d/{SHEET_ID}/export?format=csv&gid={SHEET_GID}"


def fetch_verses():
    resp = requests.get(CSV_URL, timeout=20)
    resp.raise_for_status()
    resp.encoding = "utf-8"  # 구글 시트 응답에 charset이 없어 requests가 잘못 추측하는 것을 방지
    reader = csv.DictReader(io.StringIO(resp.text))
    verses = []
    for row in reader:
        title = (row.get("성구 제목") or "").strip()
        content = (row.get("성구 내용") or "").strip()
        quote = (row.get("생명의 어록") or "").strip()
        if title or content:
            verses.append({"title": title, "content": content, "quote": quote})
    if not verses:
        raise ValueError("시트에서 성구를 하나도 읽어오지 못했습니다.")
    return verses


def _telegram_post(method, data, files=None, timeout=20):
    """텔레그램 API를 호출하고 응답 JSON을 돌려준다(400 오류도 내용을 읽기 위해 raise 하지 않음)."""
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/{method}"
    # 연결이 중간에 끊기는 일시적 오류(Connection reset 등)는 잠시 쉬었다가 최대 3번까지 다시 시도한다.
    for attempt in range(1, 4):
        try:
            resp = requests.post(url, data=data, files=files, timeout=timeout)
            break
        except (requests.ConnectionError, requests.Timeout) as e:
            if attempt == 3:
                raise
            print(f"{method} 연결 오류, {attempt * 5}초 뒤 다시 시도합니다 ({attempt}/3): {e!r}")
            time.sleep(attempt * 5)
    try:
        return resp.json()
    except ValueError:
        resp.raise_for_status()
        raise


def send_telegram_message(chat_id, text):
    result = _telegram_post("sendMessage", {"chat_id": chat_id, "text": text})
    if not result.get("ok"):
        raise TelegramError(chat_id, result)


def send_telegram_photo(chat_id, photo, caption=None):
    data = {"chat_id": chat_id}
    if caption:
        data["caption"] = caption
    result = _telegram_post(
        "sendPhoto", data, files={"photo": ("card.jpg", photo, "image/jpeg")}, timeout=60
    )
    if not result.get("ok"):
        raise TelegramError(chat_id, result)


class TelegramError(RuntimeError):
    def __init__(self, chat_id, result):
        self.chat_id = chat_id
        self.result = result
        self.migrate_to = (result.get("parameters") or {}).get("migrate_to_chat_id")
        super().__init__(f"텔레그램 전송 실패 (chat_id={chat_id}): {result}")


def send_to_chat(chat_id, photo, caption, message):
    """한 채팅방에 보낸다.

    - 그룹이 슈퍼그룹으로 바뀌어 chat_id가 달라졌으면 새 id로 다시 보낸다.
    - 사진 전송이 막힌 방(사진 권한 없음 등)이면 텍스트로 대신 보낸다.
    """
    try:
        if photo:
            try:
                send_telegram_photo(chat_id, photo, caption)
                return chat_id
            except TelegramError as e:
                if e.migrate_to:
                    raise
                print(f"사진 전송 실패, 텍스트로 대신 보냅니다 (chat_id={chat_id}): {e.result}")
        send_telegram_message(chat_id, message)
        return chat_id
    except TelegramError as e:
        if not e.migrate_to:
            raise
        new_id = str(e.migrate_to)
        print(
            f"chat_id {chat_id} 그룹이 슈퍼그룹으로 바뀌어 새 id {new_id}로 다시 보냅니다. "
            f"TELEGRAM_CHAT_ID 시크릿의 {chat_id}를 {new_id}로 바꿔 주세요."
        )
        return send_to_chat(new_id, photo, caption, message)


def main():
    verses = fetch_verses()
    today = today_kst()
    days_elapsed = (today - START_DATE).days
    idx = days_elapsed % len(verses)
    verse = verses[idx]

    today_str = today.strftime("%Y-%m-%d")
    quote_text = f"<생명의 어록>\n\"{verse['quote']}\"" if verse["quote"] else ""
    message = f"[오늘의 성구] {today_str}\n\n{verse['title']}\n{verse['content']}"
    if quote_text:
        message += f"\n\n{quote_text}"

    photo, caption = None, None
    try:
        from card import render_card

        photo, truncated = render_card(verse, today, idx, len(verses))
        # 어록이 길어 카드에서 일부가 생략된 날에만 전문을 사진 설명으로 함께 보낸다.
        caption = quote_text if truncated else None
    except Exception as e:
        print(f"카드 이미지 생성 실패, 텍스트로 대신 전송합니다: {e!r}")

    errors = []
    for chat_id in CHAT_IDS:
        try:
            sent_id = send_to_chat(chat_id, photo, caption, message)
            print(f"전송 완료 (chat_id={sent_id}, index={idx}): {verse['title']}")
        except Exception as e:
            errors.append(str(e))
            print(f"전송 실패 (chat_id={chat_id}): {e}")
    if errors:
        raise RuntimeError("; ".join(errors))


if __name__ == "__main__":
    main()
