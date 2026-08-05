# 桌宠 DesktopPet

透明置顶的桌面宠物：显示角色动画，单击弹台词，可拖拽，会自动犯困。喂它吃东西心情会变好，整点报时，还会提醒你喝水。

## 功能

- 6 套动画循环：待机、眨眼、卖萌、犯困、拖动、提醒
- 单击/双击弹随机台词（台词存在 `config.json` 里，可以自己改）
- 右键菜单：喂食、说句话、吐舌头、戳一下、放大缩小、退出
- 喂食涨心情和好感度，数据存本地，重启不丢
- 整点报时、45-60 分钟提醒喝水（右键可开关）
- 拖动它，松手它会自己弹回去
- 窗口位置自动记忆

## 给使用者（无需任何环境）

### 第一步：下载成品

桌宠的成品是自动打包好的，在 GitHub 的 **Actions 页面**里下载：

1. 打开仓库页面 https://github.com/kuohii/DesktopPet
2. 点击页面顶部的 **Actions** 标签页
3. 在列表里找最新的 **Build DesktopPet** 那条（状态是绿色勾 ✅）
4. 点进这条，往下拉到页面底部，会看到 **Artifacts** 区域
5. 点你系统对应的文件下载：
   - Windows 点 `DesktopPet-Windows.zip`
   - macOS 点 `DesktopPet-macOS.zip`

### 第二步：解压运行

| 平台 | 解压后运行 |
|------|-----------|
| Windows | 解压得到 `DesktopPet/` 文件夹，双击里面的 `DesktopPet.exe` |
| macOS | 解压得到 `DesktopPet.app`，双击运行 |

- 免安装、免 Python，解压即用
- **请保持整个文件夹完整**（程序依赖同目录的 `_internal` 文件夹，缺了会启动失败）
- 数据（配置/素材）存在用户目录，和程序文件夹分开：
  - Windows: `%LOCALAPPDATA%\DesktopPet\`
  - macOS: `~/Library/Application Support/DesktopPet/`
- 退出：右键桌宠 → 退出（macOS 也可 Cmd+Q）

### macOS 首次打开提示"无法验证开发者"

未公证的应用首次打开会有安全提示。处理：
1. 右键点击 `DesktopPet.app` → 打开 → 在弹窗中点"打开"
2. 之后即可正常双击打开

## 给开发者（改代码/素材后重新打包）

### 本地打包（Windows）

```bash
pip install PySide6 pyinstaller
python -m PyInstaller pet.spec --noconfirm
# 产物: dist/DesktopPet/（整个文件夹，含 DesktopPet.exe + _internal）
# 分发时压缩整个文件夹成 zip
```

### 自动打包（Windows + macOS 双平台，无需 Mac）

只要把代码推到 GitHub（push 或打 v 开头的 tag），**Actions 会自动跑一遍打包**，每次 push 都会生成最新的 Windows 和 macOS 成品，下载位置同上文「给使用者」的第一步。

也可以手动触发一次：
1. 仓库页面 → **Actions** → 左侧 **Build DesktopPet**
2. 点右上角 **Run workflow** → 选分支 → 绿色 **Run workflow** 按钮
3. 等 1-2 分钟跑完（状态变绿勾 ✅），往下拉到底部 **Artifacts** 下载

下载后的文件对应：
- `DesktopPet-Windows.zip` → 内含 `DesktopPet.exe`（Windows）
- `DesktopPet-macOS.zip` → 内含 `DesktopPet.app`（macOS）

### 修改台词 / 素材

1. 改 `config.json` 的 `lines`，或替换 `assets/` 下文件
2. 重新打包（见上）

## 素材要求

- 帧序列：`assets/<state>/frame_000.png` 透明 PNG，从 000 开始连续编号
- 支持状态：`idle`（待机循环）、`wink`（眨眼）、`native`（卖萌）、`sleep`（犯困）、`drag`（拖拽）、`notice`（提醒）
- 用 AI 工具（豆包/可灵）生成视频后，用 `tools/process_assets.py` 转帧：
  ```bash
  python tools/process_assets.py 视频.mp4 idle --mode green
  python tools/process_assets.py 视频.mp4 wink --mode rembg
  ```
  - `--mode green`：绿幕视频直接抠色（最快）
  - `--mode rembg`：AI 抠图，动漫风格建议加 `--model isnet-anime`
- 素材要求：纯色/绿幕背景、人物居中留白、时长 2-4 秒、动作循环（首尾帧一致）

## 配置项（config.json）

| 项 | 说明 |
|----|------|
| `lines` | 单击/双击时的随机台词，改成你喜欢的话 |
| `fps` | 动画帧率 |
| `scale` | 显示缩放比例 |
| `window` | 记住的窗口位置 |
| `mood` / `affection` | 心情值 / 好感度（喂食会涨） |
| `hourly_chime` | 整点报时开关 |
| `water_remind` | 喝水提醒开关 |

改完台词/设置后直接重启程序生效，不用重新打包。
