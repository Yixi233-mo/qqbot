"""
好感度系统 — 7级好感 + 事件驱动 + 语气适配
数据持久化到 data/favorability.json
"""

import json
import os
import random
import time
from datetime import datetime
from pathlib import Path

# ============================================================
# 7级好感定义
# ============================================================
LEVELS = [
    {"name": "陌生",    "min": 0,    "emoji": "🌑", "desc": "你是谁？算了，先算一卦吧。"},
    {"name": "认识",    "min": 100,  "emoji": "🌒", "desc": "又来占卜？行吧，老规矩。"},
    {"name": "朋友",    "min": 250,  "emoji": "🌓", "desc": "（收起星尘罐）今天想问什么？"},
    {"name": "好友",    "min": 450,  "emoji": "🌔", "desc": "啧，又是你。…先说好，今天不免费。"},
    {"name": "特别的人","min": 700,  "emoji": "🌕", "desc": "（耳朵微红）来了？…星星碎片给你留了。"},
    {"name": "心动",    "min": 1000, "emoji": "💫", "desc": "（转过身摆弄水晶球）…等你很久了。(。-ω-)"},
    {"name": "灵魂共鸣","min": 1500, "emoji": "✨", "desc": "（星尘罐微微发光）你已经是我的星星了…别告诉别人。✨"},
]


# ============================================================
# 事件分值定义
# ============================================================
EVENT_POINTS = {
    "chat":       (1, 3),     # AI 对话
    "tarot":      (2, 5),     # 塔罗占卜
    "horoscope":  (2, 4),     # 星座运势
    "crystal":    (2, 4),     # 水晶球
    "secret":     (5, 10),    # 秘密交换（信任行为，高分）
    "signin":     (1, 3),     # 签到
    "weather":    (1, 2),     # 天气查询
    "joke":       (1, 2),     # 笑话
    "luck":       (1, 3),     # 人品测试
    "dice":       (1, 2),     # 骰子
    "hitokoto":   (1, 2),     # 一言
    "cat":        (1, 2),     # 猫图
    "riddle":     (1, 3),     # 猜谜
}


# ============================================================
# 配置加载
# ============================================================
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DATA_FILE = DATA_DIR / "favorability.json"

_data: dict = {}  # { user_id: { score, last_event_time, events: {event: count} } }


def load():
    """加载好感度数据"""
    global _data
    try:
        if DATA_FILE.exists():
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                _data = json.load(f)
    except Exception as e:
        print(f"[Favorability] 加载失败: {e}")
        _data = {}


def save():
    """持久化好感度数据"""
    try:
        with open(DATA_FILE, "w", encoding="utf-8") as f:
            json.dump(_data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[Favorability] 保存失败: {e}")


load()


# ============================================================
# 核心 API
# ============================================================
def get_level(uid: str) -> dict:
    """获取用户当前好感等级信息"""
    uid = str(uid)
    score = _data.get(uid, {}).get("score", 0)
    for i in range(len(LEVELS) - 1, -1, -1):
        if score >= LEVELS[i]["min"]:
            return {**LEVELS[i], "score": score}
    return {**LEVELS[0], "score": score}


def add(uid: str, event: str, amount: int = None) -> dict:
    """
    增加好感度
    返回: { level_info, gained, new_score }
    """
    uid = str(uid)
    if uid not in _data:
        _data[uid] = {"score": 0, "events": {}, "first_met": time.time()}

    user = _data[uid]

    # 计算本次获得的分值
    if amount is None and event in EVENT_POINTS:
        lo, hi = EVENT_POINTS[event]
        amount = random.randint(lo, hi)

    old_score = user["score"]
    user["score"] = old_score + (amount or 1)
    user["events"][event] = user["events"].get(event, 0) + 1
    user["last_active"] = time.time()

    old_level = None
    for i in range(len(LEVELS) - 1, -1, -1):
        if old_score >= LEVELS[i]["min"]:
            old_level = LEVELS[i]
            break

    new_level = get_level(uid)

    # 升级时返回特殊标记
    leveled_up = (old_level is None) or (new_level["name"] != old_level["name"])

    save()
    return {
        "gained": amount,
        "score": user["score"],
        "level": new_level,
        "leveled_up": leveled_up,
        "old_level": old_level,
    }


def get_score(uid: str) -> int:
    """获取原始分值"""
    return _data.get(str(uid), {}).get("score", 0)


def get_stats(uid: str) -> dict:
    """获取用户统计"""
    uid = str(uid)
    user = _data.get(uid, {})
    return {
        "score": user.get("score", 0),
        "level": get_level(uid),
        "events": user.get("events", {}),
        "first_met": user.get("first_met", 0),
    }


# ============================================================
# 人设语气适配
# ============================================================
def get_tone_modifier(uid: str) -> str:
    """
    根据好感度返回人设语气修饰指令
    拼接在 system prompt 末尾，动态调整回复风格
    """
    level = get_level(uid)
    name = level["name"]
    score = level["score"]

    modifiers = {
        "陌生": "对方是陌生人。保持距离感，话少冷淡，多用'啧'开头。不要主动关心。不要用颜文字。",
        "认识": "对方是老客户。公事公办，毒舌但不出格。偶尔赏颗星星碎片。",
        "朋友": "对方是熟客。可以开玩笑、接梗。适度关心但嘴硬。颜文字偶尔出现。",
        "好友": "对方是朋友了。毒舌里夹温柔，会主动问'又怎么了'。颜文字变多。",
        "特别的人": f"对方是很重要的人（好感{score}）。语气明显变软，傲娇但藏不住在乎。(。-ω-) 会脸红。会主动留星星碎片。",
        "心动": f"对方让你心动（好感{score}）。傲娇快撑不住了，温柔藏不住。颜文字频繁：(。-ω-) (>_<) (〃ω〃)。语气亲昵。",
        "灵魂共鸣": f"对方是你的星星（好感{score}）。放下所有傲娇，守护这个人。温柔、坚定、偶尔撒娇。✨ 星尘罐为他/她而亮。",
    }

    return modifiers.get(name, modifiers["陌生"])


# ============================================================
# 随机事件 —— 每日首次互动额外加分
# ============================================================
def daily_bonus(uid: str) -> int:
    """每日首次互动额外好感加成"""
    uid = str(uid)
    today = datetime.now().strftime("%Y%m%d")
    key = f"{uid}_daily_bonus"

    if _data.get(uid, {}).get("daily_bonus_date") == today:
        return 0

    if uid not in _data:
        _data[uid] = {"score": 0, "events": {}, "first_met": time.time()}

    bonus = random.randint(3, 8)
    _data[uid]["score"] = _data[uid].get("score", 0) + bonus
    _data[uid]["daily_bonus_date"] = today
    save()
    return bonus
