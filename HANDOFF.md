# Artocarpus 7.1 交接说明（新对话请先读这个文件）

用户：简体中文；笔记本 ThinkPad T410 (1280x800)，Linux Mint Xfce；手机 vivo Y1（2GB，跑 PSP/PS1 模拟器）。
偏好：分阶段做（token 紧张），**先做第一页**，改界面前先给截图预览；**项目文件里绝不能出现任何动画工作室/导演的名字（用户明确要求）**。
注意：对话很长时上下文会被截断，开工前先 `grep` 看文件现状，不要凭记忆重做。

## 一、已完成并测试通过（scrcpy_gui.py / Install_Artocarpus.sh）
1. 帧率上限滑块（`--max-fps`，默认 30），H.265 并入“视频编码器”下拉框。
2. 设置保存：帧率、码率、分辨率、关闭屏幕（“保存所有设置”按钮）。
3. 全屏 ✕ 按钮：单设备页和多设备页都是“直接结束 scrcpy”；按钮每 0.5 秒重新置顶；
   用户主动关闭会打 `_user_stopped` 标记，不会触发“音频失败自动重试”。
4. scrcpy 更新：先备份将被覆盖的文件到 `scrcpy_backup/`（留 3 份），解压失败自动还原。
5. 安装脚本：scrcpy 来源顺序＝本地（`--scrcpy 路径` / 脚本旁的 scrcpy.zip）→ 项目 Release v7.1 的
   scrcpy.zip（SHA-256 校验，Linux x86-64，scrcpy 5.0.1）→ 官方最新版；全部失败不中断安装；curl 加了 -f。
6. 版本号 v7.1；README / THIRD_PARTY_LICENSES 已更新。
7. 自制暗色主题 `artocarpus-dark`（默认，叶子绿主色，圆形复选框/滑块，不依赖外部库）；旧主题仍可选；
   sv-ttk 只是可选；`UI_STYLE_VERSION=3` 旧设置首次迁移一次。窗口 820x730。
回归测试脚本在 `tests_dev/`（路径写死 /home/claude/Artocarpus-7.1，用 `xvfb-run -a python3 xxx.py` 运行）。

## 二、进行中：羊皮纸 + 木框主题 `artocarpus-parchment`（**尚未接入 scrcpy_gui.py**）
已经有：`parchment_skin.py`（模块）、`assets/paper_frame.png|json`（992x741 的窗口图，已抹掉原图烤死的标题和选项卡，
含最小化/置顶/关闭三个小按钮的坐标、标题位置、羊皮纸内容区 inner=(61,66,936,700)）、`assets/tab_*.png`、
`assets/fonts/ArtocarpusKai-Regular.ttf`（霞鹜文楷的裁剪改名版，OFL，必须保留 OFL.txt 和 NOTICE.txt）、
`tools/make_paper_frame.py`、`tools/make_tab_images.py`。
**接入清单（第 1 步已做，第 2 步也已做（`_PAL`、`install_artocarpus_theme(style,name,palette,post)`、`_install_theme_impl`、图片累加、配色加 `track`）；第 3 步也已做（`_apply_theme` 羊皮纸分支、`_apply_art_font(parch=True)` 楷体且字号+1、`_native_palette`、状态日志字体、按钮粗体）；第 4 步也已做（`_setup_parchment_layout`、`_paper_close`、`_pack_in`、标题同步、`__main__` 调用；顺带修了 parchment_skin 的 `canvas.lower` bug 和去标题栏要设在 wrapper 窗口上的问题）；第 7 步（压缩版面）也已做：`_compact_for_paper`（状态日志 3 行、间距收紧、`_tighten_grid`）、`_layout_paper_notice`（提示条并到选项卡行右侧；英文选项卡太长时改放第 1 页按钮行下方，只在第 1 页显示）；6 个页面实测都放得下、状态栏可见；第 5、6 步也已做（进出羊皮纸弹“需要重启”提示并保存设置；`__main__` 先 `setup_fonts()`，ART/PARCH/SV 主题名传 None 给 ThemedTk，arc 等旧主题现在能切换）；第 8 步也已做（安装脚本本地/远程两条分支都补了 skylark_ai.py、parchment_skin.py、assets/，远程下载不全时自动跳过羊皮纸主题；build-windows.yml 加 add-data/hidden-import；**appimage.yml 之前也漏了 skylark_ai.py，一并补上**）；**8 个步骤全部完成，只剩在真实桌面（Windows/Linux）上实机验证**）：**
1. ✅【已完成】scrcpy_gui.py 顶部：`import parchment_skin as PS`（try/except）→ `PARCH_AVAILABLE`、`PARCH_THEME="artocarpus-parchment"`，
   加进 `THEME_LABELS`、`self.available_themes`（约 659 行后）、`resolve_saved_theme`。
2. ✅【已完成】把 `P = ART_PALETTE`（5 处，约 85/95/104/111/140 行）改成 `_PAL[0] or ART_PALETTE`，定义 `_PAL=[None]`；
   `install_artocarpus_theme(style)` 改成可传 `(style, name, palette, post)`（包一层，内部实现改名 `_install_theme_impl`）；
   `_install_art_images` 里 `m._art_images` 要累加而不是覆盖。
3. ✅【已完成】`_apply_theme` 加羊皮纸分支（`install_artocarpus_theme(style, PARCH_THEME, PS.PALETTE, post=lambda st: PS.install_tabs(...))`）；
   `_apply_art_font(parch=True)` 优先用 "Artocarpus Kai"，字号 +1；`_native_palette` 加羊皮纸配色；
   状态日志的 `font=("Arial", 9)` 改 `"TkTextFont"`。
4. ✅【已完成】新增 `_setup_parchment_layout()`：建 `PS.PaperFrame`、`PS.set_decorations(root, False)`、`resizable(False, False)`、
   居中；把 `lbl_notice / notebook / status_frame_container` 用 `pack_info()` + `pack(in_=inner)` + `lift()` 搬进 inner。
   `_paper_close()` 调用 `WM_DELETE_WINDOW` 的处理函数。语言切换时（约 1787 行 `master.title(...)`）同步 `self._paper.set_title(...)`。
5. ✅【已完成】`change_theme`：进出羊皮纸主题要**重启才生效**（保存设置 + 弹提示），其它主题仍即时切换。
6. ✅【已完成】`__main__`（文件末尾）：创建根窗口前 `PS.setup_fonts()`；**修 bug**：`ThemedTk(theme=...)` 遇到 ART/PARCH 主题名会报错并退回
   普通 tk.Tk（导致 arc 等旧主题切不过去），条件要改成“saved_theme 在 SV_THEMES 或 ART/PARCH 时传 None”；
   建好 GUI 后若当前主题是羊皮纸就调用 `_setup_parchment_layout()`。
7. ✅【已完成】**版面要压缩**：inner 只有 875x634，而第一页原本要约 731 高 → 状态日志 6 行改 3 行、提示条（notice）想办法并入、减小间距；
   先量 `inner` 里各块的 `winfo_reqheight()` 再调。
8. ✅【已完成】安装脚本 `install_app_files` 要多复制 `parchment_skin.py`、`assets/`（**另外发现它也没复制 `skylark_ai.py`，翻译功能装完可能缺文件，顺手补上**）；
   Windows 打包（.github/workflows/build-windows.yml）加 `--add-data "assets;assets"`、`parchment_skin.py;.`、`--hidden-import parchment_skin`。
9. THIRD_PARTY_LICENSES 加字体条目（LXGW WenKai / Klee One，SIL OFL 1.1，改名 Artocarpus Kai）；README 说明。
10. 截图预览（用 Xvfb + openbox 测无边框、拖动、三个按钮），再跑 tests_dev 全部回归，打包给用户。
限制：无边框只在 Linux(X11) 实现（`_MOTIF_WM_HINTS`），Windows/macOS 保留系统标题栏；控件不能透明，羊皮纸内部是平色。

## 三、没做
其它五页只是套用主题，没有逐页检查排版；Windows 无边框；用户说过“不需要改”的项（pkill 误杀、更新解压校验）不要再提。


## 补充（实机反馈后）：去掉木框外圈的白边
- 原因：`assets/paper_frame.png` 的外圈是不透明的白色。已把它抠成 RGBA（外圈 alpha=0，抗锯齿浅色边也一并吃掉），
  并生成 `assets/paper_frame_mask.bin`（XBM 位图，992x741，1=保留）。
- `parchment_skin.apply_window_shape(root, meta)`：Linux 用 X11 Shape 扩展（libXext）按轮廓裁窗口；Windows 用
  `-transparentcolor`（`KEY_COLOR`，画布底色也用它）；失败就什么都不做（外圈显示为画布底色）。在 `_setup_parchment_layout` 里调用。
- Windows 的 `-transparentcolor` **没有实机验证**。原始带白底的图备份不在包里（需要的话在 /tmp 重新生成）。
- 安装脚本的素材清单已加上 `paper_frame_mask.bin`。
