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


def make_embeds(st):
    name = server_name()
    now = int(datetime.now(timezone.utc).timestamp())
    nxt = (now // 300 + 1) * 300  # 다음 5분 단위 (35분, 40분, 45분 ...)
    extra = []

    if st is None:
        color = 0xED4245
        embed = {
            "title": f"🔴  {name}",
            "description": "## 서버 꺼짐\n지금은 접속할 수 없어요 💤\n\u200b",
            "color": color,
            "fields": [],
        }
    else:
        online, mx, names, version = st
        color = 0x57F287
        embed = {
            "title": f"🟢  {name}",
            "description": f"## {online} / {mx}명\n\u200b",
            "color": color,
            "fields": [],
        }
        if online == 0:
            embed["fields"].append({"name": "🎮 접속 중", "value": "아무도 없어요 🌙\n\u200b"})
        elif not names:
            embed["fields"].append({"name": "🎮 접속 중", "value": "목록 비공개\n\u200b"})
        else:
            # 플레이어마다 작은 카드 하나 (스킨 머리 + 이름), 디코 제한 때문에 최대 8명
            for n in names[:8]:
                extra.append({
                    "author": {"name": n, "icon_url": f"https://mc-heads.net/avatar/{n}/64"},
                    "color": color,
                })
            if online > len(names[:8]):
                extra[-1]["footer"] = {"text": f"외 {online - len(names[:8])}명"}
    info = []
    if st is not None:
        info.append({"name": "📦 버전", "value": f"`{version}`", "inline": True})
    info.append({"name": "🌐 주소", "value": f"`{ADDRESS}`", "inline": True})
    info.append({"name": "⏱️ 다음 업데이트", "value": f"<t:{nxt}:t>", "inline": True})
    embed["thumbnail"] = {"url": f"https://api.mcsrvstat.us/icon/{ADDRESS}"}
    footer = {"text": "5분마다 자동 업데이트"}

    if not extra:
        # 접속자 카드가 없으면 한 덩어리로
        embed["fields"] += info
        embed["footer"] = footer
        return [embed]
    # 접속자 카드가 있으면: 위(서버 이름·인원) → 접속자 카드 → 아래(버전·주소·시간)
    embed["description"] = embed["description"].replace("\n\u200b", "")
    return [embed] + extra + [{"color": color, "fields": info, "footer": footer}]


def call(method, url, body):
    req = urllib.request.Request(
        url, data=json.dumps(body).encode(), method=method,
        headers={"Content-Type": "application/json", "User-Agent": "mc-status"})
    with urllib.request.urlopen(req) as r:
        text = r.read().decode()
        return json.loads(text) if text else {}


def main():
    body = {"embeds": make_embeds(get_status())}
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
