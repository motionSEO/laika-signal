"""
라이카 시그널 서버 (전시용: 아이패드 + 캐논 SELPHY CP1300)

- 아이패드에서  http://<이 컴퓨터 IP>:8000/pen  을 열면 손글씨 작성 화면이 나옵니다.
- 송신된 손글씨를 Google Gemini 로 읽고 감정 결을 나눈 뒤,
  가장 가까운 영화 대사와 흑백 장면으로 4x6 기록지를 만들어 프린터로 보냅니다.
- http://localhost:8000 은 기존 3D 웹 프로토타입입니다.
- API 키는 이 컴퓨터의 .env 파일에만 둡니다 (웹페이지에는 들어가지 않음).

실행:  python server.py
필요:  pip install pillow pywin32      (pywin32 는 Windows 에서 인쇄할 때만)
.env:  GEMINI_API_KEY=발급받은키
       PRINTER_NAME=Canon SELPHY CP1300   (비우면 Windows 기본 프린터)
       PRINT=on                            (off 면 인쇄 없이 prints 폴더에 저장만)
"""

import base64
import json
import os
import posixpath
import random
import socket
import threading
import urllib.error
import urllib.request
from datetime import datetime
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlparse

ROOT = Path(__file__).resolve().parent
DEFAULT_MODEL = "gemini-2.5-flash"
EMOTIONS = ["위로", "쉼", "설렘", "용기", "그리움", "영감"]


def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


load_env()
API_KEY = os.environ.get("GEMINI_API_KEY", "")
MODEL = os.environ.get("GEMINI_MODEL", DEFAULT_MODEL)
HOST = os.environ.get("HOST", "0.0.0.0")
PORT = int(os.environ.get("PORT", "8000"))
PRINTER_NAME = os.environ.get("PRINTER_NAME", "")
PRINT_ON = os.environ.get("PRINT", "on").lower() not in ("off", "0", "false", "no")

FILM_DATA = json.loads((ROOT / "kiosk" / "film.json").read_text(encoding="utf-8"))
PRINTS = ROOT / "prints"
DATA = ROOT / "data"

# 웹으로 열어 줄 파일만 허용 (.env, 코드, 인쇄 기록은 절대 나가지 않게)
PUBLIC_FILES = {"/index.html", "/kiosk/pen.html"}
PUBLIC_DIRS = ("/assets/", "/kiosk/fonts/")

# ───────────────────────── Gemini

SCHEMA = {
    "type": "OBJECT",
    "properties": {
        "text": {"type": "STRING"},
        "wish": {"type": "STRING"},
        "emotions": {
            "type": "OBJECT",
            "properties": {k: {"type": "NUMBER"} for k in EMOTIONS},
            "required": EMOTIONS,
        },
    },
    "required": ["text", "wish", "emotions"],
}

EMOTION_GUIDE = f"""그 기대의 정서를 다음 6가지 감정 결로 나누어 합이 1이 되는 비율로 emotions 에 적으세요:
   {", ".join(EMOTIONS)}
   - 위로: 위안, 따뜻함, 치유   - 쉼: 휴식, 고요, 여유
   - 설렘: 기대, 두근거림, 즐거움   - 용기: 응원, 다시 시작, 힘
   - 그리움: 추억, 지난 시절, 사람   - 영감: 창작, 질문, 생각할 거리"""

# 3D 프로토타입: 카메라로 찍은 종이 카드
PROMPT_CARD = f"""이 사진은 영화관 관객이 손으로 쓴 카드입니다.
카드에는 보통 "이 영화가 나에게 ____ 영화였으면" 같은 문장이 적혀 있습니다.

1. 카드에 적힌 손글씨를 그대로 읽어 text 에 적으세요. 읽을 수 없으면 빈 문자열.
2. 빈칸에 해당하는 관객의 기대 부분만 wish 에 적으세요. (예: "다시 그림을 그리고 싶어지는")
3. {EMOTION_GUIDE}
글자가 없거나 카드가 아니면 text 와 wish 를 빈 문자열로, emotions 는 모두 0 으로 두세요.
반드시 JSON 만 출력하세요."""

# 전시: 아이패드에 펜으로 쓴 키워드
PROMPT_PEN = f"""이 이미지는 영화관 관객이 태블릿 화면에 펜으로 직접 쓴 손글씨입니다.
관객은 "이 영화가 나에게 ____ 영화였으면" 문장의 빈칸에 들어갈 기대를 짧은 키워드나 구절로 적었습니다.

1. 손글씨를 그대로 읽어 text 와 wish 에 적으세요. 흘려 쓴 글씨도 문맥상 가장 그럴듯한 한국어 낱말로 읽으세요.
2. {EMOTION_GUIDE}
글자가 아니거나(낙서, 그림, 빈 화면) 도저히 읽을 수 없거나, 욕설·혐오 표현이면
text 와 wish 를 빈 문자열로, emotions 는 모두 0 으로 두세요.
반드시 JSON 만 출력하세요."""


def ask_gemini(png_or_jpeg_b64, mime, prompt):
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent"
    body = {
        "contents": [{"parts": [
            {"inline_data": {"mime_type": mime, "data": png_or_jpeg_b64}},
            {"text": prompt},
        ]}],
        "generationConfig": {
            "temperature": 0.2,
            "response_mime_type": "application/json",
            "response_schema": SCHEMA,
        },
    }
    req = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json", "x-goog-api-key": API_KEY},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=40) as r:
        data = json.loads(r.read().decode("utf-8"))
    raw = data["candidates"][0]["content"]["parts"][0]["text"]
    out = json.loads(raw)
    emo = {k: max(0.0, float(out.get("emotions", {}).get(k, 0) or 0)) for k in EMOTIONS}
    total = sum(emo.values())
    out["emotions"] = {k: (v / total if total else 0.0) for k, v in emo.items()}
    out["weak"] = total == 0 or not (out.get("text") or "").strip()
    return out


def split_data_url(s):
    mime = "image/jpeg"
    if s.startswith("data:") and "," in s:
        head, s = s.split(",", 1)
        mime = head[5:].split(";")[0] or mime
    base64.b64decode(s, validate=True)
    return s, mime


# ───────────────────────── 기록지

_lock = threading.Lock()
_queue = None


def print_queue():
    global _queue
    if _queue is None:
        from kiosk.printer import PrintQueue
        _queue = PrintQueue(PRINTER_NAME, PRINT_ON)
    return _queue


def next_number():
    with _lock:
        DATA.mkdir(exist_ok=True)
        f = DATA / "history.json"
        h = json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"n": 0}
        h["n"] = h.get("n", 0) + 1
        f.write_text(json.dumps(h), encoding="utf-8")
        return h["n"]


def pick_dialogue(emotions):
    top = max(emotions.values())
    best = [k for k, v in emotions.items() if v == top]
    emo = random.choice(best)
    pool = [d for d in FILM_DATA["dialogues"] if d["emotion"] == emo] or FILM_DATA["dialogues"]
    return random.choice(pool)


def log_signal(entry):
    DATA.mkdir(exist_ok=True)
    with open(DATA / "signals.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def make_signal(ai):
    from kiosk.card import render_card
    no = next_number()
    dialogue = pick_dialogue(ai["emotions"])
    now = datetime.now()
    img = render_card(no, FILM_DATA["film"], dialogue, ai["emotions"], now)
    PRINTS.mkdir(exist_ok=True)
    path = PRINTS / f"{now:%Y%m%d_%H%M%S}_{no:04d}.png"
    img.save(path, dpi=(300, 300))
    waiting = print_queue().add(path)
    log_signal({"no": no, "at": now.isoformat(timespec="seconds"), "wish": ai.get("wish", ""),
                "emotions": ai["emotions"], "dialogue": dialogue["text"]})
    return {"ok": True, "no": no, "waiting": waiting}


# ───────────────────────── HTTP

class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=str(ROOT), **kw)

    def log_message(self, fmt, *args):
        if "/api/" in str(args[0] if args else ""):
            super().log_message(fmt, *args)

    def send_json(self, code, obj):
        payload = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        # %2e%2e 같은 인코딩된 경로까지 풀어서 정리한 뒤 허용 목록과 비교
        path = posixpath.normpath(unquote(urlparse(self.path).path))
        if path == "/api/status":
            return self.send_json(200, {"ai": bool(API_KEY), "model": MODEL})
        if path == "/api/printer":
            return self.send_json(200, print_queue().status())
        if path in ("/pen", "/pen/"):
            self.send_response(302)
            self.send_header("Location", "/kiosk/pen.html")
            self.end_headers()
            return None
        if path == "/":
            path = "/index.html"
        if ".." in path or "\\" in path or not (path in PUBLIC_FILES or path.startswith(PUBLIC_DIRS)):
            return self.send_error(404)
        self.path = path
        return super().do_GET()

    do_HEAD = do_GET

    def read_image(self):
        n = int(self.headers.get("Content-Length", "0"))
        if n > 12 * 1024 * 1024:
            raise ValueError("이미지가 너무 커요")
        req = json.loads(self.rfile.read(n).decode("utf-8"))
        return split_data_url(req.get("image", ""))

    def do_POST(self):
        path = urlparse(self.path).path
        if path not in ("/api/read", "/api/signal"):
            return self.send_json(404, {"error": "not found"})
        if not API_KEY:
            return self.send_json(503, {"error": ".env 에 GEMINI_API_KEY 가 없습니다"})
        try:
            img, mime = self.read_image()
            if path == "/api/read":
                return self.send_json(200, ask_gemini(img, mime, PROMPT_CARD))
            ai = ask_gemini(img, mime, PROMPT_PEN)
            print(f"[송신] 읽은 글씨: {ai.get('text', '')!r}")
            if ai["weak"]:
                # 읽지 못한 글씨는 인쇄하지 않고 다시 써 달라고 안내
                return self.send_json(200, {"ok": False, "reason": "unreadable"})
            return self.send_json(200, make_signal(ai))
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:500]
            print("Gemini 오류:", e.code, detail)
            return self.send_json(502, {"error": f"Gemini {e.code}", "detail": detail})
        except Exception as e:  # noqa: BLE001
            print("처리 오류:", e)
            return self.send_json(500, {"error": str(e)})


def lan_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))  # 실제로 보내지는 않고, 바깥으로 나가는 네트워크 주소만 확인
        ip = s.getsockname()[0]
        s.close()
        return ip
    except OSError:
        return "127.0.0.1"


if __name__ == "__main__":
    q = print_queue()
    print("─" * 52)
    print(" 라이카 시그널")
    print(f" 아이패드에서 열 주소 :  http://{lan_ip()}:{PORT}/pen")
    print(f" 3D 프로토타입       :  http://localhost:{PORT}")
    print(" AI 인식 :", f"켜짐 ({MODEL})" if API_KEY else "꺼짐 — .env 에 GEMINI_API_KEY 를 넣어 주세요")
    st = q.status()
    if st["enabled"]:
        print(f" 인쇄    : 켜짐 → {st['printer'] or '(프린터 없음! PRINTER_NAME 확인)'}")
    else:
        print(" 인쇄    : 꺼짐 — 기록지는 prints 폴더에 저장만 됩니다")
    print(" 끄려면 이 창에서 Ctrl + C")
    print("─" * 52)
    ThreadingHTTPServer((HOST, PORT), Handler).serve_forever()
