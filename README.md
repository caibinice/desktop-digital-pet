# 金团独立桌面宠物

Python + Tkinter 实现的 Windows 10/11 透明桌面宠物。开发源码、BAT 控制脚本和免安装发布包都在本目录中。

## 使用

- `StartDigitalPet.bat`：双击启动。
- `StopDigitalPet.bat`：双击关闭宠物进程。
- `DebugDigitalPet.bat`：使用本机 Python 启动，便于观察报错。
- `BuildPortable.bat`：生成 `dist\DigitalPet` 免安装发布目录。

将整个 `dist\DigitalPet` 文件夹复制到其他 Windows 10/11 电脑后，双击其中的 `DigitalPet.exe` 或 `StartDigitalPet.bat` 即可，无需安装 Python。

## 可调参数

编辑正在启动的 EXE 同目录下的 `config.json`。根目录的 `StartDigitalPet.bat` 会明确把根目录的配置传给便携版 EXE；直接运行 EXE 时则读取 EXE 同目录的配置。配置会在约 1 秒内热重载，无需重启。

- `display_scale`：显示倍率；当前文件保留为 `0.8`，改为 `0.5` 即显示为原始尺寸的一半。
- `render_fps`：渲染帧率，默认 `60` FPS。旧的 `animation_fps` 字段仍兼容，但推荐使用新字段。
- `always_on_top`：是否置顶。
- `alpha_threshold`：Windows 色键透明阈值；默认值可消除绿色边缘和动作残影。
- `idle_sequence_delay_seconds`：无操作后多久启动闲置流程，默认 20 秒。
- `idle_blink_seconds`、`idle_pause_seconds`、`idle_head_shake_seconds`、`idle_walk_seconds`、`idle_walk_distance`：闲置流程的时长和自动散步距离。

## 操作

鼠标移入会跳跃；按住向左/右拖动会走路且可在拖动中即时反向；双击打开计算器；右键可打开菜单或退出。无操作 20 秒后，宠物依次眨眼、停顿、晃头、停顿、左走、停顿、右走；任何鼠标操作都会立刻中断该流程。

## 测试

```powershell
python -m unittest discover -s tests -v
python src/main.py --self-test
```

完整规格见 [SPEC.md](SPEC.md)。
