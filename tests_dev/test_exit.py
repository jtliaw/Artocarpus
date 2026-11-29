import os, sys, tempfile, subprocess
pkg, mode = sys.argv[1], sys.argv[2]      # mode: works | ignores
home = tempfile.mkdtemp(); os.environ["HOME"] = home
sys.path.insert(0, pkg)
import tkinter as tk
import scrcpy_gui as m

root = tk.Tk()
g = m.ScrcpyGUI(root, initial_theme="default", initial_lang="zh")
g.last_connected_serial = "ABC123"
g.scrcpy_process = subprocess.Popen(["sleep", "40"])

# 假的 scrcpy 全屏窗口：标题 = 设备序列号，Alt+F 切换全屏（mode=ignores 时不响应 Alt+F）
fake = tk.Toplevel(root); fake.title("ABC123"); fake.geometry("800x600+50+50")
def toggle(e=None):
    fake.attributes("-fullscreen", not fake.attributes("-fullscreen"))
if mode == "works":
    fake.bind("<Alt-f>", toggle); fake.bind("<Alt-F>", toggle)
fake.attributes("-fullscreen", True)

def fs_state():
    wid = subprocess.run(["xdotool", "search", "--name", "^ABC123$"], capture_output=True, text=True).stdout.split()[-1]
    out = subprocess.run(["xprop", "-id", wid, "_NET_WM_STATE"], capture_output=True, text=True).stdout
    return "_NET_WM_STATE_FULLSCREEN" in out
def btn_exists():
    w = getattr(g, "_exit_btn_win", None); return bool(w and w.winfo_exists())
def proc_alive(): return g.scrcpy_process.poll() is None

def step0():
    g._show_fullscreen_exit_button()
    root.focus_force(); root.update()          # 模拟：焦点在 Artocarpus 主窗口（会导致原版把 Alt+F 发错窗口）
    print("起始: scrcpy窗口全屏=%s 按钮存在=%s" % (fs_state(), btn_exists()), flush=True)
    g._exit_fullscreen()                       # == 点击 ✕
root.after(1500, step0)
def step1():
    print("点击1次后: scrcpy窗口全屏=%s 按钮存在=%s scrcpy进程存活=%s" % (fs_state(), btn_exists(), proc_alive()), flush=True)
    if mode == "ignores":
        g._exit_fullscreen()
root.after(5000, step1)
def step2():
    if mode == "ignores":
        print("点击2次后: 按钮存在=%s scrcpy进程存活=%s" % (btn_exists(), proc_alive()), flush=True)
    if proc_alive(): g.scrcpy_process.terminate()
    root.destroy()
root.after(9500, step2)
root.mainloop()
