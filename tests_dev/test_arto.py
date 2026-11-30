import os, sys, json, tempfile
home = tempfile.mkdtemp(); os.environ["HOME"] = home
sys.path.insert(0, "/home/claude/Artocarpus-7.1")
import tkinter as tk
import scrcpy_gui as m
from ttkthemes import ThemedTk
SF = os.path.join(home, ".scrcpy_gui_v4.json")

root = ThemedTk(theme=None)
g = m.ScrcpyGUI(root, initial_theme=m.ART_THEME, initial_lang="zh")
print("启动主题:", g._current_theme, "| 下拉框显示:", g.theme_var.get(), "| 日志框底色:", g.txt_status.cget("background"))
labels = list(g.combo_theme["values"]); print("下拉框选项:", labels[:5], "共", len(labels), "个")
bad = []
for lab in labels:                      # 每个选项都选一遍
    g.theme_var.set(lab); g.change_theme(); root.update()
    if g._current_theme != g._label_to_theme(lab): bad.append(lab)
print("逐个选择失败的:", bad or "无")
g.theme_var.set(g._theme_to_label(m.ART_THEME)); g.change_theme(); root.update()
print("切回自制主题后: 主题=%s 日志框底色=%s 根窗口底色=%s" % (g._current_theme, g.txt_status.cget("background"), root.cget("background")))
g.save_settings(); d = json.load(open(SF))
print("保存的是内部名称:", d["selected_theme"], "| 风格版本:", d["ui_style_version"])
# 重新启动一次，应该恢复同一个主题
g.theme_var.set(g._theme_to_label("arc")); g.change_theme(); g.save_settings()
print("选 arc 保存后重新读取 ->", m.resolve_saved_theme(json.load(open(SF))))
root.destroy()

print("== 两个外部库都没装（普通 tk.Tk 根窗口）==")
m.TTKTHEMES_AVAILABLE = False; m.SVTTK_AVAILABLE = False
root = tk.Tk(); g = m.ScrcpyGUI(root, initial_theme=m.ART_THEME, initial_lang="zh"); root.update()
print("主题:", g._current_theme, "| 可选:", g.available_themes, "| 日志框底色:", g.txt_status.cget("background"))
root.destroy(); print("完成")
