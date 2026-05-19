# VoiceInteractionSystem_win

G1 高层 AI 交互 Windows 直连版。

这个项目的目标是保留 `VoiceInteractionSystem/` 现有主线能力，同时彻底移除 WSL 文件队列通信层，改成 Windows 单进程直接连接机器人。

## 交接说明

当前项目已从旧路径迁移到：

- 新路径：`F:\Unitree_G1\VoiceInteractionSystem_win`
- 旧路径：`F:\G1机器人训练\VoiceInteractionSystem_win`

后续所有代码修改、启动命令、文档路径、排查动作，都必须以新路径为准，不要再回旧路径工作。

### 当前交接结论

本项目目前已经完成一版“Windows 单进程直连机器人”的主链落地，核心目标是：

- 保留旧 `VoiceInteractionSystem/` 的主要功能能力
- 去掉 WSL 文件桥和共享目录主通信
- 改成 Windows 本机直接连接机器人
- 尽量降低通信链路长度与交互延迟

### 当前已完成

- 新项目骨架已建立
- 已迁入 AI 文本交互主链
- 已迁入语音交互主链
- 已迁入固定表演主链
- 已迁入运控菜单与手动动作菜单
- 已接入统一 `RobotRuntime`
- 已接入状态轮询线程
- 已接入官方 `rt/audio_msg` 的 ASR 监听线程
- 已保留音量缓存与本地运行快照
- 已把配置语义改成“机器人固定 IP 为主，本机接口自动探测兜底”

### 当前配置语义

`config/runtime.local.json` 中机器人配置字段语义如下：

- `robot.target_ip`：机器人固定 IP，当前主目标地址
- `robot.local_ip`：Windows 本机网桥候选地址
- `robot.network_interface`：高级覆盖项。默认留空，仅在自动探测不稳定时手动指定

当前默认配置是：

```json
"robot": {
  "target_ip": "192.168.123.164",
  "local_ip": "192.168.123.1",
  "network_interface": "",
  "state_poll_interval": 0.5,
  "asr_poll_interval": 0.2,
  "default_volume": 50
}
```

### 当前主入口

- 主入口：`src/main.py`
- 统一运行时：`src/robot/robot_runtime.py`

### 当前推荐启动方式

在 `F:\Unitree_G1\VoiceInteractionSystem_win` 下运行：

```powershell
python "src/main.py"
```

只有当自动探测本机 DDS 接口不稳定时，才显式覆盖：

```powershell
python "src/main.py" --network-interface "192.168.123.1"
```

### 当前仍需现场验证

- Windows 下 `ChannelFactoryInitialize(0, interface)` 对当前网桥环境的稳定性
- `rt/audio_msg` 在 Windows 下是否持续稳定收到 ASR
- 固定表演中的音频文件播放是否依赖本机 `ffmpeg`
- 真实机器人状态读取、运控切换、手臂动作调用在当前路径迁移后是否仍然正常

### 下一位代理最该继续做的事

1. 在新路径 `F:\Unitree_G1\VoiceInteractionSystem_win` 下继续开发，不要回旧路径。
2. 先用真实环境启动 `src/main.py`，确认：
   - 启动时打印的机器人目标 IP 正确
   - 自动探测出的本机 DDS 接口正确
   - 状态线程能读到 FSM
   - ASR 线程能收到 `rt/audio_msg`
3. 若自动探测不稳定，再补一个更强的 Windows 网卡探测逻辑。
4. 补一个 `scripts/probe_windows_robot.py`，单独验证：
   - DDS 初始化
   - `LocoClient`
   - `ArmActionClient`
   - `AudioClient`
   - `GetFsmId`
   - `rt/audio_msg`
5. 在主控台里继续增强可观测性，例如：
   - 启动自检面板
   - 当前接口状态
   - ASR 最近一句
   - 当前动作权限
   - 更明显的错误提示

## 当前主线

- 平台：Windows
- 通信：Windows 直接连接机器人 DDS
- 形态：单进程主控台 + 本地后台线程
- 目标：更低延迟、更少桥接层、更方便修改和调试

## 功能范围

当前目标与旧项目保持一致：

- 运控模式
- 手动动作
- AI 文本交互
- 语音交互
- 混合模式
- 固定表演
- 音量调节
- 机器人状态读取
- 官方 ASR 接入
- 安全动作拦截
- TTS / 音频文件播放

## 启动

在 `F:\Unitree_G1\VoiceInteractionSystem_win` 下运行：

```powershell
python "src/main.py"
```

默认情况下，程序会以 `robot.target_ip=192.168.123.164` 为目标，并自动探测同网段的 Windows 本机接口。

只有当自动探测不稳定时，才需要手动指定本机接口：

```powershell
python "src/main.py" --network-interface "192.168.123.1"
```

首次使用前请检查：

- `config/runtime.local.json` 中的 `siliconflow.api_key`
- `config/runtime.local.json` 中的 `robot.target_ip`
- Windows 网桥到机器人 `192.168.123.164` 已连通

配置说明：

- `robot.target_ip`：机器人固定 IP，也是主配置里最重要的目标地址
- `robot.local_ip`：可选，本机网桥 IP 候选，用于帮助 DDS 绑定本机接口
- `robot.network_interface`：高级覆盖项。留空时自动探测；只有自动探测不稳定时才需要手动填

## 当前实现状态

当前版本已经完成：

- 新项目骨架
- Windows 单进程主入口
- 统一 `RobotRuntime`
- 运控模式菜单
- 手动动作菜单
- AI 文本交互
- 语音交互主循环
- 固定表演
- 音量缓存
- 状态轮询线程
- ASR 监听线程
- 动作安全拦截

当前版本仍依赖现场验证：

- Windows 下自动探测本机 DDS 接口在你当前网桥环境下的稳定性
- 官方 `rt/audio_msg` 在你当前 Windows 环境下的实时稳定性
- 音频文件播放时 `ffmpeg` 是否已在 Windows PATH 中

## 说明

`runtime/*.json` 仅作为本地运行快照，用于调试与排障，不再承担 Windows/WSL 之间的通信职责。
