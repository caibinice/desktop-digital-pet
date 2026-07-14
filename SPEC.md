# 金团独立桌面宠物 — 开发规格

## 1. 目标

在 Windows 10/11 上提供一个可直接双击运行的独立桌面宠物：`金团`。它以透明、置顶、无边框小窗口呈现，不依赖浏览器或 Electron 运行时；开发期保留 Python 源码和 BAT 脚本，交付期提供免安装的 PyInstaller 便携目录。

## 2. 用户交互

| 场景 | 行为 |
| --- | --- |
| 静置 | 保持单帧休息姿态；完全无操作 20 秒后，顺序执行眨眼、停顿、晃头、停顿、左走、停顿、右走。 |
| 鼠标移入宠物 | 播放 60 帧开心跳跃循环，并立即中断闲置流程。 |
| 按住并向右拖动 | 宠物跟随鼠标移动，并播放 60 帧右行循环。 |
| 按住并向左拖动 | 宠物跟随鼠标移动，并播放 60 帧左行循环；拖动中改向会立即切换。 |
| 松开鼠标 | 恢复休息或悬停跳跃；20 秒无操作后再进入闲置流程。 |
| 双击宠物 | 启动系统 `calc.exe`。 |
| 右键宠物 | 显示“打开计算器 / 退出金团”菜单。 |

## 3. 动画和资源

- 显示尺寸：`192 x 208` 像素。
- 状态：`rest`（1 帧）、`blink`、`head_shake`、`hover`、`walk_left`、`walk_right`；所有动作状态均 60 帧，默认刷新率 60 FPS。
- 动画来源：项目中的 `金团` 图集（由用户的金渐层参考图生成）。
- 生成策略：从已验证的基础动作中导出 60 帧条带，加微位移补间和安全边距；每张限制小于 1 MB。
- 运行时预加载 301 张小图，避免反复文件读取造成卡顿；连同 Tk/Pillow/解释器和窗口缓存的目标工作集保持在 500 MB 以下。
- `config.json`：提供显示倍率、60 FPS 渲染、置顶、透明阈值与闲置流程参数，支持约 1 秒内热重载。

## 4. 技术方案

- **语言 / GUI**：Python 3 + Tkinter + Pillow + Win32 `ctypes`。
- **透明窗口**：Windows `-transparentcolor`，无标题栏、置顶、支持拖动。
- **透明修复**：资源导出采用二值 Alpha；运行时缩放后再转为精确色键，避免 Tk 半透明像素产生绿色边缘或动作残影。
- **单实例**：Windows 命名 Mutex `Local\\DigitalPetJinTuan-v1`；第二次启动立即退出。
- **进程管理**：运行时写入 `%LOCALAPPDATA%\\DigitalPet\\digital_pet.pid`；关闭脚本先按 PID 终止，再兜底终止 `DigitalPet.exe`。
- **日志**：最多 3 个、每个 512 KB 的滚动日志，无常驻后台服务。
- **发布**：PyInstaller `--onedir --windowed`；复制整个 `dist\\DigitalPet` 到任意 Win10/Win11 机器即可运行，无需安装 Python。

## 5. 项目结构

```text
digitalPet/
  src/digital_pet/         # 应用源码
  scripts/generate_assets.py # 从图集生成 60 帧资源
  assets/frames/           # 5 个动作 x 60 帧，加 1 帧休息图
  tests/                   # 资源与状态机测试
  StartDigitalPet.bat      # 双击启动
  StopDigitalPet.bat       # 强制关闭当前宠物进程
  DebugDigitalPet.bat      # Python 调试启动
  BuildPortable.bat        # 生成免安装发布目录
  dist/DigitalPet/         # 发布产物
```

## 6. 验收标准

1. `StartDigitalPet.bat` 或 `DigitalPet.exe` 可启动；重复启动不会出现第二只宠物。
2. `StopDigitalPet.bat` 能终止正在运行的宠物进程。
3. 每个动作状态存在 60 帧，单个 PNG 不超过 1 MB，资源测试通过。
4. `--self-test` 返回成功；窗口可启动、自动退出且无异常。
5. 鼠标悬停、左右拖动、双击计算器与右键退出逻辑在 Windows 桌面上可用。
6. 正常待机无额外子进程、无轮询线程；内存上限设计为 500 MB 以下。
