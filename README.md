# 桌面闪念便签与每日任务 (Desktop Sticky Notes)

一个轻量、低占用的 Windows 桌面悬浮便签，帮你 **3 秒记下脑海里闪现的灵感**，同时清晰管理 **每日重复任务与待办事项**。

## 📥 下载使用（普通用户）

前往右侧 **[Releases 页面](https://github.com/passion-daohe/desktop-sticky-notes/releases)** 下载最新版本：

- **推荐下载安装版**：`DesktopStickyNotes_Setup_vX.Y.Z.exe`
  - 无需管理员权限，一路下一步即可安装，支持覆盖安装自动保留原有便签与任务数据。
- **绿色便携版**：`DesktopStickyNotes_Portable_vX.Y.Z_win64.zip`
  - 解压后双击 `DesktopStickyNotes.exe` 直接运行，数据保存在程序同目录。

> 提示：由于个人项目未购买商业代码签名证书，Windows 首次运行可能会弹出“Windows 已保护你的电脑”，点击 **「更多信息 → 仍要运行」** 即可。

---

## ✨ 核心功能

- **全局快捷键随时呼出 / 隐藏**：默认 `Ctrl + Alt + N`（可在 `⚙ → ⌨️ 呼出快捷键` 一键切换为 `Alt + N`、`Alt + S`、`Ctrl + Alt + Q` 等），随时弹出并自动聚焦输入框，打字按 `Enter` 即存（`Shift + Enter` 换行）。
- **每日重复任务自动重置**：支持「🔁 每日重复」与「📌 单次任务」两种类型，跨天后每日任务自动重置并记录打卡次数，未完成的单次任务自动保留。
- **灵感一键转任务**：点击闪念卡片「转任务」即可变为待办，也可输入 `#todo 内容` 或 `#daily 内容` 快速建任务；双击任意卡片即可打开同风格编辑窗。
- **4 套主题 & 低占用运行**：内置「暖纸便签 / 暗夜磨砂 / 薄荷清新 / 淡紫微光」四套主题，支持置顶、透明度、折叠收起、开机自启、Markdown 导出及 **内置 GitHub 新版本检查**，待机 CPU 占用接近 0%。

---

## 🛠️ 本地开发与发布新版

### 本地运行
```bash
pip install -r requirements.txt
python main.py
```

### 发布新版本（GitHub Actions 自动打包）
1. 修改 `version.py` 中的 `APP_VERSION`（例如改为 `"1.1.0"`）；
2. 提交代码并推送版本标签：
   ```bash
   git add .
   git commit -m "feat: 新功能说明"
   git push
   git tag v1.1.0
   git push origin v1.1.0
   ```
3. GitHub Actions 会自动在云端构建 Windows 安装包和绿色便携包，并发布到 Releases 页面；其他用户的软件会自动收到新版本更新提示。
