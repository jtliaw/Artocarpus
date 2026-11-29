import os, sys, tempfile, time
pkg = sys.argv[1]
home = tempfile.mkdtemp(); os.environ["HOME"] = home
sys.path.insert(0, pkg)
import tkinter as tk
import scrcpy_gui as m
fake = os.path.join(home, "scrcpy")
open(fake, "w").write("#!/bin/sh\nsleep 3\n"); os.chmod(fake, 0o755)
root = tk.Tk()
g = m.ScrcpyGUI(root, initial_theme="default", initial_lang="zh")
g.entry_scrcpy_path.delete(0, tk.END); g.entry_scrcpy_path.insert(0, fake)
g.combo_devices['values'] = ["ABC123"]; g.combo_devices_var.set("ABC123")
g.var_fullscreen.set(True); g._on_fullscreen_toggled()
g.connect_selected_device()
def report(tag):
    w = getattr(g, "_exit_btn_win", None)
    print(tag, "按钮窗口存在:", bool(w and w.winfo_exists()), "| scrcpy 运行中:", bool(g.scrcpy_process and g.scrcpy_process.poll() is None), flush=True)
root.after(2800, lambda: report("scrcpy运行中(2.8s)"))
root.after(9000, lambda: report("scrcpy结束后(9s)"))
def finish():
    if g.scrcpy_process: g.scrcpy_process.terminate()
    root.destroy()
root.after(9500, finish)
root.mainloop()
