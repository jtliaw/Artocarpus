# -*- coding: utf-8 -*-
"""Artocarpus 羊皮纸主题：木框 + 羊皮纸的窗口。

整个窗口就是一张图（assets/paper_frame.png，由 tools/make_paper_frame.py 从原图处理出来），
左上角三个小按钮是真正的"最小化 / 置顶 / 关闭"，程序的内容放进中间的羊皮纸区域。
Linux(X11) 上会去掉系统标题栏；其它系统保留系统标题栏（图里的按钮照样能用）。

素材：assets/paper_frame.png / paper_frame.json / tab_*.png / fonts/ArtocarpusKai-Regular.ttf
（字体的来源和授权见 assets/fonts/NOTICE.txt 和 OFL.txt）
"""
import json
import os
import sys
import tkinter as tk

FONT_FAMILY = "Artocarpus Kai"
KEY_COLOR = "#ff00fe"      # Windows 的“透明色”：图片外圈（alpha=0 的部分）会显示成这个颜色，然后被系统镂空

# 羊皮纸配色：纸色底、深褐文字、叶子绿作主色
PALETTE = dict(
    bg="#efd9a0", field="#fbf1d1", btn="#dcc28a", btn_hover="#e5cd96", btn_press="#cfb274",
    border="#7f5f3a", fg="#3a2a17", muted="#7a6444", disabled="#aa9873",
    accent="#5f8f3a", accent_hover="#6ea044", accent_press="#4d7a2e", accent_dim="#86a95f", accent_fg="#fffbe9",
    danger="#a8412f", track="#c9ad74",
)


def _base_dirs():
    dirs = []
    if getattr(sys, "_MEIPASS", None):           # 打包成 exe 后，素材在临时解压目录里
        dirs.append(sys._MEIPASS)
    dirs.append(os.path.dirname(os.path.abspath(__file__)))
    return dirs


def asset(*parts):
    for d in _base_dirs():
        p = os.path.join(d, "assets", *parts)
        if os.path.exists(p):
            return p
    return os.path.join(_base_dirs()[-1], "assets", *parts)


def available():
    """素材齐全才提供这个主题（缺文件时程序照常运行，只是没有这个选项）"""
    names = ("paper_frame.png", "paper_frame.json", "tab_normal.png", "tab_hover.png", "tab_selected.png")
    return all(os.path.isfile(asset(n)) for n in names)


def setup_fonts():
    """必须在创建 Tk 根窗口之前调用：把随程序带的字体加入本进程（不需要安装，也不改系统字体）"""
    path = asset("fonts", "ArtocarpusKai-Regular.ttf")
    if not os.path.isfile(path):
        return False
    try:
        if sys.platform.startswith("win"):
            import ctypes
            return bool(ctypes.windll.gdi32.AddFontResourceExW(path, 0x10, 0))      # FR_PRIVATE：只对本进程有效
        if sys.platform.startswith("linux") and not os.environ.get("FONTCONFIG_FILE"):
            cache = os.path.join(os.path.expanduser("~"), ".cache", "artocarpus")
            os.makedirs(cache, exist_ok=True)
            conf = os.path.join(cache, "fonts.conf")
            xml = ('<?xml version="1.0"?>\n<!DOCTYPE fontconfig SYSTEM "fonts.dtd">\n<fontconfig>\n'
                   '  <include ignore_missing="yes">/etc/fonts/fonts.conf</include>\n'
                   '  <dir>%s</dir>\n  <cachedir>%s</cachedir>\n</fontconfig>\n' % (os.path.dirname(path), os.path.join(cache, "fontcache")))
            old = open(conf, encoding="utf-8").read() if os.path.exists(conf) else ""
            if old != xml:
                with open(conf, "w", encoding="utf-8") as f:
                    f.write(xml)
            os.environ["FONTCONFIG_FILE"] = conf
            return True
    except Exception:
        pass
    return False


def _wm_windows(x11, dpy, root):
    """Tk 的 winfo_id() 是内容窗口；窗口管理器管理的是它外面的一层 wrapper，所以要处理的窗口有两个"""
    import ctypes
    targets = [root.winfo_id()]
    try:
        x11.XQueryTree.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong),
                                   ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_void_p),
                                   ctypes.POINTER(ctypes.c_uint)]
        x11.XFree.argtypes = [ctypes.c_void_p]
        rt, par, kids, n = ctypes.c_ulong(), ctypes.c_ulong(), ctypes.c_void_p(), ctypes.c_uint()
        if x11.XQueryTree(dpy, targets[0], ctypes.byref(rt), ctypes.byref(par), ctypes.byref(kids), ctypes.byref(n)):
            if kids.value: x11.XFree(kids)
            if par.value and par.value != rt.value: targets.append(par.value)
    except Exception:
        pass
    return targets


def apply_window_shape(root, meta):
    """按木框的轮廓把窗口“裁”成不规则形状，外圈的白边就不会出现。
    Linux/X11：用 Shape 扩展（需要 libXext，几乎所有桌面都有；没有就什么都不做）。
    Windows：用 -transparentcolor（图片外圈填的是这个关键色）。成功返回 True"""
    if sys.platform.startswith("win"):
        try:
            root.attributes("-transparentcolor", KEY_COLOR)
            return True
        except Exception:
            return False
    if not sys.platform.startswith("linux"):
        return False
    try:
        import ctypes
        import ctypes.util
        W, H = meta["width"], meta["height"]
        with open(asset("paper_frame_mask.bin"), "rb") as f:
            data = f.read()
        if len(data) != ((W + 7) // 8) * H:
            return False
        x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
        xext = ctypes.CDLL(ctypes.util.find_library("Xext") or "libXext.so.6")
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XCreateBitmapFromData.restype = ctypes.c_ulong
        x11.XCreateBitmapFromData.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_char_p, ctypes.c_uint, ctypes.c_uint]
        x11.XFreePixmap.argtypes = [ctypes.c_void_p, ctypes.c_ulong]
        x11.XFlush.argtypes = [ctypes.c_void_p]
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        xext.XShapeCombineMask.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int, ctypes.c_int,
                                           ctypes.c_int, ctypes.c_ulong, ctypes.c_int]
        dpy = x11.XOpenDisplay(None)
        if not dpy:
            return False
        ok = False
        for win in _wm_windows(x11, dpy, root):
            pm = x11.XCreateBitmapFromData(dpy, win, data, W, H)
            if pm:
                xext.XShapeCombineMask(dpy, win, 0, 0, 0, pm, 0)     # ShapeBounding, 偏移 0,0, ShapeSet
                x11.XFreePixmap(dpy, pm)
                ok = True
        x11.XFlush(dpy)
        x11.XCloseDisplay(dpy)
        return ok
    except Exception:
        return False


def set_decorations(root, show):
    """Linux/X11：用 _MOTIF_WM_HINTS 去掉（show=False）或恢复（show=True）系统标题栏。
    窗口仍然由窗口管理器管理，所以任务栏、Alt+Tab、键盘焦点都正常。成功返回 True"""
    if not sys.platform.startswith("linux"):
        return False
    try:
        import ctypes
        import ctypes.util
        x11 = ctypes.CDLL(ctypes.util.find_library("X11") or "libX11.so.6")
        x11.XOpenDisplay.restype = ctypes.c_void_p
        x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x11.XInternAtom.restype = ctypes.c_ulong
        x11.XInternAtom.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_int]
        x11.XChangeProperty.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong, ctypes.c_ulong,
                                        ctypes.c_int, ctypes.c_int, ctypes.c_void_p, ctypes.c_int]
        x11.XFlush.argtypes = [ctypes.c_void_p]
        x11.XCloseDisplay.argtypes = [ctypes.c_void_p]
        dpy = x11.XOpenDisplay(None)
        if not dpy:
            return False
        atom = x11.XInternAtom(dpy, b"_MOTIF_WM_HINTS", 0)
        hints = (ctypes.c_ulong * 5)(2, 0, 1 if show else 0, 0, 0)     # flags=只设置“装饰”；decorations: 0=无, 1=全部
        targets = _wm_windows(x11, dpy, root)
        for win in targets:
            x11.XChangeProperty(dpy, win, atom, atom, 32, 0, ctypes.byref(hints), 5)
        x11.XFlush(dpy)
        x11.XCloseDisplay(dpy)
        return True
    except Exception:
        return False


def install_tabs(style, master, P):
    """用图片重画选项卡（圆角顶、深褐描边）。必须在主题已激活时调用"""
    imgs = {k: tk.PhotoImage(master=master, file=asset("tab_%s.png" % k)) for k in ("normal", "hover", "selected")}
    master._paper_tab_images = imgs                                    # 挂在根窗口上，防止被回收
    style.element_create("Paper.tab", "image", str(imgs["normal"]),
                         ("selected", str(imgs["selected"])), ("active", str(imgs["hover"])),
                         border=(14, 14, 14, 4), padding=(0, 0, 0, 0), sticky="nswe")
    style.layout("TNotebook.Tab", [("Paper.tab", {"sticky": "nswe", "children": [
        ("Notebook.padding", {"side": "top", "sticky": "nswe", "children": [
            ("Notebook.focus", {"side": "top", "sticky": "nswe", "children": [
                ("Notebook.label", {"side": "top", "sticky": ""})]})]})]})])
    style.configure("TNotebook.Tab", padding=(10, 6, 10, 6), foreground=P["fg"], background=P["bg"])
    style.map("TNotebook.Tab", foreground=[("selected", P["fg"]), ("active", P["fg"])], expand=[("selected", (1, 2, 1, 0))])
    # 选项卡整体向右缩进一点，避开左上角的小按钮和藤蔓
    style.configure("TNotebook", tabmargins=(30, 8, 2, 0), background=P["bg"], bordercolor=P["border"],
                    lightcolor=P["bg"], darkcolor=P["bg"])


class PaperFrame:
    """整个窗口的外框：背景图 + 标题 + 三个按钮 + 可以拖动窗口；inner 是放程序内容的羊皮纸区域"""

    BTN_TIPS = {"minimize": "最小化", "pin": "置顶", "close": "关闭"}

    def __init__(self, root, palette, title, on_close):
        with open(asset("paper_frame.json"), encoding="utf-8") as f:
            meta = json.load(f)
        self.root, self.meta, self.on_close = root, meta, on_close
        self.W, self.H = meta["width"], meta["height"]
        self.img = tk.PhotoImage(master=root, file=asset("paper_frame.png"))
        c = self.canvas = tk.Canvas(root, width=self.W, height=self.H, highlightthickness=0, bd=0, bg=(KEY_COLOR if sys.platform.startswith("win") else "#6b4a2a"))
        c.create_image(0, 0, image=self.img, anchor="nw")
        # 标题：浅色字 + 深色阴影，木板上才看得清
        tx, ty = meta["title"]
        self._title_shadow = c.create_text(tx + 1, ty + 1, text=title, fill="#2a1b0e")
        self._title = c.create_text(tx, ty, text=title, fill="#fbeec9")
        self._rings = {}
        for key, (cx, cy, r) in meta["buttons"].items():
            self._rings[key] = c.create_oval(cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2, outline="", width=2)
        self._pinned = False
        self._press = None
        self._drag = None
        c.bind("<Motion>", self._on_motion)
        c.bind("<Leave>", lambda e: self._hover(None))
        c.bind("<ButtonPress-1>", self._on_press)
        c.bind("<B1-Motion>", self._on_drag)
        c.bind("<ButtonRelease-1>", self._on_release)
        x0, y0, x1, y1 = meta["inner"]
        self.inner = tk.Frame(root, bg=palette["bg"], bd=0, highlightthickness=0)
        self._inner_box = (x0, y0, x1 - x0, y1 - y0)
        self.apply_font()

    def apply_font(self):
        try:
            import tkinter.font as tkfont
            fam = FONT_FAMILY if FONT_FAMILY in tkfont.families() else tkfont.nametofont("TkDefaultFont").cget("family")
            self.canvas.itemconfigure(self._title, font=(fam, 14, "bold"))
            self.canvas.itemconfigure(self._title_shadow, font=(fam, 14, "bold"))
        except Exception:
            pass

    def show(self):
        x, y, w, h = self._inner_box
        self.canvas.place(x=0, y=0, width=self.W, height=self.H)
        tk.Misc.lower(self.canvas)          # 注意：Canvas.lower 是画布内部元素的方法，这里要的是窗口层叠
        self.inner.place(x=x, y=y, width=w, height=h)
        self.inner.lift()

    def set_title(self, text):
        self.canvas.itemconfigure(self._title, text=text)
        self.canvas.itemconfigure(self._title_shadow, text=text)

    # ---- 按钮 / 拖动 ----
    def _hit(self, x, y):
        for key, (cx, cy, r) in self.meta["buttons"].items():
            if (x - cx) ** 2 + (y - cy) ** 2 <= (r + 3) ** 2:
                return key
        return None

    def _hover(self, key):
        for k, ring in self._rings.items():
            if k == "pin" and self._pinned:
                self.canvas.itemconfigure(ring, outline="#8fcf5a")
            else:
                self.canvas.itemconfigure(ring, outline="#fff1bd" if k == key else "")
        self.canvas.configure(cursor="hand2" if key else "")

    def _on_motion(self, e):
        self._hover(self._hit(e.x, e.y))

    def _on_press(self, e):
        key = self._hit(e.x, e.y)
        if key:
            self._press, self._drag = key, None
        else:
            self._press = None
            self._drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def _on_drag(self, e):
        if self._drag:
            self.root.geometry("+%d+%d" % (e.x_root - self._drag[0], e.y_root - self._drag[1]))

    def _on_release(self, e):
        key, self._press = self._press, None
        if key and key == self._hit(e.x, e.y):
            if key == "close":
                self.on_close()
            elif key == "minimize":
                self.root.iconify()
            elif key == "pin":
                self._pinned = not self._pinned
                try:
                    self.root.attributes("-topmost", self._pinned)
                except tk.TclError:
                    pass
                self._hover(key)
