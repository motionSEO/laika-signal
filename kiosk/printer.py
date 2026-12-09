"""
기록지 이미지를 프린터로 보냅니다. (Windows 전용, 확인 창 없이 바로 인쇄)

- 필요한 것:  pip install pywin32 pillow
- 프린터:     .env 의 PRINTER_NAME (비우면 Windows 기본 프린터)
- 용지·테두리 없음 설정은 Windows 의 프린터 '인쇄 기본 설정'을 따릅니다.
- Windows 가 아니거나 PRINT=off 이면 인쇄하지 않고 prints 폴더에 저장만 합니다.
"""

import queue
import sys
import threading
import time
from pathlib import Path

from PIL import Image

HORZRES, VERTRES = 8, 10  # GetDeviceCaps: 인쇄 가능한 영역 (픽셀)


def can_print():
    return sys.platform == "win32"


def list_printers():
    if not can_print():
        return []
    import win32print
    flags = win32print.PRINTER_ENUM_LOCAL | win32print.PRINTER_ENUM_CONNECTIONS
    return [p[2] for p in win32print.EnumPrinters(flags)]


def default_printer():
    if not can_print():
        return ""
    import win32print
    try:
        return win32print.GetDefaultPrinter()
    except Exception:  # noqa: BLE001
        return ""


def print_image(path, printer_name=""):
    import win32ui
    from PIL import ImageWin

    name = printer_name or default_printer()
    if not name:
        raise RuntimeError("프린터를 찾지 못했어요. .env 에 PRINTER_NAME 을 적어 주세요.")
    img = Image.open(path).convert("RGB")
    hdc = win32ui.CreateDC()
    hdc.CreatePrinterDC(name)
    try:
        pw, ph = hdc.GetDeviceCaps(HORZRES), hdc.GetDeviceCaps(VERTRES)
        # 프린터가 가로 방향이면 돌려서 맞춤
        if (pw > ph) != (img.width > img.height):
            img = img.rotate(90, expand=True)
        # 용지를 꽉 채우되 비율은 유지 (가장자리가 조금 잘릴 수 있음, 디자인에 여백 있음)
        s = max(pw / img.width, ph / img.height)
        w, h = round(img.width * s), round(img.height * s)
        x, y = (pw - w) // 2, (ph - h) // 2
        hdc.StartDoc(Path(path).name)
        hdc.StartPage()
        ImageWin.Dib(img).draw(hdc.GetHandleOutput(), (x, y, x + w, y + h))
        hdc.EndPage()
        hdc.EndDoc()
    finally:
        hdc.DeleteDC()
    return name


class PrintQueue:
    """여러 명이 연달아 송신해도 한 장씩 차례로 인쇄합니다."""

    def __init__(self, printer_name="", enabled=True):
        self.printer_name = printer_name
        self.enabled = enabled and can_print()
        self.q = queue.Queue()
        self.last = {"state": "idle"}
        threading.Thread(target=self._run, daemon=True).start()

    def add(self, path):
        self.q.put(Path(path))
        return self.q.qsize()

    def status(self):
        return {
            "enabled": self.enabled,
            "printer": self.printer_name or default_printer(),
            "waiting": self.q.qsize(),
            "last": self.last,
        }

    def _run(self):
        while True:
            path = self.q.get()
            t = time.strftime("%H:%M:%S")
            if not self.enabled:
                self.last = {"state": "saved", "file": path.name, "at": t}
                print(f"[인쇄 꺼짐] 저장만 했어요: {path}")
                continue
            try:
                self.last = {"state": "printing", "file": path.name, "at": t}
                name = print_image(path, self.printer_name)
                self.last = {"state": "sent", "file": path.name, "printer": name, "at": t}
                print(f"[인쇄] {path.name} → {name}")
            except Exception as e:  # noqa: BLE001
                self.last = {"state": "error", "file": path.name, "error": str(e), "at": t}
                print(f"[인쇄 오류] {path.name}: {e}")
