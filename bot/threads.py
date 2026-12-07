"""스레드(Threads) 자동 게시: 아직 안 올린 지원금 글을 한 번에 1개씩 내 계정에 올린다.
실행: python -m bot.threads  (THREADS_TOKEN 필요. 없으면 아무것도 안 함)
- 오전 8시~밤 10시(KST)에만, 마지막 게시 후 THREADS_GAP_HOURS(기본 6시간) 지나야 올림 → 하루 2~3개
- 이미 올린 글은 data/threads_sent.json 에 기록 (중복 게시 없음)"""
import datetime as dt
import json
import os
import time

import requests

from . import config

API = "https://graph.threads.net/v1.0"
SENT = config.DATA_DIR / "threads_sent.json"
KST = dt.timezone(dt.timedelta(hours=9))


def compose(d):
    a = d["article"]
    title = a.get("title", "").strip()
    desc = (a.get("description") or "").strip()
    url = f"{config.SITE_URL}/posts/{d['id']}"
    text = f"{title}\n\n{desc}\n\n자세한 조건·신청 방법 👉 {url}"
    return text[:490]  # 스레드 글자 제한 500자


def post(token, text):
    r = requests.post(f"{API}/me/threads", data={"media_type": "TEXT", "text": text, "access_token": token}, timeout=30)
    r.raise_for_status()
    cid = r.json()["id"]
    time.sleep(5)  # 컨테이너 준비 시간
    r = requests.post(f"{API}/me/threads_publish", data={"creation_id": cid, "access_token": token}, timeout=30)
    r.raise_for_status()
    return r.json()["id"]


def main():
    token = os.environ.get("THREADS_TOKEN")
    if not token:
        print("THREADS_TOKEN 없음 → 건너뜀")
        return
    now = dt.datetime.now(KST)
    if not 8 <= now.hour < 22:
        print("게시 시간대 아님")
        return
    sent = json.loads(SENT.read_text("utf-8")) if SENT.exists() else {"ids": [], "last": None}
    gap = float(os.environ.get("THREADS_GAP_HOURS") or 6)
    if sent["last"] and now - dt.datetime.fromisoformat(sent["last"]) < dt.timedelta(hours=gap):
        print("최근에 올려서 대기")
        return
    posts = [json.loads(p.read_text("utf-8")) for p in config.POSTS_DIR.glob("*.json")]
    posts = [d for d in posts if d.get("published_at") and d["id"] not in sent["ids"] and d.get("article", {}).get("title")]
    if not posts:
        print("올릴 글 없음")
        return
    d = max(posts, key=lambda x: x["published_at"])  # 최신 글부터
    pid = post(token, compose(d))
    sent["ids"].append(d["id"])
    sent["last"] = now.isoformat()
    SENT.write_text(json.dumps(sent, ensure_ascii=False, indent=1), "utf-8")
    print("스레드 게시:", d["id"], pid)
    try:  # 장기 토큰(60일) 자동 연장
        requests.get(f"{API.rsplit('/', 1)[0]}/refresh_access_token", params={"grant_type": "th_refresh_token", "access_token": token}, timeout=20)
    except Exception:
        pass


if __name__ == "__main__":
    main()
