"""Generate two 2x-supersampled annotated PNG plates locating S03 Plan A (A1 vs A2)."""
import math
from pathlib import Path
import sys

from PIL import Image, ImageDraw, ImageFont

sys.dont_write_bytecode = True

BASE = Path(r"D:\alpine-mega-arch\outputs\Alpine_Transit_30s")
STORY = BASE / "storyboard_r21_1k"
OUT = BASE / "trailer_r22" / "s03_3s_clay_preview"
UNUSED_HTML = OUT / "s03_planA_locations.html"

SCALE = 2
W, H = 1024, 576


def load_font(size_px: int) -> ImageFont.FreeTypeFont:
    candidates = [
        Path(r"C:\Windows\Fonts\msyhbd.ttc"),
        Path(r"C:\Windows\Fonts\msyh.ttc"),
        Path(r"C:\Windows\Fonts\simhei.ttf"),
    ]
    for p in candidates:
        if p.is_file():
            return ImageFont.truetype(str(p), size_px * SCALE)
    raise FileNotFoundError("No Windows CJK font found (msyhbd.ttc / msyh.ttc / simhei.ttf)")


def ellipse_points(cx: float, cy: float, rx: float, ry: float, angle_deg: float = 0.0, n: int = 128):
    ang = math.radians(angle_deg)
    ca, sa = math.cos(ang), math.sin(ang)
    pts = []
    for i in range(n):
        t = math.tau * i / n
        ex, ey = rx * math.cos(t), ry * math.sin(t)
        x = cx + ex * ca - ey * sa
        y = cy + ex * sa + ey * ca
        pts.append((x * SCALE, y * SCALE))
    return pts


def draw_badge(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.FreeTypeFont,
               anchor_xy: tuple[float, float], border_rgba, fill_rgba, text_rgba,
               align: str = "center", pad_x: int = 11, pad_y: int = 6, radius: int = 6):
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    bw, bh = tw + 2 * pad_x * SCALE, th + 2 * pad_y * SCALE
    ax, ay = anchor_xy[0] * SCALE, anchor_xy[1] * SCALE
    if align == "center":
        x0 = ax - bw / 2
    elif align == "left":
        x0 = ax
    else:
        x0 = ax - bw
    y0 = ay - bh / 2
    margin = 10 * SCALE
    x0 = max(margin, min(W * SCALE - margin - bw, x0))
    y0 = max(margin, min(H * SCALE - margin - bh, y0))
    x1, y1 = x0 + bw, y0 + bh
    draw.rounded_rectangle([x0, y0, x1, y1], radius=radius * SCALE,
                           fill=fill_rgba, outline=border_rgba, width=int(1.6 * SCALE))
    tx = x0 + pad_x * SCALE - bbox[0]
    ty = y0 + pad_y * SCALE - bbox[1]
    draw.text((tx, ty), text, font=font, fill=text_rgba)
    return (x0 / SCALE, y0 / SCALE, x1 / SCALE, y1 / SCALE)


def draw_arrow(draw: ImageDraw.ImageDraw, p0: tuple[float, float], p1: tuple[float, float],
               color, width: float = 3.0, dashed: bool = False, dash_len: float = 10.0,
               gap_len: float = 7.0, head_len: float = 13.0, head_w: float = 7.0):
    x0, y0 = p0[0] * SCALE, p0[1] * SCALE
    x1, y1 = p1[0] * SCALE, p1[1] * SCALE
    dx, dy = x1 - x0, y1 - y0
    dist = math.hypot(dx, dy)
    ux, uy = dx / dist, dy / dist
    line_end = dist - head_len * SCALE * 0.65
    if dashed:
        s = 0.0
        step = (dash_len + gap_len) * SCALE
        dlen = dash_len * SCALE
        while s < line_end:
            e = min(line_end, s + dlen)
            draw.line([(x0 + ux * s, y0 + uy * s), (x0 + ux * e, y0 + uy * e)],
                      fill=color, width=int(width * SCALE))
            s += step
    else:
        draw.line([(x0, y0), (x0 + ux * line_end, y0 + uy * line_end)],
                  fill=color, width=int(width * SCALE))
    bx, by = x1 - ux * head_len * SCALE, y1 - uy * head_len * SCALE
    px, py = -uy * head_w * SCALE, ux * head_w * SCALE
    draw.polygon([(x1, y1), (bx + px, by + py), (bx - px, by - py)], fill=color)


def draw_dashed_rect(draw: ImageDraw.ImageDraw, box: tuple[float, float, float, float],
                     color, width: float = 2.0, dash: float = 6.0, gap: float = 4.0):
    x0, y0, x1, y1 = box
    edges = [((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))]
    for a, b in edges:
        ax, ay, bx, by = a[0] * SCALE, a[1] * SCALE, b[0] * SCALE, b[1] * SCALE
        dist = math.hypot(bx - ax, by - ay)
        ux, uy = (bx - ax) / dist, (by - ay) / dist
        s = 0.0
        while s < dist:
            e = min(dist, s + dash * SCALE)
            draw.line([(ax + ux * s, ay + uy * s), (ax + ux * e, ay + uy * e)],
                      fill=color, width=int(width * SCALE))
            s += (dash + gap) * SCALE


def draw_ring(draw: ImageDraw.ImageDraw, cx: float, cy: float, rx: float, ry: float,
              stroke_rgba, fill_rgba, angle_deg: float = 0.0, width: float = 4.0):
    pts = ellipse_points(cx, cy, rx, ry, angle_deg=angle_deg, n=144)
    draw.polygon(pts, fill=fill_rgba)
    draw.line(pts + [pts[0]], fill=(10, 10, 12, 110), width=int((width + 2.2) * SCALE), joint="curve")
    draw.line(pts + [pts[0]], fill=stroke_rgba, width=int(width * SCALE), joint="curve")


def plate_01() -> Path:
    src = STORY / "S07_03_f680_L3_r19_sunset.png"
    dst = OUT / "s03_planA_01_panorama.png"
    base = Image.open(src).convert("RGBA")
    assert base.size == (W, H), base.size
    overlay = Image.new("RGBA", (W * SCALE, H * SCALE), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    f_main = load_font(14)
    f_sub = load_font(13)

    red = (255, 92, 57, 255)
    red_fill = (255, 92, 57, 52)
    cyan = (34, 211, 238, 255)
    cyan_fill = (34, 211, 238, 52)
    gold = (245, 185, 66, 255)

    # Sightline: A2 -> Tower crown (623, 219)
    draw_arrow(d, (872, 488), (636, 230), (34, 211, 238, 235), width=2.5, dashed=True, dash_len=9, gap_len=6)
    draw_badge(d, "S03 仰望主塔视线", f_sub, (758, 294), (34, 211, 238, 220),
               (8, 18, 26, 218), (186, 245, 255, 255), align="center")

    # F-22 path arrow: swooping over A2 into under-deck arch bay
    draw_arrow(d, (882, 504), (818, 438), gold, width=3.2, dashed=False, head_len=12, head_w=6.5)
    draw_badge(d, "F-22 掠顶钻桥底", f_sub, (730, 456), (245, 185, 66, 230),
               (22, 16, 8, 225), (254, 234, 160, 255), align="center")

    # A1: under B07 / south arm steel truss
    draw_ring(d, 848, 412, 54, 22, red, red_fill, angle_deg=0, width=4.0)
    d.line([(848 * SCALE, 390 * SCALE), (848 * SCALE, 360 * SCALE)], fill=red, width=int(2.6 * SCALE))
    r = 4 * SCALE
    d.ellipse([848 * SCALE - r, 390 * SCALE - r, 848 * SCALE + r, 390 * SCALE + r], fill=red)
    draw_badge(d, "A1 桥底悬空栈道（B07 正下方 Z≈70m）", f_main, (1006, 352),
               red, (20, 10, 10, 232), (255, 218, 208, 255), align="right")

    # A2: foreground canyon cliff cantilever near current S03 camera
    draw_ring(d, 894, 512, 34, 34, cyan, cyan_fill, angle_deg=0, width=4.0)
    d.line([(860 * SCALE, 512 * SCALE), (792 * SCALE, 512 * SCALE)], fill=cyan, width=int(2.6 * SCALE))
    d.ellipse([860 * SCALE - r, 512 * SCALE - r, 860 * SCALE + r, 512 * SCALE + r], fill=cyan)
    draw_badge(d, "A2 前景冰崖悬挑平台（Z≈24–42m · 原S03大仰角）", f_main, (790, 512),
               cyan, (8, 18, 26, 232), (207, 250, 254, 255), align="right")

    # Top-left plate tag
    draw_badge(d, "图 1 / 全景空间定位（f680 · A1 桥底栈道 vs A2 冰崖悬挑平台）", f_sub, (16, 28),
               (255, 255, 255, 95), (10, 14, 20, 205), (243, 244, 246, 255), align="left")

    out = Image.alpha_composite(base, overlay.resize((W, H), Image.LANCZOS)).convert("RGB")
    out.save(dst, format="PNG")
    print("WROTE", dst, dst.stat().st_size)
    return dst


def plate_02() -> Path:
    src = STORY / "S03_02_f286.png"
    dst = OUT / "s03_planA_02_underbridge.png"
    base = Image.open(src).convert("RGBA")
    assert base.size == (W, H), base.size
    overlay = Image.new("RGBA", (W * SCALE, H * SCALE), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    f_main = load_font(14)
    f_sub = load_font(13)

    red = (255, 92, 57, 255)
    red_fill = (255, 92, 57, 52)
    cyan = (34, 211, 238, 255)
    gold = (245, 185, 66, 255)

    # B07 hangar reference box
    draw_dashed_rect(d, (706, 366, 774, 408), gold, width=2.3, dash=6, gap=4)
    d.line([(740 * SCALE, 366 * SCALE), (740 * SCALE, 336 * SCALE)], fill=gold, width=int(2.2 * SCALE))
    draw_badge(d, "B 07 机库", f_sub, (740, 322), gold, (22, 16, 8, 225), (254, 234, 160, 255), align="center")

    # A1 tilted ellipse under B07 steel truss girder
    draw_ring(d, 790, 422, 115, 38, red, red_fill, angle_deg=-14.0, width=4.0)
    pts = [(716 * SCALE, 456 * SCALE), (694 * SCALE, 486 * SCALE), (668 * SCALE, 486 * SCALE)]
    d.line(pts, fill=red, width=int(2.6 * SCALE))
    r = 4 * SCALE
    d.ellipse([716 * SCALE - r, 456 * SCALE - r, 716 * SCALE + r, 456 * SCALE + r], fill=red)
    draw_badge(d, "A1 挂载区：B07 正下方悬空检修栈道（护栏紧贴桥底钢构）", f_main, (666, 486),
               red, (20, 10, 10, 234), (255, 218, 208, 255), align="right")

    # Bottom cyan viewpoint explanation bar
    draw_badge(d, "当前画面本身就是站在 A2（前景冰崖悬挑平台）仰望主塔；若选 A1 则机位上移至红圈处贴桥底钢构拍",
               f_sub, (512, 548), (34, 211, 238, 210), (8, 18, 26, 222), (207, 250, 254, 255),
               align="center", pad_x=18, pad_y=6)

    # Top-left plate tag
    draw_badge(d, "图 2 / 站在 A2 仰望桥底实景（f286 · 红圈为 A1 挂载位置）", f_sub, (16, 28),
               (255, 255, 255, 95), (10, 14, 20, 205), (243, 244, 246, 255), align="left")

    out = Image.alpha_composite(base, overlay.resize((W, H), Image.LANCZOS)).convert("RGB")
    out.save(dst, format="PNG")
    print("WROTE", dst, dst.stat().st_size)
    return dst


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    if UNUSED_HTML.exists():
        UNUSED_HTML.unlink()
        print("REMOVED", UNUSED_HTML)
    plate_01()
    plate_02()


if __name__ == "__main__":
    main()
