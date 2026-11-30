import os, sys, tempfile, time
home = tempfile.mkdtemp(); os.environ["HOME"] = home
sys.path.insert(0, sys.argv[1])
import tkinter as tk
import scrcpy_gui as m

launch_log = os.path.join(home, "launches.txt")
fake = os.path.join(home, "fake_scrcpy.sh")
# 诱饵：每次启动记一行；被 TERM 结束时输出含 "audio" 的内容并以非 0 退出（最容易触发“自动重试”）
open(fake, "w").write(f"""#!/bin/bash
echo "$@" >> {launch_log}
echo "INFO: Using audio encoder" >&2
sleep 60 &
SP=$!
trap 'kill $SP 2>/dev/null; echo "INFO: audio encoder closed" >&2; exit 1' TERM
wait $SP
""")
os.chmod(fake, 0o755)

root = tk.Tk(); g = m.ScrcpyGUI(root, initial_theme="default", initial_lang="zh")
def alive(sr):
    p = g.multi_scrcpy_processes.get(sr); return bool(p and p.poll() is None)
def btn(sr):
    w = g._multi_exit_btn_wins.get(sr); return bool(w and w.winfo_exists())
def launches(): return len(open(launch_log).read().split("\n")) - 1 if os.path.exists(launch_log) else 0

g._run_scrcpy_thread([fake, "--serial=DEV_A"], "DEV_A", is_multi=True)
g._run_scrcpy_thread([fake, "--serial=DEV_B"], "DEV_B", is_multi=True)

def s1():
    g._show_multi_fullscreen_exit_button("DEV_A", "DEV_A", 0)
    g._show_multi_fullscreen_exit_button("DEV_B", "DEV_B", 1)
    print("点击前: A存活=%s B存活=%s A按钮=%s B按钮=%s 启动次数=%d" % (alive("DEV_A"), alive("DEV_B"), btn("DEV_A"), btn("DEV_B"), launches()), flush=True)
    g._exit_multi_fullscreen("DEV_A", "DEV_A")       # == 点击 A 的 ✕
def s2():
    print("点A的✕后: A存活=%s B存活=%s A按钮=%s B按钮=%s 启动次数=%d" % (alive("DEV_A"), alive("DEV_B"), btn("DEV_A"), btn("DEV_B"), launches()), flush=True)
    g._exit_multi_fullscreen("DEV_B", "DEV_B")       # == 点击 B 的 ✕
def s3():
    print("点B的✕后: A存活=%s B存活=%s A按钮=%s B按钮=%s 启动次数=%d (应仍为2，无自动重试)" % (alive("DEV_A"), alive("DEV_B"), btn("DEV_A"), btn("DEV_B"), launches()), flush=True)
    log = g.txt_status.get("1.0", "end")
    print("日志含“已被用户关闭”:", log.count("已被用户关闭"), "次 | 含“自动加上 --no-audio 重试”:", log.count("--no-audio 重试"), "次", flush=True)
    root.destroy()
root.after(1500, s1); root.after(3500, s2); root.after(5500, s3)
root.mainloop()
