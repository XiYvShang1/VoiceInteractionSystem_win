# VoiceInteractionSystem_win

面向 Unitree G1 的 Windows 端机器人 Agent 原型。

这个项目把大模型放在决策层，把机器人通信、状态读取、语音输入、动作执行和安全拦截拆成一套可控的本地运行时。核心思路不是让模型直接碰底层 SDK，而是手搭一层传输与执行通道：模型输出结构化意图，本地 Agent Runtime 负责校验、转换并下发到机器人。

## 项目定位

`VoiceInteractionSystem_win` 是一个单进程 Windows 控制台程序，用来验证“语言模型控制真实机器人”的完整链路：

- 用户通过文本或语音提出交互意图
- 大模型根据系统提示词和实时机器人状态生成结构化响应
- 本地解析器把模型响应转换为语音、动作或组合任务
- 安全策略检查当前 FSM 状态和动作权限
- 手写执行层通过 Unitree SDK2 / DDS 调用 G1 的运控、手臂动作和音频能力
- 运行时持续监听机器人状态与官方 ASR 消息，形成闭环上下文

换句话说，这里更像是一个轻量机器人 Agent 框架，而不是单纯的语音菜单程序。

## 架构

```text
User voice/text
      |
      v
ASR / console input
      |
      v
LLM Agent
      |
      v
Structured robot payload
      |
      v
Policy guard + response parser
      |
      v
RobotRuntime
      |
      +-- LocoActionController  -> Unitree locomotion API
      +-- ArmActionController   -> Unitree arm action API
      +-- AudioOutputController -> TTS / audio playback
      +-- AsrListener           -> rt/audio_msg subscriber
      +-- RobotState polling    -> FSM and safety context
```

## 核心模块

- `src/main.py`: Windows 控制台主入口
- `src/robot/robot_runtime.py`: 统一机器人运行时，负责 DDS 初始化、客户端初始化、状态轮询和 ASR 线程
- `src/interfaces/voice_session.py`: 语音 Agent 主循环，把 ASR 文本交给模型并执行结果
- `src/interfaces/ai_session.py`: 文本 Agent 交互入口
- `src/agent/response_parser.py`: 模型响应解析
- `src/orchestrator/policy_guard.py`: 动作安全策略
- `src/orchestrator/executor.py`: 将结构化响应执行为机器人动作和语音输出
- `src/robot/loco_actions.py`: 下肢运控封装
- `src/robot/arm_actions.py`: 手臂动作封装
- `src/robot/audio_output.py`: TTS 与本地音频播放封装
- `src/runtime/asr_listener.py`: 官方 `rt/audio_msg` 订阅
- `config/system_prompt.md`: 约束模型输出格式和机器人行为边界
- `config/actions.json`: 可用手臂动作目录
- `config/preset_triggers.json`: 固定表演触发配置
- `config/runtime.example.json`: 运行配置模板

## Agent 输出约定

模型不直接调用机器人 SDK。它只输出类似下面的结构化 payload：

```json
{
  "reply_text": "好的，我挥手和你打个招呼。",
  "speech_text": "你好，很高兴见到你。",
  "actions": [
    {
      "type": "arm_action",
      "name": "high wave"
    }
  ],
  "auto_release_arm": true,
  "end_session": false
}
```

本地执行层会做几件事：

- 解析并规范化模型输出
- 检查动作类型是否在允许范围内
- 根据机器人当前 FSM 判断是否允许上肢动作
- 将高层动作名映射到 Unitree SDK 调用
- 并行处理语音播报和动作执行
- 把执行结果打印回控制台，方便现场调试

这让模型负责“想做什么”，而本地运行时负责“能不能做、怎么做、什么时候做”。

## 手写传输层

项目保留了一层明确的本地传输和执行边界，用来替代早期 Windows / WSL 之间的文件队列通信。

当前 Windows 版本的主链路是：

- Windows 单进程启动
- 自动或手动选择本机 DDS 网卡接口
- 使用 Unitree SDK2 初始化 DDS Channel
- 通过本地控制器调用运控、手臂动作和音频接口
- 后台线程订阅 `rt/audio_msg`
- 后台线程轮询机器人 FSM 状态

这样做的目标是减少桥接层，让模型到机器人之间的路径更短、更可观测，也更容易做安全控制。

## 功能范围

- 文本 Agent 交互
- 官方 ASR 语音 Agent 交互
- 混合模式：用户手动控制下肢，模型负责语音和上肢表现
- 运控模式切换
- 手动动作菜单
- 固定表演触发
- TTS 播报
- 本地音频文件播放
- 音量缓存
- 机器人 FSM 状态读取
- 上肢动作安全拦截
- 启动自检和运行时观测输出

## 配置

复制配置模板：

```powershell
Copy-Item config/runtime.example.json config/runtime.local.json
```

然后编辑 `config/runtime.local.json`：

```json
{
  "provider": "siliconflow",
  "siliconflow": {
    "base_url": "https://api.deepseek.com/chat/completions",
    "model": "deepseek-chat",
    "api_key": "",
    "verify_ssl": true,
    "timeout": 30.0
  },
  "robot": {
    "target_ip": "192.168.123.164",
    "local_ip": "192.168.123.1",
    "network_interface": "",
    "state_poll_interval": 0.5,
    "asr_poll_interval": 0.2,
    "default_volume": 50
  }
}
```

字段说明：

- `siliconflow.api_key`: 大模型接口密钥，不要提交到 Git
- `robot.target_ip`: G1 机器人固定 IP
- `robot.local_ip`: Windows 本机连接机器人网段的 IP 候选
- `robot.network_interface`: 高级覆盖项，自动检测不稳定时手动指定
- `state_poll_interval`: FSM 状态轮询间隔
- `asr_poll_interval`: ASR 订阅轮询间隔
- `default_volume`: 默认播报音量

## 启动

在仓库根目录运行：

```powershell
python "src/main.py"
```

如果 DDS 网卡自动检测不稳定，可以显式指定本机接口：

```powershell
python "src/main.py" --network-interface "192.168.123.1"
```

## 菜单模式

主控制台包含以下入口：

- 运控模式
- 手动动作
- AI 文本交互
- 语音交互
- 混合模式
- 固定表演
- 系统帮助 / 状态观测

在 AI / 语音 / 混合模式中，可以输入：

```text
volume:50
```

或：

```text
volum:50
```

来调整全局播报音量。

## 安全边界

这个项目默认把真实机器人执行放在本地 Runtime 里，而不是完全交给模型。

已有安全边界包括：

- 模型输出必须被解析成结构化 payload
- 不识别的动作类型不会执行
- 上肢动作需要通过 FSM 状态检查
- 不安全状态下只允许语音回复，不执行手臂动作
- 手动下肢控制限定在可移动 FSM 集合内
- `runtime.local.json` 和运行快照默认被 `.gitignore` 排除

## 测试

从父目录运行测试可以保持包名导入一致：

```powershell
python -m unittest discover -s VoiceInteractionSystem_win\tests
```

如果当前目录就是仓库根目录，也可以先回到父目录，或者按项目包名加入 `PYTHONPATH`。

## 现场验证清单

真实机器人环境下建议依次确认：

- Windows 网卡已连接到 G1 对应网段
- `robot.target_ip` 指向正确机器人地址
- `ChannelFactoryInitialize(0, interface)` 初始化成功
- `LocoClient`、`ArmActionClient`、`AudioClient` 初始化成功
- FSM 状态能稳定读取
- `rt/audio_msg` 能持续收到官方 ASR 消息
- `ffmpeg` 已加入 PATH，用于非 WAV 音频转码
- 安全模式下模型动作会被正确拦截

## 当前状态

当前版本已经完成 Windows 单进程主链路，适合作为 G1 Agent 控制层的原型继续扩展。下一步可以继续增强：

- 独立机器人探测脚本
- 更清晰的启动自检面板
- 更强的网卡自动检测
- 更细的动作权限模型
- 多轮任务状态记忆
- 工具调用式 Agent 接口
- 面向真实演示的任务编排层
