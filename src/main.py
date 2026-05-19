from __future__ import annotations

import argparse
import sys
from pathlib import Path


CURRENT_FILE = Path(__file__).resolve()
WORKSPACE_ROOT = CURRENT_FILE.parents[2]
if str(WORKSPACE_ROOT) not in sys.path:
    sys.path.insert(0, str(WORKSPACE_ROOT))

from VoiceInteractionSystem_win.src.agent.context_manager import ContextManager
from VoiceInteractionSystem_win.src.api.siliconflow_client import SiliconFlowClient
from VoiceInteractionSystem_win.src.interfaces.ai_session import run_ai_mode
from VoiceInteractionSystem_win.src.interfaces.preset_session import (
    load_preset_triggers as _load_preset_triggers,
    run_preset_menu,
)
from VoiceInteractionSystem_win.src.interfaces.voice_session import run_voice_ai_mode
from VoiceInteractionSystem_win.src.interfaces.windows_console import (
    ARM_OPTIONS,
    DIRECTION_OPTIONS,
    MODE_OPTIONS,
    build_arm_payload,
    build_loco_payload,
    render_arm_help,
    render_direction_help,
    render_mode_help,
    render_top_menu,
)
from VoiceInteractionSystem_win.src.orchestrator.policy_guard import enforce_policy
from VoiceInteractionSystem_win.src.robot.robot_runtime import (
    RobotRuntime,
    RobotStartupError,
    load_runtime_config,
)
from VoiceInteractionSystem_win.src.runtime.audio_settings import read_audio_settings


ROOT_DIR = Path(__file__).resolve().parents[1]
CONFIG_DIR = ROOT_DIR / "config"
SESSION_TIMEOUT_SECONDS = 300.0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Windows 直连版 G1 主控台")
    parser.add_argument(
        "--config",
        default=str(CONFIG_DIR / "runtime.local.json"),
        help="运行配置路径",
    )
    parser.add_argument(
        "--network-interface",
        default="",
        help="覆盖自动探测结果，强制指定 DDS 使用的本机接口 IP 或网卡名",
    )
    return parser.parse_args()


def load_system_prompt() -> str:
    return (CONFIG_DIR / "system_prompt.md").read_text(encoding="utf-8")


def load_preset_triggers() -> list[dict]:
    return _load_preset_triggers(CONFIG_DIR)


def build_client(runtime_config: dict) -> SiliconFlowClient:
    config = runtime_config["siliconflow"]
    api_key = str(config.get("api_key", "")).strip()
    if not api_key:
        raise RuntimeError("siliconflow.api_key 不能为空")
    return SiliconFlowClient(
        api_key=api_key,
        model=config["model"],
        base_url=config["base_url"],
        timeout=float(config.get("timeout", 30.0)),
        verify_ssl=bool(config.get("verify_ssl", True)),
    )


def parse_volume_command(text: str) -> int | None:
    normalized = text.strip().lower().replace(" ", "")
    for prefix in ("volum:", "volume:"):
        if normalized.startswith(prefix):
            raw_value = normalized.split(":", 1)[1]
            try:
                volume = int(raw_value)
            except ValueError:
                return None
            if 0 <= volume <= 100:
                return volume
            return None
    return None


def handle_volume_command(runtime: RobotRuntime, text: str) -> tuple[bool, str]:
    volume = parse_volume_command(text)
    if volume is None:
        return False, ""

    runtime.set_volume(volume)
    return True, f"[音量] 已将全局音量设置为 {volume}，后续语音播报将持续使用该音量。"


def _print_startup_banner(runtime_config: dict) -> None:
    robot_cfg = runtime_config.get("robot", {})
    print("[VoiceInteractionSystem_win] Windows 直连主控台已启动。")
    print("[说明] 当前主线为 Windows 单进程直连机器人，不再依赖 WSL 文件桥。")
    print(
        "[说明] 功能包含：运控模式、手动操控、AI 交互、语音交互、混合模式、固定表演、系统帮助。"
    )
    print("[说明] 第一次使用时，请先进入【运控模式】完成机器人模式切换。")
    print("[说明] 用户必须先切到安全运控模式，AI 才能执行上肢动作。")
    print("[说明] 可在 AI/语音/混合模式输入 volum:50 调整全局音量并持续生效。")
    print("[说明] 退出口令：q / quit / exit / 再见 / 退下。")
    print(f"[网络] 机器人目标 IP：{robot_cfg.get('target_ip')}")
    if robot_cfg.get("local_ip"):
        print(f"[网络] 配置中的本地接口候选：{robot_cfg.get('local_ip')}")


def _render_startup_panel(runtime: RobotRuntime) -> str:
    lines = [
        "\n========== 启动自检 ==========",
    ]
    for item in runtime.get_startup_diagnostics():
        status = "OK" if item.get("ok") else "FAIL"
        detail = str(item.get("detail") or "")
        line = f"[{status:<4}] {item.get('name')}"
        if detail:
            line += f" | {detail}"
        lines.append(line)
    lines.append("==============================\n")
    return "\n".join(lines)


def _render_runtime_observability(runtime: RobotRuntime) -> str:
    state = runtime.get_runtime_state()
    asr_status = runtime.get_asr_status()
    latest = asr_status.get("latest_record") or {}
    latest_text = str(latest.get("text") or "").strip() or "<none>"
    latest_time = str(latest.get("received_at") or "").strip() or "<none>"
    last_error = str(asr_status.get("last_error") or "").strip() or "<none>"
    received_count = asr_status.get("received_count", 0)
    play_state_count = asr_status.get("play_state_count", 0)
    last_play_state = asr_status.get("last_play_state")
    lines = [
        "========== 运行时观测 ==========",
        f"FSM: {state.get('fsm_id')} ({state.get('fsm_label')})",
        f"动作权限: {'已解锁' if state.get('safe_for_arm_actions') else '未解锁'}",
        f"ASR计数: {received_count}",
        f"播放状态计数: {play_state_count}",
        f"最近播放状态: {last_play_state}",
        f"最近ASR: {latest_text}",
        f"最近ASR时间: {latest_time}",
        f"ASR错误: {last_error}",
        "==============================",
    ]
    return "\n".join(lines)


def _is_exit_text(text: str, context: ContextManager) -> bool:
    return text.lower() in {"q", "quit", "exit"} or context.should_end_session(text)


def _execute_payload(runtime: RobotRuntime, payload: dict) -> dict:
    enforce_policy(payload)
    return runtime.execute_payload(payload)


def run_loco_menu(runtime: RobotRuntime) -> None:
    print(render_mode_help())
    print("[提示] 输入编号或英文模式名；输入 back 返回主菜单。")
    while True:
        user_text = input("运控模式> ").strip()
        if user_text in {"back", "b"}:
            return
        if user_text == "100":
            print(f"[当前状态] {runtime.get_runtime_state()}")
            continue
        if user_text == "130" or user_text == "flow help":
            print(render_mode_help())
            continue

        selected = None
        for name, option_id, _ in MODE_OPTIONS:
            if user_text == name or user_text == str(option_id):
                selected = name
                break
        if selected is None:
            print("[未匹配] 未找到对应运控命令，请重新输入。")
            continue

        payload = build_loco_payload(selected)
        result = _execute_payload(runtime, payload)
        print(f"机器人：{payload['reply_text']}")
        print(f"[执行] {result}")


def run_manual_control_menu(runtime: RobotRuntime) -> None:
    movable_fsm_ids = {500, 501, 801, 802}
    print(render_arm_help())
    print(render_direction_help())
    print(
        "[提示] 输入动作编号/英文名执行上肢动作；输入 W/A/S/D/Q/E/X 控制下身；输入 list 查看动作；输入 back 返回主菜单。"
    )
    while True:
        user_text = input("手控模式> ").strip()
        if user_text in {"back", "b"}:
            return
        if user_text == "list":
            print(render_arm_help())
            print(render_direction_help())
            continue

        normalized = user_text.lower()
        if normalized == "x":
            state = runtime.get_runtime_state()
            fsm_id = state.get("fsm_id")
            if fsm_id not in movable_fsm_ids:
                print(
                    f"[拦截] 当前 FSM={fsm_id} 不在可移动模式，请先切到 500 / 501 / 801 / 802。"
                )
                continue
            result = runtime.loco_controller.stop_move()
            print(f"[执行] {result}")
            continue

        selected_direction = next(
            (item for item in DIRECTION_OPTIONS if item.key == normalized), None
        )
        if selected_direction is not None:
            state = runtime.get_runtime_state()
            fsm_id = state.get("fsm_id")
            if fsm_id not in movable_fsm_ids:
                print(
                    f"[拦截] 当前 FSM={fsm_id} 不在可移动模式，请先切到 500 / 501 / 801 / 802。"
                )
                continue
            result = runtime.loco_controller.move(
                selected_direction.vx,
                selected_direction.vy,
                selected_direction.vyaw,
                continuous=selected_direction.continuous,
            )
            print(f"[方向] {selected_direction.label}")
            print(f"[执行] {result}")
            continue

        selected = None
        for option in ARM_OPTIONS:
            if user_text == option.name or user_text == str(option.id):
                selected = option.name
                break
        if selected is None:
            print("[未匹配] 没有找到对应动作，请输入 list 查看全部动作。")
            continue

        payload = build_arm_payload(selected)
        result = _execute_payload(runtime, payload)
        print(f"机器人：{payload['reply_text']}")
        print(f"[执行] {result}")


def run_hybrid_mode(
    runtime: RobotRuntime, client: SiliconFlowClient, system_prompt: str
) -> None:
    print("[混合模式] 已进入混合模式。")
    print("[说明] 用户负责下身行走控制；AI 负责语音互动和手部动作。")
    print(
        "[说明] 当前语音入口来自 Windows 本机官方 ASR 订阅，检测到新的 final 文本后会自动交给 AI。"
    )
    print(render_direction_help())
    print("[说明] 在混合模式中，可输入 W/A/S/D/Q/E/X 控制下身；AI 继续处理语音与手部。")
    print("[说明] 输入 back 返回主菜单。")
    run_voice_ai_mode(
        runtime=runtime,
        client=client,
        system_prompt=system_prompt,
        is_exit_text=_is_exit_text,
        handle_volume_command=handle_volume_command,
        allow_manual_loco=True,
    )


def print_system_help(runtime: RobotRuntime) -> None:
    state = runtime.get_runtime_state()
    audio_settings = read_audio_settings(ROOT_DIR)
    print(render_top_menu(state))
    print(render_mode_help())
    print(render_arm_help())
    print(f"当前全局音量：{audio_settings.get('volume', 50)}")
    print("AI 交互说明：")
    print("- 当前阶段的 AI 交互入口以文本为主。")
    print("- 当前已经接入宇树官方 ASR，语音模式会自动消费新的 final 识别文本。")
    print("- 当前 AI 会根据实时运行状态判断：只能语音，还是可以动作 + 语音。\n")
    print("语音交互说明：")
    print("- 通过 Windows 直接订阅官方 rt/audio_msg。")
    print("- 主控台会对重复、中间结果、低置信度结果做过滤后交给 AI。\n")
    print("混合模式说明：")
    print("- 用户可以手动控制下身走路方向与运控切换。")
    print("- AI 负责语音互动与手部动作。")
    print("- 这可以形成‘用户控移动，AI 负责互动表现’的伪机器人互动效果。\n")
    print(render_direction_help())
    print(_render_runtime_observability(runtime))


def run_main() -> None:
    args = parse_args()
    config_path = Path(args.config)
    runtime_config = load_runtime_config(config_path)

    if args.network_interface:
        runtime_config.setdefault("robot", {})["network_interface"] = (
            args.network_interface
        )

    client = build_client(runtime_config)
    system_prompt = load_system_prompt()
    runtime = RobotRuntime(root=ROOT_DIR, robot_config=runtime_config.get("robot", {}))
    try:
        runtime.start()
    except RobotStartupError as exc:
        _print_startup_banner(runtime_config)
        print(_render_startup_panel(runtime))
        print(f"[启动失败] 步骤：{exc.step}")
        print(f"[启动失败] 原因：{exc.cause}")
        raise

    context = ContextManager(max_turns=6, timeout_seconds=SESSION_TIMEOUT_SECONDS)
    _print_startup_banner(runtime_config)
    print(f"[网络] 实际使用的本机 DDS 接口：{runtime.resolved_interface}")
    print(_render_startup_panel(runtime))
    print(_render_runtime_observability(runtime))

    try:
        while True:
            if context.is_timed_out():
                print("[系统] 5 分钟无操作，自动退出主控台")
                break

            runtime_state = runtime.get_runtime_state()
            print(render_top_menu(runtime_state))
            user_text = input("主菜单> ").strip()

            if not user_text:
                continue
            if _is_exit_text(user_text, context):
                print("[系统] 主控台已退出")
                break

            context.touch()
            if user_text == "1":
                run_loco_menu(runtime)
            elif user_text == "2":
                run_manual_control_menu(runtime)
            elif user_text == "3":
                run_ai_mode(
                    runtime=runtime,
                    client=client,
                    system_prompt=system_prompt,
                    is_exit_text=_is_exit_text,
                    handle_volume_command=handle_volume_command,
                    enforce_policy=enforce_policy,
                )
            elif user_text == "4":
                run_voice_ai_mode(
                    runtime=runtime,
                    client=client,
                    system_prompt=system_prompt,
                    is_exit_text=_is_exit_text,
                    handle_volume_command=handle_volume_command,
                )
            elif user_text == "5":
                run_hybrid_mode(runtime, client, system_prompt)
            elif user_text == "6":
                run_preset_menu(runtime, load_preset_triggers())
            elif user_text == "7":
                print_system_help(runtime)
            else:
                print("[提示] 无效输入，请按菜单编号选择。")
    finally:
        runtime.stop()


if __name__ == "__main__":
    run_main()
