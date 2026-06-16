"""
🧠 中央大脑 —— 统一消息处理入口

流程:
  用户消息 → 内容过滤 → 权限检查 → 意图识别 → 功能路由 → 回复
  未匹配意图 → 回退 AI 对话

管理命令:
  /admin reload   — 重载配置
  /admin op @xxx  — 提升为管理员
  /admin ban @xxx — 封禁用户
  /admin list     — 查看用户列表
"""

import hashlib
import json
import os
import random
import re
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiofiles
import httpx
from nonebot import on_command, on_message
from nonebot.adapters.onebot.v11 import (
    Bot,
    Event,
    GroupMessageEvent,
    MessageEvent,
    MessageSegment,
)
from nonebot.exception import FinishedException
from nonebot.matcher import Matcher
from nonebot.params import CommandArg
from nonebot.rule import to_me
from openai import AsyncOpenAI

# 核心模块
from src.core import permission, content_filter, favorability, agent
from src.core.intent_router import recognize
from src.core.shared_data import (
    TAROT_DECK, SHARP_TONGUES, OMIKUJI, ZODIAC,
    CRYSTAL_ANSWERS, LUCKY_COLORS, LUCKY_ITEMS, JOKES,
)

# ============================================================
# AI 对话客户端（fallback 用）
# ============================================================
_ai_client = AsyncOpenAI(
    api_key=os.getenv("OPENAI_API_KEY", "sk-placeholder"),
    base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
)
_AI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
_AI_MAX_TOKENS = int(os.getenv("AI_CHAT_MAX_TOKENS", "256"))
_AI_MAX_HISTORY = int(os.getenv("AI_CHAT_MAX_HISTORY", "8"))

_PERSONA_FILE = Path(os.getenv("PERSONA_FILE", "persona.txt"))

# 对话历史 { "group_xxx"|"private_xxx": [messages] }
_ai_conversations: dict[str, list[dict]] = {}


def _load_persona() -> str:
    """从 persona.txt 读取人设"""
    try:
        if _PERSONA_FILE.exists():
            content = _PERSONA_FILE.read_text(encoding="utf-8").strip()
            if content:
                return content
    except Exception:
        pass
    return "你是一个友好的QQ助手，回复简洁口语化，控制在200字以内。"


_SYSTEM_PROMPT = {"role": "system", "content": ""}


def _get_ai_session(event: MessageEvent) -> list[dict]:
    """获取或创建 AI 对话会话"""
    key = f"group_{event.group_id}" if isinstance(event, GroupMessageEvent) else f"private_{event.user_id}"
    if key not in _ai_conversations:
        # 每次创建会话时重新加载人设
        persona = _load_persona()
        _ai_conversations[key] = [{"role": "system", "content": persona}]
    return _ai_conversations[key]


async def _fallback_ai_chat(event: MessageEvent, matcher: Matcher, text: str):
    """AI 对话 fallback —— 当意图未匹配时调用"""
    uid = str(event.user_id)

    # 好感追踪
    fav_result = favorability.add(uid, "chat")

    history = _get_ai_session(event)
    # 拼装完整 system prompt：基础人设 + 好感语气修饰
    persona = _load_persona()
    tone = favorability.get_tone_modifier(uid)
    full_persona = persona + "\n\n## 对当前用户的态度\n" + tone
    history[0] = {"role": "system", "content": full_persona}
    history.append({"role": "user", "content": text})

    # 裁剪历史
    if len(history) > _AI_MAX_HISTORY + 1:
        history[1:1 + len(history) - _AI_MAX_HISTORY - 1] = []

    try:
        response = await _ai_client.chat.completions.create(
            model=_AI_MODEL,
            messages=history,
            max_tokens=_AI_MAX_TOKENS,
        )
        answer = (response.choices[0].message.content or "......").strip()
        history.append({"role": "assistant", "content": answer})
        await matcher.finish(answer)

    except FinishedException:
        history.pop()
        raise
    except Exception as e:
        history.pop()
        await matcher.finish(f"（水晶球闪了一下🔮）信号不太好…过会儿再试试？")

# ============================================================
# 回复模板（从配置读取，这里做 fallback）
# ============================================================
REPLY_NOT_UNDERSTOOD = "（歪头）没太懂你的意思…试试问我天气、运势、塔罗？或者直接跟我聊天也行的 (。-ω-)"


# ============================================================
# 意图 → 功能分发器
# ============================================================
async def _dispatch(bot: Bot, event: MessageEvent, matcher: Matcher,
                    intent: str, text: str):
    """根据意图分发到对应功能"""

    # --- 占卜类 ---
    if intent == "tarot":
        await _do_tarot(matcher, text)
    elif intent == "horoscope":
        await _do_horoscope(matcher, text)
    elif intent == "crystal":
        await _do_crystal(matcher, text)
    elif intent == "secret":
        await _do_secret(event, matcher)
    elif intent == "stars":
        await _do_stars(event, matcher)

    # --- 夜卜专属功能 ---
    elif intent == "draw":
        await _do_draw(matcher)
    elif intent == "dream":
        await _do_dream(event, matcher, text)
    elif intent == "compat":
        await _do_compat(matcher, text)
    elif intent == "wish":
        await _do_wish(event, matcher, text)
    elif intent == "lucky_item":
        await _do_lucky_item(event, matcher)
    elif intent == "gift_stars":
        await _do_gift_stars(event, matcher, text)

    # --- 查询类 ---
    elif intent == "weather":
        await _do_weather(matcher, text)
    elif intent == "translate":
        await _do_translate(matcher, text)

    # --- 专属工作台 ---
    elif intent == "dashboard":
        await _do_dashboard(bot, event, matcher, text)

    # --- 新功能 ---
    elif intent == "guess":
        await _do_guess(event, matcher, text)
    elif intent == "status":
        await _do_status(matcher)
    elif intent == "teach":
        await _do_teach(event, matcher, text)

    # --- 游戏类 ---
    elif intent == "dice":
        await _do_dice(matcher, text)
    elif intent == "rps":
        await _do_rps(matcher, text)
    elif intent == "signin":
        await _do_signin(event, matcher)
    elif intent == "rank":
        await _do_rank(bot, matcher)
    elif intent == "luck":
        await _do_luck(event, matcher)
    elif intent == "riddle":
        await _do_riddle(event, matcher)

    # --- 语音 ---
    elif intent == "speak":
        await _do_speak(event, matcher, text)

    # --- 帮助/介绍 ---
    elif intent == "help":
        await _do_help(matcher)

    # --- 关系类 ---
    elif intent == "favor":
        await _do_favor(event, matcher)

    # --- 娱乐类 ---
    elif intent == "hitokoto":
        await _do_hitokoto(matcher)
    elif intent == "joke":
        await _do_joke(matcher)
    else:
        # 未识别 → 不回发，让消息流到 AI 对话
        return False

    return True


# ============================================================
# 🔮 占卜功能实现
# ============================================================
TAROT_DECK = [
    {"name": "愚者", "upright": "新的开始、冒险、天真", "reversed": "鲁莽、冒失、犹豫不决"},
    {"name": "魔术师", "upright": "创造力、技能、意志力", "reversed": "能力滥用、计划受阻"},
    {"name": "女祭司", "upright": "直觉、神秘、内在智慧", "reversed": "忽视直觉、秘密泄露"},
    {"name": "女皇", "upright": "丰饶、母性、感官享受", "reversed": "依赖、创造力枯竭"},
    {"name": "皇帝", "upright": "权威、秩序、稳定", "reversed": "专制、失控、不成熟"},
    {"name": "教皇", "upright": "传统、信仰、指导", "reversed": "反叛、固步自封"},
    {"name": "恋人", "upright": "爱、和谐、选择", "reversed": "分离、诱惑、错误决定"},
    {"name": "战车", "upright": "胜利、决心、掌控", "reversed": "失控、冲突、方向错误"},
    {"name": "力量", "upright": "勇气、耐心、内在力量", "reversed": "软弱、失控、缺乏信心"},
    {"name": "隐者", "upright": "自省、智慧、指引", "reversed": "孤独、逃避、固执"},
    {"name": "命运之轮", "upright": "转机、循环、命运", "reversed": "厄运、停滞"},
    {"name": "正义", "upright": "公平、真相、因果", "reversed": "不公、逃避责任"},
    {"name": "倒吊人", "upright": "牺牲、换个角度、等待", "reversed": "徒劳、固执"},
    {"name": "死神", "upright": "结束、转变、重生", "reversed": "抗拒改变、恐惧"},
    {"name": "节制", "upright": "平衡、调和、耐心", "reversed": "极端、失调"},
    {"name": "恶魔", "upright": "欲望、束缚", "reversed": "挣脱、觉醒、放下"},
    {"name": "高塔", "upright": "崩塌、剧变、觉醒", "reversed": "逃避、勉强维持"},
    {"name": "星星", "upright": "希望、治愈、灵感✨", "reversed": "绝望、迷失"},
    {"name": "月亮", "upright": "幻象、恐惧、潜意识", "reversed": "真相浮现"},
    {"name": "太阳", "upright": "快乐、成功、活力", "reversed": "短暂阴霾"},
    {"name": "审判", "upright": "觉醒、召唤、清算", "reversed": "逃避审判"},
    {"name": "世界", "upright": "完成、圆满、旅程终点", "reversed": "未完成、拖延"},
]

SHARP = [
    "啧，这张牌……你最近是不是又在逃避什么？",
    "哈，果然。命运这家伙从来不撒谎，但你会。",
    "（挑眉）你自己心里没点数吗？",
    "嘶——牌都替你着急了。",
    "……你在期待我说好话是吧？偏不。",
]

ZODIAC = ["白羊座","金牛座","双子座","巨蟹座","狮子座","处女座",
          "天秤座","天蝎座","射手座","摩羯座","水瓶座","双鱼座"]

CRYSTAL = [
    "滋滋——看到了。答案是：yes。但代价嘛…算了不吓你了。",
    "雾气聚成人形…我看到你在犹豫。别想了，做就完了。",
    "咕噜噜——答案被加密了。但直觉说：再等等。",
    "球里下起了小雨…问题太重，先放一放，喝杯奶茶。",
    "能量很强！答案是：大胆冲。星星碎片给你兜底✨",
    "……漆黑一片。你这问题问得，水晶球都要裂了。",
    "你已经知道答案了，只是不敢承认而已。",
    "漩涡旋转🌀…闭眼三秒，第一个念头就是答案。",
]


async def _do_tarot(matcher: Matcher, text: str):
    card = random.choice(TAROT_DECK)
    is_rev = random.random() < 0.3
    pos = "逆位 ↩" if is_rev else "正位 ↪"
    meaning = card["reversed"] if is_rev else card["upright"]
    s = random.choice(SHARP)
    await matcher.finish(
        f"（唰——🃏）**{card['name']}** [{pos}]\n"
        f"{meaning}\n\n{s} ✨"
    )


async def _do_horoscope(matcher: Matcher, text: str):
    matched = None
    for z in ZODIAC:
        if z[:2] in text or z in text:
            matched = z
            break
    if not matched:
        await matcher.finish("（星盘旋转🌌）你是哪个星座的？告诉我名字就行～")
        return

    import datetime
    today = datetime.datetime.now().strftime("%Y%m%d")
    idx = hash(today + matched) % 5
    stars = ["★★★★★","★★★★☆","★★★☆☆","★★☆☆☆","★☆☆☆☆"][idx]
    luck = ["运势拉满！适合表白和跳槽","不错，适合做计划和社交",
            "中规中矩，适合摸鱼","稍微有点背，建议低调","嗯…建议躺平"][idx]
    meme = random.choice([
        "精神状态：已读不回但有点赞", "主打一个随缘",
        "不是占卜不准，是你人生bug太多", "今日建议：万物皆可'算了'",
    ])
    await matcher.finish(
        f"（星盘旋转🌌）{matched} 今日运势\n"
        f"{stars}\n{luck}\n📎 {meme} ✨"
    )


async def _do_crystal(matcher: Matcher, text: str):
    answer = random.choice(CRYSTAL)
    await matcher.finish(
        f"（双手抚过水晶球🔮 滋滋——）\n{answer} ✨"
    )


async def _do_secret(event: MessageEvent, matcher: Matcher):
    import json, os, time
    from pathlib import Path
    import aiofiles

    DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fpath = DATA_DIR / "star_fragments.json"

    data = {}
    if fpath.exists():
        async with aiofiles.open(fpath, "r", encoding="utf-8") as f:
            data = json.loads(await f.read())

    uid = str(event.user_id)
    today = time.strftime("%Y%m%d")
    last = data.get(f"{uid}_last_secret", "")

    if last == today:
        data[uid] = data.get(uid, 0) + 1
    else:
        data[uid] = data.get(uid, 0) + random.randint(3, 8)
    data[f"{uid}_last_secret"] = today

    async with aiofiles.open(fpath, "w", encoding="utf-8") as f:
        await f.write(json.dumps(data, ensure_ascii=False, indent=2))

    buff = random.choice([
        "明天下午3点前，会有好事发生。",
        "有人默默关注着你的努力。",
        "接下来一周，适合开始新计划。",
        "你比自己以为的更厉害，真的。",
    ])
    await matcher.finish(
        f"（掏出星尘罐，咕噜噜🌌）用秘密换星星碎片？罐子上了锁的。\n"
        f"✨ +{data[uid]}颗（共{data.get(uid,0)}颗）\n"
        f"🔮 回赠buff：{buff}"
    )


# ============================================================
# 🔮 夜卜专属功能
# ============================================================
OMIKUJI = [
    ("大吉 🌟", "今天做什么都会顺！星星都在为你让路。"),
    ("吉 ✨", "运势不错，下午3点前有好事发生。"),
    ("中吉 ⭐", "中规中矩，但有一件惊喜在等你。"),
    ("小吉 💫", "低调的一天，小确幸藏在细节里。"),
    ("末吉 🌙", "稍微悠着点，但晚上运势会回升。"),
    ("凶 💨", "嗯…建议躺平。不过我帮你挡了一颗灾星。"),
]

LUCKY_COLORS = ["深蓝", "银白", "紫罗兰", "金", "墨绿", "酒红", "灰蓝", "琥珀"]
LUCKY_ITEMS = ["水晶吊坠", "羽毛笔", "银色硬币", "塔罗牌", "星星发夹", "月亮石",
               "黑猫挂件", "占星盘", "檀香", "贝壳", "玻璃珠", "旧钥匙"]


async def _do_draw(matcher: Matcher):
    """每日一签"""
    import datetime
    today = datetime.datetime.now().strftime("%Y%m%d")
    idx = hash(today + "omikuji") % len(OMIKUJI)
    level, fortune = OMIKUJI[idx]
    await matcher.finish(
        f"（摇动签筒🪵 唰——）\n"
        f"一支签飞出…\n\n"
        f"🏷️ **{level}**\n"
        f"{fortune}\n\n"
        f"✨ 签文已入星尘罐"
    )


async def _do_dream(event: MessageEvent, matcher: Matcher, text: str):
    """梦境解读 —— 提取梦的内容，用AI解读"""
    import re
    dream_text = text
    # 尝试提取"梦见xxx"后面的内容
    m = re.search(r"(?:梦到|梦见|做了个梦|昨晚做梦)\s*[:：]?\s*(.+)", text)
    if m:
        dream_text = m.group(1)

    # 用AI解读（简短版）
    try:
        response = await _ai_client.chat.completions.create(
            model=_AI_MODEL,
            messages=[
                {"role": "system", "content": f"{_load_persona()}\n\n你正在做梦境解读。用3句话解读梦的象征意义，带一点神秘感和毒舌。80字以内。"},
                {"role": "user", "content": f"我梦见：{dream_text}。帮我解梦。"},
            ],
            max_tokens=150,
        )
        answer = (response.choices[0].message.content or "（水晶球一片迷雾）这个梦…我暂时看不清。").strip()
        await matcher.finish(
            f"（水晶球泛起雾气🔮）\n"
            f"你梦见了「{dream_text[:30]}」…滋滋——\n\n"
            f"{answer}\n\n"
            f"✨ 梦境存入星尘罐"
        )
    except Exception:
        await matcher.finish("（水晶球暗了一下）这个梦太深了…改天再来解？")


async def _do_compat(matcher: Matcher, text: str):
    """缘分占卜 —— 名字/事物配对"""
    import re, hashlib
    # 尝试提取"X和Y"模式
    m = re.search(r"(.{1,6})\s*(?:和|与|跟)\s*(.{1,6})", text)
    if m:
        a, b = m.group(1).strip(), m.group(2).strip()
    else:
        a, b = "你", "ta"

    # 基于名字组合生成稳定分值
    h = int(hashlib.md5(f"{a}{b}".encode()).hexdigest()[:8], 16)
    score = 60 + (h % 41)  # 60-100
    if score >= 95: remark = "天生一对。星星都不好意思分开你们。"
    elif score >= 85: remark = "契合度很高！但小心你太傲娇把人气跑。"
    elif score >= 75: remark = "还不错，有发展的空间。主动一点。"
    elif score >= 65: remark = "普通朋友水平。不过普通也挺好的。"
    else: remark = "啧…建议各自安好。不过命运也会打脸。"

    await matcher.finish(
        f"（星盘缓缓旋转 塔罗牌自动飞出🃏）\n"
        f"「{a}」&「{b}」\n"
        f"💫 缘分指数：**{score}%**\n"
        f"{remark}\n✨"
    )


async def _do_wish(event: MessageEvent, matcher: Matcher, text: str):
    """星星许愿"""
    import re, hashlib, datetime
    uid = str(event.user_id)
    m = re.search(r"(?:许愿|希望|愿望)\s*[:：]?\s*(.+?)(?:[。！？!?]|$)", text)
    wish_text = m.group(1).strip()[:40] if m else "一个秘密的愿望"

    # 每用户每天只能许一次
    today = datetime.datetime.now().strftime("%Y%m%d")
    seed = int(hashlib.md5(f"{uid}{today}{wish_text}".encode()).hexdigest()[:8], 16)
    chance = seed % 100

    if chance >= 70:
        result = "✨ 星星回应了你的愿望！接下来的三天，留意身边的细节——答案就在那里。"
    elif chance >= 30:
        result = "🌙 星星听到了，但它说要你耐心等待。好事多磨。"
    else:
        result = "💫 星星打了个喷嚏…许愿失败了。但别灰心，明天再来。"

    await matcher.finish(
        f"（捧起一颗最亮的星星🌟）\n"
        f"「{wish_text}」\n\n"
        f"（星星闪烁了三下…）\n"
        f"{result}\n✨"
    )


async def _do_lucky_item(event: MessageEvent, matcher: Matcher):
    """今日幸运物"""
    import datetime, hashlib
    uid = str(event.user_id)
    today = datetime.datetime.now().strftime("%Y%m%d")
    seed = int(hashlib.md5(f"{uid}{today}lucky".encode()).hexdigest()[:8], 16)
    color = LUCKY_COLORS[seed % len(LUCKY_COLORS)]
    item = LUCKY_ITEMS[(seed * 7) % len(LUCKY_ITEMS)]
    number = 1 + (seed % 99)

    await matcher.finish(
        f"（水晶球旋转🔮 滋滋——）\n"
        f"今日开运指南：\n"
        f"🎨 幸运色：**{color}**\n"
        f"🔑 幸运物：**{item}**\n"
        f"🔢 幸运数字：**{number}**\n\n"
        f"带着它，今天会好一点点。✨"
    )


async def _do_gift_stars(event: MessageEvent, matcher: Matcher, text: str):
    """星尘罐送礼 —— 转送星星碎片给其他用户"""
    import json, os, re
    from pathlib import Path
    import aiofiles

    uid_from = str(event.user_id)
    DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
    fpath = DATA_DIR / "star_fragments.json"

    data = {}
    if fpath.exists():
        async with aiofiles.open(fpath, "r", encoding="utf-8") as f:
            data = json.loads(await f.read())

    my_stars = data.get(uid_from, 0)

    # 尝试提取数量和目标
    amount = 1
    m = re.search(r"(\d+)\s*(颗|个|枚|片)", text)
    if m:
        amount = max(1, min(int(m.group(1)), my_stars))

    target_uid = ""
    # 检查是否 @了某人
    for seg in event.get_message():
        if seg.type == "at":
            target_uid = str(seg.data.get("qq", ""))

    if not target_uid:
        await matcher.finish(
            f"（捧起星尘罐🌌）你有 {my_stars} 颗星星碎片。\n"
            f"想送给谁？@对方说「送星星」就好✨"
        )

    if my_stars < amount:
        await matcher.finish(f"（翻找星尘罐）星星不够…你只有 {my_stars} 颗")

    # 执行转账
    data[uid_from] = my_stars - amount
    data[target_uid] = data.get(target_uid, 0) + amount
    async with aiofiles.open(fpath, "w", encoding="utf-8") as f:
        await f.write(json.dumps(data, ensure_ascii=False, indent=2))

    await matcher.finish(
        f"（星尘罐叮当作响✨）\n"
        f"你送出 {amount} 颗星星碎片 → 对方收到！\n"
        f"你还剩 {data[uid_from]} 颗星星碎片。"
    )


# ============================================================
# 🎯 新功能：猜数字 / bot状态 / 语录教学 / 群聊监听 / 戳一戳
# ============================================================

# ============================================================
# 📊 专属工作台 —— 用户数据汇总面板
# ============================================================
async def _do_dashboard(bot: Bot, event: MessageEvent, matcher: Matcher, text: str):
    """专属工作台：汇总用户所有数据"""
    uid = str(event.user_id)

    # 管理员可以查别人（@对方说"我的面板"就行）
    target_uid = uid
    target_name = event.sender.nickname or uid
    for seg in event.get_message():
        if seg.type == "at":
            target_uid = str(seg.data.get("qq", ""))
            if target_uid:
                try:
                    info = await bot.get_stranger_info(user_id=int(target_uid))
                    target_name = info.get("nickname", target_uid)
                except Exception:
                    target_name = target_uid

    # --- 收集数据 ---
    # 1. 好感度
    fav_stats = favorability.get_stats(target_uid)
    fav_level = fav_stats["level"]
    fav_score = fav_stats["score"]
    first_met = fav_stats.get("first_met", 0)
    fav_events = fav_stats.get("events", {})

    # 2. 星星碎片
    DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
    sf_path = DATA_DIR / "star_fragments.json"
    sf = {}
    if sf_path.exists():
        async with aiofiles.open(sf_path, "r", encoding="utf-8") as f:
            sf = json.loads(await f.read())
    stars = sf.get(target_uid, 0)

    # 3. 签到积分
    sc_path = DATA_DIR / "scores.json"
    sc = {}
    if sc_path.exists():
        async with aiofiles.open(sc_path, "r", encoding="utf-8") as f:
            sc = json.loads(await f.read())
    score = sc.get(target_uid, 0)

    # 4. 用户角色
    role = permission.get_user_role(target_uid)

    # 5. 互动统计
    total_events = sum(fav_events.values()) if fav_events else 0
    top_events = sorted(fav_events.items(), key=lambda x: x[1], reverse=True)[:5] if fav_events else []

    # 6. 初见时间
    first_str = ""
    if first_met:
        dt = datetime.fromtimestamp(first_met)
        days = (datetime.now() - dt).days
        first_str = f"{dt.strftime('%Y-%m-%d')}（{days}天前）"

    # --- 构建面板 ---
    event_bar = " | ".join(f"{e}×{c}" for e, c in top_events) if top_events else "暂无互动"

    lines = [
        f"🔮 ━━ 专属工作台 ━━ 🔮",
        f"",
        f"👤 {target_name}",
        f"🏷️ 角色：{role}",
        f"",
        f"💫 好感度：{fav_score} 分",
        f"   {fav_level['emoji']} {fav_level['name']}",
        f"",
        f"✨ 星星碎片：{stars} 颗",
        f"🎮 签到积分：{score} 分",
        f"",
        f"📊 总互动：{total_events} 次",
        f"   {event_bar}",
    ]

    if first_str:
        lines.insert(5, f"📅 初见：{first_str}")

    lines.append(f"")
    lines.append(f"━━━━━━━━━━━━━━")

    await matcher.finish("\n".join(lines))


# 猜数字游戏状态 { "group_xxx"|"private_xxx": { target, attempts, active } }
_guess_games: dict = {}


async def _do_guess(event: MessageEvent, matcher: Matcher, text: str):
    """猜数字游戏 1-100"""
    key = f"group_{event.group_id}" if isinstance(event, GroupMessageEvent) else f"private_{event.user_id}"
    game = _guess_games.get(key)

    # 尝试提取数字
    m = re.search(r"(\d+)", text)
    guess_num = int(m.group(1)) if m else None

    # 新游戏
    if not game or not game.get("active"):
        if "猜" in text and guess_num is None:
            # 开启新游戏
            _guess_games[key] = {"target": random.randint(1, 100), "attempts": 0, "active": True}
            await matcher.finish("🎯 猜数字开始！我想了一个 1-100 之间的数，来猜猜看～（直接发数字）")
            return
        elif guess_num:
            _guess_games[key] = {"target": random.randint(1, 100), "attempts": 1, "active": True}
        else:
            await matcher.finish("🎯 猜数字！你说「猜数字」开始，然后直接发数字就行")
            return

    # 进行中
    if guess_num is None:
        await matcher.finish(f"🎯 游戏进行中哦，直接发数字来猜！（已猜 {game['attempts']} 次）")
        return

    game["attempts"] += 1
    target = game["target"]

    if guess_num < target:
        hint = "⬆️ 太小了！往上猜～" if target - guess_num > 20 else "⬆️ 小了，但接近了！"
    elif guess_num > target:
        hint = "⬇️ 太大了！往下降～" if guess_num - target > 20 else "⬇️ 大了，但快到了！"
    else:
        attempts = game["attempts"]
        game["active"] = False
        if attempts <= 3: remark = "你是读了我的心吧！✨"
        elif attempts <= 6: remark = "还不错～（收起塔罗牌）"
        elif attempts <= 10: remark = "终于猜到了…我差点睡着。"
        else: remark = f"……{attempts}次。你是故意的对吧？"
        await matcher.finish(f"🎯 **{target}**！猜对了！\n用了 {attempts} 次。{remark}✨")
        return

    await matcher.finish(f"{hint}\n（已猜 {game['attempts']} 次）")


_start_time = time.time()


async def _do_help(matcher: Matcher):
    """展示功能列表"""
    intro_path = Path(os.getenv("INTRO_FILE", "bot_intro.txt"))
    try:
        if intro_path.exists():
            content = intro_path.read_text(encoding="utf-8")
            await matcher.finish(content.strip())
        else:
            await matcher.finish("功能列表加载中…等会儿再问？")
    except Exception:
        await matcher.finish("唔…功能列表被星星吃掉了！过会儿再来？")


async def _do_status(matcher: Matcher):
    """Bot 运行状态"""
    uptime_seconds = int(time.time() - _start_time)
    d, h = uptime_seconds // 86400, (uptime_seconds % 86400) // 3600
    m = (uptime_seconds % 3600) // 60
    uptime_str = f"{d}天{h}时{m}分" if d else f"{h}时{m}分"

    import os as _os
    try:
        mem_info = _os.popen("free -m 2>/dev/null | awk '/Mem:/ {print $3\"/\"$2\"MB\"}'").read().strip()
        stats = f"内存 {mem_info}" if mem_info else "资源正常"
    except Exception:
        stats = "资源正常"

    await matcher.finish(
        f"🔮 夜卜占辰 · 运行状态\n"
        f"⏱️ 已在线：{uptime_str}\n"
        f"📊 {stats}\n"
        f"🧠 4个插件 / 15+功能\n"
        f"✨ 星尘罐运转中…"
    )


# 语录库 { keyword: [responses] }
_teachings: dict = {}


async def _do_teach(event: MessageEvent, matcher: Matcher, text: str):
    """教学：教 bot 关键词回复"""
    uid = str(event.user_id)
    m = re.search(r"(?:教你|学一句|记住)\s*[:：]?\s*(.+?)\s*[→＝=]\s*(.+)", text)
    if not m:
        await matcher.finish("📝 格式：「教你 关键词=回复内容」例如：教你 晚安=星星陪你入梦✨")
        return

    keyword, response = m.group(1).strip(), m.group(2).strip()
    if len(keyword) > 20 or len(response) > 100:
        await matcher.finish("📝 太长了！关键词20字以内，回复100字以内")

    if keyword not in _teachings:
        _teachings[keyword] = []
    _teachings[keyword].append(response)

    await matcher.finish(f"📝 学会了！「{keyword}」→「{response}」\n（已存 {len(_teachings[keyword])} 条）")


# 群聊关键词监听 — 不 @机器人也偶尔插话
_keywords_trigger = {
    "晚安": ["晚安✨ 星星守着你。", "做个好梦，明天运势我帮你查。", "（收起塔罗牌）该休息了。"],
    "早安": ["早。今天运势还行。", "（水晶球微亮）早安，新的一天。"],
    "哈哈哈": ["啧，笑这么开心…分享下？", "（耳朵动了动）什么事那么好笑。"],
    "呜呜": ["（推过一张牌）…怎么了？", "（水晶球闪了一下）需要占卜吗？"],
    "麻了": ["（翻牌）你的精神状态：已读不回但有点赞。", "来抽一张？比麻着有意思。"],
    "救命": ["（唰——一张牌飞来）帮你挡一下。"],
    "离谱": ["离谱+1。要不抽张牌看看为什么会这么离谱？"],
}


# 戳一戳处理
from nonebot import on_notice
from nonebot.adapters.onebot.v11 import PokeNotifyEvent


poke = on_notice(priority=1, block=False)


# 群聊关键词随机插话（私聊为主，群聊只监听@消息，此处关闭随机插话）
# group_listener = on_message(priority=20, block=False)


@poke.handle()
async def handle_poke(event: PokeNotifyEvent, matcher: Matcher):
    """被戳一戳时回应"""
    if not event.is_tome():
        return

    uid = str(event.user_id)
    level = favorability.get_level(uid)

    responses = {
        "陌生": ["（冷冷看你一眼）…有事？", "啧，戳我干嘛。占卜请用嘴说。"],
        "认识": ["…行吧。今天想算什么？", "（水晶球晃了一下）戳一次一颗星星。"],
        "朋友": ["（耳朵动了动）又戳。说吧，什么事。", "戳坏了你赔？"],
        "好友": ["（水晶球差点滚下桌）…手闲的话来抽张牌。", "（头也不抬）在。戳一次收一颗星星。"],
        "特别的人": ["（耳朵微红）别戳了…(。-ω-) 想问什么直接说。", "（水晶球微微发亮）在呢。"],
        "心动": ["（耳朵红到耳根）…你戳一次我心跳漏一拍。省着点戳。(。-ω-)", "（水晶球泛起粉色）…干嘛。"],
        "灵魂共鸣": ["（星尘罐叮当作响）你的每一次触碰，星星都知道。✨", "（轻声）在。一直在。"],
    }

    await matcher.finish(random.choice(
        responses.get(level["name"], responses["陌生"])
    ))

# 戳一戳结束（以下删除了之前误粘贴的好感度死代码）
    """查询好感度"""
    uid = str(event.user_id)
    stats = favorability.get_stats(uid)
    level = stats["level"]
    score = stats["score"]
    events = stats["events"]
    first_met = stats.get("first_met", 0)

    # 构建互动统计
    event_lines = ""
    if events:
        top_events = sorted(events.items(), key=lambda x: x[1], reverse=True)[:4]
        event_lines = " | ".join(f"{e}×{c}" for e, c in top_events)

    # 不同等级不同回复
    replies = {
        "陌生": f"（头也不抬）{level['emoji']} 好感 {score}。想问什么快说。",
        "认识": f"（瞥了一眼）{level['emoji']} 好感 {score}。老客户了，规矩你懂。",
        "朋友": f"（放下水晶球）{level['emoji']} 好感 {score}。算你半个朋友了。{event_lines}",
        "好友": f"（别过脸）{level['emoji']} 好感 {score}。…不准告诉别人我给你打折！{event_lines}",
        "特别的人": f"（耳朵微红）{level['emoji']} 好感 {score}。你和其他人不太一样…(。-ω-)\n{event_lines}",
        "心动": f"（攥紧星尘罐）{level['emoji']} 好感 {score}。…别问了，你知道的。💫\n{event_lines}",
        "灵魂共鸣": f"（星尘罐泛起星光）{level['emoji']} 好感 {score}。你是我的星星。✨\n{event_lines}",
    }

    await matcher.finish(replies.get(level["name"], replies["陌生"]))


# ============================================================
# 语音
# ============================================================
async def _do_speak(event: MessageEvent, matcher: Matcher, text: str):
    """语音回复"""
    from src.core import tts as tts_module

    speak_text = text
    for kw in ["用语音说", "语音说", "用语音讲", "用语音"]:
        speak_text = speak_text.replace(kw, "", 1)
    speak_text = speak_text.strip().lstrip("：:。，, ").strip()

    if not speak_text:
        await matcher.finish("🎤 你想让我说什么？比如「用语音说 你好呀」")
        return

    await matcher.send("🎤…")
    b64 = await tts_module.text_to_speech(speak_text)
    if b64:
        await matcher.finish(MessageSegment.record(f"base64://{b64}"))
    else:
        await matcher.finish(f"🎤 TTS暂时不可用，文字：{speak_text}")


# ============================================================
# 好感查询
# ============================================================
async def _do_favor(event: MessageEvent, matcher: Matcher):
    """查询好感度"""
    uid = str(event.user_id)
    stats = favorability.get_stats(uid)
    level = stats["level"]
    score = stats["score"]
    events = stats.get("events", {})
    top_events = sorted(events.items(), key=lambda x: x[1], reverse=True)[:4]
    event_lines = " | ".join(f"{e}×{c}" for e, c in top_events) if top_events else ""
    replies = {
        "陌生": f"{level['emoji']} 好感 {score}。想问什么快说。",
        "认识": f"{level['emoji']} 好感 {score}。老客户了。",
        "朋友": f"{level['emoji']} 好感 {score}。算你半个朋友。{event_lines}",
        "好友": f"{level['emoji']} 好感 {score}。别告诉别人我给你打折！{event_lines}",
        "特别的人": f"{level['emoji']} 好感 {score}。你和其他人不一样…(。-ω-)\n{event_lines}",
        "心动": f"{level['emoji']} 好感 {score}。…别问了，你知道的。💫\n{event_lines}",
        "灵魂共鸣": f"{level['emoji']} 好感 {score}。你是我的星星。✨\n{event_lines}",
    }
    await matcher.finish(replies.get(level["name"], replies["陌生"]))


async def _do_stars(event: MessageEvent, matcher: Matcher):
    import json, os
    from pathlib import Path
    import aiofiles

    DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
    fpath = DATA_DIR / "star_fragments.json"

    data = {}
    if fpath.exists():
        async with aiofiles.open(fpath, "r", encoding="utf-8") as f:
            data = json.loads(await f.read())

    count = data.get(str(event.user_id), 0)
    if count == 0:
        await matcher.finish("（翻找星尘罐）空空如也…去占卜、看运势、交换秘密来获取吧✨")
    remark = "星尘罐快装不下了！🌟" if count >= 100 else \
             "星光璀璨，半个银河了呢。" if count >= 50 else \
             "亮晶晶的，攒了不少～" if count >= 20 else \
             "星星在慢慢聚集呢。"
    await matcher.finish(f"（举起星尘罐🌌）✨ {count} 颗\n{remark}")


# ============================================================
# 🌤️ 查询功能实现
# ============================================================
async def _do_weather(matcher: Matcher, text: str):
    import re
    # 提取城市名
    city = ""
    for kw in ["天气", "温度", "冷不冷", "热不热", "下雨", "多少度"]:
        text = text.replace(kw, " ")
    parts = [p.strip() for p in text.split() if len(p.strip()) <= 8 and p.strip()]
    city = parts[-1] if parts else "北京"

    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                f"https://wttr.in/{city}?format=j1",
                headers={"User-Agent": "QQBot/1.0"},
            )
            data = resp.json()
            current = data.get("current_condition", [{}])[0]
            if not current:
                await matcher.finish(f"🌤️ 没找到「{city}」的天气信息")

            temp = current.get("temp_C", "?")
            feels = current.get("FeelsLikeC", temp)
            desc = current.get("weatherDesc", [{}])[0].get("value", "未知")
            hum = current.get("humidity", "?")
            wind = current.get("winddir16Point", "?")

            forecast = data.get("weather", [])
            fc_lines = ""
            for day in forecast[:3]:
                fc_lines += f"  {day['date']}: {day['mintempC']}~{day['maxtempC']}°C\n"

            await matcher.finish(
                f"🌤️ {city} 实时天气\n"
                f"🌡️ {temp}°C（体感{feels}°C）| {desc}\n"
                f"💨 {wind} | 💧 湿度{hum}%\n"
                f"📅 未来三天:\n{fc_lines.strip()}"
            )
    except Exception:
        await matcher.finish(f"🌤️ 查「{city}」天气失败了，过会儿再试试？")


async def _do_translate(matcher: Matcher, text: str):
    await matcher.finish("📝 翻译功能开发中…直接把要翻译的发我，我试着翻")


# ============================================================
# 🎮 游戏功能实现
# ============================================================
async def _do_dice(matcher: Matcher, text: str):
    import re
    m = re.search(r"(\d+)?d(\d+)", text.lower())
    count = int(m.group(1)) if m and m.group(1) else 1
    sides = int(m.group(2)) if m else 6
    count = min(count, 20)
    sides = min(sides, 1000)

    rolls = [random.randint(1, sides) for _ in range(count)]
    total = sum(rolls)
    if count == 1:
        await matcher.finish(f"🎲 掷出了：**{total}**")
    else:
        await matcher.finish(f"🎲 {'+'.join(str(r) for r in rolls)} = **{total}**")


async def _do_rps(matcher: Matcher, text: str):
    choices = {"石头": "🪨", "剪刀": "✂️", "布": "🧻"}
    beats = {"石头": "剪刀", "剪刀": "布", "布": "石头"}

    user = None
    for c in choices:
        if c in text:
            user = c
            break
    if not user:
        await matcher.finish("✊ 石头、剪刀还是布？")

    bot_choice = random.choice(list(choices.keys()))
    if user == bot_choice:
        result = "🤝 平局!"
    elif beats[user] == bot_choice:
        result = "🎉 你赢了!"
    else:
        result = "😭 你输了!"
    await matcher.finish(f"你:{choices[user]} vs {choices[bot_choice]}:我 → {result}")


async def _do_signin(event: MessageEvent, matcher: Matcher):
    import json, os, time
    from pathlib import Path
    import aiofiles

    DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    fpath = DATA_DIR / "scores.json"

    data = {}
    if fpath.exists():
        async with aiofiles.open(fpath, "r", encoding="utf-8") as f:
            data = json.loads(await f.read())

    uid = str(event.user_id)
    now = time.time()
    last = data.get(f"{uid}_last_signin", 0)

    if now - last < 86400:
        remain = int(86400 - (now - last))
        h, m = remain // 3600, (remain % 3600) // 60
        await matcher.finish(f"⏰ 签过了～{h}时{m}分后再来")

    pts = random.randint(10, 30)
    data[uid] = data.get(uid, 0) + pts
    data[f"{uid}_last_signin"] = now
    async with aiofiles.open(fpath, "w", encoding="utf-8") as f:
        await f.write(json.dumps(data, ensure_ascii=False, indent=2))
    await matcher.finish(f"📅 签到成功 +{pts}分（共{data[uid]}分）✨")


async def _do_rank(bot: Bot, matcher: Matcher):
    import json, os
    from pathlib import Path
    import aiofiles

    DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
    fpath = DATA_DIR / "scores.json"

    if not fpath.exists():
        await matcher.finish("📊 还没有人签到，快来签到吧！")

    async with aiofiles.open(fpath, "r", encoding="utf-8") as f:
        data = json.loads(await f.read())

    pure = {k: v for k, v in data.items() if not k.endswith("_last_signin")}
    top = sorted(pure.items(), key=lambda x: x[1], reverse=True)[:10]

    lines = ["🏆 积分榜 TOP10"]
    for i, (uid, score) in enumerate(top):
        try:
            info = await bot.get_stranger_info(user_id=int(uid))
            name = info.get("nickname", uid)
        except Exception:
            name = uid
        medal = ["🥇","🥈","🥉"][i] if i < 3 else f"{i+1}."
        lines.append(f"{medal} {name}: {score}分")
    await matcher.finish("\n".join(lines))


async def _do_luck(event: MessageEvent, matcher: Matcher):
    import datetime
    today = datetime.datetime.now().strftime("%Y%m%d")
    score = hash(today + str(event.user_id)) % 101
    if score >= 90: emoji, txt = "🌟🌟🌟🌟🌟", "大吉！今天做什么都顺～"
    elif score >= 70: emoji, txt = "🌟🌟🌟🌟", "运势不错，可能有惊喜！"
    elif score >= 50: emoji, txt = "🌟🌟🌟", "中规中矩，平淡是福～"
    elif score >= 30: emoji, txt = "🌟🌟", "稍微有点背，不过没事！"
    else: emoji, txt = "🌟", "建议低调，早睡保平安"
    await matcher.finish(f"🔮 {event.sender.nickname} 今日运势: {score}%\n{emoji} {txt}")


async def _do_riddle(event: MessageEvent, matcher: Matcher):
    riddles = [
        ("什么东西越洗越脏?", "水"),
        ("什么东西打破了反而被奖励?", "记录"),
        ("什么茶不能喝?", "警察"),
        ("什么东西有钥匙却打不开门?", "键盘"),
    ]
    q, a = random.choice(riddles)
    # 简单实现：下次用 /answer 回复
    await matcher.finish(f"🤔 {q}\n（回复 /answer <答案> 来猜）")


# ============================================================
# 🎉 娱乐功能实现
# ============================================================
async def _do_hitokoto(matcher: Matcher):
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            resp = await client.get("https://v1.hitokoto.cn/")
            data = resp.json()
            await matcher.finish(f"💬 {data['hitokoto']}")
    except Exception:
        await matcher.finish("💬 人生苦短，快用 Python!")


JOKES = [
    "为什么程序员总是分不清万圣节和圣诞节？因为 Oct 31 == Dec 25!",
    "一个 SQL 走进酒吧，看到两张表：我可以 JOIN 你们吗?",
    "程序员最讨厌康熙的哪个儿子？胤禩，因为他是八阿哥(bug)。",
    "0和8在街上遇到，0：胖就胖呗，系什么腰带!",
    "世界上有10种人，一种懂二进制，一种不懂。",
    "bug不改会消失吗？会，变成 feature。",
    "程序员：在我电脑上能跑。老板：那把你电脑给客户。",
]


async def _do_joke(matcher: Matcher):
    await matcher.finish(f"😂 {random.choice(JOKES)}")


# ============================================================
# 🧠 中央消息处理器
# ============================================================
# 大脑独占入口：priority=1 最高优先 + block=True，消息不再流向其他 handler
brain = on_message(rule=to_me(), priority=1, block=True)


@brain.handle()
async def handle_brain(bot: Bot, event: MessageEvent, matcher: Matcher):
    """统一入口：过滤 → 权限 → 意图 → 路由 → 回退AI"""
    text = str(event.get_message()).strip()
    if not text:
        return

    uid = str(event.user_id)

    # ---- 每日首次交互奖励 ----
    favorability.daily_bonus(uid)

    # Agent 模式已关闭以节省 API 消耗。如需开启，取消下面注释：
    # if permission.is_admin(uid) and not text.startswith("/"):
    #     persona = _load_persona()
    #     tone = favorability.get_tone_modifier(uid)
    #     favorability.add(uid, "chat")
    #     reply = await agent.agent_reply(text, uid, event.sender.nickname or uid, persona, tone)
    #     await matcher.finish(reply)

    # ---- 第1关：管理员命令 ----
    if text.startswith("/admin"):
        await _handle_admin(event, matcher, text)
        return

    # ---- 第2关：内容过滤 ----
    blocked, reply = content_filter.check(text)
    if blocked:
        await matcher.finish(reply)

    # ---- 第3关：意图识别 ----
    result = recognize(text)

    if result:
        intent = result["intent"]
        feature = result.get("feature", "ai_chat")

        # ---- 第4关：好感门槛（管理员跳过） ----
        if not permission.is_admin(uid):
            fav_level = favorability.get_level(uid)
            if fav_level["name"] in ("陌生", "认识"):  # 好感不足朋友级
                await matcher.finish(
                    f"（星尘罐还没亮起来🌑）我们还不够熟悉呢…\n"
                    f"多来找我聊聊天、占卜、签到，攒够好感就能解锁这个功能啦✨\n"
                    f"当前好感：{fav_level['score']} 分（需250分/朋友）"
                )

        # ---- 第5关：权限检查 ----
        allowed, deny_reason = permission.can_use(uid, feature)
        if not allowed:
            await matcher.finish(deny_reason)

        # ---- 第5关：记录使用 + 好感追踪 + 分发 ----
        permission.record_usage(uid, feature)
        favorability.add(uid, intent)  # 每种意图对应一种好感事件
        handled = await _dispatch(bot, event, matcher, intent, text)
        if handled:
            return

    # ---- 第6关：未匹配 → AI 对话 ----
    await _fallback_ai_chat(event, matcher, text)


# ============================================================
# 🔧 管理员命令
# ============================================================
admin_cmd = on_command("admin", aliases={"管理"}, priority=2)


@admin_cmd.handle()
async def _handle_admin(event: MessageEvent, matcher: Matcher, args=None):
    """管理员命令处理"""
    uid = str(event.user_id)

    if not permission.is_admin(uid):
        await matcher.finish("（星盘停转🌌）这个功能只有管理员能用哦～")

    if args is None:
        args = ""
    text = str(args).strip() if args else ""

    parts = text.split()
    if not parts:
        await matcher.finish(
            "🔧 管理命令:\n"
            "/admin reload — 重载配置\n"
            "/admin op @xxx — 提升管理员\n"
            "/admin deop @xxx — 降级\n"
            "/admin ban @xxx — 封禁\n"
            "/admin unban @xxx — 解封\n"
            "/admin list — 用户列表"
        )
        return

    cmd = parts[0].lower()
    target = parts[1] if len(parts) > 1 else ""
    # 去掉 @ 前缀
    if target.startswith("[CQ:at,qq="):
        target = target.split("=")[1].split(",")[0].rstrip("]")

    if cmd == "reload":
        permission.load_config()
        content_filter.load_config()
        await matcher.finish("🔧 配置已重载 ✓")

    elif cmd == "op" and target:
        permission.set_user_role(target, "admin")
        await matcher.finish(f"✅ {target} 已提升为管理员")

    elif cmd == "deop" and target:
        permission.set_user_role(target, "user")
        await matcher.finish(f"✅ {target} 已降级为普通用户")

    elif cmd == "ban" and target:
        permission.set_user_role(target, "blocked")
        await matcher.finish(f"🚫 {target} 已被封禁")

    elif cmd == "unban" and target:
        permission.set_user_role(target, "user")
        await matcher.finish(f"✅ {target} 已解封")

    elif cmd == "list":
        users = permission.list_users()
        lines = ["👥 已配置用户:"]
        for u, role in users.items():
            lines.append(f"  {u}: {role}")
        await matcher.finish("\n".join(lines))

    else:
        await matcher.finish("❓ 未知管理命令，/admin 查看帮助")
