#!/usr/bin/env python3
"""把一张"木框 + 羊皮纸"的图片处理成程序用的窗口边框。

用法:  python3 tools/make_paper_frame.py 原图.jpg [窗口高度，默认 741]
输出:  assets/paper_frame.png  和  assets/paper_frame.json（按钮、标题、内容区的坐标）

做了什么：
  1. 抹掉原图里烤死的标题文字和选项卡（程序会用真正的文字重新画，这样才能点击、也能切换语言）
  2. 整张图等比缩放到窗口大小（原图比例约 1.34:1，所以窗口宽度 = 高度 × 1.34）
下面的坐标是针对 1200x896 那张原图量出来的；换别的图要重新量一遍。
"""
import json, os, sys
from PIL import Image

SRC_W, SRC_H = 1200, 896
TAB_BAND = (99, 200)          # 原图里选项卡所在的行范围（要抹掉）
PAGE_X = (74, 1134)            # 羊皮纸可用的列范围（避开两边的木头）
TITLE_BOX = (396, 10, 852, 64) # 原图里标题文字所在的区域（要抹掉）
CLEAN_PLANK = (872, 10, 1058, 64)  # 标题右边一段干净的木板，拿来盖住标题
BUTTONS = {"minimize": (50, 38, 19), "pin": (105, 38, 22), "close": (158, 38, 21)}   # 圆心x, 圆心y, 半径
INNER = (74, 80, 1132, 846)    # 羊皮纸内容区（原图坐标）
TITLE_CENTER = (622, 38)

def ramp(n, a, b):
    """长度为 n 的渐变：前 a 个从 0 升到 1，后 b 个从 1 降到 0，中间为 1"""
    return [min(1.0, (i + 1) / (a + 1) if i < a else 1.0, (n - i) / (b + 1) if i >= n - b else 1.0) for i in range(n)]

def clean(src):
    import numpy as np
    S = np.asarray(src).astype(float); im = src.copy()
    # 1) 抹掉选项卡：用正下方一段同样高度的羊皮纸盖上去（只上下移动，所以左右的边缘阴影保持对齐）。
    #    先做颜色校正：让补丁最上面几行的颜色接上它上方的原图，影响随着往下逐渐消失
    top, bot = TAB_BAND; h = bot - top + 1; x0, x1 = PAGE_X
    patch = S[bot + 1: bot + 1 + h, x0:x1].copy()
    delta = S[top - 4: top, x0:x1].mean(axis=0) - patch[0:4].mean(axis=0)            # 每一列一个修正量
    fade = np.clip(1 - np.arange(h) / 45.0, 0, 1)[:, None, None]
    patch = np.clip(patch + delta[None, :, :] * fade, 0, 255)
    patch_im = Image.fromarray(patch.astype("uint8"))
    ys = ramp(h, 8, 26)
    mask = Image.new("L", (x1 - x0, h)); mask.putdata([int(255 * ys[y]) for y in range(h) for _ in range(x1 - x0)])
    im.paste(patch_im, (x0, top), mask)
    # 2) 抹掉标题：把标题右边干净的木板横向拉宽盖在标题上；先让补丁两端的颜色接上两边的原图（逐行校正）
    bx0, by0, bx1, by1 = TITLE_BOX; w = bx1 - bx0; hh = by1 - by0
    plank = np.asarray(src.crop(CLEAN_PLANK).resize((w, hh), Image.LANCZOS)).astype(float)
    dl = S[by0:by1, bx0 - 5: bx0].mean(axis=1) - plank[:, 0:5].mean(axis=1)            # 左端每行的差
    dr = S[by0:by1, bx1: bx1 + 5].mean(axis=1) - plank[:, w - 5:].mean(axis=1)         # 右端每行的差
    t = (np.arange(w) / (w - 1.0))[None, :, None]
    plank = np.clip(plank + dl[:, None, :] * (1 - t) + dr[:, None, :] * t, 0, 255)
    xs = ramp(w, 5, 5); mask = Image.new("L", (w, hh)); mask.putdata([int(255 * xs[x]) for y in range(hh) for x in range(w)])
    im.paste(Image.fromarray(plank.astype("uint8")), (bx0, by0), mask)
    return im

def main():
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(1)
    src = Image.open(sys.argv[1]).convert("RGB")
    assert src.size == (SRC_W, SRC_H), f"原图应该是 {SRC_W}x{SRC_H}，实际是 {src.size}"
    H = int(sys.argv[2]) if len(sys.argv) > 2 else 741
    s = H / SRC_H; W = round(SRC_W * s)
    out = clean(src).resize((W, H), Image.LANCZOS)
    here = os.path.dirname(os.path.abspath(__file__)); assets = os.path.join(here, "..", "assets"); os.makedirs(assets, exist_ok=True)
    out.save(os.path.join(assets, "paper_frame.png"), optimize=True)
    sc = lambda v: round(v * s)
    meta = {"width": W, "height": H, "scale": round(s, 4),
            "buttons": {k: [sc(x), sc(y), max(6, sc(r))] for k, (x, y, r) in BUTTONS.items()},
            "title": [sc(TITLE_CENTER[0]), sc(TITLE_CENTER[1])],
            "inner": [sc(INNER[0]), sc(INNER[1]), sc(INNER[2]), sc(INNER[3])]}
    json.dump(meta, open(os.path.join(assets, "paper_frame.json"), "w"), indent=1)
    print("已生成:", W, "x", H, "| 内容区:", meta["inner"], "| 按钮:", meta["buttons"])

if __name__ == "__main__":
    main()
