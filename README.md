# 桌宠 DesktopPet

透明置顶的桌面宠物：显示角色动画，单击弹台词，可拖拽，自动休眠。

## 给使用者（无需任何环境）

| 平台 | 文件 | 说明 |
|------|------|------|
| Windows | `DesktopPet-Windows.zip` | 解压后运行文件夹里的 `DesktopPet.exe` |
| macOS | `DesktopPet-macOS.zip` | 解压后得到 `DesktopPet.app`，双击运行 |

- 免安装、免 Python
- **请保持整个文件夹完整**（程序依赖同目录的 `_internal` 文件夹）
- 数据（配置/素材）存在用户目录：
  - Windows: `%LOCALAPPDATA%\DesktopPet\`
  - macOS: `~/Library/Application Support/DesktopPet/`
- 右键 → 退出（macOS 也可 Cmd+Q）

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

1. 把项目推到 GitHub
2. 在仓库页面：**Actions** → **Build DesktopPet** → **Run workflow**
3. 跑完后在 workflow 的 **Artifacts** 里下载：
   - `DesktopPet-Windows.zip` → 内含 `DesktopPet.exe`
   - `DesktopPet-macOS.zip` → 内含 `DesktopPet.app`

### 修改台词 / 素材

1. 改 `config.json` 的 `lines`，或替换 `assets/` 下文件
2. 重新打包（见上）

## 素材要求

- 帧序列：`assets/<state>/frame_000.png` 透明 PNG
- 支持状态：`idle`（待机循环）、`click`（单击）、`drag`（拖拽）、`sleep`（休眠）
- 用 AI 工具（即梦/可灵）生成视频后，用 `tools/process_assets.py` 转帧：
  ```bash
  python tools/process_assets.py 视频.mp4 idle --mode rembg --size 110x150
  ```
- 素材要求：纯色/绿幕背景、人物居中留白、时长 2-4 秒、动作循环

## 配置项（config.json）

| 项 | 说明 |
|----|------|
| `lines` | 单击时的随机台词 |
| `fps` | 动画帧率 |
| `scale` | 显示缩放比例 |
| `window` | 记住的窗口位置 |
