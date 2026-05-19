from __future__ import annotations

from dataclasses import dataclass

from VoiceInteractionSystem_win.src.protocol.payloads import build_robot_payload
from VoiceInteractionSystem_win.src.robot.command_catalog import (
    EXPERT_MODE_OPTIONS,
    MODE_OPTIONS,
    NORMAL_MODE_OPTIONS,
    STATUS_OPTIONS,
    get_action_label,
    get_mode_description,
    get_mode_label,
)


@dataclass
class ArmOption:
    name: str
    id: int


@dataclass
class DirectionOption:
    key: str
    label: str
    vx: float
    vy: float
    vyaw: float
    continuous: bool = True


ARM_OPTIONS = [
    ArmOption(name="release arm", id=0),
    ArmOption(name="shake hand", id=1),
    ArmOption(name="high five", id=2),
    ArmOption(name="hug", id=3),
    ArmOption(name="high wave", id=4),
    ArmOption(name="clap", id=5),
    ArmOption(name="face wave", id=6),
    ArmOption(name="left kiss", id=7),
    ArmOption(name="heart", id=8),
    ArmOption(name="right heart", id=9),
    ArmOption(name="hands up", id=10),
    ArmOption(name="x-ray", id=11),
    ArmOption(name="right hand up", id=12),
    ArmOption(name="reject", id=13),
    ArmOption(name="right kiss", id=14),
    ArmOption(name="two-hand kiss", id=15),
]


DIRECTION_OPTIONS = [
    DirectionOption(key="w", label="前进", vx=0.2, vy=0.0, vyaw=0.0),
    DirectionOption(key="s", label="后退", vx=-0.15, vy=0.0, vyaw=0.0),
    DirectionOption(key="a", label="左移", vx=0.0, vy=0.15, vyaw=0.0),
    DirectionOption(key="d", label="右移", vx=0.0, vy=-0.15, vyaw=0.0),
    DirectionOption(key="q", label="左转", vx=0.0, vy=0.0, vyaw=0.25),
    DirectionOption(key="e", label="右转", vx=0.0, vy=0.0, vyaw=-0.25),
]


TOP_MENU = [
    (
        "1",
        "运控模式",
        "切换高层运控状态。第一次使用必须先完成此步骤，才能解锁动作能力。",
    ),
    ("2", "手控模式", "手动控制上肢动作与下身移动，作为完整高层手动控制入口。"),
    (
        "3",
        "AI 交互",
        "进入 AI 对话，由 AI 根据当前环境决定语音或动作。当前阶段以文本入口为主。",
    ),
    ("4", "语音交互", "监听官方 ASR；可通过开关控制是否把 ASR 自动交给 AI。"),
    ("5", "混合模式", "用户控制走路方向，AI 负责语音和手部动作。"),
    ("6", "固定表演", "直接触发预设好的动作与音频组合。"),
    ("7", "系统帮助", "查看当前模式说明、推荐流程和退出规则。"),
    ("q", "退出", "退出 Windows 主控台。"),
]


def render_top_menu(runtime_state: dict) -> str:
    safe = runtime_state.get("safe_for_arm_actions", False)
    fsm_id = runtime_state.get("fsm_id")
    fsm_label = runtime_state.get("fsm_label", get_mode_label(fsm_id))
    lines = [
        "\n========== Windows 直连主控台 ==========",
        f"当前机器人状态：FSM={fsm_id}（{fsm_label}）",
        f"动作权限：{'已解锁' if safe else '未解锁，仅允许语音互动'}",
        "音量调节：在 AI/语音/混合模式输入 volum:50 或 volume:50",
        "----------------------------------------",
    ]
    for key, title, desc in TOP_MENU:
        lines.append(f"[{key}] {title}：{desc}")
    lines.append("========================================\n")
    return "\n".join(lines)


def render_mode_help() -> str:
    lines = ["\n运控模式功能："]
    lines.append("- 状态/帮助：")
    for name, option_id, desc in STATUS_OPTIONS:
        lines.append(f"  - 编号 {option_id:>3} | 名称：{name} | 说明：{desc}")
    lines.append("- 普通接口组：")
    for name, option_id, desc in NORMAL_MODE_OPTIONS:
        lines.append(f"  - 编号 {option_id:>3} | 名称：{name} | 说明：{desc}")
    lines.append("- 专家接口组：")
    for name, option_id, desc in EXPERT_MODE_OPTIONS:
        lines.append(f"- 编号 {option_id:>3} | 名称：{name} | 说明：{desc}")
    lines.append("\n推荐流程：")
    lines.append("- 普通接口链：阻尼 -> Start -> StandUp -> BalanceStand")
    lines.append("- 专家接口链：0 -> 1 -> 4 -> 500 -> 801/802")
    lines.append(
        "- 两条链禁止混用，不要把 stand up 等价成 fsm 4，也不要把 balance stand 等价成 fsm 500。"
    )
    lines.append(
        "- 你当前确定的入门主线：先进入阻尼，再进入站立（无平衡），最后进入平衡站立。"
    )
    lines.append("- 进入上肢动作前，至少要切到 4 / 500 / 501 / 801 / 802。\n")
    return "\n".join(lines)


def render_arm_help() -> str:
    lines = ["\n手控模式 - 上肢动作列表："]
    for option in ARM_OPTIONS:
        lines.append(
            f"- 编号 {option.id:>2} | 中文：{get_action_label(option.name)} | 英文：{option.name}"
        )
    lines.append('\n提示：输入 "list" 可再次查看全部动作。\n')
    lines.append("手控模式说明：")
    lines.append("- 本模式同时支持上肢动作与下身方向控制。")
    lines.append("- 如果当前不是安全运控模式，系统会最终拦截上肢动作。\n")
    return "\n".join(lines)


def render_direction_help() -> str:
    lines = ["\n手控模式 - 下身方向控制："]
    for option in DIRECTION_OPTIONS:
        lines.append(
            f"- 按键 {option.key.upper()} | {option.label} | vx={option.vx}, vy={option.vy}, vyaw={option.vyaw}"
        )
    lines.append("- 按键 X | 停止移动")
    lines.append("- 输入 back 返回主菜单")
    lines.append("- 建议先切到 500 / 501 / 801 / 802 再使用下身移动。\n")
    return "\n".join(lines)


def build_loco_payload(command_name: str, speech_text: str = "") -> dict:
    label = get_mode_description(command_name)
    text = speech_text or f"正在执行：{label}"
    return build_robot_payload(
        reply_text=text,
        speech_text=text,
        actions=[{"type": "loco_command", "name": command_name}],
        auto_release_arm=False,
    )


def build_arm_payload(action_name: str, speech_text: str = "") -> dict:
    label = get_action_label(action_name)
    text = speech_text or f"开始执行动作：{label}"
    return build_robot_payload(
        reply_text=text,
        speech_text=text,
        actions=[{"type": "arm_action", "name": action_name}],
        auto_release_arm=True,
    )
