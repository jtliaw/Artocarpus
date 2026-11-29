import os, sys, json, tempfile
home = tempfile.mkdtemp(); os.environ["HOME"] = home
sys.path.insert(0, "/home/claude/Artocarpus-7.1")
import tkinter as tk
import scrcpy_gui as m
from ttkthemes import ThemedTk
SF = os.path.join(home, ".scrcpy_gui_v4.json")

def gui(root_kind="themed", theme=None):
    root = ThemedTk(theme=None) if root_kind == "themed" else tk.Tk()
    return root, m.ScrcpyGUI(root, initial_theme=theme or m.DEFAULT_THEME, initial_lang="zh")

print("== A 来回切换主题 ==")
root, g = gui()
print(" 可选主题:", g.available_themes[:4], "...")
for name in ["sun-valley-dark", "arc", "sun-valley-light", "breeze", "sun-valley-dark", "yaru", "sun-valley-light"]:
    ok = g._apply_theme(name); root.update()
    st = g.txt_status.cget("background")
    print(f" 切到 {name:18s} 成功={ok}  日志框底色={st}")
root.destroy()

print("== B 旧设置迁移 ==")
json.dump({"selected_theme": "arc", "language": "zh"}, open(SF, "w"))
print(" 旧设置(arc,无风格版本) ->", m.resolve_saved_theme({"selected_theme": "arc"}))
print(" 新设置(arc,版本2)      ->", m.resolve_saved_theme({"selected_theme": "arc", "ui_style_version": 2}))
print(" 新设置(暗色,版本2)     ->", m.resolve_saved_theme({"selected_theme": "sun-valley-dark", "ui_style_version": 2}))
root, g = gui(theme=m.resolve_saved_theme({"selected_theme": "arc"})); g.load_settings()
print(" 加载旧设置后下拉框显示:", g.theme_var.get())
g.theme_var.set("现代 暗色 (Dark)"); g.change_theme(); g.save_settings()
saved = json.load(open(SF)); print(" 保存后:", saved["selected_theme"], "| 风格版本:", saved["ui_style_version"])
root.destroy()

print("== C 没装 sv-ttk 的电脑 ==")
m.SVTTK_AVAILABLE = False; m.DEFAULT_THEME = "arc"
print(" 旧设置若记着暗色主题 ->", m.resolve_saved_theme({"selected_theme": "sun-valley-dark", "ui_style_version": 2}))
root, g = gui(theme="arc"); print(" 可选主题:", g.available_themes[:3], "| 下拉框:", g.theme_var.get()); root.destroy()

print("== D 两个库都没装（普通 tk 根窗口）==")
m.TTKTHEMES_AVAILABLE = False
root, g = gui("plain", "arc"); print(" 可选主题:", g.available_themes, "| 切换返回:", g._apply_theme("arc")); root.update(); root.destroy()
print("全部完成")
