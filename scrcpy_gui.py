#!/bin/sh
"exec" "$(command -v python3 || command -v python)" "$0" "$@"
# ^ 上面这行对 Python 只是一个无害的字符串；但如果被 bash/sh 当成脚本执行，
#   它会自动改用 python3 重新运行本文件，所以拖进终端/双击/bash 运行都可以。
"""
Artocarpus (Scrcpy GUI)

Copyright (C) 2025 JTLIAW

Licensed under the MIT License. See the LICENSE file for details.
"""

import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import subprocess
import os
import sys
import threading
import re
import datetime
import json

# 确保 ttkthemes 已安装 (pip install ttkthemes)
try:
    from ttkthemes import ThemedTk
    TTKTHEMES_AVAILABLE = True
except ImportError:
    TTKTHEMES_AVAILABLE = False

# 现代主题 sv-ttk（Windows 11 风格，支持亮色/暗色）：pip install sv-ttk
try:
    import sv_ttk
    SVTTK_AVAILABLE = True
except ImportError:
    SVTTK_AVAILABLE = False

# 羊皮纸 + 木框主题（素材缺失或模块导入失败时，程序照常运行，只是没有这个选项）
try:
    import parchment_skin as PS
    PARCH_AVAILABLE = bool(PS.available())
except Exception:
    PS = None
    PARCH_AVAILABLE = False

SV_THEMES = ["sun-valley-light", "sun-valley-dark"]
ART_THEME = "artocarpus-dark"      # 自己设计的暗色主题（不依赖任何外部库）
PARCH_THEME = "artocarpus-parchment"   # 羊皮纸 + 木框主题（无边框窗口，需重启生效）
DEFAULT_THEME = ART_THEME
UI_STYLE_VERSION = 3   # 界面风格版本：旧设置（风格版本<3）首次启动会切换到新的默认主题一次
THEME_LABELS = {ART_THEME: "Artocarpus 暗色 (绿)", "sun-valley-light": "Sun Valley 亮色 (Light)", "sun-valley-dark": "Sun Valley 暗色 (Dark)", PARCH_THEME: "羊皮纸 木框"}
# Artocarpus 主题配色：深灰底带一点绿调，主色取自叶子图标的绿色
ART_PALETTE = dict(
    bg="#191c18", field="#242822", btn="#2c312a", btn_hover="#363c33", btn_press="#222620",
    border="#3a4136", fg="#e8ece4", muted="#9aa392", disabled="#59614f",
    accent="#7cb342", accent_hover="#8fc455", accent_press="#659a35", accent_dim="#4f7a2c", accent_fg="#10190a",
    danger="#ff9a90",
)

def _hex2rgb(c): return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))

# 当前用于"运行时画图"的配色：None＝默认的 ART_PALETTE；安装别的主题（如羊皮纸）期间临时换成它的配色
_PAL = [None]

def _art_image(master, w, h, pick):
    """逐像素画一张图（4x4 超采样做抗锯齿）。pick(x, y) 返回该点的 '#rrggbb' 颜色，颜色已混合好背景"""
    img = tk.PhotoImage(master=master, width=w, height=h)
    ss = 4
    rows = []
    for y in range(h):
        row = []
        for x in range(w):
            r = g = b = 0
            for sy in range(ss):
                for sx in range(ss):
                    cr, cg, cb = _hex2rgb(pick(x + (sx + .5) / ss, y + (sy + .5) / ss))
                    r += cr; g += cg; b += cb
            n = ss * ss
            row.append("#%02x%02x%02x" % (r // n, g // n, b // n))
        rows.append(row)
    img.put(rows)
    return img

def _in_round_rect(px, py, w, h, inset, radius):
    r = max(radius - inset, 0.01)
    dx = max(abs(px - w / 2) - (w / 2 - inset - r), 0)
    dy = max(abs(py - h / 2) - (h / 2 - inset - r), 0)
    return dx * dx + dy * dy <= r * r

def _seg_dist(px, py, a, b):
    ax, ay = a; bx, by = b
    vx, vy = bx - ax, by - ay
    t = max(0, min(1, ((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy)))
    cx, cy = ax + t * vx, ay + t * vy
    return ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5

def _art_checkbox(master, fill, border, tick=None, size=18, gap=8):
    P = _PAL[0] or ART_PALETTE; k = size / 18.0
    pts = [(4.6 * k, 9.4 * k), (7.8 * k, 12.3 * k), (13.4 * k, 5.9 * k)]
    def pick(px, py):
        if tick and (_seg_dist(px, py, pts[0], pts[1]) <= 1.0 * k or _seg_dist(px, py, pts[1], pts[2]) <= 1.0 * k): return tick
        if _in_round_rect(px, py, size, size, 1.2, 4.5): return fill
        if _in_round_rect(px, py, size, size, 0, 4.5): return border
        return P["bg"]
    return _art_image(master, size + gap, size, pick)

def _art_thumb(master, fill, size=16):
    P = _PAL[0] or ART_PALETTE; c = size / 2.0
    def pick(px, py):
        d = ((px - c) ** 2 + (py - c) ** 2) ** 0.5
        if d <= c - 0.8: return fill
        if d <= c - 0.1: return P["bg"]
        return P["bg"]
    return _art_image(master, size, size, pick)

def _art_track(master, color, w=10, h=4):
    P = _PAL[0] or ART_PALETTE
    def pick(px, py):
        return color if _in_round_rect(px, py, w, h, 0, h / 2.0) else P["bg"]
    return _art_image(master, w, h, pick)

def _install_art_images(style):
    """圆角复选框、圆形滑块（运行时画出来，不需要图片文件）"""
    P = _PAL[0] or ART_PALETTE; m = style.master
    box = {
        "off": _art_checkbox(m, P["field"], P["border"]),
        "off_hover": _art_checkbox(m, P["field"], P["accent_dim"]),
        "off_dis": _art_checkbox(m, P["bg"], P["btn"]),
        "on": _art_checkbox(m, P["accent"], P["accent"], P["accent_fg"]),
        "on_hover": _art_checkbox(m, P["accent_hover"], P["accent_hover"], P["accent_fg"]),
        "on_dis": _art_checkbox(m, P["btn"], P["btn"], P["disabled"]),
    }
    thumb = {"n": _art_thumb(m, P["accent"]), "h": _art_thumb(m, P["accent_hover"]), "d": _art_thumb(m, P["disabled"])}
    track = _art_track(m, P.get("track") or "#444d3f")
    m._art_images = list(getattr(m, "_art_images", [])) + list(box.values()) + list(thumb.values()) + [track]   # 挂在根窗口上保留引用（挂在临时的 Style 上会被回收，图片就消失了）
    style.element_create("Artocarpus.Check", "image", str(box["off"]),
                         ("selected", "disabled", str(box["on_dis"])), ("disabled", str(box["off_dis"])),
                         ("selected", "active", str(box["on_hover"])), ("selected", str(box["on"])),
                         ("active", str(box["off_hover"])), sticky="w")
    style.layout("TCheckbutton", [("Checkbutton.padding", {"sticky": "nswe", "children": [
        ("Artocarpus.Check", {"side": "left", "sticky": ""}),
        ("Checkbutton.focus", {"side": "left", "sticky": "w", "children": [("Checkbutton.label", {"sticky": "nswe"})]})]})])
    style.element_create("Horizontal.Scale.slider", "image", str(thumb["n"]),
                         ("disabled", str(thumb["d"])), ("active", str(thumb["h"])), sticky="")
    style.element_create("Horizontal.Scale.track", "image", str(track), border=(4, 0, 4, 0), sticky="we")
    style.layout("Horizontal.TScale", [("Horizontal.Scale.trough", {"sticky": "nswe", "children": [
        ("Horizontal.Scale.track", {"sticky": "we"}),
        ("Horizontal.Scale.slider", {"side": "left", "sticky": ""})]})])

def install_artocarpus_theme(style, name=None, palette=None, post=None):
    """基于 clam 创建扁平主题（每个主题名只创建一次）。
    默认创建暗色主题；羊皮纸等其它主题传 (style, 主题名, 配色, post)：
    post(style) 会在新主题已激活时调用，用来追加该主题独有的元素（如图片选项卡）。"""
    name = name or ART_THEME
    palette = palette or ART_PALETTE
    old = _PAL[0]
    _PAL[0] = palette                      # 让运行时画图的函数用这套配色
    try:
        _install_theme_impl(style, name, palette, post)
    finally:
        _PAL[0] = old

def _install_theme_impl(style, name, P, post=None):
    if name in style.theme_names(): return
    def box(bg):  # 把 clam 的立体边框改成平的
        return dict(bordercolor=P["border"], lightcolor=bg, darkcolor=bg)
    entry = dict(fieldbackground=P["field"], foreground=P["fg"], insertcolor=P["fg"], padding=(6, 3),
                 selectbackground=P["accent"], selectforeground=P["accent_fg"], **box(P["field"]))
    entry_map = {"bordercolor": [("focus", P["accent"]), ("disabled", P["btn"])],
                 "lightcolor": [("focus", P["field"])], "darkcolor": [("focus", P["field"])],
                 "fieldbackground": [("disabled", P["bg"]), ("readonly", P["field"])],
                 "foreground": [("disabled", P["disabled"])]}
    check = dict(background=P["bg"], foreground=P["fg"], indicatorbackground=P["field"], indicatorforeground=P["accent_fg"],
                 upperbordercolor=P["border"], lowerbordercolor=P["border"], padding=(2, 3))
    check_map = {"indicatorbackground": [("selected", P["accent"]), ("pressed", P["btn_press"]), ("disabled", P["bg"])],
                 "upperbordercolor": [("selected", P["accent"])], "lowerbordercolor": [("selected", P["accent"])],
                 "foreground": [("disabled", P["disabled"])], "background": [("active", P["bg"])]}
    settings = {
        ".": {"configure": dict(background=P["bg"], foreground=P["fg"], fieldbackground=P["field"], troughcolor=P["field"],
                                bordercolor=P["border"], lightcolor=P["bg"], darkcolor=P["bg"], focuscolor=P["bg"],
                                insertcolor=P["fg"], selectbackground=P["accent"], selectforeground=P["accent_fg"]),
              "map": {"foreground": [("disabled", P["disabled"])]}},
        "TFrame": {"configure": {"background": P["bg"]}},
        "TLabel": {"configure": {"background": P["bg"], "foreground": P["fg"]}, "map": {"foreground": [("disabled", P["disabled"])]}},
        "TLabelframe": {"configure": dict(background=P["bg"], relief="solid", borderwidth=1, **box(P["bg"]))},
        "TLabelframe.Label": {"configure": {"background": P["bg"], "foreground": P["accent"], "padding": (4, 0)}},
        "TButton": {"configure": dict(background=P["btn"], foreground=P["fg"], focuscolor=P["btn"], padding=(10, 4), anchor="center", relief="flat", **box(P["btn"])),
                    "map": {"background": [("disabled", P["bg"]), ("pressed", P["btn_press"]), ("active", P["btn_hover"])],
                            "foreground": [("disabled", P["disabled"])],
                            "bordercolor": [("disabled", P["btn"]), ("pressed", P["accent"]), ("active", P["accent_dim"])],
                            "lightcolor": [("pressed", P["btn_press"]), ("active", P["btn_hover"])],
                            "darkcolor": [("pressed", P["btn_press"]), ("active", P["btn_hover"])]}},
        "Accent.TButton": {"configure": dict(background=P["accent"], foreground=P["accent_fg"], focuscolor=P["accent"], padding=(12, 5),
                                             bordercolor=P["accent"], lightcolor=P["accent"], darkcolor=P["accent"]),
                           "map": {"background": [("disabled", P["btn"]), ("pressed", P["accent_press"]), ("active", P["accent_hover"])],
                                   "foreground": [("disabled", P["disabled"])],
                                   "bordercolor": [("disabled", P["btn"]), ("pressed", P["accent_press"]), ("active", P["accent_hover"])],
                                   "lightcolor": [("pressed", P["accent_press"]), ("active", P["accent_hover"])],
                                   "darkcolor": [("pressed", P["accent_press"]), ("active", P["accent_hover"])]}},
        "Danger.TButton": {"configure": {"foreground": P["danger"]}, "map": {"foreground": [("disabled", P["disabled"])]}},
        "TEntry": {"configure": entry, "map": entry_map},
        "TSpinbox": {"configure": dict(entry, arrowcolor=P["muted"]), "map": entry_map},
        "TCombobox": {"configure": dict(entry, background=P["field"], arrowcolor=P["muted"]),
                      "map": dict(entry_map, background=[("active", P["btn"]), ("disabled", P["bg"])],
                                  arrowcolor=[("disabled", P["disabled"])],
                                  selectbackground=[("readonly", P["field"])], selectforeground=[("readonly", P["fg"])])},
        "TCheckbutton": {"configure": check, "map": check_map},
        "TRadiobutton": {"configure": check, "map": check_map},
        "Horizontal.TScale": {"configure": dict(background=P["bg"], troughcolor=P["bg"], bordercolor=P["bg"], lightcolor=P["bg"], darkcolor=P["bg"])},
        "TNotebook": {"configure": dict(background=P["bg"], tabmargins=(2, 4, 2, 0), **box(P["bg"]))},
        "TNotebook.Tab": {"configure": dict(background=P["field"], foreground=P["muted"], padding=(16, 7), bordercolor=P["border"], lightcolor=P["field"], darkcolor=P["field"]),
                          "map": {"background": [("selected", P["bg"]), ("active", P["btn_hover"])],
                                  "foreground": [("selected", P["accent"]), ("active", P["fg"])],
                                  "lightcolor": [("selected", P["bg"])], "darkcolor": [("selected", P["bg"])]}},
        "TScrollbar": {"configure": dict(background=P["btn"], troughcolor=P["bg"], arrowcolor=P["muted"], gripcount=0, relief="flat",
                                         bordercolor=P["bg"], lightcolor=P["btn"], darkcolor=P["btn"]),
                       "map": {"background": [("pressed", P["accent_dim"]), ("active", P["btn_hover"])]}},
        "TProgressbar": {"configure": dict(background=P["accent"], troughcolor=P["field"], bordercolor=P["border"], lightcolor=P["accent"], darkcolor=P["accent"])},
        "TSeparator": {"configure": {"background": P["border"]}},
        "Treeview": {"configure": dict(background=P["field"], fieldbackground=P["field"], foreground=P["fg"], rowheight=24,
                                       bordercolor=P["border"], lightcolor=P["field"], darkcolor=P["field"]),
                     "map": {"background": [("selected", P["accent"])], "foreground": [("selected", P["accent_fg"])]}},
        "Treeview.Heading": {"configure": dict(background=P["btn"], foreground=P["fg"], relief="flat", padding=(6, 4),
                                               bordercolor=P["border"], lightcolor=P["btn"], darkcolor=P["btn"]),
                             "map": {"background": [("active", P["btn_hover"])]}},
    }
    style.theme_create(name, parent="clam", settings=settings)
    prev = style.theme_use()
    style.theme_use(name)
    try:
        try: _install_art_images(style)
        except Exception: pass      # 画图失败时退回 clam 自带的样子，不影响使用
        if post:
            try: post(style)
            except Exception: pass  # 主题专属元素失败时，保留基础样式
    finally: style.theme_use(prev)

# sv-ttk 的配色，用来给不属于 ttk 的控件（Text / Listbox / 对话框背景）配上同样的颜色
SV_PALETTE = {
    "sun-valley-light": dict(bg="#fafafa", fg="#1c1c1c", field="#ffffff", border="#d0d0d0", sel="#2f60d8", selfg="#ffffff", accent="#005fb8"),
    "sun-valley-dark":  dict(bg="#1c1c1c", fg="#fafafa", field="#2b2b2b", border="#454545", sel="#2f60d8", selfg="#ffffff", accent="#57c8ff"),
}

def resolve_saved_theme(settings):
    """从设置里决定启动用的主题：旧版本的设置只迁移一次到新的默认主题"""
    theme = settings.get("selected_theme", DEFAULT_THEME)
    if settings.get("ui_style_version", 1) < UI_STYLE_VERSION:
        theme = DEFAULT_THEME
    if theme in SV_THEMES and not SVTTK_AVAILABLE:
        theme = DEFAULT_THEME
    if theme == PARCH_THEME and not PARCH_AVAILABLE:
        theme = DEFAULT_THEME
    return theme

# --- 屏幕翻译模块（skylark_ai.py）---
skylark_ai = None
_SKYLARK_ERR = None  # (语言表里的键, 参数) —— 显示时按当前界面语言翻译

def _load_skylark():
    """在程序所在文件夹、上一层、当前目录、主文件夹和 ~/Artocarpus* 里找 skylark_ai.py"""
    global skylark_ai, _SKYLARK_ERR
    import glob as _glob
    here = os.path.dirname(os.path.abspath(__file__))
    dirs = [here, os.path.dirname(here), os.getcwd(), os.path.expanduser("~")]
    dirs += sorted(_glob.glob(os.path.expanduser("~/Artocarpus*")))
    dirs += [os.path.join(d, "app") for d in list(dirs)]
    for d in dirs:
        if os.path.isfile(os.path.join(d, "skylark_ai.py")):
            if d not in sys.path:
                sys.path.insert(0, d)
            break
    try:
        import skylark_ai as _m
        skylark_ai = _m
    except ModuleNotFoundError as e:
        if e.name == "skylark_ai":
            _SKYLARK_ERR = ("skylark_err_notfound", (here,))
        else:
            _SKYLARK_ERR = ("skylark_err_module", (e.name, sys.executable, "pillow" if e.name == "PIL" else e.name))
    except Exception as e:
        _SKYLARK_ERR = ("skylark_err_load", (str(e),))

_load_skylark()

class PhoneFileBrowser(tk.Toplevel):
    def __init__(self, master, adb_path, device_serial, callback_func):
        super().__init__(master)
        self.transient(master)
        self.grab_set()
        self.title("浏览手机文件")
        self.geometry("500x600")

        self.adb_path = adb_path
        self.device_serial = device_serial
        self.callback = callback_func
        self.current_path = "/sdcard/"

        nav_frame = ttk.Frame(self)
        nav_frame.pack(fill=tk.X, padx=5, pady=5)
        self.btn_up = ttk.Button(nav_frame, text="⬅ 返回上一级", command=self._go_up)
        self.btn_up.pack(side=tk.LEFT)
        self.path_var = tk.StringVar(value=self.current_path)
        self.entry_path = ttk.Entry(nav_frame, textvariable=self.path_var)
        self.entry_path.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.entry_path.bind("<Return>", lambda e: self._populate_list(self.path_var.get()))

        list_frame = ttk.Frame(self)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5)
        self.tree = ttk.Treeview(list_frame, columns=("name",), show="headings", selectmode="browse")
        self.tree.heading("name", text="文件名")
        self.tree.column("name", anchor="w")
        vsb = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.tree.bind("<Double-1>", self._on_item_double_click)

        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Button(btn_frame, text="确定", command=self._on_ok).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="取消", command=self.destroy).pack(side=tk.RIGHT)
        self._populate_list(self.current_path)

    def _populate_list(self, path):
        if path == "/":
            self.current_path = path
        else:
            self.current_path = path.rstrip('/') + '/'
        self.path_var.set(self.current_path)
        self.tree.delete(*self.tree.get_children())
        self.update_idletasks()
        cmd = [self.adb_path, "-s", self.device_serial, "shell", "ls", "-F", self.current_path]
        def target():
            try:
                result = subprocess.run(cmd, capture_output=True, text=True, check=True, timeout=15, encoding='utf-8', errors='replace')
                folders = sorted([item for item in result.stdout.strip().splitlines() if item.endswith('/')])
                files = sorted([item for item in result.stdout.strip().splitlines() if not item.endswith('/')])
                self.master.after(0, lambda: self._insert_items(folders, files))
            except Exception as e:
                self.master.after(0, lambda err=e: messagebox.showerror("错误", f"无法读取目录 {self.current_path}:\n{err}", parent=self))
        threading.Thread(target=target, daemon=True).start()

    def _insert_items(self, folders, files):
        # 去除文件夹条目的'/'后缀
        for item in folders:
            folder_name = item.rstrip('/')  # 关键修改：去除后缀
            self.tree.insert("", "end", values=(f"📁 {folder_name}",))
        for item in files:
            self.tree.insert("", "end", values=(f"📄 {item}",))

    def _on_item_double_click(self, event):
        item_id = self.tree.focus()
        if not item_id: return
        item_text_with_icon = self.tree.item(item_id, "values")[0]
        if item_text_with_icon.startswith("📁"):
            item_text = item_text_with_icon[2:]  # 去掉图标前缀
            # 正确拼接路径（当前路径 + 文件夹名 + '/'）
            new_path = os.path.join(self.current_path, item_text) + '/'
            self._populate_list(new_path)

    def _go_up(self):
        if self.current_path in ["", "/"]: 
            return  # 已经在根目录
        
        # 使用os.path处理路径
        parent_path = os.path.dirname(self.current_path.rstrip('/'))
        if parent_path:
            parent_path += '/'  # 确保非根目录以'/'结尾
        else:
            parent_path = '/'  # 根目录
        
        self._populate_list(parent_path)

    def _on_ok(self):
        selected_path = self.current_path
        item_id = self.tree.focus()
        if item_id:
            item_text_with_icon = self.tree.item(item_id, "values")[0]
            item_text = item_text_with_icon[2:]  # 去掉图标前缀
            # 正确拼接路径
            selected_path = os.path.join(self.current_path, item_text)
        
        # 返回前去除多余的'/'（根目录除外）
        if selected_path != "/":
            selected_path = selected_path.rstrip('/')
        
        self.callback(selected_path)
        self.destroy()
        
class DeviceSelector(tk.Toplevel):
    def __init__(self, master, devices, callback):
        super().__init__(master)
        self.title("选择 USB 设备")
        self.geometry("400x300")
        self.callback = callback
        self.transient(master)
        self.grab_set()

        ttk.Label(self, text="检测到多个设备，请选择要开启 TCP/IP 的设备：", padding=10).pack()
        
        self.listbox = tk.Listbox(self, font=("Arial", 10))
        self.listbox.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        for dev in devices:
            self.listbox.insert(tk.END, dev)
        
        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill=tk.X, pady=10)
        ttk.Button(btn_frame, text="确定", command=self._on_ok).pack(side=tk.RIGHT, padx=10)
        
    def _on_ok(self):
        selection = self.listbox.curselection()
        if selection:
            serial = self.listbox.get(selection[0]).split()[0] # 提取序列号
            self.callback(serial)
            self.destroy()  

class PCFileBrowser(tk.Toplevel):
    def __init__(self, master, callback_func):
        super().__init__(master)
        self.transient(master)
        self.grab_set()
        self.title("浏览电脑文件")
        self.geometry("600x600")
        self.callback = callback_func
        self.current_path = os.path.expanduser("~")

        nav_frame = ttk.Frame(self)
        nav_frame.pack(fill=tk.X, padx=5, pady=5)
        self.btn_up = ttk.Button(nav_frame, text="⬅ 返回上一级", command=self._go_up)
        self.btn_up.pack(side=tk.LEFT)
        self.path_var = tk.StringVar(value=self.current_path)
        self.entry_path = ttk.Entry(nav_frame, textvariable=self.path_var)
        self.entry_path.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        self.entry_path.bind("<Return>", lambda e: self._populate_list(self.path_var.get()))

        list_frame = ttk.Frame(self)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=5)
        self.tree = ttk.Treeview(list_frame, columns=("name",), show="headings", selectmode="browse")
        self.tree.heading("name", text="文件名")
        self.tree.column("name", anchor="w")
        vsb = ttk.Scrollbar(list_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side=tk.RIGHT, fill=tk.Y)
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        self.tree.bind("<Double-1>", self._on_item_double_click)

        btn_frame = ttk.Frame(self)
        btn_frame.pack(fill=tk.X, padx=5, pady=5)
        ttk.Button(btn_frame, text="确定", command=self._on_ok).pack(side=tk.RIGHT, padx=5)
        ttk.Button(btn_frame, text="取消", command=self.destroy).pack(side=tk.RIGHT)
        self._populate_list(self.current_path)

    def _populate_list(self, path):
        try:
            if not os.path.isdir(path):
                messagebox.showerror("路径错误", f"路径不存在或不是一个文件夹:\n{path}", parent=self)
                return
            self.current_path = os.path.abspath(path)
            self.path_var.set(self.current_path)
            self.tree.delete(*self.tree.get_children())
            self.update_idletasks()
            items = os.listdir(path)
            folders = sorted([f for f in items if os.path.isdir(os.path.join(path, f))])
            files = sorted([f for f in items if os.path.isfile(os.path.join(path, f))])
            self._insert_items(folders, files)
        except PermissionError:
            messagebox.showwarning("权限错误", f"无法访问此文件夹:\n{path}", parent=self)
        except Exception as e:
            messagebox.showerror("错误", f"读取目录时发生错误:\n{e}", parent=self)

    def _insert_items(self, folders, files):
        for folder in folders: self.tree.insert("", "end", values=(f"📁 {folder}",))
        for file in files: self.tree.insert("", "end", values=(f"📄 {file}",))

    def _on_item_double_click(self, event):
        item_id = self.tree.focus()
        if not item_id: return
        item_text_with_icon = self.tree.item(item_id, "values")[0]
        if item_text_with_icon.startswith("📁"):
            folder_name = item_text_with_icon[2:]
            new_path = os.path.join(self.current_path, folder_name)
            self._populate_list(new_path)

    def _go_up(self):
        new_path = os.path.dirname(self.current_path)
        if new_path != self.current_path: self._populate_list(new_path)

    def _on_ok(self):
        selected_path = self.current_path
        item_id = self.tree.focus()
        if item_id:
            item_text_with_icon = self.tree.item(item_id, "values")[0]
            item_name = item_text_with_icon[2:]
            selected_path = os.path.join(self.current_path, item_name)
        self.callback(selected_path)
        self.destroy()

# --- 语言字典 ---
LANGUAGES = {
    "app_title": {"zh": "Artocarpus (Scrcpy 图形界面) v8.1", "en": "Artocarpus (Scrcpy GUI) v8.1"},
    "tab_single_device": {"zh": "精细控制", "en": "Fine Control"},
    "tab_multi_device": {"zh": "多设备预设", "en": "Multi-Device Profiles"},
    "profile_label": {"zh": "预设 P{}", "en": "Profile P{}"},
    "profile_enable_checkbox": {"zh": "启用", "en": "Enable"},
    "profile_category_label": {"zh": "分类", "en": "Category"},
    "connect_selected_profiles_button": {"zh": "连接所有启用的预设", "en": "Connect Enabled Profiles"},
    "disconnect_all_profiles_button": {"zh": "断开所有预设连接", "en": "Disconnect All Profiles"},
    "duplicate_device_error_title": {"zh": "设备重复错误", "en": "Duplicate Device Error"},
    "duplicate_device_error_message": {"zh": "设备 '{}' 在多个启用的预设中被选中。请确保每个启用的预设都选择一个独一无二的设备。", "en": "Device '{}' is selected in multiple enabled profiles. Please ensure each enabled profile uses a unique device."},
    "error": {"zh": "错误", "en": "Error"}, "info": {"zh": "提示", "en": "Info"}, "warning": {"zh": "警告", "en": "Warning"},
    "translate_button": {"zh": "翻译", "en": "Translate"},
    "skylark_err_notfound": {"zh": "没有找到 skylark_ai.py。\n请把它复制到程序所在的文件夹：\n{}", "en": "skylark_ai.py was not found.\nPlease copy it into the program's folder:\n{}"},
    "skylark_err_module": {"zh": "缺少 Python 模块 {0}。请在终端运行：\n{1} -m pip install {2}", "en": "Missing Python module {0}. Run this in a terminal:\n{1} -m pip install {2}"},
    "skylark_err_load": {"zh": "屏幕翻译模块加载失败：{}", "en": "Failed to load the screen translator module: {}"},
    "skylark_unavailable": {"zh": "屏幕翻译模块不可用。", "en": "The screen translator module is unavailable."},
    "skylark_start_failed": {"zh": "屏幕翻译启动失败: {}", "en": "Failed to start the screen translator: {}"},
    "skylark_bar_failed": {"zh": "显示翻译悬浮条失败: {}", "en": "Failed to show the translator bar: {}"},
    "notice_label": {"zh": "手机重启后需先通过USB启用TCPIP模式才可以使用wifi连接。", "en": "After restart the phone, you need to enable TCPIP mode via USB before you can use the wifi connection."},
    "config_frame": {"zh": "全局配置", "en": "Global Configuration"}, "scrcpy_path_label": {"zh": "Scrcpy 命令/路径:", "en": "Scrcpy Command/Path:"},
    "browse_button": {"zh": "浏览", "en": "Browse"}, "browse_scrcpy_title": {"zh": "选择 scrcpy 可执行文件", "en": "Select scrcpy Executable"},
    "scrcpy_path_set_log": {"zh": "Scrcpy路径已设置为", "en": "Scrcpy path has been set to"},
    "scrcpy_path_invalid": {"zh": "Scrcpy路径无效或无执行权限", "en": "Scrcpy path is invalid or lacks execute permission"},
    "theme_label": {"zh": "界面主题:", "en": "Theme:"}, "language_label": {"zh": "语言:", "en": "Language:"},
    "connection_frame": {"zh": "连接与设备", "en": "Connection & Devices"}, "bitrate_label": {"zh": "比特率 (Mbps):", "en": "Bitrate (Mbps):"},
    "usb_tcpip_button": {"zh": "USB启TCPIP", "en": "USB TCPIP"}, "target_ip_label": {"zh": "目标IP (建连用):", "en": "Target IP (for connection):"},
    "connect_ip_button": {"zh": "连接此IP", "en": "Connect IP"}, "enter_ip_error": {"zh": "请输入IP地址！", "en": "Please enter an IP address!"},
    "autostart_checkbox": {"zh": "启动时自动连接", "en": "Auto-connect on startup"}, "devices_label": {"zh": "可用设备:", "en": "Available Devices:"},
    "refresh_button": {"zh": "刷新列表", "en": "Refresh"}, "select_device_error": {"zh": "请选择一个设备！", "en": "Please select a device!"},
    "scrcpy_already_running_error": {"zh": "Scrcpy已在运行，请先断开。", "en": "Scrcpy is already running. Please disconnect first."},
    "scrcpy_options_frame": {"zh": "Scrcpy 控制选项", "en": "Scrcpy Control Options"}, "crop_label": {"zh": "裁剪 (W:H:X:Y):", "en": "Crop (W:H:X:Y):"},
    "crop_warning": {"zh": "如需裁剪，所有W,H,X,Y参数必须填写有效非负数字。\nW和H必须大于0。", "en": "For cropping, all W,H,X,Y parameters must be valid non-negative numbers.\nW and H must be greater than 0."},
    "turn_off_screen_checkbox": {"zh": "关闭手机屏幕", "en": "Turn off screen"}, "large_window_checkbox": {"zh": "默认最大化启动", "en": "Start maximized by default"},
    "fullscreen_checkbox": {"zh": "全屏", "en": "Fullscreen"},
    "fullscreen_exit_hint": {"zh": "全屏时浮动退出按钮", "en": "Fullscreen exit button"},
    "h265_checkbox": {"zh": "使用 H.265 编码", "en": "Use H.265 codec"}, "max_fps_checkbox": {"zh": "帧率上限:", "en": "Max FPS:"}, "video_encoder_label": {"zh": "视频编码器:", "en": "Video Encoder:"},
    "encoder_default": {"zh": "自动 (Scrcpy 默认)", "en": "Auto (Scrcpy Default)"}, "custom_res_checkbox": {"zh": "自定义分辨率 (最大边):", "en": "Custom Resolution (max side):"},
    "record_checkbox": {"zh": "录制视频:", "en": "Record Video:"}, "record_path_button": {"zh": "选择保存位置", "en": "Select Save Location"},
    "record_path_label": {"zh": "保存至:", "en": "Save to:"}, "record_path_error": {"zh": "已启用录制但未指定保存路径。", "en": "Recording is enabled but no save path is specified."},
    "save_settings_button": {"zh": "保存所有设置", "en": "Save All Settings"}, "connect_device_button": {"zh": "连接选中设备", "en": "Connect Selected Device"},
    "disconnect_button": {"zh": "断开连接", "en": "Disconnect"}, "status_frame": {"zh": "状态显示栏", "en": "Status Log"},
    "settings_loaded": {"zh": "设置已加载。", "en": "Settings loaded."}, "settings_saved": {"zh": "设置已保存。", "en": "Settings saved."},
    "settings_load_fail": {"zh": "加载设置失败", "en": "Failed to load settings"}, "no_settings_file": {"zh": "未找到设置文件，使用默认设置。", "en": "Settings file not found, using defaults."},
    "theme_changed": {"zh": "界面主题已切换为", "en": "Theme changed to"}, "theme_change_fail": {"zh": "错误: 切换主题", "en": "Error: Failed to switch theme"},
    "theme_restart_needed": {"zh": "进出“羊皮纸 木框”主题需要重启程序才能生效。\n已保存你的选择，请关闭后重新打开程序。", "en": "Switching to or from the Parchment theme takes effect after a restart.\nYour choice has been saved; please close and reopen the app."},
    "theme_restart_title": {"zh": "需要重启", "en": "Restart required"},
    "language_changed": {"zh": "语言已切换为", "en": "Language changed to"},
    "tab_file_transfer": {"zh": "文件传输", "en": "File Transfer"},
    "pull_from_phone_frame": {"zh": "从手机复制到电脑 (adb pull)", "en": "Copy from Phone to PC (adb pull)"},
    "push_to_phone_frame": {"zh": "从电脑复制到手机 (adb push)", "en": "Copy from PC to Phone (adb push)"},
    "phone_source_path_label": {"zh": "手机源路径:", "en": "Phone Source Path:"},
    "pc_dest_path_label": {"zh": "电脑目标文件夹:", "en": "PC Destination Folder:"},
    "pc_source_path_label": {"zh": "电脑源文件/夹:", "en": "PC Source File/Folder:"},
    "phone_dest_path_label": {"zh": "手机目标路径:", "en": "Phone Destination Path:"},
    "browse_phone_button": {"zh": "浏览手机...", "en": "Browse Phone..."},
    "browse_pc_button": {"zh": "浏览电脑...", "en": "Browse PC..."},
    "path_not_selected": {"zh": "尚未选择", "en": "Not Selected"},
    "start_pull_button": {"zh": "开始复制 (手机 -> 电脑)", "en": "Start Copy (Phone -> PC)"},
    "start_push_button": {"zh": "开始复制 (电脑 -> 手机)", "en": "Start Copy (PC -> Phone)"},
    "tab_shortcuts": {"zh": "组合键用法", "en": "Shortcuts"},
    "tab_about": {"zh": "关于 & 更新", "en": "About & Update"},
    "about_app_frame": {"zh": "关于 Artocarpus", "en": "About Artocarpus"},
    "about_app_desc": {"zh": "Artocarpus 是一款 Scrcpy 图形界面工具，\n让你更方便地控制和管理 Android 设备。", "en": "Artocarpus is a GUI tool for Scrcpy,\nmaking it easier to control and manage Android devices."},
    "about_author": {"zh": "作者: JTLIAW", "en": "Author: JTLIAW"},
    "about_github_link": {"zh": "项目主页 (GitHub)", "en": "Project Homepage (GitHub)"},
    "scrcpy_version_frame": {"zh": "Scrcpy 版本管理", "en": "Scrcpy Version Manager"},
    "current_version_label": {"zh": "当前版本:", "en": "Current Version:"},
    "latest_version_label": {"zh": "最新版本:", "en": "Latest Version:"},
    "version_unknown": {"zh": "未知", "en": "Unknown"},
    "version_checking": {"zh": "检查中...", "en": "Checking..."},
    "version_up_to_date": {"zh": "✓ 已是最新版本", "en": "✓ Already up to date"},
    "version_outdated": {"zh": "⚠ 有新版本可用！", "en": "⚠ New version available!"},
    "version_check_failed": {"zh": "检查失败", "en": "Check failed"},
    "btn_check_update": {"zh": "检查更新", "en": "Check for Updates"},
    "btn_do_update": {"zh": "一键更新 Scrcpy", "en": "Update Scrcpy Now"},
    "btn_open_release": {"zh": "打开 GitHub 下载页", "en": "Open GitHub Releases"},
    "update_downloading": {"zh": "正在下载", "en": "Downloading"},
    "update_extracting": {"zh": "正在解压...", "en": "Extracting..."},
    "update_success": {"zh": "✓ Scrcpy 已更新完成！", "en": "✓ Scrcpy updated successfully!"},
    "update_failed": {"zh": "更新失败", "en": "Update failed"},
    "update_in_progress": {"zh": "正在准备更新...", "en": "Preparing update..."},
    "scrcpy_running_warning": {"zh": "Scrcpy 正在运行中，请先断开连接再更新。", "en": "Scrcpy is running. Please disconnect before updating."},
    "tab_advanced": {"zh": "高级工具", "en": "Advanced Tools"},
    "camera_btn_tooltip": {"zh": "摄像头模式", "en": "Camera Mode"},
    "camera_window_title": {"zh": "📷 摄像头模式", "en": "📷 Camera Mode"},
    "camera_not_supported": {"zh": "摄像头模式目前仅支持 Linux 系统。", "en": "Camera mode is currently only supported on Linux."},
    "camera_device_label": {"zh": "选择设备:", "en": "Select Device:"},
    "camera_facing_label": {"zh": "摄像头:", "en": "Camera:"},
    "camera_facing_back": {"zh": "后置摄像头", "en": "Back Camera"},
    "camera_facing_front": {"zh": "前置摄像头", "en": "Front Camera"},
    "camera_mic_label": {"zh": "启用麦克风", "en": "Enable Microphone"},
    "camera_v4l2_label": {"zh": "虚拟摄像头设备:", "en": "Virtual Camera Device:"},
    "camera_v4l2_hint": {"zh": "（此功能是使用手机摄像头代替WebCam,将虚拟摄像头设备输入到你的软件内）", "en": "(This feature allows you to input a virtual camera device into your software using your phone's camera instead of a webcam.)"},
    "camera_start_btn": {"zh": "▶ 启动摄像头模式", "en": "▶ Start Camera Mode"},
    "camera_stop_btn": {"zh": "■ 停止", "en": "■ Stop"},
    "camera_running": {"zh": "摄像头模式运行中...", "en": "Camera mode running..."},
    "camera_no_device": {"zh": "请先选择设备。", "en": "Please select a device first."},
    "camera_v4l2_missing": {"zh": "未检测到 v4l2loopback 模块，请先安装：\nsudo apt install v4l2loopback-dkms\nsudo modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label=\"Phone Camera\"", "en": "v4l2loopback module not found. Please install it first:\nsudo apt install v4l2loopback-dkms\nsudo modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label=\"Phone Camera\""},
    "camera_install_hint": {"zh": "安装后运行: sudo modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label=\"Phone Camera\"", "en": "After install, run: sudo modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label=\"Phone Camera\""},
    "camera_v4l2_device_label": {"zh": "可用虚拟设备:", "en": "Available Virtual Device:"},
    "camera_v4l2_no_device": {"zh": "未找到可用的 /dev/video* 设备，请确认 v4l2loopback 已正确加载。\n运行: sudo modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label=\"Phone Camera\"", "en": "No /dev/video* device found. Please confirm v4l2loopback is loaded.\nRun: sudo modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label=\"Phone Camera\""},
    "camera_resolution_label": {"zh": "分辨率限制:", "en": "Max Resolution:"},
    "camera_load_v4l2_btn": {"zh": "🔌 加载 v4l2loopback", "en": "🔌 Load v4l2loopback"},
    "camera_v4l2_loading": {"zh": "正在加载模块，请在弹窗中输入密码...", "en": "Loading module, please enter password in dialog..."},
    "camera_v4l2_load_success": {"zh": "✓ v4l2loopback 已加载", "en": "✓ v4l2loopback loaded"},
    "camera_v4l2_load_fail": {"zh": "✗ 加载失败，请手动运行: sudo modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label=\"Phone Camera\"", "en": "✗ Load failed. Run manually: sudo modprobe v4l2loopback exclusive_caps=1 video_nr=10 card_label=\"Phone Camera\""},
    "adv_app_manager_frame": {"zh": "应用管理", "en": "App Manager"},
    "adv_warning_title": {"zh": "⚠ 危险操作警告", "en": "⚠ Danger Warning"},
    "adv_warning_text": {"zh": "此功能是卸载手机应用。\n用于卸载手机默认安装的软件，但不包括需要ROOT权限的软件。\n删除后的软件将无法在这里安装回，你需要为自己的操作负全部责任。", "en": "This function is uninstalls mobile applications.\nIt uninstalls the default software installed on your phone, but excludes software that requires root access.\nDeleted software cannot be reinstalled here; you are fully responsible for your actions."},
    "adv_scan_btn": {"zh": "我了解风险，开始扫描应用", "en": "I understand the risks, scan apps"},
    "adv_scanning": {"zh": "正在扫描应用，请稍候...", "en": "Scanning apps, please wait..."},
    "adv_search_placeholder": {"zh": "搜索应用名称或包名...", "en": "Search app name or package..."},
    "adv_select_all": {"zh": "全选", "en": "Select All"},
    "adv_deselect_all": {"zh": "取消全选", "en": "Deselect All"},
    "adv_show_system": {"zh": "显示系统应用", "en": "Show System Apps"},
    "adv_uninstall_btn": {"zh": "🗑 卸载所选应用", "en": "🗑 Uninstall Selected"},
    "adv_no_selection": {"zh": "请先勾选要卸载的应用。", "en": "Please select apps to uninstall first."},
    "adv_confirm1_title": {"zh": "第一次确认", "en": "First Confirmation"},
    "adv_confirm1_msg": {"zh": "你即将卸载以下 {} 个应用：\n{}\n\n此操作不可撤销，确定继续？", "en": "You are about to uninstall {} app(s):\n{}\n\nThis cannot be undone. Continue?"},
    "adv_confirm2_title": {"zh": "最终确认", "en": "Final Confirmation"},
    "adv_confirm2_msg": {"zh": "最后确认：真的要永久卸载这 {} 个应用吗？\n卸载后无法通过本工具恢复！", "en": "Final confirmation: permanently uninstall {} app(s)?\nThey cannot be restored through this tool!"},
    "adv_uninstalling": {"zh": "正在卸载: {}", "en": "Uninstalling: {}"},
    "adv_uninstall_done": {"zh": "✓ 卸载完成，共卸载 {} 个应用。", "en": "✓ Done, {} app(s) uninstalled."},
    "adv_no_device": {"zh": "请先选择设备再扫描。", "en": "Please select a device before scanning."},
    "adv_app_count": {"zh": "共找到 {} 个应用", "en": "Found {} apps total"},
    "adv_col_name": {"zh": "应用名称", "en": "App Name"},
    "adv_col_package": {"zh": "包名", "en": "Package Name"},
    "adv_col_type": {"zh": "类型", "en": "Type"},
    "adv_type_system": {"zh": "系统", "en": "System"},
    "adv_type_user": {"zh": "用户", "en": "User"},
}

def get_executable_path(name):
    # Windows 需要 .exe 后缀
    if os.name == 'nt' and not name.endswith('.exe'):
        name_with_exe = name + '.exe'
    else:
        name_with_exe = name
    
    # 1. 检查打包后的路径 (PyInstaller)
    if hasattr(sys, '_MEIPASS'):
        bundled_path = os.path.join(sys._MEIPASS, name_with_exe if os.name == 'nt' else name)
        if os.path.exists(bundled_path): 
            return bundled_path
    
    # 2. 检查 AppImage 路径
    appdir = os.environ.get('APPDIR')
    if appdir:
        bundled_path = os.path.join(appdir, 'usr/bin', name)
        if os.path.exists(bundled_path) and os.access(bundled_path, os.X_OK): 
            return bundled_path
    
    # 3. 检查当前脚本目录
    script_dir = os.path.dirname(os.path.abspath(__file__))
    local_path = os.path.join(script_dir, name_with_exe if os.name == 'nt' else name)
    if os.path.exists(local_path):
        return local_path
    
    # 4. 检查系统 PATH（使用 shutil.which）
    import shutil
    which_result = shutil.which(name_with_exe if os.name == 'nt' else name)
    if which_result:
        return which_result
    
    # 5. 最后返回原名称（可能会失败，但会给出清晰的错误信息）
    return name_with_exe if os.name == 'nt' else name

class ScrcpyGUI:
    def __init__(self, master, initial_theme, initial_lang):
        self.master = master
        self.scrcpy_process = None
        self.multi_scrcpy_processes = {}
        self._multi_exit_btn_wins = {}
        self.translator = None  # 屏幕翻译（延迟创建）
        self.current_language = initial_lang
        self.auto_connect_performed = False
        
        # 修改主题列表，只保留指定的主题
        if TTKTHEMES_AVAILABLE: 
            # 定义允许的主题列表
            allowed_themes = ["yaru", "ubuntu", "radiance", "clam", "breeze", "arc", 
                            "scidgreen", "scidgery", "scidmint", "scidpink", "scidpurple", "scidsand"]
            
            # 获取可用的主题并过滤
            all_themes = sorted(self.master.get_themes()) if hasattr(self.master, "get_themes") else []
            self.available_themes = [theme for theme in all_themes if theme in allowed_themes]
        else: 
            self.available_themes = []
        if SVTTK_AVAILABLE:
            self.available_themes = list(SV_THEMES) + self.available_themes
        self.available_themes = [ART_THEME] + self.available_themes
        if PARCH_AVAILABLE:
            self.available_themes.insert(1, PARCH_THEME)   # 紧跟在 Artocarpus 暗色后面
        self._initial_theme = initial_theme
        self._current_theme = None
        self._apply_theme(initial_theme)   # 先应用主题，再创建控件
            
        self.available_languages = ["中文 (Chinese)", "英文 (English)"]
        self.profile_category_options = ["无 / None", "16:9", "4:3", "full screen"]
        self.profile_widgets = []
        self.last_connected_serial = None
        self.settings_file = os.path.join(os.path.expanduser("~"), ".scrcpy_gui_v4.json")
        self.scrcpy_launched = False
        self.adb_executable_path = get_executable_path("adb")
        self.default_scrcpy_path = get_executable_path("scrcpy")
        self.custom_scrcpy_path = ""  # 存储用户自定义的scrcpy路径
        self.pull_dest_pc_path_var = tk.StringVar()
        self.push_source_pc_path_var = tk.StringVar()

        self.master.title(self._("app_title"))
        self.master.geometry("820x730")

    # 设置窗口图标
        try:
            # 使用我们已有的 get_executable_path 函数来确保打包后也能找到图标
            icon_path = get_executable_path("artocarpus_icon.png")
            if os.path.exists(icon_path):
                icon_image = tk.PhotoImage(file=icon_path)
                self.master.iconphoto(True, icon_image)
            else:
                # 如果找不到图标文件，只在日志中提示，不影响程序运行
                self.log_status("图标文件 'artocarpus_icon.png' 未找到。")
        except Exception as e:
            self.log_status(f"加载图标时出错: {e}")

        self.lbl_notice = ttk.Label(self.master, text=self._("notice_label"), foreground="red", font=("Arial", 10, "bold"), anchor="center")
        self.lbl_notice.pack(side=tk.TOP, fill=tk.X, padx=10, pady=(5, 0))

        self.notebook = ttk.Notebook(self.master); self.notebook.pack(pady=5, padx=10, fill="both", expand=True)
        self.notebook.bind("<<NotebookTabChanged>>", self._on_tab_changed)
        self.tab1_frame = ttk.Frame(self.notebook); self.tab1_frame.columnconfigure(0, weight=1); self.tab1_frame.rowconfigure(999, weight=1); self.tab2_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.tab1_frame, text=self._("tab_single_device"))
        self.notebook.add(self.tab2_frame, text=self._("tab_multi_device"))
        self.tab3_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.tab3_frame, text=self._("tab_file_transfer"))
        self.tab4_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.tab4_frame, text=self._("tab_shortcuts"))
        self.tab5_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.tab5_frame, text=self._("tab_advanced"))
        self.tab6_frame = ttk.Frame(self.notebook)
        self.notebook.add(self.tab6_frame, text=self._("tab_about"))

        self._create_tab1_widgets()
        self._create_tab2_widgets()
        self._create_tab3_widgets()
        self._create_tab4_shortcuts()
        self._create_tab5_advanced()
        self._create_tab6_about()

        self.status_frame_container = ttk.Frame(self.master); self.status_frame_container.pack(pady=(0, 10), padx=10, fill="x", expand=False)
        self.status_frame = ttk.LabelFrame(self.status_frame_container, text=self._("status_frame")); self.status_frame.pack(fill="both", expand=True)
        self._create_status_log(self.status_frame)
        
        self.apply_custom_styles()
        self.load_settings()
        self.update_all_ui_texts()
        self._apply_native_widget_colors()   # 控件都创建好以后，再让日志框等原生控件套上主题颜色
        self.toggle_resolution_controls_state()
        self.toggle_recording_controls_state()
        self.refresh_device_list()
        self.master.after(1000, self.perform_startup_auto_connect)

    def _try_auto_launch_scrcpy(self, success, device_address_used):
        if success:
            self.scrcpy_process = None
            self.log_status(f"自动连接成功: {device_address_used}。尝试启动 Scrcpy。")
            self.master.after(2000, lambda: self._select_and_launch_scrcpy(device_address_used))
        else:
            self.log_status(f"自动连接失败: {device_address_used}。Scrcpy 未启动。")

    def _select_and_launch_scrcpy(self, device_to_select):
        if self.scrcpy_launched:
            self.log_status("⚠️ scrcpy 已启动，跳过重复启动")
            return

        self.scrcpy_launched = True  # 标记已启动
        # 确保我们切换到正确的页面来触发连接
        self.notebook.select(self.tab1_frame)
        self.master.update_idletasks()

        available_devices = self.combo_devices['values']
        if device_to_select in available_devices:
            self.combo_devices_var.set(device_to_select)
            self.log_status(f"自动启动: 已在列表中选中 {device_to_select}，启动 Scrcpy...")

            self.connect_selected_device()
        else:
            self.log_status(f"自动启动失败: 在设备列表中未找到 {device_to_select}。")

    def _(self, key):
        return LANGUAGES.get(key, {}).get(self.current_language, key)

    def _create_tab1_widgets(self):
        parent = self.tab1_frame; current_row=0

        self.config_frame = ttk.LabelFrame(parent, text=self._("config_frame")); self.config_frame.grid(row=current_row, column=0, columnspan=4, padx=5, pady=3, sticky="ew"); self.config_frame.grid_columnconfigure(1, weight=1); current_row+=1
        self.lbl_scrcpy_path = ttk.Label(self.config_frame, text=self._("scrcpy_path_label")); self.lbl_scrcpy_path.grid(row=0, column=0, padx=5, pady=3, sticky="w"); self.entry_scrcpy_path = ttk.Entry(self.config_frame); self.entry_scrcpy_path.grid(row=0, column=1, padx=5, pady=3, sticky="ew"); self.btn_browse_scrcpy = ttk.Button(self.config_frame, text=self._("browse_button"), command=self.browse_scrcpy_path, width=8); self.btn_browse_scrcpy.grid(row=0, column=4, padx=5, pady=3)
        self.lbl_theme = ttk.Label(self.config_frame, text=self._("theme_label")); self.lbl_theme.grid(row=1, column=0, padx=5, pady=3, sticky="w"); self.theme_var = tk.StringVar(value=self._theme_to_label(self._current_theme or self._initial_theme)); self.combo_theme = ttk.Combobox(self.config_frame, textvariable=self.theme_var, values=[self._theme_to_label(t) for t in self.available_themes], state="readonly", width=18);
        self.combo_theme.bind("<<ComboboxSelected>>", self.change_theme)
        self.combo_theme.grid(row=1, column=1, padx=5, pady=3, sticky="w")
        self.lbl_language = ttk.Label(self.config_frame, text=self._("language_label")); self.lbl_language.grid(row=1, column=2, padx=(10, 5), pady=3, sticky="e"); self.language_var = tk.StringVar(); lang_map = {"zh": "中文 (Chinese)", "en": "英文 (English)"}; self.language_var.set(lang_map.get(self.current_language)); self.combo_language = ttk.Combobox(self.config_frame, textvariable=self.language_var, values=self.available_languages, state="readonly", width=12); self.combo_language.bind("<<ComboboxSelected>>", self.change_language); self.combo_language.grid(row=1, column=4, padx=5, pady=3, sticky="e")


        
        self.conn_params_frame = ttk.LabelFrame(parent, text=self._("connection_frame")); self.conn_params_frame.grid(row=current_row, column=0, columnspan=4, padx=5, pady=3, sticky="ew"); self.conn_params_frame.grid_columnconfigure(3, weight=1); current_row+=1
        conn_frame_row = 0; self.lbl_bitrate = ttk.Label(self.conn_params_frame, text=self._("bitrate_label")); self.lbl_bitrate.grid(row=conn_frame_row, column=0, padx=5, pady=3, sticky="w"); self.scale_bitrate_var = tk.DoubleVar(value=5); self.scale_bitrate = ttk.Scale(self.conn_params_frame, from_=1, to=20, orient=tk.HORIZONTAL, length=150, variable=self.scale_bitrate_var, command=self.update_bitrate_label_display); self.scale_bitrate.grid(row=conn_frame_row, column=1, padx=5, pady=3, sticky="w"); self.lbl_bitrate_value = ttk.Label(self.conn_params_frame, text=f"{int(self.scale_bitrate_var.get())} Mbps"); self.lbl_bitrate_value.grid(row=conn_frame_row, column=2, padx=5, pady=3, sticky="w"); self.btn_tcpip_mode = ttk.Button(self.conn_params_frame, text=self._("usb_tcpip_button"), command=self.enable_tcpip_mode, width=12); self.btn_tcpip_mode.grid(row=conn_frame_row, column=3, padx=5, pady=3, sticky="e"); conn_frame_row += 1
        self.lbl_wifi_ip = ttk.Label(self.conn_params_frame, text=self._("target_ip_label")); self.lbl_wifi_ip.grid(row=conn_frame_row, column=0, padx=5, pady=3, sticky="w"); ip_auto_frame = ttk.Frame(self.conn_params_frame); ip_auto_frame.grid(row=conn_frame_row, column=1, columnspan=2, padx=0, pady=0, sticky="ew"); self.target_ip_var = tk.StringVar(); self.entry_wifi_ip = ttk.Entry(ip_auto_frame, textvariable=self.target_ip_var, width=18); self.entry_wifi_ip.pack(side=tk.LEFT, padx=(5,2)); self.var_auto_connect_startup = tk.BooleanVar(); self.chk_auto_connect_startup = ttk.Checkbutton(ip_auto_frame, text=self._("autostart_checkbox"), variable=self.var_auto_connect_startup); self.chk_auto_connect_startup.pack(side=tk.LEFT, padx=(2,5)); self.btn_adb_connect_ip = ttk.Button(self.conn_params_frame, text=self._("connect_ip_button"), command=self.adb_connect_wifi_ip_manual, width=12); self.btn_adb_connect_ip.grid(row=conn_frame_row, column=3, padx=5, pady=3, sticky="e"); conn_frame_row += 1
        self.lbl_devices = ttk.Label(self.conn_params_frame, text=self._("devices_label")); self.lbl_devices.grid(row=conn_frame_row, column=0, padx=5, pady=3, sticky="w"); self.combo_devices_var = tk.StringVar(); self.combo_devices = ttk.Combobox(self.conn_params_frame, textvariable=self.combo_devices_var, width=35, state="readonly"); self.combo_devices.grid(row=conn_frame_row, column=1, columnspan=2, padx=5, pady=3, sticky="ew"); self.btn_refresh_devices_tab1 = ttk.Button(self.conn_params_frame, text=self._("refresh_button"), command=self.refresh_device_list, width=12); self.btn_refresh_devices_tab1.grid(row=conn_frame_row, column=3, padx=5, pady=3, sticky="e")

        self.scrcpy_ctrl_frame = ttk.LabelFrame(parent, text=self._("scrcpy_options_frame")); self.scrcpy_ctrl_frame.grid(row=current_row, column=0, columnspan=4, padx=5, pady=3, sticky="ew"); self.scrcpy_ctrl_frame.grid_columnconfigure(1, weight=1); current_row+=1
        ctrl_row = 0
        self.lbl_video_encoder = ttk.Label(self.scrcpy_ctrl_frame, text=self._("video_encoder_label")); self.lbl_video_encoder.grid(row=ctrl_row, column=0, padx=5, pady=3, sticky="w"); self.encoder_options = [self._("encoder_default"), "H.265 (HEVC)", "c2.android.avc.encoder", "OMX.google.h264.encoder"]; self.video_encoder_var = tk.StringVar(value=self.encoder_options[0]); self.combo_video_encoder = ttk.Combobox(self.scrcpy_ctrl_frame, textvariable=self.video_encoder_var, values=self.encoder_options, width=30, state="readonly"); self.combo_video_encoder.grid(row=ctrl_row, column=1, columnspan=3, padx=5, pady=3, sticky="ew"); ctrl_row += 1
        self.var_enable_recording = tk.BooleanVar(value=False); self.chk_enable_recording = ttk.Checkbutton(self.scrcpy_ctrl_frame, text=self._("record_checkbox"), variable=self.var_enable_recording, command=self.toggle_recording_controls_state); self.chk_enable_recording.grid(row=ctrl_row, column=0, padx=5, pady=3, sticky="w"); self.record_format_var = tk.StringVar(value="mp4"); self.combo_record_format = ttk.Combobox(self.scrcpy_ctrl_frame, textvariable=self.record_format_var, values=["mp4", "mkv"], width=6, state="disabled"); self.combo_record_format.grid(row=ctrl_row, column=1, padx=(5,0), pady=3, sticky="w"); self.btn_browse_record_path = ttk.Button(self.scrcpy_ctrl_frame, text=self._("record_path_button"), command=self.browse_record_save_path, state=tk.DISABLED); self.btn_browse_record_path.grid(row=ctrl_row+1, column=0, padx=5, pady=3, sticky="ew")
        fps_frame = ttk.Frame(self.scrcpy_ctrl_frame); fps_frame.grid(row=ctrl_row, column=2, columnspan=2, padx=5, pady=3, sticky="e")
        self.var_limit_fps = tk.BooleanVar(value=True); self.fps_var = tk.IntVar(value=30)
        self.chk_limit_fps = ttk.Checkbutton(fps_frame, text=self._("max_fps_checkbox"), variable=self.var_limit_fps, command=self.toggle_fps_controls_state); self.chk_limit_fps.pack(side=tk.LEFT)
        self.scale_fps = ttk.Scale(fps_frame, from_=15, to=60, orient=tk.HORIZONTAL, length=90, variable=self.fps_var, command=self.update_fps_label_display); self.scale_fps.pack(side=tk.LEFT, padx=4)
        self.lbl_fps_value = ttk.Label(fps_frame, text="30", width=3); self.lbl_fps_value.pack(side=tk.LEFT)
        ctrl_row += 1
        self.lbl_record_path_display_label = ttk.Label(self.scrcpy_ctrl_frame, text=self._("record_path_label"), state=tk.DISABLED); self.entry_record_path_var = tk.StringVar(); self.lbl_record_path_display = ttk.Label(self.scrcpy_ctrl_frame, textvariable=self.entry_record_path_var, relief="sunken", width=40, state=tk.DISABLED, anchor="w", wraplength=350); self.lbl_record_path_display.grid(row=ctrl_row, column=1, columnspan=3, padx=5, pady=3, sticky="ew"); ctrl_row += 1
        self.lbl_crop = ttk.Label(self.scrcpy_ctrl_frame, text=self._("crop_label")); self.lbl_crop.grid(row=ctrl_row, column=0, padx=5, pady=3, sticky="w"); crop_inputs_frame = ttk.Frame(self.scrcpy_ctrl_frame); crop_inputs_frame.grid(row=ctrl_row, column=1, columnspan=2, padx=5, pady=3, sticky="ew"); self.entry_crop_w = ttk.Entry(crop_inputs_frame, width=5); self.entry_crop_w.pack(side=tk.LEFT, padx=(0,1)); ttk.Label(crop_inputs_frame, text=":").pack(side=tk.LEFT, padx=1); self.entry_crop_h = ttk.Entry(crop_inputs_frame, width=5); self.entry_crop_h.pack(side=tk.LEFT, padx=1); ttk.Label(crop_inputs_frame, text=":").pack(side=tk.LEFT, padx=1); self.entry_crop_x = ttk.Entry(crop_inputs_frame, width=5); self.entry_crop_x.pack(side=tk.LEFT, padx=1); ttk.Label(crop_inputs_frame, text=":").pack(side=tk.LEFT, padx=1); self.entry_crop_y = ttk.Entry(crop_inputs_frame, width=5); self.entry_crop_y.pack(side=tk.LEFT, padx=1); self.btn_save_settings = ttk.Button(self.scrcpy_ctrl_frame, text=self._("save_settings_button"), command=self.save_settings); self.btn_save_settings.grid(row=ctrl_row, column=3, padx=5, pady=3, sticky="e"); ctrl_row += 1
        self.var_custom_resolution = tk.BooleanVar(value=True); self.chk_custom_resolution = ttk.Checkbutton(self.scrcpy_ctrl_frame, text=self._("custom_res_checkbox"), variable=self.var_custom_resolution, command=self.toggle_resolution_controls_state); self.chk_custom_resolution.grid(row=ctrl_row, column=0, padx=5, pady=3, sticky="w"); self.resolution_scale_var = tk.IntVar(value=720); self.scale_resolution = ttk.Scale(self.scrcpy_ctrl_frame, from_=480, to=2560, orient=tk.HORIZONTAL, length=150, variable=self.resolution_scale_var, command=self.update_resolution_label_display, state=tk.DISABLED); self.scale_resolution.grid(row=ctrl_row, column=1, padx=5, pady=3, sticky="ew"); self.lbl_resolution_value = ttk.Label(self.scrcpy_ctrl_frame, text=f"{self.resolution_scale_var.get()}px", state=tk.DISABLED); self.lbl_resolution_value.grid(row=ctrl_row, column=2, columnspan=2, padx=5, pady=3, sticky="w"); ctrl_row += 1
        checkbox_options_frame = ttk.Frame(self.scrcpy_ctrl_frame); checkbox_options_frame.grid(row=ctrl_row, column=0, columnspan=4, padx=2, pady=(0, 2), sticky="w")
        self.var_turn_off_screen = tk.BooleanVar(); self.chk_turn_off_screen = ttk.Checkbutton(checkbox_options_frame, text=self._("turn_off_screen_checkbox"), variable=self.var_turn_off_screen); self.chk_turn_off_screen.pack(side=tk.LEFT, padx=5, pady=3)
        self.var_maximize_window = tk.BooleanVar(); self.chk_maximize_window = ttk.Checkbutton(checkbox_options_frame, text=self._("large_window_checkbox"), variable=self.var_maximize_window, command=self._on_maximize_toggled); self.chk_maximize_window.pack(side=tk.LEFT, padx=5, pady=3)
        self.var_fullscreen = tk.BooleanVar(); self.chk_fullscreen = ttk.Checkbutton(checkbox_options_frame, text=self._("fullscreen_checkbox"), variable=self.var_fullscreen, command=self._on_fullscreen_toggled); self.chk_fullscreen.pack(side=tk.LEFT, padx=5, pady=3)
        ctrl_row += 1
        

        action_frame = ttk.Frame(parent); action_frame.grid(row=current_row, column=0, columnspan=4, sticky="ew", padx=5, pady=5)
        action_frame.grid_columnconfigure(0, weight=1); action_frame.grid_columnconfigure(1, weight=1)
        self.btn_connect_selected = ttk.Button(action_frame, text=self._("connect_device_button"), command=self.connect_selected_device); self.btn_connect_selected.grid(row=0, column=0, padx=5, pady=3, sticky="ew")
        self.btn_disconnect = ttk.Button(action_frame, text=self._("disconnect_button"), command=self.disconnect_scrcpy); self.btn_disconnect.grid(row=0, column=1, padx=5, pady=3, sticky="ew")
        self.btn_camera_mode = ttk.Button(action_frame, text="📷", width=4, command=self.open_camera_mode); self.btn_camera_mode.grid(row=0, column=2, padx=(0, 5), pady=3, sticky="e")
        self.btn_translate = ttk.Button(action_frame, text=self._("translate_button"), width=9, command=self.open_translator); self.btn_translate.grid(row=0, column=3, padx=(0, 5), pady=3, sticky="e")

    def _create_tab2_widgets(self):
        parent = self.tab2_frame; profiles_container = ttk.Frame(parent); profiles_container.pack(pady=3, padx=5, fill="both", expand=True)
        for i in range(4):
            profile_frame = ttk.LabelFrame(profiles_container, text=self._("profile_label").format(i + 1)); profile_frame.pack(pady=3, padx=5, fill="x", expand=False)
            top_row = ttk.Frame(profile_frame); top_row.pack(fill="x", expand=True)
            enable_var = tk.BooleanVar(value=False); chk_enable = ttk.Checkbutton(top_row, text=self._("profile_enable_checkbox"), variable=enable_var); chk_enable.pack(side=tk.LEFT, padx=5, pady=3)
            lbl_device = ttk.Label(top_row, text=self._("devices_label")); lbl_device.pack(side=tk.LEFT, padx=5, pady=3)
            device_var = tk.StringVar(); combo_device = ttk.Combobox(top_row, textvariable=device_var, state="readonly", width=25); combo_device.pack(side=tk.LEFT, padx=5, pady=3, fill="x", expand=True)

            lbl_category = ttk.Label(top_row, text=self._("profile_category_label")); lbl_category.pack(side=tk.LEFT, padx=(15, 5), pady=3)
            category_var = tk.StringVar(value=self.profile_category_options[0])
            combo_category = ttk.Combobox(top_row, textvariable=category_var, values=self.profile_category_options, state="normal", width=8)
            combo_category.pack(side=tk.LEFT, padx=5, pady=3)

            fullscreen_var = tk.BooleanVar(value=False)
            chk_profile_fullscreen = ttk.Checkbutton(top_row, text=self._("fullscreen_checkbox"), variable=fullscreen_var)
            chk_profile_fullscreen.pack(side=tk.LEFT, padx=(15, 5), pady=3)

            bottom_row = ttk.Frame(profile_frame); bottom_row.pack(fill="x", expand=True)
            lbl_crop = ttk.Label(bottom_row, text=self._("crop_label")); lbl_crop.pack(side=tk.LEFT, padx=5, pady=3)
            crop_entries = {}; crop_frame = ttk.Frame(bottom_row)
            crop_frame.pack(side=tk.LEFT, padx=5, pady=3)
            entry_w = ttk.Entry(crop_frame, width=5); entry_w.pack(side=tk.LEFT); crop_entries['w'] = entry_w
            ttk.Label(crop_frame, text=":").pack(side=tk.LEFT)
            entry_h = ttk.Entry(crop_frame, width=5); entry_h.pack(side=tk.LEFT); crop_entries['h'] = entry_h
            ttk.Label(crop_frame, text=":").pack(side=tk.LEFT)
            entry_x = ttk.Entry(crop_frame, width=5); entry_x.pack(side=tk.LEFT); crop_entries['x'] = entry_x
            ttk.Label(crop_frame, text=":").pack(side=tk.LEFT)
            entry_y = ttk.Entry(crop_frame, width=5); entry_y.pack(side=tk.LEFT); crop_entries['y'] = entry_y
            lbl_encoder = ttk.Label(bottom_row, text=self._("video_encoder_label")); lbl_encoder.pack(side=tk.LEFT, padx=(15, 3), pady=3)
            encoder_options = [self._("encoder_default"), "c2.android.avc.encoder", "OMX.google.h264.encoder"]
            encoder_var = tk.StringVar(value=encoder_options[0])
            combo_encoder = ttk.Combobox(bottom_row, textvariable=encoder_var, values=encoder_options, width=26, state="readonly"); combo_encoder.pack(side=tk.LEFT, padx=5, pady=3)

            self.profile_widgets.append({"frame": profile_frame, "enable_var": enable_var, "device_var": device_var, "combo_device": combo_device, "lbl_category": lbl_category, "category_var": category_var, "combo_category": combo_category, "fullscreen_var": fullscreen_var, "chk_profile_fullscreen": chk_profile_fullscreen, "crop_entries": crop_entries, "encoder_var": encoder_var, "combo_encoder": combo_encoder, "lbl_encoder": lbl_encoder})

        action_frame = ttk.Frame(parent); action_frame.pack(pady=(3, 3), padx=5, fill="x", side="bottom")
        action_frame.columnconfigure(0, weight=1); action_frame.columnconfigure(1, weight=1); action_frame.columnconfigure(2, weight=1)
        btn_refresh_tab2 = ttk.Button(action_frame, text=self._("refresh_button"), command=self.refresh_device_list); btn_refresh_tab2.grid(row=0, column=0, padx=5, sticky="ew")
        btn_connect_multi = ttk.Button(action_frame, text=self._("connect_selected_profiles_button"), command=self.connect_multi_devices); btn_connect_multi.grid(row=0, column=1, padx=5, sticky="ew")
        btn_disconnect_multi = ttk.Button(action_frame, text=self._("disconnect_all_profiles_button"), command=self.disconnect_all_multi); btn_disconnect_multi.grid(row=0, column=2, padx=5, sticky="ew")

    def _create_status_log(self, parent_frame):
        parent_frame.grid_columnconfigure(0, weight=1); parent_frame.grid_rowconfigure(0, weight=1)
        self.txt_status_sb = ttk.Scrollbar(parent_frame, orient=tk.VERTICAL)
        self.txt_status = tk.Text(parent_frame, height=6, relief="solid", borderwidth=1, yscrollcommand=self.txt_status_sb.set, wrap=tk.WORD, font="TkTextFont")
        self.txt_status_sb.config(command=self.txt_status.yview); self.txt_status.grid(row=0, column=0, sticky="nsew"); self.txt_status_sb.grid(row=0, column=1, sticky="ns"); self.txt_status.config(state=tk.DISABLED)

    def _create_tab3_widgets(self):
        parent = self.tab3_frame
        parent.columnconfigure(0, weight=1)

        # 设备选择
        device_frame = ttk.Frame(parent)
        device_frame.grid(row=0, column=0, padx=5, pady=5, sticky="ew")
        self.lbl_tab3_devices = ttk.Label(device_frame, text=self._("devices_label"))
        self.lbl_tab3_devices.pack(side=tk.LEFT, padx=5)
        self.combo_devices_tab3_var = tk.StringVar()
        self.combo_devices_tab3 = ttk.Combobox(device_frame, textvariable=self.combo_devices_tab3_var, state="readonly")
        self.combo_devices_tab3.pack(side=tk.LEFT, padx=5, fill="x", expand=True)

        # --- 从手机 Pull 到电脑 ---
        self.pull_frame = ttk.LabelFrame(parent, text=self._("pull_from_phone_frame"))
        self.pull_frame.grid(row=1, column=0, padx=5, pady=5, sticky="ew")
        self.pull_frame.columnconfigure(1, weight=1)

        self.lbl_phone_source = ttk.Label(self.pull_frame, text=self._("phone_source_path_label"))
        self.lbl_phone_source.grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.entry_pull_source_phone = ttk.Entry(self.pull_frame)
        self.entry_pull_source_phone.grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        self.btn_browse_phone_pull = ttk.Button(self.pull_frame, text=self._("browse_phone_button"), command=lambda: self._open_phone_browser(self.entry_pull_source_phone))
        self.btn_browse_phone_pull.grid(row=0, column=2, padx=5, pady=5)

        self.lbl_pc_dest = ttk.Label(self.pull_frame, text=self._("pc_dest_path_label"))
        self.lbl_pc_dest.grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.pull_dest_pc_path_var = tk.StringVar(value=self._("path_not_selected"))
        ttk.Label(self.pull_frame, textvariable=self.pull_dest_pc_path_var, relief="sunken", anchor="w").grid(row=1, column=1, padx=5, pady=5, sticky="ew")
        self.btn_browse_pc_pull = ttk.Button(self.pull_frame, text=self._("browse_pc_button"), command=lambda: self._open_pc_browser(self.pull_dest_pc_path_var))
        self.btn_browse_pc_pull.grid(row=1, column=2, padx=5, pady=5)

        self.btn_start_pull = ttk.Button(self.pull_frame, text=self._("start_pull_button"), command=self._execute_pull)
        self.btn_start_pull.grid(row=2, column=0, columnspan=3, padx=5, pady=10, sticky="ew")

        # --- 从电脑 Push 到手机 ---
        self.push_frame = ttk.LabelFrame(parent, text=self._("push_to_phone_frame"))
        self.push_frame.grid(row=2, column=0, padx=5, pady=5, sticky="ew")
        self.push_frame.columnconfigure(1, weight=1)

        self.lbl_pc_source = ttk.Label(self.push_frame, text=self._("pc_source_path_label"))
        self.lbl_pc_source.grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.push_source_pc_path_var = tk.StringVar(value=self._("path_not_selected"))
        ttk.Label(self.push_frame, textvariable=self.push_source_pc_path_var, relief="sunken", anchor="w").grid(row=0, column=1, padx=5, pady=5, sticky="ew")
        self.btn_browse_pc_push = ttk.Button(self.push_frame, text=self._("browse_pc_button"), command=lambda: self._open_pc_browser(self.push_source_pc_path_var))
        self.btn_browse_pc_push.grid(row=0, column=2, padx=5, pady=5)

        self.lbl_phone_dest = ttk.Label(self.push_frame, text=self._("phone_dest_path_label"))
        self.lbl_phone_dest.grid(row=1, column=0, padx=5, pady=5, sticky="w")
        self.entry_push_dest_phone = ttk.Entry(self.push_frame)
        self.entry_push_dest_phone.grid(row=1, column=1, padx=5, pady=5, sticky="ew")
        self.btn_browse_phone_push = ttk.Button(self.push_frame, text=self._("browse_phone_button"), command=lambda: self._open_phone_browser(self.entry_push_dest_phone))
        self.btn_browse_phone_push.grid(row=1, column=2, padx=5, pady=5)

        self.btn_start_push = ttk.Button(self.push_frame, text=self._("start_push_button"), command=self._execute_push)
        self.btn_start_push.grid(row=2, column=0, columnspan=3, padx=5, pady=10, sticky="ew")

    def _open_phone_browser(self, target_entry):
        serial = self.combo_devices_tab3_var.get()
        if not serial:
            messagebox.showerror(self._("error"), self._("select_device_error"), parent=self.master)
            return
        def update_path_callback(path):
            target_entry.delete(0, tk.END)
            target_entry.insert(0, path)
        browser = PhoneFileBrowser(master=self.master, adb_path=self.adb_executable_path, device_serial=serial, callback_func=update_path_callback)
        browser.wait_window()
        
    def _open_pc_browser(self, target_var):
        def update_path_callback(path):
            target_var.set(path)
        browser = PCFileBrowser(master=self.master, callback_func=update_path_callback)
        browser.wait_window()

    def _open_phone_browser(self, target_entry):
        serial = self.combo_devices_tab3_var.get()
        if not serial:
            messagebox.showerror(self._("error"), self._("select_device_error"), parent=self.master)
            return
        def update_path_callback(path):
            target_entry.delete(0, tk.END)
            target_entry.insert(0, path)
        browser = PhoneFileBrowser(master=self.master, adb_path=self.adb_executable_path, device_serial=serial, callback_func=update_path_callback)
        browser.wait_window()
        
    def _open_pc_browser(self, target_var):
        def update_path_callback(path):
            target_var.set(path)
        browser = PCFileBrowser(master=self.master, callback_func=update_path_callback)
        browser.wait_window()

    def _run_adb_transfer_thread(self, cmd, success_msg, failure_msg):
        self.log_status(f"执行: {' '.join(cmd)}")
        def target():
            try:
                # 使用 Popen 来实时读取输出
                process = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding='utf-8', errors='replace', creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                
                # 逐行读取，实时更新到状态栏
                while True:
                    output = process.stdout.readline()
                    if output == '' and process.poll() is not None:
                        break
                    if output:
                        self.log_status(output.strip())
                
                # 检查最终结果
                if process.poll() == 0:
                    self.log_status(success_msg)
                else:
                    self.log_status(failure_msg)
            except Exception as e:
                self.log_status(f"执行传输时出错: {e}")

        threading.Thread(target=target, daemon=True).start()

    def _execute_pull(self):
        serial = self.combo_devices_tab3_var.get()
        phone_path = self.entry_pull_source_phone.get().strip()
        phone_path = phone_path.rstrip('*')  # 去掉可能的 *
        pc_path = self.pull_dest_pc_path_var.get()

        if not all([serial, phone_path, pc_path != self._("path_not_selected")]):
            messagebox.showerror(self._("error"), "请确保已选择设备，并已填写手机源路径和电脑目标文件夹。", parent=self.master)
            return
            
        cmd = [self.adb_executable_path, "-s", serial, "pull", phone_path, pc_path]
        self._run_adb_transfer_thread(cmd, f"成功将 {phone_path} 复制到 {pc_path}", "从手机复制失败。")

    def _execute_push(self):
        serial = self.combo_devices_tab3_var.get()
        pc_path = self.push_source_pc_path_var.get()
        phone_path = self.entry_push_dest_phone.get().strip()

        if not all([serial, phone_path, pc_path != self._("path_not_selected")]):
            messagebox.showerror(self._("error"), "请确保已选择设备，并已选择电脑源文件夹和填写手机目标路径。", parent=self.master)
            return
            
        cmd = [self.adb_executable_path, "-s", serial, "push", pc_path, phone_path]
        self._run_adb_transfer_thread(cmd, f"成功将 {pc_path} 复制到 {phone_path}", "向手机复制失败。")

    def _create_tab4_shortcuts(self):
        parent = self.tab4_frame
        
        # 创建带滚动条的Text控件
        text_frame = ttk.Frame(parent)
        text_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        text_widget = tk.Text(text_frame, wrap=tk.WORD, bd=0, highlightthickness=0, font=("Arial", 11), relief="sunken", padx=10, pady=10)
        scrollbar = ttk.Scrollbar(text_frame, command=text_widget.yview)
        text_widget.configure(yscrollcommand=scrollbar.set)
        
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        text_widget.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        # 定义快捷键和说明
        shortcuts = {
    		"切换全屏模式": "Alt + f",
   		 "Toggle fullscreen mode": "Alt + f",
   		 "旋转设备屏幕": "Alt + r",
    		"Rotate device screen": "Alt + r",
   		 "将窗口调整为1:1像素匹配（去除黑边）": "Alt + g",
    		"Resize window to 1:1 pixel perfect (remove black borders)": "Alt + g",
  		  "调整窗口大小以移除黑边": "Alt + x | 双击黑边",
   		 "Resize window to remove black borders": "Alt + x | Double-click black borders",
    		"点击 HOME 键": "Alt + h | 鼠标中键",
   		 "Click HOME key": "Alt + h | Middle mouse button",
    		"点击 BACK 键": "Alt + b | 鼠标右键",
    		"Click BACK key": "Alt + b | Right mouse button",
  		  "点击 APP_SWITCH 键 (多任务切换)": "Alt + s",
   		 "Click APP_SWITCH key (multi-tasking)": "Alt + s",
  		  "点击 MENU 键": "Alt + m",
   		 "Click MENU key": "Alt + m",
   		 "音量增加": "Alt + ↑ (上箭头)",
   		 "Volume up": "Alt + ↑ (Up arrow)",
   		 "音量减小": "Alt + ↓ (下箭头)",
   		 "Volume down": "Alt + ↓ (Down arrow)",
   		 "电源键 (锁屏/亮屏)": "Alt + p",
   		 "Power button (lock/unlock screen)": "Alt + p",
   		 "关闭手机屏幕 (保持投屏)": "Alt + o",
    		"Turn off device screen (keep mirroring)": "Alt + o",
   		 "开启手机屏幕": "Alt + Shift + o",
   		 "Turn on device screen": "Alt + Shift + o",
   		 "展开通知面板": "Alt + n",
  		  "Expand notification panel": "Alt + n",
   		 "展开设置面板": "Alt + Shift + n",
   		 "Expand settings panel": "Alt + Shift + n",
    		"折叠所有面板": "Alt + Shift + s",
   		 "Collapse all panels": "Alt + Shift + s",
   		 "复制内容到电脑剪贴板": "Alt + c",
    		"Copy content to computer clipboard": "Alt + c",
    		"粘贴电脑剪贴板内容到手机": "Alt + v",
    		"Paste computer clipboard content to device": "Alt + v",
   		 "注入电脑剪贴板内容为手机按键序列": "Alt + Shift + v",
    		"Inject computer clipboard content as device key events": "Alt + Shift + v",
    		"将设备文件拖拽到窗口以安装APK": "拖放 APK",
    		"Drag device file to window to install APK": "Drag and drop APK",
   		 "将文件推送到手机 /sdcard/Download/": "拖放 非APK文件",
    		"Push file to device /sdcard/Download/": "Drag and drop non-APK file"
}

        # 定义文本样式
        text_widget.tag_configure("key", font=("Arial", 11, "bold"), foreground="#007acc")
        text_widget.tag_configure("desc", font=("Arial", 11))

        # 插入内容
        for desc, key in shortcuts.items():
            text_widget.insert(tk.END, f"  • {desc}: ", "desc")
            text_widget.insert(tk.END, f"{key}\n\n", "key")

        # 设置为只读
        text_widget.config(state=tk.DISABLED)

    def _get_scrcpy_install_dir(self):
        """
        可靠地获取 scrcpy 安装目录。
        优先使用当前 scrcpy_gui.py 文件所在目录的同级 scrcpy/ 子目录，
        这样无论 Artocarpus 文件夹改名到什么版本都能正确找到。
        如果找不到则退回到 entry_scrcpy_path 的父目录。
        """
        # 方法1: 根据本脚本位置推算（最可靠，不受保存路径影响）
        try:
            script_dir = os.path.dirname(os.path.abspath(__file__))
            # scrcpy_gui.py 在 app/ 下，往上一级再进 scrcpy/
            candidate = os.path.join(os.path.dirname(script_dir), "scrcpy")
            if os.path.isdir(candidate):
                return candidate
            # 也可能直接在同一层
            candidate2 = os.path.join(script_dir, "scrcpy")
            if os.path.isdir(candidate2):
                return candidate2
        except Exception:
            pass
        # 方法2: 退回到 entry_scrcpy_path 的父目录
        scrcpy_exec = self.entry_scrcpy_path.get().strip()
        return os.path.dirname(scrcpy_exec) if scrcpy_exec else ""

    def _create_tab6_about(self):
        parent = self.tab6_frame
        parent.columnconfigure(0, weight=1)

        # --- 关于软件 ---
        self.about_frame = ttk.LabelFrame(parent, text=self._("about_app_frame"))
        self.about_frame.grid(row=0, column=0, padx=10, pady=(10, 5), sticky="ew")
        self.about_frame.columnconfigure(0, weight=1)

        self.lbl_about_desc = ttk.Label(self.about_frame, text=self._("about_app_desc"), justify=tk.CENTER, anchor="center")
        self.lbl_about_desc.grid(row=0, column=0, padx=10, pady=(8, 2), sticky="ew")
        self.lbl_about_author = ttk.Label(self.about_frame, text=self._("about_author"), anchor="center")
        self.lbl_about_author.grid(row=1, column=0, padx=10, pady=2, sticky="ew")
        self.lbl_artocarpus_link = ttk.Label(self.about_frame, text=self._("about_github_link"),
                                              foreground="#0066cc", cursor="hand2", font=("Arial", 10, "underline"))
        self.lbl_artocarpus_link.grid(row=2, column=0, padx=10, pady=(2, 8))
        self.lbl_artocarpus_link.bind("<Button-1>", lambda e: self._open_url("https://github.com/jtliaw/Artocarpus"))

        # --- Scrcpy 版本管理 ---
        self.scrcpy_ver_frame = ttk.LabelFrame(parent, text=self._("scrcpy_version_frame"))
        self.scrcpy_ver_frame.grid(row=1, column=0, padx=10, pady=5, sticky="ew")
        self.scrcpy_ver_frame.columnconfigure(1, weight=1)

        self.lbl_cur_ver_title = ttk.Label(self.scrcpy_ver_frame, text=self._("current_version_label"))
        self.lbl_cur_ver_title.grid(row=0, column=0, padx=10, pady=8, sticky="w")
        self.lbl_current_version = ttk.Label(self.scrcpy_ver_frame, text=self._("version_unknown"), font=("Arial", 10, "bold"))
        self.lbl_current_version.grid(row=0, column=1, padx=5, pady=8, sticky="w")
        self.btn_check_update = ttk.Button(self.scrcpy_ver_frame, text=self._("btn_check_update"), command=self.check_scrcpy_update, width=16)
        self.btn_check_update.grid(row=0, column=2, padx=10, pady=8, sticky="e")

        self.lbl_lat_ver_title = ttk.Label(self.scrcpy_ver_frame, text=self._("latest_version_label"))
        self.lbl_lat_ver_title.grid(row=1, column=0, padx=10, pady=8, sticky="w")
        self.lbl_latest_version = ttk.Label(self.scrcpy_ver_frame, text="—", font=("Arial", 10, "bold"))
        self.lbl_latest_version.grid(row=1, column=1, padx=5, pady=8, sticky="w")
        self.btn_do_update = ttk.Button(self.scrcpy_ver_frame, text=self._("btn_do_update"), command=self.do_scrcpy_update, width=16, state=tk.DISABLED)
        self.btn_do_update.grid(row=1, column=2, padx=10, pady=8, sticky="e")

        self.lbl_update_status = ttk.Label(self.scrcpy_ver_frame, text="", foreground="gray")
        self.lbl_update_status.grid(row=2, column=0, columnspan=2, padx=10, pady=(0, 8), sticky="w")
        self.lbl_scrcpy_release_link = ttk.Label(self.scrcpy_ver_frame, text=self._("btn_open_release"),
                                                   foreground="#0066cc", cursor="hand2", font=("Arial", 10, "underline"))
        self.lbl_scrcpy_release_link.grid(row=2, column=2, padx=10, pady=(0, 8), sticky="e")
        self.lbl_scrcpy_release_link.bind("<Button-1>", lambda e: self._open_url("https://github.com/Genymobile/scrcpy/releases/latest"))

        self.master.after(800, self.fetch_current_scrcpy_version)

    # ─────────────────────────────────────────────
    # 📷 摄像头模式
    # ─────────────────────────────────────────────
    def open_camera_mode(self):
        if os.name == 'nt':
            messagebox.showinfo(self._("info"), self._("camera_not_supported"), parent=self.master)
            return
        win = tk.Toplevel(self.master)
        win.title(self._("camera_window_title"))
        win.geometry("500x330")
        win.resizable(False, False)
        win.transient(self.master)
        win.grab_set()
        win.columnconfigure(1, weight=1)

        # 设备选择
        ttk.Label(win, text=self._("camera_device_label")).grid(row=0, column=0, padx=10, pady=8, sticky="w")
        cam_device_var = tk.StringVar()
        devices = list(self.combo_devices["values"]) if self.combo_devices["values"] else []
        combo_cam_dev = ttk.Combobox(win, textvariable=cam_device_var, values=devices, state="readonly", width=28)
        if devices: combo_cam_dev.current(0)
        combo_cam_dev.grid(row=0, column=1, padx=10, pady=8, sticky="ew")

        # 前置/后置
        ttk.Label(win, text=self._("camera_facing_label")).grid(row=1, column=0, padx=10, pady=8, sticky="w")
        facing_var = tk.StringVar(value="back")
        facing_frame = ttk.Frame(win)
        facing_frame.grid(row=1, column=1, padx=10, pady=8, sticky="w")
        ttk.Radiobutton(facing_frame, text=self._("camera_facing_back"), variable=facing_var, value="back").pack(side=tk.LEFT, padx=5)
        ttk.Radiobutton(facing_frame, text=self._("camera_facing_front"), variable=facing_var, value="front").pack(side=tk.LEFT, padx=5)

        # 分辨率限制
        ttk.Label(win, text=self._("camera_resolution_label")).grid(row=2, column=0, padx=10, pady=5, sticky="w")
        res_frame = ttk.Frame(win)
        res_frame.grid(row=2, column=1, padx=10, pady=5, sticky="w")
        res_var = tk.StringVar(value="1280")
        for r in ["640", "1280", "1920"]:
            ttk.Radiobutton(res_frame, text=r, variable=res_var, value=r).pack(side=tk.LEFT, padx=4)

        # v4l2 虚拟设备 — 自动扫描可用设备
        ttk.Label(win, text=self._("camera_v4l2_label")).grid(row=3, column=0, padx=10, pady=(8, 0), sticky="w")
        v4l2_var = tk.StringVar(value="/dev/video10")
        import glob
        available_v4l2 = sorted(glob.glob("/dev/video*"))
        if available_v4l2:
            v4l2_combo = ttk.Combobox(win, textvariable=v4l2_var, values=available_v4l2, width=18)
            preferred = [d for d in available_v4l2 if int(d.replace("/dev/video", "") or 0) >= 10]
            v4l2_var.set(preferred[0] if preferred else available_v4l2[-1])
            v4l2_combo.grid(row=3, column=1, padx=10, pady=(8, 0), sticky="w")
        else:
            ttk.Entry(win, textvariable=v4l2_var, width=20).grid(row=3, column=1, padx=10, pady=(8, 0), sticky="w")

        ttk.Label(win, text=self._("camera_v4l2_hint"), foreground="gray",
                  wraplength=300, justify=tk.LEFT).grid(row=4, column=0, columnspan=2, padx=10, pady=(2, 5), sticky="w")

        # 状态标签
        status_lbl = ttk.Label(win, text="", foreground="gray")
        status_lbl.grid(row=5, column=0, columnspan=2, padx=10, pady=2, sticky="w")

        # 按钮行
        btn_frame = ttk.Frame(win)
        btn_frame.grid(row=6, column=0, columnspan=2, pady=10)
        cam_proc = [None]

        def load_v4l2():
            """用 pkexec 图形化询问密码来加载 v4l2loopback 模块"""
            import subprocess as _sp
            status_lbl.config(text=self._("camera_v4l2_loading"), foreground="gray")
            btn_load.config(state=tk.DISABLED)
            def do_load():
                try:
                    result = _sp.run(
                        ["pkexec", "modprobe", "v4l2loopback", "exclusive_caps=1", "video_nr=10", "card_label=Phone Camera"],
                        capture_output=True, text=True, timeout=30
                    )
                    if result.returncode == 0:
                        new_devices = sorted(glob.glob("/dev/video*"))
                        def update_ui_ok():
                            status_lbl.config(text=self._("camera_v4l2_load_success"), foreground="green")
                            btn_load.config(state=tk.NORMAL)
                            self.log_status("v4l2loopback 模块已加载")
                            if new_devices:
                                try:
                                    v4l2_combo.config(values=new_devices)
                                    preferred2 = [d for d in new_devices if int(d.replace("/dev/video", "") or 0) >= 10]
                                    v4l2_var.set(preferred2[0] if preferred2 else new_devices[-1])
                                except Exception:
                                    pass
                        win.after(0, update_ui_ok)
                    else:
                        def update_ui_fail():
                            status_lbl.config(text=self._("camera_v4l2_load_fail"), foreground="red")
                            btn_load.config(state=tk.NORMAL)
                            self.log_status(f"v4l2loopback 加载失败: {result.stderr.strip()}")
                        win.after(0, update_ui_fail)
                except Exception as e:
                    win.after(0, lambda: (
                        status_lbl.config(text=str(e), foreground="red"),
                        btn_load.config(state=tk.NORMAL)
                    ))
            threading.Thread(target=do_load, daemon=True).start()

        def start_camera():
            serial = cam_device_var.get().strip()
            if not serial:
                status_lbl.config(text=self._("camera_no_device"), foreground="red")
                return
            import subprocess as _sp
            chk = _sp.run(["lsmod"], capture_output=True, text=True)
            if "v4l2loopback" not in chk.stdout:
                messagebox.showwarning(self._("warning"), self._("camera_v4l2_missing"), parent=win)
                return
            v4l2_dev = v4l2_var.get().strip()
            if not os.path.exists(v4l2_dev):
                messagebox.showwarning(self._("warning"), self._("camera_v4l2_no_device"), parent=win)
                return
            scrcpy_exec = self.entry_scrcpy_path.get().strip()
            cmd = [
                scrcpy_exec,
                f"--serial={serial}",
                "--video-source=camera",
                f"--camera-facing={facing_var.get()}",
                "--video-codec=h264",
                f"--max-size={res_var.get()}",
                f"--v4l2-sink={v4l2_dev}",
                "--no-video-playback",
                "--no-audio",
            ]
            self.log_status(f"启动摄像头模式: {' '.join(cmd)}")
            status_lbl.config(text=self._("camera_running"), foreground="green")
            btn_start.config(state=tk.DISABLED)
            btn_stop.config(state=tk.NORMAL)
            def run():
                cam_proc[0] = _sp.Popen(cmd, stdout=_sp.PIPE, stderr=_sp.PIPE,
                                         text=True, encoding="utf-8", errors="replace")
                stdout, stderr = cam_proc[0].communicate()
                combined = (stdout + stderr).strip()
                if cam_proc[0].returncode != 0:
                    self.log_status(f"摄像头模式退出: {combined}")
                else:
                    self.log_status("摄像头模式已结束。")
                win.after(0, lambda: (
                    status_lbl.config(text="", foreground="gray"),
                    btn_start.config(state=tk.NORMAL),
                    btn_stop.config(state=tk.DISABLED)
                ))
            threading.Thread(target=run, daemon=True).start()

        def stop_camera():
            if cam_proc[0] and cam_proc[0].poll() is None:
                cam_proc[0].terminate()
            status_lbl.config(text="", foreground="gray")
            btn_start.config(state=tk.NORMAL)
            btn_stop.config(state=tk.DISABLED)

        def on_close():
            stop_camera()
            win.destroy()

        btn_load = ttk.Button(btn_frame, text=self._("camera_load_v4l2_btn"), command=load_v4l2, width=16)
        btn_load.pack(side=tk.LEFT, padx=5)
        btn_start = ttk.Button(btn_frame, text=self._("camera_start_btn"), command=start_camera, width=16)
        btn_start.pack(side=tk.LEFT, padx=5)
        btn_stop = ttk.Button(btn_frame, text=self._("camera_stop_btn"), command=stop_camera, width=6, state=tk.DISABLED)
        btn_stop.pack(side=tk.LEFT, padx=5)
        win.protocol("WM_DELETE_WINDOW", on_close)

    # ─────────────────────────────────────────────
    # Tab6 — 高级工具（应用管理）
    # ─────────────────────────────────────────────
    def _create_tab5_advanced(self):
        parent = self.tab5_frame
        parent.columnconfigure(0, weight=1)
        parent.rowconfigure(2, weight=1)

        # 设备选择行
        dev_frame = ttk.Frame(parent)
        dev_frame.grid(row=0, column=0, padx=10, pady=(10, 5), sticky="ew")
        dev_frame.columnconfigure(1, weight=1)
        self.lbl_adv_device = ttk.Label(dev_frame, text=self._("devices_label"))
        self.lbl_adv_device.pack(side=tk.LEFT, padx=5)
        self.combo_adv_device_var = tk.StringVar()
        self.combo_adv_device = ttk.Combobox(dev_frame, textvariable=self.combo_adv_device_var, state="readonly", width=30)
        self.combo_adv_device.pack(side=tk.LEFT, padx=5, fill="x", expand=True)

        # 警告框
        self.warn_frame = ttk.LabelFrame(parent, text=self._("adv_warning_title"))
        self.warn_frame.grid(row=1, column=0, padx=10, pady=5, sticky="ew")
        self.warn_frame.columnconfigure(0, weight=1)
        self.lbl_adv_warning = ttk.Label(self.warn_frame, text=self._("adv_warning_text"),
                                          foreground="#cc3300", justify=tk.LEFT, wraplength=620)
        self.lbl_adv_warning.grid(row=0, column=0, padx=10, pady=8, sticky="w")
        self.btn_adv_scan = ttk.Button(self.warn_frame, text=self._("adv_scan_btn"), command=self._adv_scan_apps)
        self.btn_adv_scan.grid(row=1, column=0, padx=10, pady=(0, 10))

        # 应用列表区（初始隐藏，扫描后显示）
        self.adv_list_frame = ttk.Frame(parent)
        self.adv_list_frame.grid(row=2, column=0, padx=10, pady=5, sticky="nsew")
        self.adv_list_frame.columnconfigure(0, weight=1)
        self.adv_list_frame.rowconfigure(1, weight=1)
        self.adv_list_frame.grid_remove()  # 初始隐藏

        # 搜索和过滤行
        filter_frame = ttk.Frame(self.adv_list_frame)
        filter_frame.grid(row=0, column=0, sticky="ew", pady=(0, 5))
        filter_frame.columnconfigure(1, weight=1)
        self.adv_search_var = tk.StringVar()
        self.adv_search_var.trace_add("write", self._adv_filter_apps)
        ttk.Entry(filter_frame, textvariable=self.adv_search_var, width=25).pack(side=tk.LEFT, padx=(0, 5))
        self.adv_show_system_var = tk.BooleanVar(value=False)
        ttk.Checkbutton(filter_frame, text=self._("adv_show_system"),
                        variable=self.adv_show_system_var,
                        command=self._adv_filter_apps).pack(side=tk.LEFT, padx=5)
        ttk.Button(filter_frame, text=self._("adv_select_all"), command=self._adv_select_all, width=8).pack(side=tk.RIGHT, padx=2)
        ttk.Button(filter_frame, text=self._("adv_deselect_all"), command=self._adv_deselect_all, width=8).pack(side=tk.RIGHT, padx=2)
        self.lbl_adv_count = ttk.Label(filter_frame, text="", foreground="gray")
        self.lbl_adv_count.pack(side=tk.RIGHT, padx=10)

        # 应用列表（Treeview with checkboxes via tags）
        list_container = ttk.Frame(self.adv_list_frame)
        list_container.grid(row=1, column=0, sticky="nsew")
        list_container.columnconfigure(0, weight=1)
        list_container.rowconfigure(0, weight=1)
        self.adv_tree = ttk.Treeview(list_container,
                                      columns=("check", "name", "package", "type"),
                                      show="headings", selectmode="browse", height=12)
        self.adv_tree.heading("check", text="✓", anchor="center")
        self.adv_tree.heading("name", text=self._("adv_col_name"))
        self.adv_tree.heading("package", text=self._("adv_col_package"))
        self.adv_tree.heading("type", text=self._("adv_col_type"))
        self.adv_tree.column("check", width=35, anchor="center", stretch=False)
        self.adv_tree.column("name", width=160)
        self.adv_tree.column("package", width=260)
        self.adv_tree.column("type", width=70, anchor="center")
        self.adv_tree.tag_configure("checked", background="#e8f5e9")
        self.adv_tree.tag_configure("system", foreground="#888888")
        self.adv_tree.bind("<Button-1>", self._adv_toggle_check)
        vsb = ttk.Scrollbar(list_container, orient="vertical", command=self.adv_tree.yview)
        self.adv_tree.configure(yscrollcommand=vsb.set)
        self.adv_tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")

        # 卸载按钮
        self.btn_adv_uninstall = ttk.Button(self.adv_list_frame, text=self._("adv_uninstall_btn"),
                                             command=self._adv_uninstall_selected)
        self.btn_adv_uninstall.grid(row=2, column=0, pady=8)

        # 内部数据
        self._adv_all_apps = []       # [(name, package, is_system), ...]
        self._adv_checked = set()     # 勾选的包名集合
        self._adv_visible = []        # 当前显示的包名列表

    def _adv_scan_apps(self):
        serial = self.combo_adv_device_var.get().strip()
        if not serial:
            messagebox.showerror(self._("error"), self._("adv_no_device"), parent=self.master)
            return
        self.btn_adv_scan.config(state=tk.DISABLED, text=self._("adv_scanning"))
        def scan():
            try:
                # 获取所有包（含系统）
                res_all = subprocess.run(
                    [self.adb_executable_path, "-s", serial, "shell", "pm", "list", "packages", "-f"],
                    capture_output=True, text=True, timeout=30, encoding='utf-8', errors='replace'
                )
                # 获取系统包
                res_sys = subprocess.run(
                    [self.adb_executable_path, "-s", serial, "shell", "pm", "list", "packages", "-s"],
                    capture_output=True, text=True, timeout=30, encoding='utf-8', errors='replace'
                )
                system_pkgs = set()
                for line in res_sys.stdout.strip().splitlines():
                    if line.startswith("package:"):
                        system_pkgs.add(line[8:].strip())
                apps = []
                for line in res_all.stdout.strip().splitlines():
                    if not line.startswith("package:"): continue
                    # 格式: package:/path/to/app.apk=com.example.app
                    try:
                        pkg = line.split("=")[-1].strip()
                        # 尝试获取应用显示名称
                        label_res = subprocess.run(
                            [self.adb_executable_path, "-s", serial, "shell",
                             "cmd", "package", "resolve-activity", "--brief", pkg],
                            capture_output=True, text=True, timeout=5, encoding='utf-8', errors='replace'
                        )
                        # 简单用包名最后段作为显示名
                        display_name = pkg.split(".")[-1].replace("_", " ").title()
                        is_sys = pkg in system_pkgs
                        apps.append((display_name, pkg, is_sys))
                    except Exception:
                        continue
                apps.sort(key=lambda x: (x[2], x[1]))  # 先用户应用，再系统应用
                self.master.after(0, lambda: self._adv_populate(apps))
            except Exception as e:
                self.master.after(0, lambda: (
                    self.btn_adv_scan.config(state=tk.NORMAL, text=self._("adv_scan_btn")),
                    self.log_status(f"扫描应用失败: {e}")
                ))
        threading.Thread(target=scan, daemon=True).start()

    def _adv_populate(self, apps):
        self._adv_all_apps = apps
        self._adv_checked = set()
        self.btn_adv_scan.config(state=tk.NORMAL, text=self._("adv_scan_btn"))
        self.adv_list_frame.grid()
        self._adv_filter_apps()

    def _adv_filter_apps(self, *_):
        query = self.adv_search_var.get().lower()
        show_sys = self.adv_show_system_var.get()
        self.adv_tree.delete(*self.adv_tree.get_children())
        self._adv_visible = []
        for name, pkg, is_sys in self._adv_all_apps:
            if is_sys and not show_sys: continue
            if query and query not in name.lower() and query not in pkg.lower(): continue
            self._adv_visible.append(pkg)
            checked = "☑" if pkg in self._adv_checked else "☐"
            type_label = self._("adv_type_system") if is_sys else self._("adv_type_user")
            tags = []
            if pkg in self._adv_checked: tags.append("checked")
            if is_sys: tags.append("system")
            self.adv_tree.insert("", "end", iid=pkg, values=(checked, name, pkg, type_label), tags=tags)
        self.lbl_adv_count.config(text=self._("adv_app_count").format(len(self._adv_visible)))

    def _adv_toggle_check(self, event):
        row = self.adv_tree.identify_row(event.y)
        if not row: return
        if row in self._adv_checked:
            self._adv_checked.discard(row)
        else:
            self._adv_checked.add(row)
        self._adv_filter_apps()

    def _adv_select_all(self):
        self._adv_checked = set(self._adv_visible)
        self._adv_filter_apps()

    def _adv_deselect_all(self):
        self._adv_checked = set()
        self._adv_filter_apps()

    def _adv_uninstall_selected(self):
        if not self._adv_checked:
            messagebox.showwarning(self._("warning"), self._("adv_no_selection"), parent=self.master)
            return
        serial = self.combo_adv_device_var.get().strip()
        pkgs = list(self._adv_checked)
        pkg_preview = "\n".join(pkgs[:10]) + (f"\n...等共 {len(pkgs)} 个" if len(pkgs) > 10 else "")
        # 第一次确认
        if not messagebox.askyesno(
            self._("adv_confirm1_title"),
            self._("adv_confirm1_msg").format(len(pkgs), pkg_preview),
            parent=self.master, icon="warning"
        ): return
        # 第二次确认
        if not messagebox.askyesno(
            self._("adv_confirm2_title"),
            self._("adv_confirm2_msg").format(len(pkgs)),
            parent=self.master, icon="warning"
        ): return
        # 执行卸载
        self.btn_adv_uninstall.config(state=tk.DISABLED)
        def do_uninstall():
            success_count = 0
            for pkg in pkgs:
                self.master.after(0, lambda p=pkg: self.log_status(self._("adv_uninstalling").format(p)))
                res = subprocess.run(
                    [self.adb_executable_path, "-s", serial, "shell", "pm", "uninstall", "-k", "--user", "0", pkg],
                    capture_output=True, text=True, timeout=30, encoding='utf-8', errors='replace'
                )
                if "Success" in res.stdout:
                    success_count += 1
                else:
                    self.master.after(0, lambda p=pkg, r=res.stdout.strip():
                        self.log_status(f"✗ 卸载失败 {p}: {r}"))
            def finish():
                self.log_status(self._("adv_uninstall_done").format(success_count))
                self.btn_adv_uninstall.config(state=tk.NORMAL)
                self._adv_checked.clear()
                self._adv_scan_apps()  # 重新扫描刷新列表
            self.master.after(0, finish)
        threading.Thread(target=do_uninstall, daemon=True).start()

    def _open_url(self, url):
        import webbrowser
        webbrowser.open(url)

    def fetch_current_scrcpy_version(self):
        def target():
            try:
                scrcpy_exec = self.entry_scrcpy_path.get().strip()
                if not scrcpy_exec or not os.path.isfile(scrcpy_exec):
                    version_str = self._("version_unknown")
                else:
                    result = subprocess.run(
                        [scrcpy_exec, "--version"],
                        capture_output=True, text=True, timeout=5,
                        encoding='utf-8', errors='replace'
                    )
                    output = (result.stdout + result.stderr).strip()
                    match = re.search(r'(\d+\.\d+[\.\d]*)', output)
                    version_str = match.group(1) if match else self._("version_unknown")
            except Exception as e:
                version_str = self._("version_unknown")
                self.log_status(f"读取 scrcpy 版本时出错: {e}")
            self.master.after(0, lambda: self.lbl_current_version.config(text=version_str))
        threading.Thread(target=target, daemon=True).start()

    def check_scrcpy_update(self):
        self.lbl_latest_version.config(text=self._("version_checking"), foreground="gray")
        self.lbl_update_status.config(text="", foreground="gray")
        self.btn_check_update.config(state=tk.DISABLED)
        self.btn_do_update.config(state=tk.DISABLED)
        self.fetch_current_scrcpy_version()
        def target():
            try:
                import urllib.request, json as _json, time
                req = urllib.request.Request(
                    "https://api.github.com/repos/Genymobile/scrcpy/releases/latest",
                    headers={"User-Agent": "Artocarpus-GUI"}
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = _json.loads(resp.read().decode())
                latest_tag = data.get("tag_name", "").lstrip("v")
                if not latest_tag:
                    raise ValueError("无法解析版本号")
                time.sleep(0.8)  # 等 fetch_current_scrcpy_version 完成
                current = self.lbl_current_version.cget("text")
                if current in (self._("version_unknown"), ""):
                    status_text = f"当前版本读取失败，最新版为 v{latest_tag}，可尝试手动更新"
                    status_color = "orange"; enable_update = True
                elif current == latest_tag:
                    status_text = self._("version_up_to_date")
                    status_color = "green"; enable_update = False
                else:
                    status_text = self._("version_outdated")
                    status_color = "orange"; enable_update = True
                def update_ui():
                    self.lbl_latest_version.config(text=latest_tag, foreground="black")
                    self.lbl_update_status.config(text=status_text, foreground=status_color)
                    self.btn_check_update.config(state=tk.NORMAL)
                    if enable_update:
                        self.btn_do_update.config(state=tk.NORMAL)
                self.master.after(0, update_ui)
            except Exception as e:
                def fail_ui():
                    self.lbl_latest_version.config(text=self._("version_check_failed"), foreground="red")
                    self.lbl_update_status.config(text=str(e), foreground="red")
                    self.btn_check_update.config(state=tk.NORMAL)
                self.master.after(0, fail_ui)
                self.log_status(f"检查更新失败: {e}")
        threading.Thread(target=target, daemon=True).start()

    SCRCPY_BACKUPS_TO_KEEP = 3   # 最多保留最近几份备份

    def _scrcpy_archive_targets(self, archive, is_windows):
        """列出压缩包解压后（去掉顶层目录）会写入的相对路径"""
        import zipfile, tarfile
        if is_windows:
            with zipfile.ZipFile(archive) as zf:
                names = [i.filename for i in zf.infolist() if not i.is_dir()]
        else:
            with tarfile.open(archive, "r:gz") as tar:
                names = [m.name for m in tar.getmembers() if m.isfile()]
        out = []
        for n in names:
            parts = n.split("/", 1)
            if len(parts) == 2 and parts[1] and not parts[1].startswith("/") and ".." not in parts[1].split("/"):
                out.append(parts[1])
        return out

    def _backup_before_scrcpy_update(self, archive, scrcpy_dir, is_windows):
        """更新前，把即将被覆盖的旧文件备份到 <安装目录>/scrcpy_backup/scrcpy-<旧版本>-<时间>/。
        返回 (备份目录, 已备份的相对路径列表)；没有旧文件可备份时返回 (None, [])"""
        import shutil, time
        ver = ""
        try:
            ver = self.lbl_current_version.cget("text")
        except Exception:
            pass
        ver = re.sub(r"[^0-9A-Za-z._-]", "", ver) if re.search(r"\d", ver or "") else "unknown"
        root = os.path.join(os.path.dirname(os.path.abspath(scrcpy_dir)), "scrcpy_backup")
        dest = os.path.join(root, f"scrcpy-{ver}-{time.strftime('%Y%m%d-%H%M%S')}")
        copied = []
        for rel in self._scrcpy_archive_targets(archive, is_windows):
            src = os.path.join(scrcpy_dir, rel)
            if os.path.isfile(src):
                dst = os.path.join(dest, rel)
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copy2(src, dst)
                copied.append(rel)
        if not copied:
            return None, []
        # 只保留最近几份（按名字末尾的时间戳排序，只清理本程序创建的备份）
        try:
            olds = sorted((d for d in os.listdir(root) if re.match(r"scrcpy-.+-\d{8}-\d{6}$", d)), key=lambda d: d[-15:])
            for d in olds[:-self.SCRCPY_BACKUPS_TO_KEEP]:
                shutil.rmtree(os.path.join(root, d), ignore_errors=True)
        except Exception:
            pass
        return dest, copied

    def _restore_scrcpy_backup(self, backup_dir, scrcpy_dir, copied):
        """把备份的文件原样放回去（更新失败时自动调用）"""
        import shutil
        restored = 0
        for rel in copied:
            try:
                shutil.copy2(os.path.join(backup_dir, rel), os.path.join(scrcpy_dir, rel))
                restored += 1
            except Exception as e:
                self.master.after(0, lambda m=f"还原 {rel} 失败: {e}": self.log_status(m))
        return restored

    def do_scrcpy_update(self):
        if self.scrcpy_process and self.scrcpy_process.poll() is None:
            messagebox.showwarning(self._("warning"), self._("scrcpy_running_warning"), parent=self.master)
            return
        self.btn_do_update.config(state=tk.DISABLED)
        self.btn_check_update.config(state=tk.DISABLED)
        self.lbl_update_status.config(text=self._("update_in_progress"), foreground="gray")

        def target():
            try:
                import urllib.request, json as _json, tarfile, zipfile, tempfile

                # 1. 获取 release 信息
                req = urllib.request.Request(
                    "https://api.github.com/repos/Genymobile/scrcpy/releases/latest",
                    headers={"User-Agent": "Artocarpus-GUI"}
                )
                with urllib.request.urlopen(req, timeout=15) as resp:
                    data = _json.loads(resp.read().decode())
                assets = data.get("assets", [])
                latest_tag = data.get("tag_name", "").lstrip("v")

                # 2. 根据平台选择下载包
                is_windows = os.name == 'nt'
                if is_windows:
                    asset = next(
                        (a for a in assets if "win64" in a["name"].lower() and a["name"].endswith(".zip")),
                        None
                    )
                else:
                    asset = next(
                        (a for a in assets if "linux" in a["name"].lower() and a["name"].endswith(".tar.gz")),
                        None
                    )
                if not asset:
                    raise ValueError("未找到适合当前系统的下载包")
                download_url = asset["browser_download_url"]
                total_size = asset.get("size", 0)

                # 3. 确定安装目录（用脚本位置推算，不依赖保存的路径）
                scrcpy_dir = self._get_scrcpy_install_dir()
                if not scrcpy_dir or not os.path.isdir(scrcpy_dir):
                    raise ValueError(f"无法确定 scrcpy 安装目录: {scrcpy_dir}")
                self.log_status(f"scrcpy 安装目录: {scrcpy_dir}")

                # 4. 分块下载，实时显示进度
                ext = ".zip" if is_windows else ".tar.gz"
                tmp_file = os.path.join(tempfile.gettempdir(), f"scrcpy_update{ext}")
                req2 = urllib.request.Request(download_url, headers={"User-Agent": "Artocarpus-GUI"})
                downloaded = 0
                chunk_size = 65536
                with urllib.request.urlopen(req2, timeout=60) as resp2, open(tmp_file, "wb") as f:
                    while True:
                        chunk = resp2.read(chunk_size)
                        if not chunk:
                            break
                        f.write(chunk)
                        downloaded += len(chunk)
                        if total_size > 0:
                            pct = int(downloaded * 100 / total_size)
                            msg = f"{self._('update_downloading')} {downloaded/1048576:.1f} / {total_size/1048576:.1f} MB ({pct}%)"
                        else:
                            msg = f"{self._('update_downloading')} {downloaded/1048576:.1f} MB..."
                        self.master.after(0, lambda m=msg: self.lbl_update_status.config(text=m, foreground="gray"))

                # 4.5 更新前先备份将被覆盖的旧文件
                backup_dir, backed_up = self._backup_before_scrcpy_update(tmp_file, scrcpy_dir, is_windows)
                if backup_dir:
                    self.master.after(0, lambda m=f"已备份旧版本（{len(backed_up)} 个文件）到: {backup_dir}": self.log_status(m))

                # 5. 解压覆盖，去除顶层目录（失败时自动还原备份）
                self.master.after(0, lambda: (
                    self.lbl_update_status.config(text=self._("update_extracting"), foreground="gray"),
                    self.log_status(self._("update_extracting"))
                ))
                try:
                    if is_windows:
                        with zipfile.ZipFile(tmp_file, "r") as zf:
                            for member in zf.infolist():
                                # 去除顶层目录
                                parts = member.filename.split("/", 1)
                                if len(parts) < 2 or not parts[1]:
                                    continue
                                member.filename = parts[1]
                                zf.extract(member, scrcpy_dir)
                    else:
                        with tarfile.open(tmp_file, "r:gz") as tar:
                            for member in tar.getmembers():
                                parts = member.name.split("/", 1)
                                if len(parts) < 2 or not parts[1]:
                                    continue
                                member.name = parts[1]
                                tar.extract(member, scrcpy_dir)
                except Exception:
                    if backup_dir:
                        n = self._restore_scrcpy_backup(backup_dir, scrcpy_dir, backed_up)
                        self.master.after(0, lambda m=f"解压失败，已自动还原旧版本（{n} 个文件）": self.log_status(m))
                    raise
                finally:
                    try:
                        os.remove(tmp_file)
                    except Exception:
                        pass

                # 6. 确保可执行权限（Linux）
                if not is_windows:
                    for fname in ["scrcpy", "adb"]:
                        fp = os.path.join(scrcpy_dir, fname)
                        if os.path.exists(fp):
                            os.chmod(fp, 0o755)

                def success_ui():
                    if backup_dir:
                        self.log_status(f"旧版本备份在: {backup_dir}（新版不好用时，把里面的文件复制回 scrcpy 文件夹覆盖即可）")
                    self.lbl_current_version.config(text=latest_tag)
                    self.lbl_latest_version.config(text=latest_tag)
                    self.lbl_update_status.config(text=self._("update_success"), foreground="green")
                    self.btn_do_update.config(state=tk.DISABLED)
                    self.btn_check_update.config(state=tk.NORMAL)
                    self.log_status(self._("update_success"))
                self.master.after(0, success_ui)

            except Exception as e:
                err_msg = f"{self._('update_failed')}: {e}"
                def fail_ui():
                    self.lbl_update_status.config(text=err_msg, foreground="red")
                    self.btn_do_update.config(state=tk.NORMAL)
                    self.btn_check_update.config(state=tk.NORMAL)
                self.master.after(0, fail_ui)
                self.log_status(err_msg)

        threading.Thread(target=target, daemon=True).start()

    def update_all_ui_texts(self):
        if hasattr(self, "btn_translate"):
            self.btn_translate.config(text=self._("translate_button"))
        if getattr(self, "translator", None):
            self.translator.set_host_lang(self.current_language)  # 翻译程序设为“自动”时会跟着换语言
        self.master.title(self._("app_title"))
        if getattr(self, "_paper", None):
            self._paper.set_title(self._("app_title")); self.master.after_idle(self._layout_paper_notice)
        self.notebook.tab(self.tab1_frame, text=self._("tab_single_device")); self.notebook.tab(self.tab2_frame, text=self._("tab_multi_device"))
        if self.notebook.index("end") > 2:
             self.notebook.tab(self.tab3_frame, text=self._("tab_file_transfer"))
             self.lbl_tab3_devices.config(text=self._("devices_label"))
             self.pull_frame.config(text=self._("pull_from_phone_frame"))
             self.lbl_phone_source.config(text=self._("phone_source_path_label"))
             self.lbl_pc_dest.config(text=self._("pc_dest_path_label"))
             self.btn_browse_phone_pull.config(text=self._("browse_phone_button"))
             self.btn_browse_pc_pull.config(text=self._("browse_pc_button"))
             self.btn_start_pull.config(text=self._("start_pull_button"))
             self.push_frame.config(text=self._("push_to_phone_frame"))
             self.lbl_pc_source.config(text=self._("pc_source_path_label"))
             self.lbl_phone_dest.config(text=self._("phone_dest_path_label"))
             self.btn_browse_pc_push.config(text=self._("browse_pc_button"))
             self.btn_browse_phone_push.config(text=self._("browse_phone_button"))
             self.btn_start_push.config(text=self._("start_push_button"))
        if self.notebook.index("end") > 3:
             self.notebook.tab(self.tab4_frame, text=self._("tab_shortcuts"))
        if self.notebook.index("end") > 4:
            self.notebook.tab(self.tab5_frame, text=self._("tab_advanced"))
            self.lbl_adv_device.config(text=self._("devices_label"))
            self.warn_frame.config(text=self._("adv_warning_title"))
            self.lbl_adv_warning.config(text=self._("adv_warning_text"))
            self.btn_adv_scan.config(text=self._("adv_scan_btn"))
            self.btn_adv_uninstall.config(text=self._("adv_uninstall_btn"))
            self.adv_tree.heading("name", text=self._("adv_col_name"))
            self.adv_tree.heading("package", text=self._("adv_col_package"))
            self.adv_tree.heading("type", text=self._("adv_col_type"))
        if self.notebook.index("end") > 5:
            self.notebook.tab(self.tab6_frame, text=self._("tab_about"))
            self.about_frame.config(text=self._("about_app_frame"))
            self.lbl_about_desc.config(text=self._("about_app_desc"))
            self.lbl_about_author.config(text=self._("about_author"))
            self.lbl_artocarpus_link.config(text=self._("about_github_link"))
            self.scrcpy_ver_frame.config(text=self._("scrcpy_version_frame"))
            self.lbl_cur_ver_title.config(text=self._("current_version_label"))
            self.lbl_lat_ver_title.config(text=self._("latest_version_label"))
            self.btn_check_update.config(text=self._("btn_check_update"))
            self.btn_do_update.config(text=self._("btn_do_update"))
            self.lbl_scrcpy_release_link.config(text=self._("btn_open_release"))
        # 刷新「尚未选择」占位文字（仅当用户还没选择路径时）
        if self.pull_dest_pc_path_var.get() in ("尚未选择", "Not Selected"):
            self.pull_dest_pc_path_var.set(self._("path_not_selected"))
        if self.push_source_pc_path_var.get() in ("尚未选择", "Not Selected"):
            self.push_source_pc_path_var.set(self._("path_not_selected"))
        # 第1页控件文字更新
        self.config_frame.config(text=self._("config_frame")); self.lbl_scrcpy_path.config(text=self._("scrcpy_path_label")); self.btn_browse_scrcpy.config(text=self._("browse_button")); self.lbl_theme.config(text=self._("theme_label")); self.lbl_language.config(text=self._("language_label"))
        self.lbl_notice.config(text=self._("notice_label")); self.conn_params_frame.config(text=self._("connection_frame")); self.lbl_bitrate.config(text=self._("bitrate_label")); self.btn_tcpip_mode.config(text=self._("usb_tcpip_button")); self.lbl_wifi_ip.config(text=self._("target_ip_label")); self.btn_adb_connect_ip.config(text=self._("connect_ip_button")); self.chk_auto_connect_startup.config(text=self._("autostart_checkbox")); self.lbl_devices.config(text=self._("devices_label")); self.btn_refresh_devices_tab1.config(text=self._("refresh_button"))
        self.scrcpy_ctrl_frame.config(text=self._("scrcpy_options_frame")); self.lbl_video_encoder.config(text=self._("video_encoder_label")); self.chk_enable_recording.config(text=self._("record_checkbox")); self.btn_browse_record_path.config(text=self._("record_path_button")); self.lbl_record_path_display_label.config(text=self._("record_path_label")); self.lbl_crop.config(text=self._("crop_label")); self.chk_turn_off_screen.config(text=self._("turn_off_screen_checkbox")); self.chk_maximize_window.config(text=self._("large_window_checkbox")); self.chk_limit_fps.config(text=self._("max_fps_checkbox")); self.chk_custom_resolution.config(text=self._("custom_res_checkbox")); self.btn_save_settings.config(text=self._("save_settings_button")); self.chk_fullscreen.config(text=self._("fullscreen_checkbox"))
        self.btn_connect_selected.config(text=self._("connect_device_button")); self.btn_disconnect.config(text=self._("disconnect_button"))
        self.encoder_options[0] = self._("encoder_default"); self.combo_video_encoder.config(values=self.encoder_options); 
        if "Auto" in self.video_encoder_var.get() or "自动" in self.video_encoder_var.get(): self.video_encoder_var.set(self._("encoder_default"))
        for i, widgets in enumerate(self.profile_widgets):
            widgets["frame"].config(text=self._("profile_label").format(i + 1))
            widgets["frame"].winfo_children()[0].winfo_children()[0].config(text=self._("profile_enable_checkbox"))
            widgets["frame"].winfo_children()[0].winfo_children()[1].config(text=self._("devices_label"))
            widgets["lbl_category"].config(text=self._("profile_category_label"))
            widgets["chk_profile_fullscreen"].config(text=self._("fullscreen_checkbox"))
            widgets["frame"].winfo_children()[1].winfo_children()[0].config(text=self._("crop_label"))
            widgets["lbl_encoder"].config(text=self._("video_encoder_label"))
            new_enc_options = [self._("encoder_default"), "c2.android.avc.encoder", "OMX.google.h264.encoder"]
            widgets["combo_encoder"].config(values=new_enc_options)
            if "Auto" in widgets["encoder_var"].get() or "自动" in widgets["encoder_var"].get():
                widgets["encoder_var"].set(self._("encoder_default"))
        tab2_actions = self.tab2_frame.winfo_children()[1]; tab2_actions.winfo_children()[0].config(text=self._("refresh_button")); tab2_actions.winfo_children()[1].config(text=self._("connect_selected_profiles_button")); tab2_actions.winfo_children()[2].config(text=self._("disconnect_all_profiles_button"))
        self.status_frame.config(text=self._("status_frame"))

    def change_language(self, event=None): self.current_language = "zh" if "中文" in self.language_var.get() else "en"; self.update_all_ui_texts(); self.save_settings()
    def _theme_to_label(self, theme):
        return THEME_LABELS.get(theme, theme)

    def _label_to_theme(self, label):
        for k, v in THEME_LABELS.items():
            if v == label: return k
        return label

    def _apply_theme(self, name):
        """切换界面主题：sun-valley-* 用 sv-ttk，其它用 ttkthemes。成功返回 True"""
        try:
            if name == ART_THEME:
                style = ttk.Style(self.master)
                install_artocarpus_theme(style)
                style.theme_use(ART_THEME)
                self._apply_art_font()
            elif name == PARCH_THEME and PARCH_AVAILABLE:
                style = ttk.Style(self.master)
                install_artocarpus_theme(style, PARCH_THEME, PS.PALETTE,
                                         post=lambda st: PS.install_tabs(st, self.master, PS.PALETTE))
                style.theme_use(PARCH_THEME)
                self._apply_art_font(parch=True)
            elif name in SV_THEMES and SVTTK_AVAILABLE:
                sv_ttk.set_theme("dark" if name.endswith("dark") else "light", self.master)
                self._apply_modern_font()
            elif TTKTHEMES_AVAILABLE and hasattr(self.master, "set_theme") and name != "default":
                self.master.set_theme(name)
            else:
                return False
        except tk.TclError:
            return False
        self._current_theme = name
        if hasattr(self, "btn_connect_selected"):      # 界面已创建后才需要刷新样式和颜色
            self.apply_custom_styles()
        self._apply_native_widget_colors()
        return True

    def _apply_art_font(self, parch=False):
        """统一界面字体：Windows 用 Segoe UI，其它系统用已安装的清晰字体；并准备按钮用的粗体。
        羊皮纸主题优先用随程序带的 "Artocarpus Kai"（楷体），字号 +1（楷体偏小）"""
        try:
            import tkinter.font as tkfont
            fams = set(tkfont.families())
            cands = ("Segoe UI",) if os.name == 'nt' else ("Noto Sans", "Ubuntu", "Cantarell", "Inter", "DejaVu Sans", "Liberation Sans")
            if parch: cands = ((PS.FONT_FAMILY if PS else "Artocarpus Kai"),) + tuple(cands)
            fam = next((f for f in cands if f in fams), None)
            base = tkfont.nametofont("TkDefaultFont")
            if not hasattr(self, "_font_orig_sizes"):      # 记下原始字号，反复调用也不会越加越大
                self._font_orig_sizes = {}
            if fam:
                for n in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont", "TkCaptionFont", "TkTooltipFont"):
                    try:
                        f = tkfont.nametofont(n)
                        orig = self._font_orig_sizes.setdefault(n, f.cget("size"))
                        f.configure(family=fam, size=(orig + (1 if orig > 0 else -1)) if (parch and fam == (PS.FONT_FAMILY if PS else "")) else orig)
                    except tk.TclError: pass
            bold = tkfont.Font(name="ArtBoldFont", exists=False, root=self.master) if "ArtBoldFont" not in tkfont.names(self.master) else tkfont.nametofont("ArtBoldFont")
            bold.configure(family=base.cget("family"), size=base.cget("size"), weight="bold")
        except Exception:
            pass

    def _apply_modern_font(self):
        """sv-ttk 默认用 Windows 11 的 Segoe UI Variable；Linux/macOS 上换成已安装的清晰字体"""
        if os.name == 'nt': return
        try:
            import tkinter.font as tkfont
            fams = set(tkfont.families())
            fam = next((f for f in ("Noto Sans", "Ubuntu", "Cantarell", "Inter", "DejaVu Sans", "Liberation Sans") if f in fams), None)
            if not fam: return
            for name in ("SunValleyCaptionFont", "SunValleyBodyFont", "SunValleyBodyStrongFont", "SunValleyBodyLargeFont", "SunValleySubtitleFont", "SunValleyTitleFont"):
                try: tkfont.nametofont(name).configure(family=fam)
                except tk.TclError: pass
        except Exception:
            pass

    def _native_palette(self):
        """不属于 ttk 的控件（Text / Listbox / 对话框背景）使用的颜色"""
        if self._current_theme in (ART_THEME, PARCH_THEME):
            P = PS.PALETTE if (self._current_theme == PARCH_THEME and PS) else ART_PALETTE
            return dict(bg=P["bg"], fg=P["fg"], field=P["field"], border=P["border"], sel=P["accent"], selfg=P["accent_fg"], accent=P["accent"])
        pal = SV_PALETTE.get(self._current_theme)
        if pal: return pal
        try: bg = ttk.Style().lookup("TFrame", "background") or self.master.cget("background")
        except tk.TclError: bg = self.master.cget("background")
        return dict(bg=bg, fg="black", field="white", border=None, sel=None, selfg=None, accent=None)

    def _setup_parchment_layout(self):
        """羊皮纸主题的窗口：整个窗口是一张木框图，内容搬进中间的羊皮纸区域。
        Linux(X11) 去掉系统标题栏（用图里的三个小按钮）；Windows/macOS 保留系统标题栏。
        窗口固定大小，所以进出这个主题需要重启才生效。"""
        if getattr(self, "_paper", None) or not (PARCH_AVAILABLE and PS):
            return False
        root = self.master
        self._paper = PS.PaperFrame(root, PS.PALETTE, self._("app_title"), self._paper_close)
        root.update_idletasks()
        self._paper_borderless = PS.set_decorations(root, False)     # 非 Linux 返回 False：保留系统标题栏
        root.resizable(False, False)
        W, H = self._paper.W, self._paper.H
        x = max(0, (root.winfo_screenwidth() - W) // 2)
        y = max(0, (root.winfo_screenheight() - H) // 2 - 20)
        root.geometry("%dx%d+%d+%d" % (W, H, x, y))
        root.minsize(W, H); root.maxsize(W, H)
        self._paper.show()
        root.update_idletasks()
        self._paper_shaped = PS.apply_window_shape(root, self._paper.meta)   # 按木框轮廓裁掉外圈的白边
        # 把原来直接放在根窗口里的三块搬进羊皮纸区域（记下各自原来的 pack 参数）
        inner = self._paper.inner
        for w in (self.lbl_notice, self.notebook, self.status_frame_container):
            try:
                if w.winfo_manager() != "pack": continue
                info = w.pack_info(); info.pop("in", None)
                w.pack(in_=inner, **info); w.lift()
            except tk.TclError:
                pass
        # 有些主题（Windows）保留了系统标题栏时，窗口总高度会多出标题栏：这是系统决定的，不影响内部
        self._compact_for_paper()
        return True

    def _compact_for_paper(self):
        """羊皮纸区域只有约 875x634，比原版面矮 100 多像素：状态日志 3 行、间距收紧、
        提示条并到选项卡那一行的右边空位（只在羊皮纸主题里做，其它主题的版面不动）"""
        try: self.txt_status.config(height=3)
        except tk.TclError: pass
        self.notebook.pack_configure(pady=(1, 1), padx=8)
        self.status_frame_container.pack_configure(**self._status_pack_opts())
        self._tighten_grid(self.tab1_frame, cut=2)
        try:
            self.lbl_notice.pack_forget()
            self.lbl_notice.configure(foreground=PS.PALETTE.get("danger", "#a8412f"))
        except tk.TclError:
            pass
        self.master.update_idletasks()
        self._layout_paper_notice()

    def _tighten_grid(self, container, cut=1, floor=1):
        """把容器里所有 grid 控件的上下间距各减 cut 像素（不低于 floor），让版面更紧凑"""
        import re
        stack = list(container.winfo_children())
        while stack:
            w = stack.pop()
            stack.extend(w.winfo_children())
            try:
                gi = w.grid_info()
                if not gi: continue
                nums = [int(n) for n in re.findall(r"\d+", str(gi.get("pady", "0")))]
                if not nums or max(nums) <= floor: continue
                new = tuple(max(floor, n - cut) if n > floor else n for n in nums)
                w.grid_configure(pady=new[0] if len(new) == 1 else new)
            except (tk.TclError, ValueError):
                pass

    def _layout_paper_notice(self):
        """提示条放在选项卡那一行的右边空位（宽度不够就换行成两行）"""
        if not getattr(self, "_paper", None): return
        try:
            nb = self.notebook
            nb.update_idletasks()
            # ttk 没有"选项卡位置"的命令：沿着选项卡那一行从右往左探测，找到最后一个选项卡的右边缘
            ty = 22; right = 0
            for px in range(nb.winfo_width() - 1, 0, -4):
                try:
                    nb.index("@%d,%d" % (px, ty)); right = px; break
                except tk.TclError:
                    continue
            y, h = 2, 40                                   # 选项卡那一行的大致位置和高度
            free = nb.winfo_width() - right - 26
            import tkinter.font as tkfont
            fam = tkfont.nametofont("TkDefaultFont").cget("family")
            if free >= 250:        # 空位够：放在选项卡那一行的右边（中文常见）
                self._notice_bottom = False
                self.lbl_notice.configure(font=(fam, 9, "bold"), wraplength=free, justify="right", anchor="e")
                self.lbl_notice.place(in_=nb, x=nb.winfo_width() - 10, y=y + h // 2 + 1, anchor="e")
            else:                  # 空位不够（英文选项卡很长）：放在第 1 页按钮行下方的空隙里，只在第 1 页显示
                self._notice_bottom = True
                self.lbl_notice.configure(font=(fam, 9, "bold"), wraplength=nb.winfo_width() - 60, justify="center", anchor="center")
                self.lbl_notice.place(in_=nb, relx=0.5, rely=1.0, y=-3, anchor="s")
            self.lbl_notice.lift()
            self._sync_notice_visibility()
        except (tk.TclError, ValueError):
            pass

    def _sync_notice_visibility(self):
        """提示条在“底部”模式时只在第 1 页显示，免得盖住其它页的内容"""
        try:
            if getattr(self, "_notice_bottom", False) and self.notebook.index(self.notebook.select()) != 0:
                self.lbl_notice.place_forget()
            elif getattr(self, "_notice_bottom", False):
                self.lbl_notice.place(in_=self.notebook, relx=0.5, rely=1.0, y=-3, anchor="s"); self.lbl_notice.lift()
        except tk.TclError:
            pass

    def _paper_close(self):
        """木框左上角的 ✕：和点系统关闭按钮一样（有自定义的关闭处理就调用它）"""
        try:
            cmd = self.master.protocol("WM_DELETE_WINDOW")
            if cmd: self.master.tk.call(cmd); return
        except tk.TclError:
            pass
        self.master.destroy()

    def _apply_native_widget_colors(self):
        """让 Text / Listbox / 弹出窗口的背景跟随主题（暗色主题下不会出现一块白一块黑）"""
        pal = self._native_palette()
        r = self.master
        try: r.configure(background=pal["bg"])
        except tk.TclError: pass
        # 之后新建的对话框/文本框也自动使用这些颜色
        for opt, val in (("*Toplevel.background", pal["bg"]), ("*Text.background", pal["field"]), ("*Text.foreground", pal["fg"]),
                         ("*Text.insertBackground", pal["fg"]), ("*Listbox.background", pal["field"]), ("*Listbox.foreground", pal["fg"])):
            r.option_add(opt, val)
        if pal["sel"]:
            for opt, val in (("*Text.selectBackground", pal["sel"]), ("*Text.selectForeground", pal["selfg"]),
                             ("*Listbox.selectBackground", pal["sel"]), ("*Listbox.selectForeground", pal["selfg"])):
                r.option_add(opt, val)
        def walk(w):
            for c in w.winfo_children():
                try:
                    cls = c.winfo_class()
                    if cls in ("Text", "Listbox"):
                        c.configure(background=pal["field"], foreground=pal["fg"])
                        if cls == "Text": c.configure(insertbackground=pal["fg"])
                        if pal["sel"]: c.configure(selectbackground=pal["sel"], selectforeground=pal["selfg"])
                        if pal["border"]: c.configure(relief="flat", borderwidth=0, highlightthickness=1, highlightbackground=pal["border"], highlightcolor=pal["accent"])
                    elif cls == "Toplevel":
                        c.configure(background=pal["bg"])
                except tk.TclError:
                    pass
                walk(c)
        walk(r)

    def change_theme(self, event=None):
        name = self._label_to_theme(self.theme_var.get())
        if (name == PARCH_THEME) != (self._current_theme == PARCH_THEME):
            # 羊皮纸主题是无边框的固定大小窗口：进出它要重启才能生效，其它主题之间仍然即时切换
            self.save_settings()
            self.log_status(f"{self._('theme_restart_needed').splitlines()[0]}")
            messagebox.showinfo(self._("theme_restart_title"), self._("theme_restart_needed"), parent=self.master)
            return
        if self._apply_theme(name):
            self.log_status(f"{self._('theme_changed')}: {self.theme_var.get()}"); self.save_settings()
        else:
            self.log_status(f"{self._('theme_change_fail')}: '{self.theme_var.get()}'")
        
    def save_settings(self):
        profile_settings = [{"crop": {k: e.get() for k, e in p["crop_entries"].items()}, "encoder": p["encoder_var"].get(), "category": p["category_var"].get(), "fullscreen": p["fullscreen_var"].get()} for p in self.profile_widgets]
        settings = {
            "scrcpy_path": self.entry_scrcpy_path.get().strip(),  # 保存当前scrcpy路径
            "language": self.current_language,
            "selected_theme": self._label_to_theme(self.theme_var.get()),
            "ui_style_version": UI_STYLE_VERSION,
            "auto_connect_ip": self.target_ip_var.get().strip(),
            "auto_connect_enabled": self.var_auto_connect_startup.get(),
            "maximize_window_enabled": self.var_maximize_window.get(),
            "fullscreen_enabled": self.var_fullscreen.get(),
            "limit_fps": self.var_limit_fps.get(),
            "max_fps": int(float(self.fps_var.get())),
            "bitrate_mbps": int(float(self.scale_bitrate_var.get())),
            "custom_resolution": self.var_custom_resolution.get(),
            "resolution_max_size": int(float(self.resolution_scale_var.get())),
            "turn_off_screen": self.var_turn_off_screen.get(),
            "video_encoder": self.video_encoder_var.get(),
            "crop_w": self.entry_crop_w.get().strip(),
            "crop_h": self.entry_crop_h.get().strip(),
            "crop_x": self.entry_crop_x.get().strip(),
            "crop_y": self.entry_crop_y.get().strip(),
            "profiles": profile_settings
        }
        try:
            with open(self.settings_file, 'w', encoding='utf-8') as f:
                json.dump(settings, f, indent=4, ensure_ascii=False)
            self.log_status(self._("settings_saved"))
        except Exception as e:
            self.log_status(f"保存设置失败: {e}")

    def load_settings(self):
        try:
            if not os.path.exists(self.settings_file): 
                self.log_status(self._("no_settings_file"))
                # 如果没有设置文件，使用默认路径
                self.entry_scrcpy_path.delete(0, tk.END)
                self.entry_scrcpy_path.insert(0, self.default_scrcpy_path)
                return
                
            with open(self.settings_file, 'r', encoding='utf-8') as f: 
                settings = json.load(f)
            
            # 加载scrcpy路径设置
            self.custom_scrcpy_path = settings.get("scrcpy_path", "")
            if self.custom_scrcpy_path:
                self.entry_scrcpy_path.delete(0, tk.END)
                self.entry_scrcpy_path.insert(0, self.custom_scrcpy_path)
            else:
                # 如果没有保存的自定义路径，使用默认路径
                self.entry_scrcpy_path.delete(0, tk.END)
                self.entry_scrcpy_path.insert(0, self.default_scrcpy_path)
            
            # 其他设置加载保持不变...
            self.current_language = settings.get("language", "zh")
            lang_map = {"zh": "中文 (Chinese)", "en": "英文 (English)"}
            self.language_var.set(lang_map.get(self.current_language, "中文 (Chinese)"))
            self.theme_var.set(self._theme_to_label(resolve_saved_theme(settings)))
            self.target_ip_var.set(settings.get("auto_connect_ip", ""))
            self.var_auto_connect_startup.set(settings.get("auto_connect_enabled", False))
            self.var_maximize_window.set(settings.get("maximize_window_enabled", False))
            self.var_fullscreen.set(settings.get("fullscreen_enabled", False))
            self.var_limit_fps.set(settings.get("limit_fps", True))
            self.fps_var.set(int(settings.get("max_fps", 30)))
            self.update_fps_label_display(self.fps_var.get()); self.toggle_fps_controls_state()
            self.scale_bitrate_var.set(int(settings.get("bitrate_mbps", 5))); self.update_bitrate_label_display(self.scale_bitrate_var.get())
            self.var_custom_resolution.set(settings.get("custom_resolution", True))
            self.resolution_scale_var.set(int(settings.get("resolution_max_size", 720))); self.update_resolution_label_display()
            self.var_turn_off_screen.set(settings.get("turn_off_screen", False))
            # 恢复互斥状态
            if self.var_fullscreen.get():
                self.chk_maximize_window.config(state=tk.DISABLED)
            elif self.var_maximize_window.get():
                self.chk_fullscreen.config(state=tk.DISABLED)
            
            saved_encoder = settings.get("video_encoder", "")
            if saved_encoder and saved_encoder in self.encoder_options:
                self.video_encoder_var.set(saved_encoder)
            else:
                self.video_encoder_var.set(self.encoder_options[0])
            
            self.entry_crop_w.delete(0, tk.END)
            self.entry_crop_w.insert(0, settings.get("crop_w", ""))
            self.entry_crop_h.delete(0, tk.END)
            self.entry_crop_h.insert(0, settings.get("crop_h", ""))
            self.entry_crop_x.delete(0, tk.END)
            self.entry_crop_x.insert(0, settings.get("crop_x", ""))
            self.entry_crop_y.delete(0, tk.END)
            self.entry_crop_y.insert(0, settings.get("crop_y", ""))
            
            profile_settings = settings.get("profiles", [])
            for i, p_setting in enumerate(profile_settings):
                if i < len(self.profile_widgets):
                    for key, entry_widget in self.profile_widgets[i]["crop_entries"].items():
                        entry_widget.delete(0, tk.END)
                        entry_widget.insert(0, p_setting.get("crop", {}).get(key, ""))
                    saved_enc = p_setting.get("encoder", "")
                    enc_options = self.profile_widgets[i]["encoder_var"]
                    combo = self.profile_widgets[i]["combo_encoder"]
                    if saved_enc and saved_enc in combo["values"]:
                        enc_options.set(saved_enc)
                    else:
                        enc_options.set(combo["values"][0])

                    saved_category = p_setting.get("category", "")
                    self.profile_widgets[i]["category_var"].set(saved_category if saved_category else self.profile_category_options[0])
                    self.profile_widgets[i]["fullscreen_var"].set(p_setting.get("fullscreen", False))
                        
            self.log_status(self._("settings_loaded"))
        except Exception as e: 
            self.log_status(f"{self._('settings_load_fail')}: {e}")

    def refresh_device_list(self):
        """异步刷新设备列表：adb 命令放到后台线程执行，避免在有其他adb操作(如WiFi自动连接)
        正在进行、adb server 繁忙时，把整个界面卡死、按钮点了没反应。"""
        self.log_status(self._("refresh_button") + "...")

        def task():
            try:
                result = subprocess.run([self.adb_executable_path, "devices"], capture_output=True, text=True, check=True, timeout=10,
                                         creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                device_list = sorted([line.split('\t')[0] for line in result.stdout.strip().splitlines()[1:] if '\tdevice' in line])
                self.master.after(0, lambda: self._apply_device_list(device_list))
            except Exception as e:
                err_msg = f"刷新设备列表时发生错误: {e}"
                self.master.after(0, lambda m=err_msg: self.log_status(m))

        threading.Thread(target=task, daemon=True).start()

    def _apply_device_list(self, device_list):
        # 更新“精细控制”页面的设备列表
        self.combo_devices['values'] = device_list
        if device_list:
            self.combo_devices.current(0)
        else:
            self.combo_devices_var.set('')

        # 更新“多设备预设”页面的设备列表
        for profile in self.profile_widgets:
            profile['combo_device']['values'] = device_list

        # 【修正部分】更新“文件传输”页面的设备列表
        if hasattr(self, 'combo_devices_tab3'):
            self.combo_devices_tab3['values'] = device_list
            if device_list:
                self.combo_devices_tab3.current(0)
            else:
                self.combo_devices_tab3.set('')

        # 更新"高级工具"页面的设备列表
        if hasattr(self, 'combo_adv_device'):
            self.combo_adv_device['values'] = device_list
            if device_list:
                self.combo_adv_device.current(0)
            else:
                self.combo_adv_device.set('')

        if device_list:
            self.log_status(f"找到设备: {', '.join(device_list)}")
        else:
            self.log_status("未找到已连接的ADB设备。")

    def connect_multi_devices(self):
        devices_to_launch = {}; enabled_profiles = [p for p in self.profile_widgets if p["enable_var"].get()]
        for profile in enabled_profiles:
            serial = profile["device_var"].get()
            if not serial: continue
            if serial in devices_to_launch: messagebox.showerror(self._("duplicate_device_error_title"), self._("duplicate_device_error_message").format(serial), parent=self.master); return
            crop_dict = {k: v.get().strip() for k, v in profile["crop_entries"].items()}
            category = profile["category_var"].get().strip()
            if category == self.profile_category_options[0]: category = ""
            devices_to_launch[serial] = {"crop": crop_dict, "encoder": profile["encoder_var"].get(), "category": category, "fullscreen": profile["fullscreen_var"].get()}
        
        for serial, config in devices_to_launch.items():
            if serial in self.multi_scrcpy_processes: self.log_status(f"设备 {serial} 已连接，跳过。"); continue
            scrcpy_exec = self.entry_scrcpy_path.get().strip()
            if not os.path.isfile(scrcpy_exec) or not os.access(scrcpy_exec, os.X_OK): messagebox.showerror(self._("error"), f"{self._('scrcpy_path_invalid')}: '{scrcpy_exec}'", parent=self.master); return
            category = config.get("category", "")
            window_title = f"[{category}] {serial}" if category else serial
            cmd = [scrcpy_exec, f"--serial={serial}", f"--window-title={window_title}"]
            if config.get("fullscreen"): cmd.append("--fullscreen")
            crop = config.get("crop", {}); w, h, x, y = crop.get('w'), crop.get('h'), crop.get('x'), crop.get('y')
            if all(s.isdigit() for s in [w, h, x, y]) and int(w) > 0 and int(h) > 0: cmd.append(f"--crop={w}:{h}:{x}:{y}")
            sel_enc = config.get("encoder", "")
            if sel_enc and sel_enc != self._("encoder_default"): cmd.extend(["--video-encoder", sel_enc])
            self._run_scrcpy_thread(cmd, serial, is_multi=True)
            if config.get("fullscreen"):
                slot_index = len(self._multi_exit_btn_wins)
                self.master.after(2000, lambda s=serial, wt=window_title, idx=slot_index: self._show_multi_fullscreen_exit_button(s, wt, idx))

    def disconnect_all_multi(self):
        self.log_status("正在断开所有预设连接..."); serials_to_kill = list(self.multi_scrcpy_processes.keys())
        for serial in serials_to_kill:
            proc = self.multi_scrcpy_processes.pop(serial, None)
            if proc and proc.poll() is None: proc.terminate()
        for serial, win in list(self._multi_exit_btn_wins.items()):
            try:
                if win.winfo_exists(): win.destroy()
            except Exception:
                pass
            self._multi_exit_btn_wins.pop(serial, None)
        if serials_to_kill: self._kill_scrcpy_fallback()

    def _disconnect_single_multi_device(self, serial):
        """断开某一个多设备预设对应的scrcpy进程（不影响其它已连接设备）"""
        proc = self.multi_scrcpy_processes.pop(serial, None)
        if proc and proc.poll() is None:
            try:
                proc._user_stopped = True
                proc.terminate()
            except Exception:
                pass
        self.log_status(f"已断开设备 {serial}。")
    
    def _run_scrcpy_thread(self, cmd_list, serial, is_multi=False):
        # 音频不支持时 scrcpy 输出的关键词
        AUDIO_ERROR_KEYWORDS = [
            "audio", "Audio", "AUDIO",
            "sound", "Sound",
        ]

        def _launch(cmd):
            return subprocess.Popen(
                cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                text=True, encoding='utf-8', errors='replace',
                creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
            )

        def target():
            proc = None
            try:
                self.log_status(f"为 {serial} 启动Scrcpy: {' '.join(cmd_list)}")
                proc = _launch(cmd_list)
                if is_multi: self.multi_scrcpy_processes[serial] = proc
                else: self.scrcpy_process = proc
                stdout, stderr = proc.communicate()

                if getattr(proc, "_user_stopped", False):
                    self.log_status(f"Scrcpy ({serial}) 已被用户关闭。")
                elif proc.returncode != 0:
                    # 检查是否是音频不支持导致的退出
                    combined = (stdout + stderr).lower()
                    audio_failed = any(kw.lower() in combined for kw in AUDIO_ERROR_KEYWORDS)

                    if audio_failed and "--no-audio" not in cmd_list:
                        self.log_status(f"⚠ Scrcpy ({serial}) 检测到音频不支持，自动加上 --no-audio 重试...")
                        retry_cmd = cmd_list + ["--no-audio"]
                        self.log_status(f"重试: {' '.join(retry_cmd)}")
                        proc = _launch(retry_cmd)
                        if is_multi: self.multi_scrcpy_processes[serial] = proc
                        else: self.scrcpy_process = proc
                        stdout, stderr = proc.communicate()
                        if proc.returncode != 0:
                            self.log_status(f"Scrcpy ({serial}) 重试后仍异常退出: {stderr.strip()}")
                        else:
                            self.log_status(f"Scrcpy ({serial}) 已禁用音频，会话正常结束。")
                    else:
                        self.log_status(f"Scrcpy ({serial}) 异常退出: {stderr.strip()}")
                else:
                    self.log_status(f"Scrcpy ({serial}) 会话正常结束。")

            except Exception as e:
                self.log_status(f"Scrcpy ({serial}) 启动时发生错误: {e}")
            finally:
                if is_multi and serial in self.multi_scrcpy_processes: del self.multi_scrcpy_processes[serial]
                if not is_multi and self.scrcpy_process and proc and self.scrcpy_process.pid == proc.pid: self.scrcpy_process = None

        threading.Thread(target=target, daemon=True).start()

    def log_status(self, message):
        if not hasattr(self, 'txt_status') or not self.txt_status.winfo_exists(): return
        self.txt_status.config(state=tk.NORMAL); self.txt_status.insert(tk.END, f"{message}\n"); self.txt_status.see(tk.END); self.txt_status.config(state=tk.DISABLED); print(message)
    def browse_scrcpy_path(self):
        path = filedialog.askopenfilename(title=self._("browse_scrcpy_title"), parent=self.master)
        if path: 
            self.entry_scrcpy_path.delete(0, tk.END)
            self.entry_scrcpy_path.insert(0, path)
            self.log_status(f"{self._('scrcpy_path_set_log')}: {path}")
            self.save_settings()  # 选择路径后自动保存设置
    def apply_custom_styles(self):
        try:
            s = ttk.Style()
            bold = "ArtBoldFont" if self._current_theme in (ART_THEME, PARCH_THEME) else ("SunValleyBodyStrongFont" if self._current_theme in SV_THEMES else ('Arial', 10, 'bold'))
            s.configure("Accent.TButton", font=bold); self.btn_connect_selected.config(style="Accent.TButton"); s.configure("Danger.TButton", font=bold); self.btn_disconnect.config(style="Danger.TButton")
        except tk.TclError: pass
    def update_bitrate_label_display(self, value): self.lbl_bitrate_value.config(text=f"{int(float(value))} Mbps")
    def run_command_thread(self, command_list, success_message, failure_message):
        def target():
            try:
                self.log_status(f"执行: {' '.join(command_list)}"); subprocess.run(command_list, check=True, capture_output=True, text=True, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0); self.log_status(success_message); self.master.after(0, self.refresh_device_list)
            except subprocess.CalledProcessError as e: self.log_status(f"{failure_message}\n{e.stderr.strip()}"); self.master.after(0, self.refresh_device_list)
            except Exception as e: self.log_status(f"{failure_message}: {e}"); self.master.after(0, self.refresh_device_list)
        threading.Thread(target=target, daemon=True).start()
    def enable_tcpip_mode(self):
        """点击『USB启动TCPIP』按钮后的入口"""
        try:
            # 1. 直接运行 adb devices 获取列表
            result = subprocess.run([self.adb_executable_path, "devices"], capture_output=True, text=True, check=True)
            
            # 2. 精确解析输出结果
            # adb devices 输出格式通常是:
            # List of devices attached
            # SN123456    device
            # SN789012    device
            lines = result.stdout.strip().splitlines()
            devices = []
            for line in lines[1:]: # 跳过第一行 "List of devices..."
                if "\tdevice" in line:
                    serial = line.split("\t")[0]
                    devices.append(serial)

            if not devices:
                messagebox.showwarning("提示", "未检测到任何通过 USB 连接的设备！")
                return

            if len(devices) == 1:
                # 只有一个设备，直接处理，不弹窗
                self._do_setup_tcpip(devices[0])
            else:
                # 多个设备，弹出你要求的小窗口让用户点选
                DeviceSelector(self.master, devices, self._do_setup_tcpip)

        except Exception as e:
            self.log_status(f"获取设备列表失败: {e}")

    def _do_setup_tcpip(self, serial):
        """终极排错版：排除网段地址的精准 IP 提取"""
        def task():
            self.log_status(f"正在操作设备: {serial}...")
            try:
                # 1. 开启 TCP 端口
                subprocess.run([self.adb_executable_path, "-s", serial, "tcpip", "5555"], 
                             check=True, capture_output=True, text=True)
                
                import time
                time.sleep(1) # 增加延迟，确保端口稳定

                found_ip = None
                debug_info = []

                # 定义 4 种最常用的获取 IP 的底层命令
                commands_to_try = [
                    ("路由表(ip route)", ["shell", "ip", "route"]),
                    ("网卡指定(ip addr wlan0)", ["shell", "ip", "addr", "show", "wlan0"]),
                    ("旧版指令(ifconfig wlan0)", ["shell", "ifconfig", "wlan0"]),
                    ("全局网卡(ip addr)", ["shell", "ip", "addr"]),
                ]

                # 智能匹配常见局域网 IP 段
                private_ip_pattern = re.compile(r'\b(192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[0-1])\.\d{1,3}\.\d{1,3})\b')

                for name, cmd in commands_to_try:
                    res = subprocess.run([self.adb_executable_path, "-s", serial] + cmd, 
                                         capture_output=True, text=True, timeout=3)
                    
                    output = res.stdout.strip()
                    error = res.stderr.strip()
                    
                    if output:
                        # 查找所有类似局域网 IP 的字符串
                        matches = private_ip_pattern.findall(output)
                        for candidate in matches:
                            # 【核心修复】：过滤掉代表网段的 .0 和代表广播的 .255
                            if not candidate.endswith('.0') and not candidate.endswith('.255'):
                                found_ip = candidate
                                self.log_status(f"✓ 通过 [{name}] 成功抓取到真实 IP: {found_ip}")
                                break # 找到了有效 IP，跳出内层循环
                        
                        if found_ip:
                            break # 如果已经找到了，跳出外层尝试其他命令的循环
                    
                    log_text = output if output else (error if error else "无输出")
                    debug_info.append(f"[{name}] 返回: {log_text[:100].replace(chr(10), ' ')}") 

                def update_ui():
                    if found_ip:
                        self.target_ip_var.set(found_ip)
                        # self.log_status(f"✓ 成功！设备 {serial} IP: {found_ip}") # 上面已经打印了，这里可以省略或保留
                    else:
                        error_msg = "\n".join(debug_info)
                        self.log_status(f"× 依然无法获取有效 IP，手机的真实返回结果如下：\n{error_msg}")
                        messagebox.showwarning("提示", "无法自动获取真实IP。请确认手机已连上 WiFi。")
                
                self.master.after(0, update_ui)

            except Exception as e:
                self.log_status(f"操作失败: {e}")
                self.master.after(0, lambda err=e: messagebox.showerror("错误", f"处理设备 {serial} 时出错:\n{err}"))

        threading.Thread(target=task, daemon=True).start()

    def _show_usb_device_picker(self, usb_devices):
        """弹出小窗口让用户选择要启用TCP/IP的USB设备"""
        win = tk.Toplevel(self.master)
        win.title("选择 USB 设备")
        win.geometry("380x200")
        win.resizable(False, False)
        win.transient(self.master)
        win.grab_set()

        ttk.Label(win, text="检测到多台 USB 设备，请选择要启用 TCP/IP 的设备：",
                  wraplength=340, justify=tk.LEFT).pack(padx=15, pady=(15, 8))

        selected_var = tk.StringVar()
        display_list = [f"{serial}  ({model})" for serial, model in usb_devices]
        combo = ttk.Combobox(win, textvariable=selected_var, values=display_list,
                             state="readonly", width=42)
        combo.current(0)
        combo.pack(padx=15, pady=5)

        def on_confirm():
            idx = combo.current()
            serial = usb_devices[idx][0]
            win.destroy()
            self._do_enable_tcpip(serial)

        btn_frame = ttk.Frame(win)
        btn_frame.pack(pady=12)
        ttk.Button(btn_frame, text="确定", command=on_confirm, width=10).pack(side=tk.LEFT, padx=8)
        ttk.Button(btn_frame, text="取消", command=win.destroy, width=10).pack(side=tk.LEFT, padx=8)

    def _do_enable_tcpip(self, serial):
        """对指定serial的USB设备启用TCP/IP并自动获取IP"""
        def target():
            # 步骤1: 启用 TCP/IP
            try:
                cmd_tcpip = [self.adb_executable_path, "-s", serial, "tcpip", "5555"]
                self.log_status(f"执行: {' '.join(cmd_tcpip)}")
                subprocess.run(cmd_tcpip, check=True, capture_output=True, text=True, timeout=15,
                               creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0)
                self.log_status(f"TCP/IP 模式已在 {serial} 上启用，正在获取 IP...")
            except Exception as e:
                self.log_status(f"开启 TCP/IP 模式失败: {e}")
                return

            # 步骤2: 获取手机IP，依次尝试三种方式
            ip = None

            for cmd_args, pattern in [
                (["ip", "route"],            r'src\s+([\d]+\.[\d]+\.[\d]+\.[\d]+)'),
                (["ip", "addr", "show", "wlan0"], r'inet\s+([\d]+\.[\d]+\.[\d]+\.[\d]+)'),
                (["ifconfig", "wlan0"],      r'inet\s+addr:([\d]+\.[\d]+\.[\d]+\.[\d]+)'),
            ]:
                try:
                    res = subprocess.run(
                        [self.adb_executable_path, "-s", serial, "shell"] + cmd_args,
                        capture_output=True, text=True, timeout=10,
                        creationflags=subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
                    )
                    for line in res.stdout.splitlines():
                        match = re.search(pattern, line)
                        if match:
                            candidate = match.group(1)
                            if not candidate.startswith("127."):
                                ip = candidate
                                break
                    if ip:
                        break
                except Exception:
                    continue

            def update_ui():
                self.refresh_device_list()
                if ip:
                    self.target_ip_var.set(ip)
                    self.log_status(f"✓ 已自动获取手机 IP: {ip}，可直接点击「连接此IP」")
                else:
                    self.log_status("⚠ 无法自动获取 IP，请手动在「目标IP」栏输入手机 IP 地址")
            self.master.after(0, update_ui)

        threading.Thread(target=target, daemon=True).start()
    def generic_adb_connect(self, ip_address, post_connect_action_callback=None, timeout=15):
     if not ip_address:
         if post_connect_action_callback is None:
             messagebox.showerror(self._("error"), self._("enter_ip_error"), parent=self.master)
         return

     device_address = ip_address if ":" in ip_address else f"{ip_address}:5555"
     cmd = [self.adb_executable_path, "connect", device_address]

     def on_connect_done(success):
         self.refresh_device_list()
         if post_connect_action_callback:
             # 确保刷新完成后再执行回调
             self.master.after(200, lambda: post_connect_action_callback(success, device_address))

     # 使用一个简化的 run_command_thread 版本来处理这个特定任务
     def target():
         try:
             self.log_status(f"执行: {' '.join(cmd)}")
             subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=timeout)
             self.log_status(f"已请求连接到 {device_address}。")
             self.master.after(0, lambda: on_connect_done(True))
         except Exception as e:
             self.log_status(f"连接到 {device_address} 失败。")
             self.master.after(0, lambda: on_connect_done(False))

     threading.Thread(target=target, daemon=True).start()
    def adb_connect_wifi_ip_manual(self): self.generic_adb_connect(self.target_ip_var.get().strip())
    def _on_tab_changed(self, event=None):
        """切换到第6页时隐藏状态栏腾出空间，离开时恢复"""
        try:
            current = self.notebook.index(self.notebook.select())
            self._sync_notice_visibility()
            if current == 4:  # tab5 高级工具（index从0开始，第5页=4）
                self.status_frame_container.pack_forget()
                self.notebook.pack_configure(expand=True, fill="both")
            else:
                # 恢复状态栏
                if not self.status_frame_container.winfo_ismapped():
                    self.notebook.pack_configure(expand=True, fill="both")
                    self.status_frame_container.pack(fill="x", expand=False, **self._status_pack_opts())
        except Exception:
            pass

    def _status_pack_opts(self):
        """状态栏的 pack 参数：羊皮纸里间距更紧凑，并放进羊皮纸区域"""
        if getattr(self, "_paper", None):
            return dict(pady=(0, 2), padx=8, **self._pack_in())
        return dict(pady=(0, 10), padx=10)

    def _pack_in(self):
        """羊皮纸主题下，内容要放进木框里的羊皮纸区域：pack 时附带 in_ 参数；其它主题返回空"""
        paper = getattr(self, "_paper", None)
        return {"in_": paper.inner} if paper else {}

    def _on_fullscreen_toggled(self):
        if self.var_fullscreen.get():
            self.var_maximize_window.set(False)
            self.chk_maximize_window.config(state=tk.DISABLED)
        else:
            self.chk_maximize_window.config(state=tk.NORMAL)

    def _on_maximize_toggled(self):
        if self.var_maximize_window.get():
            self.var_fullscreen.set(False)
            self.chk_fullscreen.config(state=tk.DISABLED)
        else:
            self.chk_fullscreen.config(state=tk.NORMAL)

    def _skylark_err_text(self):
        if not _SKYLARK_ERR:
            return self._("skylark_unavailable")
        key, args = _SKYLARK_ERR
        return self._(key).format(*args)

    def _ensure_translator(self, quiet=False):
        if skylark_ai is None:
            if not quiet:
                messagebox.showerror(self._("error"), self._skylark_err_text(), parent=self.master)
            return None
        if self.translator is None:
            try:
                self.translator = skylark_ai.App(master=self.master, lang=self.current_language)
            except Exception as e:
                self.log_status(self._("skylark_start_failed").format(e))
                return None
            self.translator.game_check = self._scrcpy_running  # 翻译只在游戏（投屏）运行时才响应鼠标触发
        return self.translator

    def _scrcpy_running(self):
        """优化后的进程检查：只要你手动开启了翻译功能，就稳定返回 True，绝不让鼠标失效"""
        if hasattr(self, "_translator_is_open") and self._translator_is_open:
            return True
        
        # 兜底：如果没通过状态标记，再检查一次进程
        procs = [getattr(self, "scrcpy_process", None)] + list(getattr(self, "multi_scrcpy_processes", {}).values())
        for p in procs:
            try:
                if p is not None and p.poll() is None:
                    return True
            except Exception:
                pass
        return False

    def open_translator(self):
        """手动开关翻译：彻底销毁鼠标监听器，确保关闭后点击绝对不会弹出翻译"""
        t = self._ensure_translator()
        if not t:
            return
        
        # 初始化状态记录器（如果还没有的话）
        if not hasattr(self, "_translator_is_open"):
            self._translator_is_open = False

        # 检查悬浮条当前是否在屏幕上显示
        is_visible = (t.bar is not None and t.bar.winfo_exists() and t.bar.winfo_viewable())

        if self._translator_is_open or is_visible:
            # 当前是开启的 -> 执行彻底关闭
            if t.bar is not None and t.bar.winfo_exists():
                t.bar.withdraw()
            if hasattr(t, "win") and t.win is not None and t.win.winfo_exists():
                t.win.withdraw()
            
            # 【核心修改】：把 skylark 内部的触发开关关掉
            t.armed = False
            
            # 【核心修改】：直接停止并销毁后台的鼠标监听器，防止它继续捕捉点击
            if hasattr(t, "listener") and t.listener is not None:
                try:
                    t.listener.stop()
                except Exception:
                    pass
                t.listener = None
            
            # 清理可能存在的定时任务
            if hasattr(t, "click_job") and t.click_job:
                try:
                    t.root.after_cancel(t.click_job)
                except Exception:
                    pass
                t.click_job = None
                
            self._translator_is_open = False
            self.log_status("已手动关闭翻译功能。")
        else:
            # 当前是关闭的 -> 执行开启
            t.armed = True
            t.show_bar(expand=True)
            # 如果之前监听器被停掉了，重新应用触发监听
            if hasattr(t, "apply_trigger"):
                t.listener = None  # 重置以便重新创建监听
                t.apply_trigger()
                
            self._translator_is_open = True
            self.log_status("已手动开启翻译功能。")

    def _translator_for_fullscreen(self):
        """手动模式：开全屏时不再自动打开翻译（有些游戏不需要翻译）。需要时点主页面的“翻译”按钮。"""
        return

    def _show_fullscreen_exit_button(self):
        """启动全屏后显示半透明浮动退出按钮，点击发送 Alt+F 退出全屏"""
        if hasattr(self, '_exit_btn_win') and self._exit_btn_win and self._exit_btn_win.winfo_exists():
            return
        win = tk.Toplevel(self.master)
        win.overrideredirect(True)       # 无边框
        win.attributes("-topmost", True) # 始终置顶
        win.attributes("-alpha", 0.55)   # 半透明
        # 定位到屏幕右上角
        sw = win.winfo_screenwidth()
        win.geometry(f"30x26+{sw - 40}+10")
        btn = tk.Button(
            win, text="✕", font=("Arial", 10, "bold"),
            bg="#cc3333", fg="white", relief="flat", cursor="hand2",
            command=self._exit_fullscreen
        )
        btn.pack(fill=tk.BOTH, expand=True)
        self._exit_btn_win = win
        self._exit_btn_idle = 0
        win.lift()
        self.log_status("已显示全屏关闭按钮 ✕（屏幕右上角），点击将直接关闭 scrcpy。")
        # 监听scrcpy进程结束后自动关闭浮窗
        self._poll_scrcpy_for_exit_btn()


    def _poll_scrcpy_for_exit_btn(self):
        """每0.5秒检查scrcpy是否还在运行，并把浮窗重新提到最上层（避免被后出现的全屏窗口盖住）；
        scrcpy结束后自动销毁浮窗"""
        if hasattr(self, '_exit_btn_win') and self._exit_btn_win and self._exit_btn_win.winfo_exists():
            still_running = self.scrcpy_process and self.scrcpy_process.poll() is None
            if still_running:
                self._exit_btn_idle = 0
                try:
                    self._exit_btn_win.attributes("-topmost", True)
                    self._exit_btn_win.lift()
                except Exception:
                    pass
                self.master.after(500, self._poll_scrcpy_for_exit_btn)
            else:
                # 容忍短暂的进程切换（例如音频失败后自动重试），连续约2秒都检测不到才关闭浮窗
                self._exit_btn_idle = getattr(self, '_exit_btn_idle', 0) + 1
                if self._exit_btn_idle < 4:
                    self.master.after(500, self._poll_scrcpy_for_exit_btn)
                else:
                    try:
                        self._exit_btn_win.destroy()
                    except Exception:
                        pass
                    if self.translator:
                        self.translator.on_scrcpy_end()

    def _exit_fullscreen(self):
        """全屏浮窗的 ✕：直接完全退出 scrcpy（结束进程），并销毁浮窗"""
        proc = self.scrcpy_process
        self._destroy_exit_btn()
        if proc and proc.poll() is None:
            self.log_status("已通过全屏 ✕ 按钮关闭 scrcpy。")
            proc._user_stopped = True
            self.disconnect_scrcpy()
            # 保险：2秒后如果进程还没结束，强制结束
            def _force():
                try:
                    if proc.poll() is None: proc.kill()
                except Exception:
                    pass
            self.master.after(2000, _force)

    def _destroy_exit_btn(self):
        try:
            if getattr(self, '_exit_btn_win', None):
                self._exit_btn_win.destroy()
        except Exception:
            pass

    def _show_multi_fullscreen_exit_button(self, serial, window_title, index=0):
        """为“多设备预设”页面里某个已开启全屏的窗口显示一个小型浮动关闭按钮（右上角，可多个叠放）"""
        existing = self._multi_exit_btn_wins.get(serial)
        if existing and existing.winfo_exists():
            return
        if serial not in self.multi_scrcpy_processes:
            return  # 进程已经不在了（可能启动失败/已断开），不必再显示按钮
        win = tk.Toplevel(self.master)
        win.overrideredirect(True)       # 无边框
        win.attributes("-topmost", True) # 始终置顶
        win.attributes("-alpha", 0.55)   # 半透明
        sw = win.winfo_screenwidth()
        # 多个设备同时全屏时，按钮从右上角往下依次错开排列，避免互相遮挡
        win.geometry(f"30x26+{sw - 40}+{10 + index * 32}")
        btn = tk.Button(
            win, text="✕", font=("Arial", 10, "bold"),
            bg="#cc3333", fg="white", relief="flat", cursor="hand2",
            command=lambda: self._exit_multi_fullscreen(serial, window_title)
        )
        btn.pack(fill=tk.BOTH, expand=True)
        self._multi_exit_btn_wins[serial] = win
        self._poll_multi_scrcpy_for_exit_btn(serial)


    def _poll_multi_scrcpy_for_exit_btn(self, serial):
        """每秒检查该设备的scrcpy是否还在运行，结束后自动销毁对应浮窗"""
        win = self._multi_exit_btn_wins.get(serial)
        if win and win.winfo_exists():
            still_running = serial in self.multi_scrcpy_processes and self.multi_scrcpy_processes[serial].poll() is None
            if still_running:
                self.master.after(1000, lambda: self._poll_multi_scrcpy_for_exit_btn(serial))
            else:
                try:
                    win.destroy()
                except Exception:
                    pass
                self._multi_exit_btn_wins.pop(serial, None)

    def _exit_multi_fullscreen(self, serial, window_title):
        """全屏浮窗的 ✕：直接完全退出这一台设备的 scrcpy（不影响其它设备），并销毁浮窗"""
        proc = self.multi_scrcpy_processes.get(serial)
        try:
            win = self._multi_exit_btn_wins.pop(serial, None)
            if win:
                win.destroy()
        except Exception:
            pass
        if proc and proc.poll() is None:
            self._disconnect_single_multi_device(serial)
            # 保险：2秒后如果进程还没结束，强制结束
            def _force():
                try:
                    if proc.poll() is None: proc.kill()
                except Exception:
                    pass
            self.master.after(2000, _force)

    def toggle_resolution_controls_state(self): state = tk.NORMAL if self.var_custom_resolution.get() else tk.DISABLED; self.scale_resolution.config(state=state); self.lbl_resolution_value.config(state=state)
    def update_resolution_label_display(self, event=None): self.lbl_resolution_value.config(text=f"{self.resolution_scale_var.get()}px")
    def update_fps_label_display(self, value): self.lbl_fps_value.config(text=str(int(float(value))))
    def toggle_fps_controls_state(self): state = tk.NORMAL if self.var_limit_fps.get() else tk.DISABLED; self.scale_fps.config(state=state); self.lbl_fps_value.config(state=state)
    def toggle_recording_controls_state(self): state = tk.NORMAL if self.var_enable_recording.get() else tk.DISABLED; self.combo_record_format.config(state="readonly" if state == tk.NORMAL else "disabled"); self.btn_browse_record_path.config(state=state); self.lbl_record_path_display_label.config(state=state); self.lbl_record_path_display.config(state=state)
    def browse_record_save_path(self):
           fp = filedialog.asksaveasfilename(
                 title="选择视频保存位置",
                 initialfile=f"scrcpy_{datetime.datetime.now():%Y%m%d_%H%M%S}.{self.record_format_var.get()}",
                defaultextension=f".{self.record_format_var.get()}",
                parent=self.master
           )
           if fp:
                self.entry_record_path_var.set(fp)
                self.lbl_record_path_display.config(text=fp)
                self.log_status(f"录像保存路径已设置为: {fp}")

    def connect_selected_device(self):
        if self.scrcpy_process and self.scrcpy_process.poll() is None:
            self.log_status("已有 Scrcpy 正在运行，跳过本次启动。")
            return
        serial = self.combo_devices_var.get()
        if not serial: messagebox.showerror(self._("error"), self._("select_device_error"), parent=self.master); return
        scrcpy_exec = self.entry_scrcpy_path.get().strip();
        if not os.path.isfile(scrcpy_exec) or not os.access(scrcpy_exec, os.X_OK): messagebox.showerror(self._("error"), f"{self._('scrcpy_path_invalid')}: '{scrcpy_exec}'", parent=self.master); return
        cmd = [scrcpy_exec, f"-b{int(self.scale_bitrate_var.get())}M", f"--serial={serial}", f"--window-title={serial}"]
        if self.var_turn_off_screen.get(): cmd.append("-S");
        sel_enc = self.video_encoder_var.get()
        if sel_enc == "H.265 (HEVC)": cmd.append("--video-codec=h265")
        elif sel_enc != self._("encoder_default"): cmd.extend(["--video-encoder", sel_enc])
        if self.var_maximize_window.get():
            try: cmd.extend([f"--window-width={self.master.winfo_screenwidth()}", f"--window-height={self.master.winfo_screenheight()}"])
            except tk.TclError: self.log_status("警告：无法获取屏幕尺寸。")
        if self.var_fullscreen.get():
            cmd.append("--fullscreen")
        crop_w, crop_h, crop_x, crop_y = (self.entry_crop_w.get().strip(), self.entry_crop_h.get().strip(), self.entry_crop_x.get().strip(), self.entry_crop_y.get().strip())
        if all(s.isdigit() for s in [crop_w, crop_h, crop_x, crop_y]) and all([crop_w, crop_h, crop_x, crop_y]) and int(crop_w) > 0 and int(crop_h) > 0: cmd.append(f"--crop={crop_w}:{crop_h}:{crop_x}:{crop_y}")
        elif any(s for s in [crop_w, crop_h, crop_x, crop_y]): messagebox.showwarning(self._("warning"), self._("crop_warning"), parent=self.master)
        if self.var_custom_resolution.get(): cmd.append(f"--max-size={self.resolution_scale_var.get()}")
        if self.var_limit_fps.get(): cmd.append(f"--max-fps={int(float(self.fps_var.get()))}")
        if self.var_enable_recording.get():
            rec_fp = self.entry_record_path_var.get();
            if rec_fp: cmd.extend(["--record", rec_fp, "--record-format", self.record_format_var.get()])
            else: messagebox.showerror(self._("error"), self._("record_path_error"), parent=self.master); return
        self.last_connected_serial = serial
        self._run_scrcpy_thread(cmd, serial, is_multi=False)
        if self.var_fullscreen.get():
            self.master.after(2000, self._show_fullscreen_exit_button)
    def disconnect_scrcpy(self):
        if self.scrcpy_process and self.scrcpy_process.poll() is None: self.scrcpy_process.terminate()
        else: self._kill_scrcpy_fallback()
        if self.last_connected_serial and ":" in self.last_connected_serial: self.run_command_thread([self.adb_executable_path, "disconnect", self.last_connected_serial], f"已断开 {self.last_connected_serial}", f"断开 {self.last_connected_serial} 失败")
        self.last_connected_serial = None
    def perform_startup_auto_connect(self):
        if self.auto_connect_performed:
            return  # ✅ 避免重复执行
        self.auto_connect_performed = True

        if self.var_auto_connect_startup.get():
            saved_ip = self.target_ip_var.get().strip();
            if saved_ip:
                self.scrcpy_process = None  # ✅ 强制清除状态（预防误判）
                self.log_status(f"启动时自动连接: {saved_ip}")
                # 用较短的超时时间（4秒）：如果保存的WiFi IP已失效/不在同一网络，
                # 快速失败即可，不会让USB线材连接的设备也跟着一起等很久才出现。
                self.generic_adb_connect(saved_ip, self._try_auto_launch_scrcpy, timeout=4)
    def _kill_scrcpy_fallback(self):
        cmd_name = os.path.basename(self.entry_scrcpy_path.get().strip() or "scrcpy");
        if os.name == 'nt':
            if not cmd_name.endswith(".exe"): cmd_name += ".exe";
            subprocess.run(["taskkill", "/F", "/IM", cmd_name], check=False, capture_output=True)
        else: subprocess.run(["pkill", "-f", cmd_name], check=False, capture_output=True)

if __name__ == '__main__':
    saved_theme = DEFAULT_THEME; saved_lang = "zh"
    settings_path = os.path.join(os.path.expanduser("~"), ".scrcpy_gui_v4.json")
    if os.path.exists(settings_path):
        try:
            with open(settings_path, 'r', encoding='utf-8') as f:
                settings = json.load(f)
                saved_theme = resolve_saved_theme(settings)
                saved_lang = settings.get("language", "zh")
        except Exception as e: print(f"启动时加载配置文件失败: {e}")
    if PS:
        try: PS.setup_fonts()      # 必须在创建根窗口之前：把随程序带的楷体加入本进程
        except Exception: pass
    root = None
    if TTKTHEMES_AVAILABLE:
        # 自制主题（暗色/羊皮纸）和 Sun Valley 不是 ttkthemes 的主题，传名字会报错、白白退回普通 tk.Tk，
        # 导致 arc 等旧主题之后切不过去；这几种都传 None，由程序自己安装
        try: root = ThemedTk(theme=(None if saved_theme in SV_THEMES + [ART_THEME, PARCH_THEME] else saved_theme))
        except tk.TclError: root = tk.Tk()
    else: root = tk.Tk()
    my_gui = ScrcpyGUI(root, initial_theme=saved_theme, initial_lang=saved_lang)
    if my_gui._current_theme == PARCH_THEME:
        my_gui._setup_parchment_layout()
    import traceback

    root.mainloop()
