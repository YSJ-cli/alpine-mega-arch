"""Build a five-stop review sheet from ungraded render outputs."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import json, hashlib

root = Path(__file__).resolve().parent
gains = [1, 3, 5, 8, 10]
sheet = Image.new("RGB", (1300, 2250), "#101317")
draw = ImageDraw.Draw(sheet)
def label(x, y, text, size, bold=False, color="#b2bac4", anchor="lm"):
    path = "C:/Windows/Fonts/msyh" + ("bd" if bold else "") + ".ttc"
    draw.text((x, y), text, font=ImageFont.truetype(path, size), anchor=anchor, fill=color)

label(28, 46, "雪线巨拱   /   塔后暮光", 33, True, "#eef2f6")
label(1272, 48, "第 11 镜     ·     T09     /     第 1486 帧", 25, anchor="rm")
draw.line((28, 88, 1272, 88), "#343a40", 2)
label(28, 123, "倍率", 24)
label(140, 123, "完整画面", 24)
label(874, 123, "塔身左缘局部", 24)
for i, k in enumerate(gains):
    path = root / "1280-4" / f"T09-1486-{k}x.png"
    meta = json.loads(path.with_suffix(".json").read_text(encoding="utf-8"))
    assert hashlib.sha256(path.read_bytes()).hexdigest() == meta["sha256"]
    assert meta["gain"] == k and meta["frame"] == 1486
    im = Image.open(path)
    assert im.mode == "RGB" and im.size == (1280, 720)
    y = 156 + i * 419
    label(28, y+202, f"{k}×", 42, True, "#edf1f4")
    sheet.paste(im.resize((720, 405),Image.Resampling.LANCZOS), (140, y))
    sheet.paste(im.crop((378, 138, 776, 543)), (874, y))
dest = root / "第11镜_五档暮光.jpg"
for quality in (96,94,92,90,88,86,84,82):
    sheet.save(dest,quality=quality,optimize=True,subsampling=0)
    if dest.stat().st_size < 985000:
        break
Image.open(dest).verify()
print(dest,quality,dest.stat().st_size)
