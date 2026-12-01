"""마크 서버 상태를 확인해서 디코 웹후크 메시지 하나를 계속 고쳐 주는 스크립트.
GitHub Actions가 5분마다 실행해요."""
import json
import os
import urllib.request
from datetime import datetime, timezone

from mcstatus import BedrockServer, JavaServer

WEBHOOK = os.environ["WEBHOOK_URL"].rstrip("/")
ADDRESS = os.environ["MC_ADDRESS"]
EDITION = os.environ.get("MC_EDITION", "java").strip().lower() or "java"
ID_FILE = "message_id.txt"
NAME_FILE = "server_name.txt"  # 이 파일 내용이 디코에 서버 이름으로 떠요


def server_name():
    if os.path.exists(NAME_FILE):
        name = open(NAME_FILE, encoding="utf-8").read().strip()
        if name:
            return name
    return "마크 서버"


def get_status():
    try:
        if EDITION == "bedrock":
            s = BedrockServer.lookup(ADDRESS).status()
            return s.players.online, s.players.max, [], s.version.name
        s = JavaServer.lookup(ADDRESS).status()
        names = [p.name for p in (s.players.sample or [])]
        return s.players.online, s.players.max, names, s.version.name
    except Exception:
        return None


def make_embed(st):
    name = server_name()
    if st is None:
        embed = {"title": f"🔴 {name} — 꺼짐", "color": 0xE74C3C, "fields": []}
    else:
        online, mx, names, version = st
        embed = {"title": f"🟢 {name} — {online}/{mx}명", "color": 0x2ECC71,
                 "fields": []}
        if names:
            embed["fields"].append({"name": "접속 중", "value": "\n".join(names)})
        embed["fields"].append({"name": "버전", "value": version, "inline": True})
    embed["fields"].append({"name": "주소", "value": ADDRESS, "inline": True})
    now = int(datetime.now(timezone.utc).timestamp())
    nxt = (now // 300 + 1) * 300  # 다음 5분 단위 (35분, 40분, 45분 ...)
    embed["fields"].append({"name": "다음 업데이트",
                            "value": f"<t:{nxt}:t> (<t:{nxt}:R>)"})
    embed["footer"] = {"text": "약 5분마다 자동 업데이트"}
    embed["timestamp"] = datetime.now(timezone.utc).isoformat()
    return embed


def call(method, url, body):
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method=method,
        headers={"Content-Type": "application/json", "User-Agent": "mc-status"})
    with urllib.request.urlopen(req) as r:
        text = r.read().decode()
        return json.loads(text) if text else {}


def main():
    body = {"embeds": [make_embed(get_status())]}
    msg_id = open(ID_FILE).read().strip() if os.path.exists(ID_FILE) else ""

    if msg_id:
        try:
            call("PATCH", f"{WEBHOOK}/messages/{msg_id}", body)
            print("메시지 수정 완료")
            return
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            print("이전 메시지가 지워져서 새로 보냄")

    msg = call("POST", f"{WEBHOOK}?wait=true", body)
    with open(ID_FILE, "w") as f:
        f.write(msg["id"])
    print("새 메시지 보냄:", msg["id"])


if __name__ == "__main__":
    main()
