import os, sys, tempfile, subprocess, time
home = tempfile.mkdtemp(); os.environ["HOME"] = home
sys.path.insert(0, "/home/claude/Artocarpus-7.1")
import tkinter as tk
import scrcpy_gui as m
root = tk.Tk(); g = m.ScrcpyGUI(root, initial_theme="default", initial_lang="zh")
g.last_connected_serial = "ABC123"
g.scrcpy_process = subprocess.Popen(["sleep", "60"])
def btn(): w = getattr(g, "_exit_btn_win", None); return bool(w and w.winfo_exists())
def s1():
    g._show_fullscreen_exit_button(); print("点击前: 按钮=%s scrcpy存活=%s" % (btn(), g.scrcpy_process.poll() is None), flush=True)
    g._exit_fullscreen()
def s2():
    print("点击后: 按钮=%s scrcpy存活=%s" % (btn(), g.scrcpy_process.poll() is None), flush=True)
    # 情况2：scrcpy 已经自己结束了，再点 ✕ 不应报错，也不能误杀别的进程/本程序
    g.scrcpy_process = subprocess.Popen(["true"]); time.sleep(0.3)
    g._show_fullscreen_exit_button(); g._exit_fullscreen()
    print("已结束时再点: 程序仍正常, 按钮=%s" % btn(), flush=True)
    root.destroy()
root.after(1200, s1); root.after(2500, s2); root.mainloop()
