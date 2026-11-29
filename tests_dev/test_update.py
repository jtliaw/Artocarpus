import os, sys, io, json, tarfile, tempfile, time, stat
home = tempfile.mkdtemp(); os.environ["HOME"] = home
sys.path.insert(0, "/home/claude/Artocarpus-7.1")
import tkinter as tk
import urllib.request
import scrcpy_gui as m

# ---- 假的“官方新版”压缩包：scrcpy-linux-x86_64-v9.9.9/{scrcpy,adb,scrcpy-server} 内容为 NEW ----
def make_tar():
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name, mode in [("scrcpy", 0o755), ("adb", 0o755), ("scrcpy-server", 0o644)]:
            data = f"NEW-{name}".encode()
            ti = tarfile.TarInfo(f"scrcpy-linux-x86_64-v9.9.9/{name}"); ti.size = len(data); ti.mode = mode
            tar.addfile(ti, io.BytesIO(data))
    return buf.getvalue()
TAR = make_tar()
API = json.dumps({"tag_name": "v9.9.9", "assets": [{"name": "scrcpy-linux-x86_64-v9.9.9.tar.gz", "size": len(TAR), "browser_download_url": "https://example.invalid/x.tar.gz"}]}).encode()

class Resp:
    def __init__(self, data): self.b = io.BytesIO(data)
    def read(self, n=-1): return self.b.read(n)
    def __enter__(self): return self
    def __exit__(self, *a): return False
net_fail = {"on": False}
def fake_urlopen(req, timeout=None):
    if net_fail["on"]: raise OSError("模拟网络断开")
    url = req.full_url if hasattr(req, "full_url") else req
    return Resp(API if "api.github.com" in url else TAR)
urllib.request.urlopen = fake_urlopen

root = tk.Tk(); g = m.ScrcpyGUI(root, initial_theme="default", initial_lang="zh")
base = tempfile.mkdtemp(); scr = os.path.join(base, "scrcpy"); os.makedirs(scr)
def reset_old():
    for n, mode in [("scrcpy", 0o755), ("adb", 0o755), ("scrcpy-server", 0o644)]:
        open(os.path.join(scr, n), "w").write(f"OLD-{n}"); os.chmod(os.path.join(scr, n), mode)
    open(os.path.join(scr, "LICENSE"), "w").write("keep-me")      # 不在压缩包里的文件，不应被动
g._get_scrcpy_install_dir = lambda: scr
g.lbl_current_version.config(text="5.0.1")
g.scrcpy_process = None

def rd(n): return open(os.path.join(scr, n)).read()
def backups():
    r = os.path.join(base, "scrcpy_backup")
    return sorted(os.listdir(r)) if os.path.isdir(r) else []
def logtext(): return g.txt_status.get("1.0", "end")

steps = []
def run_update(label, setup=None, check=None):
    steps.append((label, setup, check))
def exec_step(i):
    if i >= len(steps): root.destroy(); return
    label, setup, check = steps[i]
    reset_old()
    if setup: setup()
    g.lbl_update_status.config(text="")
    g.do_scrcpy_update()
    t0 = time.time()
    def wait():
        txt = g.lbl_update_status.cget("text")
        if ("完成" in txt or "失败" in txt) or time.time() - t0 > 10:
            print(f"\n[{label}] 状态: {txt}", flush=True)
            check(); exec_step(i + 1)
        else:
            root.after(150, wait)
    root.after(150, wait)

# 场景1：正常更新
def c1():
    print("  新文件内容:", rd("scrcpy"), rd("adb"), rd("scrcpy-server"), "| LICENSE:", rd("LICENSE"))
    b = backups(); print("  备份目录:", b)
    d = os.path.join(base, "scrcpy_backup", b[-1])
    print("  备份里的旧内容:", open(os.path.join(d, "scrcpy")).read(), open(os.path.join(d, "scrcpy-server")).read(),
          "| 备份中 scrcpy 可执行位:", bool(os.stat(os.path.join(d, "scrcpy")).st_mode & stat.S_IXUSR),
          "| 备份里没有LICENSE:", not os.path.exists(os.path.join(d, "LICENSE")))
    print("  新 scrcpy 可执行位:", bool(os.stat(os.path.join(scr, "scrcpy")).st_mode & stat.S_IXUSR))
    print("  日志含备份提示:", "已备份旧版本" in logtext(), "| 含恢复说明:", "复制回 scrcpy 文件夹" in logtext())
run_update("1 正常更新", None, c1)

# 场景2：只保留最近 3 份
def s2():
    r = os.path.join(base, "scrcpy_backup")
    for ts in ["20200101-000001", "20200101-000002", "20200101-000003", "20200101-000004"]:
        os.makedirs(os.path.join(r, f"scrcpy-1.0-{ts}"), exist_ok=True)
    os.makedirs(os.path.join(r, "我自己放的文件夹"), exist_ok=True)
def c2():
    b = backups(); print("  备份目录:", b)
    print("  共保留(程序创建的):", len([x for x in b if x.startswith("scrcpy-")]), "份 | 手动放的文件夹还在:", "我自己放的文件夹" in b)
run_update("2 备份只保留最近3份", s2, c2)

# 场景3：解压中途失败 → 自动还原
orig_extract = tarfile.TarFile.extract
def s3():
    shutil_rm()
    cnt = {"n": 0}
    def bad(self, member, path="", **kw):
        cnt["n"] += 1
        if cnt["n"] == 2: raise OSError("模拟磁盘写入失败")
        return orig_extract(self, member, path, **kw)
    tarfile.TarFile.extract = bad
def shutil_rm():
    import shutil; shutil.rmtree(os.path.join(base, "scrcpy_backup"), ignore_errors=True)
def c3():
    tarfile.TarFile.extract = orig_extract
    print("  还原后内容:", rd("scrcpy"), rd("adb"), rd("scrcpy-server"), "| LICENSE:", rd("LICENSE"))
    print("  日志含自动还原:", "已自动还原旧版本" in logtext())
run_update("3 解压中途失败", s3, c3)

# 场景4：网络失败 → 旧版不动、不产生备份
def s4():
    shutil_rm(); net_fail["on"] = True
def c4():
    net_fail["on"] = False
    print("  旧文件内容:", rd("scrcpy"), rd("adb"), "| 备份目录:", backups())
run_update("4 网络失败", s4, c4)

root.after(300, lambda: exec_step(0))
root.mainloop()
