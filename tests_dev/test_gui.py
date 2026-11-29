import os, sys, tempfile
home = tempfile.mkdtemp(); os.environ["HOME"] = home
sys.path.insert(0, "/home/claude/Artocarpus-7.1")
import tkinter as tk
import scrcpy_gui as m

# 假的 scrcpy 可执行文件，让路径检查通过
fake = os.path.join(home, "scrcpy"); open(fake, "w").write("#!/bin/sh\n"); os.chmod(fake, 0o755)

root = tk.Tk()
g = m.ScrcpyGUI(root, initial_theme="default", initial_lang="zh")
captured = {}
g._run_scrcpy_thread = lambda cmd, serial, is_multi=False: captured.setdefault("cmds", []).append(cmd)

g.entry_scrcpy_path.delete(0, tk.END); g.entry_scrcpy_path.insert(0, fake)
g.combo_devices['values'] = ["TEST123"]; g.combo_devices_var.set("TEST123")

def run(label):
    g.scrcpy_process = None
    g.connect_selected_device()
    print(label, "->", " ".join(captured["cmds"][-1][1:]))

print("encoder options:", g.encoder_options)
run("默认 (fps 30, 720)")

g.video_encoder_var.set("H.265 (HEVC)"); run("选 H.265")
g.video_encoder_var.set("c2.android.avc.encoder"); run("选具体编码器")
g.video_encoder_var.set(g.encoder_options[0])
g.fps_var.set(45); g.update_fps_label_display(45); print("fps 标签:", g.lbl_fps_value.cget("text")); run("fps=45")
g.var_limit_fps.set(False); g.toggle_fps_controls_state(); run("取消帧率限制")
print("滑块状态:", g.scale_fps.cget("state") if hasattr(g.scale_fps,'cget') else '?')

# 设置保存/读取往返
g.var_limit_fps.set(True); g.fps_var.set(24); g.scale_bitrate_var.set(8); g.resolution_scale_var.set(960)
g.var_turn_off_screen.set(True); g.video_encoder_var.set("H.265 (HEVC)")
g.save_settings()
g.var_limit_fps.set(False); g.fps_var.set(60); g.scale_bitrate_var.set(1); g.resolution_scale_var.set(480)
g.var_turn_off_screen.set(False); g.video_encoder_var.set(g.encoder_options[0])
g.load_settings()
print("读取后: fps=%s limit=%s bitrate=%s res=%s 关屏=%s 编码器=%s" % (g.fps_var.get(), g.var_limit_fps.get(), int(g.scale_bitrate_var.get()), g.resolution_scale_var.get(), g.var_turn_off_screen.get(), g.video_encoder_var.get()))

# 切换英文，确认文字更新不报错
g.language_var.set("英文 (English)"); g.change_language()
print("英文 fps 文字:", g.chk_limit_fps.cget("text"), "| 编码器默认项:", g.encoder_options[0])
g.language_var.set("中文 (Chinese)"); g.change_language()

# 录制开关
g.var_enable_recording.set(True); g.toggle_recording_controls_state()
g.entry_record_path_var.set("/tmp/test.mp4"); g.video_encoder_var.set(g.encoder_options[0]); run("录制 + 默认")

g.var_enable_recording.set(False); g.toggle_recording_controls_state()
g.notebook.select(g.tab1_frame); root.update(); root.update_idletasks()
print("窗口大小:", root.winfo_width(), "x", root.winfo_height(), "| 请求:", root.winfo_reqwidth(), "x", root.winfo_reqheight())
try:
    from PIL import ImageGrab
    img = ImageGrab.grab(xdisplay=os.environ.get("DISPLAY"))
    img.save("/home/claude/shot_after.png"); print("截图已保存")
except Exception as e:
    print("截图失败:", e)
root.destroy()
