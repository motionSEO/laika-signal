"""
4x6 인치 사진 용지(캐논 SELPHY CP1300, KP-108IN)에 찍을 기록지 이미지를 만듭니다.

300dpi 기준 1200 x 1800 픽셀, 세로 방향.
가장자리 없는(테두리 없는) 인쇄는 가장자리가 2~3mm 잘릴 수 있어서 여백을 넉넉히 둡니다.
"""

from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont, ImageOps

ROOT = Path(__file__).resolve().parent.parent
FONT_DIR = Path(__file__).resolve().parent / "fonts"

W, H = 1200, 1800          # 4 x 6 inch @ 300dpi
M = 100                    # 바깥 여백 (약 8.5mm)
INK = (23, 23, 23)
SUB = (23, 23, 23, 140)
ORANGE = (255, 116, 47)
TRACK = (226, 226, 226)
PAPER = (255, 255, 255)    # 인화지 흰색 그대로 (테두리 없는 인쇄에서 경계가 안 보이게)


def font(weight, size):
    name = "Pretendard-SemiBold.otf" if weight == 600 else "Pretendard-Medium.otf"
    return ImageFont.truetype(str(FONT_DIR / name), size)


def wrap(draw, text, fnt, max_w):
    """글자 단위로 줄을 나누되, 가능하면 띄어쓰기에서 끊습니다."""
    lines, line = [], ""
    for ch in text:
        test = line + ch
        if draw.textlength(test, font=fnt) > max_w and line:
            sp = line.rfind(" ")
            if sp > 0 and ch != " ":
                lines.append(line[:sp])
                line = line[sp + 1:] + ch
            else:
                lines.append(line)
                line = "" if ch == " " else ch
        else:
            line = test
    if line:
        lines.append(line)
    return lines


def dashed(draw, y):
    x = M
    while x < W - M:
        draw.line([(x, y), (min(x + 14, W - M), y)], fill=(23, 23, 23, 115), width=3)
        x += 26


def still_bw(path, w, h):
    """장면 이미지를 흑백으로, 주어진 칸을 꽉 채우도록 가운데 기준으로 자릅니다."""
    im = Image.open(path).convert("RGB")
    im = ImageOps.fit(im, (w, h), method=Image.LANCZOS, centering=(0.5, 0.5))
    g = ImageOps.grayscale(im)
    g = g.point(lambda v: max(0, min(255, round((v - 128) * 1.05 + 128))))
    return g.convert("RGB")


def render_card(no, film, dialogue, emotions, when=None):
    """
    no        기록지 번호
    film      영화 제목
    dialogue  {"text", "emotion", "still"}
    emotions  {"위로": 0.6, ...} 합이 1
    """
    when = when or datetime.now()
    img = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(img, "RGBA")
    cw = W - M * 2

    # ── 위: 머리말 + 대사
    y = M
    f = font(600, 44)
    d.text((M, y), "LAIKA CINEMA", font=f, fill=INK)
    no_txt = f"No. {no:04d}"
    f2 = font(500, 44)
    d.text((W - M - d.textlength(no_txt, font=f2), y), no_txt, font=f2, fill=INK)
    y += 72
    d.text((M, y), f"SIGNAL RECEIVED · {when:%m.%d} · {when:%H:%M}", font=font(500, 36), fill=INK)
    y += 78
    dashed(d, y)
    y += 64
    d.text((M, y), f"[{film}]", font=font(600, 58), fill=INK)
    y += 104
    fd = font(600, 70)
    for line in wrap(d, f"“{dialogue['text']}”", fd, cw):
        d.text((M, y), line, font=fd, fill=ORANGE)
        y += 96
    top = y + 28

    # ── 아래: 기대의 결 (0% 는 빼고, 많아야 3줄)
    rows = sorted(((k, v) for k, v in emotions.items() if round(v * 100) > 0), key=lambda kv: -kv[1])[:3]
    row_h = 66
    bottom_h = 64 + 66 + row_h * len(rows)
    by = H - M - bottom_h
    dashed(d, by)
    by += 64
    d.text((M, by), "기대의 결", font=font(600, 38), fill=INK)
    by += 66
    fr = font(500, 38)
    bar_x, bar_w = M + 170, cw - 170 - 120
    for i, (k, v) in enumerate(rows):
        d.text((M, by), k, font=fr, fill=INK)
        cy = by + 16
        d.rectangle([bar_x, cy, bar_x + bar_w, cy + 20], fill=TRACK)
        d.rectangle([bar_x, cy, bar_x + max(4, round(bar_w * v)), cy + 20], fill=ORANGE if i == 0 else INK)
        pct = f"{round(v * 100)}%"
        d.text((W - M - d.textlength(pct, font=fr), by), pct, font=fr, fill=INK)
        by += row_h

    # ── 가운데: 흑백 장면, 남는 높이에 맞춰 채움
    gap = 44
    room = (H - M - bottom_h) - top - gap
    still = ROOT / dialogue.get("still", "")
    if dialogue.get("still") and still.exists() and room > 200:
        src = Image.open(still)
        natural = round(cw * src.height / src.width)
        h = min(natural, room)
        img.paste(still_bw(still, cw, h), (M, top))

    return img


if __name__ == "__main__":
    # 미리보기:  python -m kiosk.card
    import json
    data = json.loads((Path(__file__).parent / "film.json").read_text(encoding="utf-8"))
    out = ROOT / "prints"
    out.mkdir(exist_ok=True)
    for i, dg in enumerate(data["dialogues"], 1):
        emo = {dg["emotion"]: 0.6, "위로" if dg["emotion"] != "위로" else "쉼": 0.3, "영감" if dg["emotion"] != "영감" else "설렘": 0.1}
        render_card(i, data["film"], dg, emo).save(out / f"preview_{i}.png", dpi=(300, 300))
    print("미리보기 저장:", out)
