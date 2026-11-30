#!/usr/bin/env python3
"""画羊皮纸主题的选项卡图片（assets/tab_*.png）。用法: python3 tools/make_tab_images.py
三张：普通 / 选中 / 鼠标悬停。圆角顶、深褐描边，选中的那张没有底边（和页面连成一体）。"""
from PIL import Image, ImageDraw
import os
W, H, R, SS = 64, 40, 10, 4          # 宽, 高, 圆角, 超采样倍数
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
OUTLINE = (74, 51, 28)

def tab(face_top, face_bot, selected):
    w, h, r = W * SS, H * SS, R * SS
    base = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    shape = Image.new("L", (w, h), 0); d = ImageDraw.Draw(shape)
    d.rounded_rectangle((0, 0, w - 1, h + r), radius=r, fill=255)        # 底部圆角画到图外面去，所以底边是平的
    ring = Image.new("L", (w, h), 0); d2 = ImageDraw.Draw(ring); b = int(2.2 * SS)
    d2.rounded_rectangle((b, b, w - 1 - b, h + r), radius=r - b, fill=255)
    outline = Image.composite(Image.new("RGBA", (w, h), OUTLINE + (255,)), base, shape)
    # 面：竖向渐变（上浅下深一点，像纸）
    grad = Image.new("RGBA", (w, h))
    for y in range(h):
        t = y / (h - 1); c = tuple(int(face_top[i] + (face_bot[i] - face_top[i]) * t) for i in range(3)) + (255,)
        ImageDraw.Draw(grad).line((0, y, w, y), fill=c)
    out = Image.alpha_composite(outline, Image.composite(grad, Image.new("RGBA", (w, h), (0, 0, 0, 0)), ring))
    if selected:                                                         # 选中的：把底边描线抹成纸色，和页面连起来
        d3 = ImageDraw.Draw(out); d3.rectangle((b, h - int(3.2 * SS), w - 1 - b, h), fill=face_bot + (255,))
    return out.resize((W, H), Image.LANCZOS)

os.makedirs(OUT, exist_ok=True)
tab((226, 196, 138), (205, 169, 106), False).save(os.path.join(OUT, "tab_normal.png"))
tab((236, 208, 150), (217, 185, 122), False).save(os.path.join(OUT, "tab_hover.png"))
tab((248, 236, 196), (240, 220, 164), True).save(os.path.join(OUT, "tab_selected.png"))
print("已生成 tab_normal / tab_hover / tab_selected")
