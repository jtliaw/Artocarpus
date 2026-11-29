import os, sys, tempfile
os.environ["HOME"] = tempfile.mkdtemp(); sys.path.insert(0, "/home/claude/Artocarpus-7.1")
import tkinter as tk
import scrcpy_gui as m
from ttkthemes import ThemedTk
from PIL import ImageGrab
root = ThemedTk(theme=None)
g = m.ScrcpyGUI(root, initial_theme="artocarpus-dark", initial_lang="zh")
g.combo_devices['values'] = ["ABC123"]; g.combo_devices_var.set("ABC123")
g.notebook.select(g.tab1_frame)
for name in ("artocarpus-dark",):
    g._apply_theme(name); g.theme_var.set(g._theme_to_label(name))
    root.update(); root.update_idletasks()
    print(name, "| 请求 %dx%d | 窗口 %dx%d" % (root.winfo_reqwidth(), root.winfo_reqheight(), root.winfo_width(), root.winfo_height()), flush=True)
    x, y = root.winfo_rootx(), root.winfo_rooty()
    ImageGrab.grab(xdisplay=os.environ["DISPLAY"]).crop((0, 0, 840, 740)).save(f"/home/claude/tab1_{name.split('-')[-1]}.png")
root.destroy()
