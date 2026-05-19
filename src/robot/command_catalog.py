from __future__ import annotations

ACTION_LABELS_ZH = {
    "release arm": "释放手臂",
    "shake hand": "握手",
    "high five": "击掌",
    "hug": "拥抱",
    "high wave": "高举挥手",
    "clap": "鼓掌",
    "face wave": "贴脸挥手",
    "left kiss": "左侧飞吻",
    "heart": "比心",
    "right heart": "右侧比心",
    "hands up": "举双手",
    "x-ray": "X 光姿势",
    "right hand up": "右手举起",
    "reject": "拒绝手势",
    "right kiss": "右侧飞吻",
    "two-hand kiss": "双手飞吻",
}

FSM_LABELS_ZH = {
    200: "主运控切换入口",
    0: "零力矩",
    1: "阻尼",
    2: "位控下蹲",
    3: "位控落座",
    4: "锁定站立",
    500: "常规运控",
    501: "常规运控-3DoF 腰部",
    702: "躺起",
    706: "平衡下蹲/蹲起",
    801: "走跑运控",
    802: "走跑运控(新)",
}

STATUS_OPTIONS = [
    ("mode status", 100, "查询当前运控状态（只读）"),
    ("flow help", 130, "打印推荐流程：阻尼 -> 站立 -> 平衡站立 / 0-1-4-500"),
]

NORMAL_MODE_OPTIONS = [
    ("damp", 110, "普通接口：切换到阻尼模式"),
    ("zero torque", 111, "普通接口：切换到零力矩模式"),
    ("start", 112, "普通接口：进入主运控切换入口"),
    ("stand up", 113, "普通接口：进入站立模式（无平衡）"),
    ("balance stand", 114, "普通接口：进入平衡站立模式"),
    ("squat", 115, "普通接口：切换到下蹲模式"),
    ("sit", 116, "普通接口：切换到落座模式"),
]

EXPERT_MODE_OPTIONS = [
    ("fsm 0", 200, "专家接口：直接 SetFsmId(0)，零力矩"),
    ("fsm 1", 201, "专家接口：直接 SetFsmId(1)，阻尼"),
    ("fsm 4", 202, "专家接口：直接 SetFsmId(4)，锁定站立"),
    ("fsm 500", 203, "专家接口：直接 SetFsmId(500)，常规运控"),
    ("fsm 501", 204, "专家接口：直接 SetFsmId(501)，常规运控-3DoF 腰部"),
    ("fsm 801", 205, "专家接口：直接 SetFsmId(801)，走跑运控"),
    ("fsm 802", 206, "专家接口：直接 SetFsmId(802)，走跑运控(新)"),
    ("fsm 702", 207, "专家接口：直接 SetFsmId(702)，躺起"),
    ("fsm 706", 208, "专家接口：直接 SetFsmId(706)，平衡下蹲/蹲起"),
]

MODE_OPTIONS = STATUS_OPTIONS + NORMAL_MODE_OPTIONS + EXPERT_MODE_OPTIONS

LOCO_COMMAND_SPECS = {
    "damp": {"method": "Damp", "fsm_id": 1, "kind": "normal"},
    "zero torque": {"method": "ZeroTorque", "fsm_id": 0, "kind": "normal"},
    "start": {"method": "Start", "fsm_id": 200, "kind": "normal"},
    "stand up": {"method": "StandUp", "fsm_id": 4, "kind": "normal"},
    "balance stand": {"method": "BalanceStand", "fsm_id": 500, "kind": "normal"},
    "squat": {"method": "Squat", "fsm_id": 2, "kind": "normal"},
    "sit": {"method": "Sit", "fsm_id": 3, "kind": "normal"},
    "fsm 0": {"method": None, "fsm_id": 0, "kind": "expert"},
    "fsm 1": {"method": None, "fsm_id": 1, "kind": "expert"},
    "fsm 4": {"method": None, "fsm_id": 4, "kind": "expert"},
    "fsm 500": {"method": None, "fsm_id": 500, "kind": "expert"},
    "fsm 501": {"method": None, "fsm_id": 501, "kind": "expert"},
    "fsm 801": {"method": None, "fsm_id": 801, "kind": "expert"},
    "fsm 802": {"method": None, "fsm_id": 802, "kind": "expert"},
    "fsm 702": {"method": None, "fsm_id": 702, "kind": "expert"},
    "fsm 706": {"method": None, "fsm_id": 706, "kind": "expert"},
}

LOCO_COMMANDS = set(LOCO_COMMAND_SPECS)


def get_action_label(name: str) -> str:
    return ACTION_LABELS_ZH.get(name, name)


def get_mode_label(fsm_id) -> str:
    return FSM_LABELS_ZH.get(fsm_id, f"未知模式({fsm_id})")


def get_mode_description(command_name: str) -> str:
    for name, _, desc in MODE_OPTIONS:
        if name == command_name:
            return desc
    return command_name
