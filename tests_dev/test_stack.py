import os, sys, tempfile
pkg = sys.argv[1]
home = tempfile.mkdtemp(); os.environ["HOME"] = home
sys.path.insert(0, pkg)
import tkinter as tk
import scrcpy_gui as m
fake = os.path.join(home, "scrcpy"); open(fake, "w").write("#!/bin/sh\nsleep 30\n"); os.chmod(fake, 0o755)
root = tk.Tk()
g = m.ScrcpyGUI(root, initial_theme="default", initial_lang="zh")
g.entry_scrcpy_path.delete(0, tk.END); g.entry_scrcpy_path.insert(0, fake)
g.combo_devices['values'] = ["ABC123"]; g.combo_devices_var.set("ABC123")
g.var_fullscreen.set(True); g._on_fullscreen_toggled()
g.connect_selected_device()
state = {}
def make_late_fullscreen():       # 模拟“比按钮更晚出现”的 scrcpy 全屏窗口
    fs = tk.Toplevel(root); fs.title("ABC123"); fs.geometry("1280x900+0+0"); fs.update()
    state["fs"] = fs
def top_is_button(tag):
    order = root.tk.call("wm", "stackorder", ".")      # 由低到高
    names = [str(x) for x in order]
    btn = str(g._exit_btn_win) if getattr(g, "_exit_btn_win", None) else None
    fs = str(state["fs"])
    print(tag, "按钮在全屏窗口之上:", names.index(btn) > names.index(fs) if btn in names and fs in names else "未知", flush=True)
root.after(2600, make_late_fullscreen)     # 按钮约 2.0s 出现，全屏窗口 2.6s 才出现
root.after(2800, lambda: top_is_button("刚出现时"))
root.after(4500, lambda: top_is_button("2秒后  "))
def finish():
    if g.scrcpy_process: g.scrcpy_process.terminate()
    root.destroy()
root.after(5000, finish)
root.mainloop()
