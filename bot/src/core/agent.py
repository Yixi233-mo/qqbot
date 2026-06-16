"""
Agent 智能体层 —— LLM 自主决策工具调用（仿 Claude Code）

流程: 用户消息 → LLM思考 → 选择工具 → 执行 → LLM总结 → 回复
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

import httpx
from openai import AsyncOpenAI

# ============================================================
# OpenAI 客户端（复用环境变量）
# ============================================================
_client = AsyncOpenAI(
    api_key=os.getenv("OPENAI_API_KEY", "sk-placeholder"),
    base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
)
_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

# ============================================================
# 工具定义（OpenAI Function Calling 格式）
# ============================================================
TOOLS = [
    {
        "type": "function",
        "function": {
            "name": "draw_tarot",
            "description": "抽塔罗牌占卜。用户想算运势、占卜、预测未来时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "daily_fortune",
            "description": "每日一签，摇签筒抽签文。用户说抽签/求签/每日一签时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_horoscope",
            "description": "查询星座今日运势。",
            "parameters": {
                "type": "object",
                "properties": {"sign": {"type": "string", "description": "星座名称，如双子座、白羊座"}},
                "required": ["sign"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "crystal_ball",
            "description": "用水晶球占卜一个问题。用户问'会不会xx''明天怎样''能成功吗'之类的问题时调用。",
            "parameters": {
                "type": "object",
                "properties": {"question": {"type": "string", "description": "用户的问题"}},
                "required": ["question"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "interpret_dream",
            "description": "解读梦境。用户说'梦到xx''梦见xx'时调用。",
            "parameters": {
                "type": "object",
                "properties": {"dream": {"type": "string", "description": "梦境内容"}},
                "required": ["dream"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_compatibility",
            "description": "缘分/配对测试。用户问'我和xx配不配''xx和yy缘分'时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "name1": {"type": "string", "description": "第一个人/事物"},
                    "name2": {"type": "string", "description": "第二个人/事物"},
                },
                "required": ["name1", "name2"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "make_wish",
            "description": "星星许愿。用户说'许愿''希望xx'时调用。",
            "parameters": {
                "type": "object",
                "properties": {"wish": {"type": "string", "description": "愿望内容"}},
                "required": ["wish"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_lucky_item",
            "description": "获取今日幸运物、幸运色、幸运数字。用户问'今天穿什么颜色''幸运物是什么'时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "查询城市天气。用户问'xx天气''xx冷不冷''会不会下雨'时调用。",
            "parameters": {
                "type": "object",
                "properties": {"city": {"type": "string", "description": "城市名"}},
                "required": ["city"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_favorability",
            "description": "查询好感度/关系。用户问'我们什么关系''好感度''你觉得我怎么样'时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_dashboard",
            "description": "查看个人数据面板/工作台。用户说'我的面板''工作台''我的数据'时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "check_stars",
            "description": "查看星星碎片数量。用户问'我的星星''有多少碎片'时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "secret_exchange",
            "description": "秘密交换。用户想倾诉、分享秘密、聊聊心事时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "sign_in",
            "description": "每日签到。用户说签到/打卡时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "roll_dice",
            "description": "掷骰子。用户说掷骰子/roll/dice时调用。",
            "parameters": {
                "type": "object",
                "properties": {"expr": {"type": "string", "description": "骰子表达式，如1d6、2d20"}},
                "required": ["expr"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "guess_number",
            "description": "猜数字游戏。用户说猜数字时调用。",
            "parameters": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "description": "start=开始新游戏, guess=猜数字"},
                    "number": {"type": "integer", "description": "猜的数字(1-100)，action=guess时需要"},
                },
                "required": ["action"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "tell_joke",
            "description": "讲笑话/段子。用户说讲个笑话/来段段子时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
    {
        "type": "function",
        "function": {
            "name": "get_hitokoto",
            "description": "获取一言/语录。用户说来一句/一言时调用。",
            "parameters": {"type": "object", "properties": {}, "required": []},
        },
    },
]


# ============================================================
# 工具执行器
# ============================================================
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)

# 塔罗牌库
TAROT = [
    ("愚者", "新的开始、冒险、天真", "鲁莽、冒失"),
    ("魔术师", "创造力、技能、意志力", "能力滥用、计划受阻"),
    ("女祭司", "直觉、神秘、内在智慧", "忽视直觉、秘密泄露"),
    ("女皇", "丰饶、母性、感官享受", "依赖、创造力枯竭"),
    ("皇帝", "权威、秩序、稳定", "专制、失控"),
    ("恋人", "爱、和谐、选择", "分离、诱惑"),
    ("战车", "胜利、决心、掌控", "失控、冲突"),
    ("力量", "勇气、耐心、内在力量", "软弱、缺乏信心"),
    ("隐者", "自省、智慧、指引", "孤独、固执"),
    ("命运之轮", "转机、循环、命运", "厄运、停滞"),
    ("正义", "公平、真相、因果", "不公、逃避"),
    ("倒吊人", "牺牲、换个角度", "徒劳、错过时机"),
    ("死神", "结束、转变、重生", "抗拒改变、恐惧"),
    ("节制", "平衡、调和、耐心", "极端、失调"),
    ("恶魔", "欲望、束缚", "挣脱、觉醒"),
    ("高塔", "崩塌、剧变、觉醒", "逃避、勉强维持"),
    ("星星", "希望、治愈✨", "绝望、迷失"),
    ("月亮", "幻象、恐惧、潜意识", "真相浮现"),
    ("太阳", "快乐、成功、活力", "短暂阴霾"),
    ("审判", "觉醒、召唤、清算", "逃避审判"),
    ("世界", "完成、圆满✨", "未完成、拖延"),
]

OMIKUJI = [
    ("大吉 🌟", "今天做什么都会顺！星星都在为你让路。"),
    ("吉 ✨", "运势不错，下午3点前有好事。"),
    ("中吉 ⭐", "中规中矩，但有一件惊喜等你。"),
    ("小吉 💫", "低调的一天，小确幸藏在细节里。"),
    ("末吉 🌙", "稍微悠着点，晚上运势回升。"),
    ("凶 💨", "建议躺平。不过我帮你挡了一颗灾星。"),
]

ZODIAC = ["白羊座","金牛座","双子座","巨蟹座","狮子座","处女座",
          "天秤座","天蝎座","射手座","摩羯座","水瓶座","双鱼座"]

CRYSTAL = [
    "滋滋——看到了。答案是：yes。代价嘛…算了不吓你了。",
    "雾气聚成人形…你在犹豫。别想了，做就完了。",
    "咕噜噜——被加密了。直觉说：再等等。",
    "球里下起了雨…问题太重，先放一放。",
    "能量很强！大胆冲。星星碎片给你兜底✨",
    "…你已经知道答案了，只是不敢承认。",
    "闭眼三秒，第一个念头就是答案。",
]

LUCKY_COLORS = ["深蓝","银白","紫罗兰","金","墨绿","酒红","琥珀"]
LUCKY_ITEMS = ["水晶吊坠","羽毛笔","银色硬币","塔罗牌","星星发夹",
               "月亮石","黑猫挂件","占星盘","檀香","贝壳"]

JOKES = [
    "为什么程序员分不清万圣节和圣诞节？Oct31==Dec25!",
    "SQL走进酒吧，看到两张表：可以JOIN你们吗?",
    "程序员最讨厌康熙的哪个儿子？胤禩(八阿哥=bug)。",
    "世界上有10种人，一种懂二进制，一种不懂。",
    "bug不改会消失吗？会，变成feature。",
]

SHARP = ["啧，又在逃避什么？","哈，命运不撒谎，但你会。","牌都替你着急了。","你在期待好话是吧？偏不。"]


import aiofiles as _aiofiles

async def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    async with _aiofiles.open(path, "r", encoding="utf-8") as f:
        return json.loads(await f.read())


async def _write_json(path: Path, data: dict):
    async with _aiofiles.open(path, "w", encoding="utf-8") as f:
        await f.write(json.dumps(data, ensure_ascii=False, indent=2))


async def execute_tool(name: str, args: dict, uid: str, nickname: str) -> str:
    """执行工具并返回结果文本"""

    # --- 塔罗 ---
    if name == "draw_tarot":
        card = random.choice(TAROT)
        rev = random.random() < 0.3
        pos = "逆位 ↩" if rev else "正位 ↪"
        meaning = card[2] if rev else card[1]
        s = random.choice(SHARP)
        return f"🃏 **{card[0]}** [{pos}]\n{meaning}\n\n{s} ✨"

    # --- 每日一签 ---
    if name == "daily_fortune":
        today = datetime.now().strftime("%Y%m%d")
        i = hash(today + "omikuji") % len(OMIKUJI)
        level, fortune = OMIKUJI[i]
        return f"🏷️ **{level}**\n{fortune} ✨"

    # --- 星座 ---
    if name == "get_horoscope":
        sign = args.get("sign", "")
        matched = None
        for z in ZODIAC:
            if sign[:2] in z or z in sign or sign in z:
                matched = z
                break
        if not matched:
            return f"🌌 没找到「{sign}」，支持的星座：白羊座、金牛座、双子座……双鱼座"
        today = datetime.now().strftime("%Y%m%d")
        idx = hash(today + matched) % 5
        stars = ["★★★★★","★★★★☆","★★★☆☆","★★☆☆☆","★☆☆☆☆"][idx]
        luck = ["运势拉满！","不错，适合做计划","中规中矩，适合摸鱼","稍微有点背","建议躺平"][idx]
        return f"🌌 {matched}：{stars}\n{luck} ✨"

    # --- 水晶球 ---
    if name == "crystal_ball":
        q = args.get("question", "一个问题")
        a = random.choice(CRYSTAL)
        return f"🔮 你问：「{q[:40]}」\n{a} ✨"

    # --- 梦境 ---
    if name == "interpret_dream":
        dream = args.get("dream", "一个梦")
        return f"🌙 梦境「{dream[:50]}」已被星尘罐收录。需要详细解读请直接说'帮我解梦'。"

    # --- 缘分 ---
    if name == "check_compatibility":
        n1 = args.get("name1", "你")
        n2 = args.get("name2", "ta")
        h = int(hashlib.md5(f"{n1}{n2}".encode()).hexdigest()[:8], 16)
        score = 60 + (h % 41)
        if score >= 95: r = "天生一对✨"
        elif score >= 85: r = "契合度高！小心你太傲娇气跑ta。"
        elif score >= 75: r = "还不错，有发展空间。"
        elif score >= 65: r = "普通朋友水平。"
        else: r = "建议各自安好。"
        return f"💫「{n1}」&「{n2}」缘分指数：**{score}%**\n{r}"

    # --- 许愿 ---
    if name == "make_wish":
        w = args.get("wish", "一个愿望")
        chance = random.randint(0, 99)
        if chance >= 70: r = "✨ 星星回应了！接下来三天留意身边细节。"
        elif chance >= 30: r = "🌙 星星听到了，但要耐心等待。"
        else: r = "💫 星星打了个喷嚏…明天再来。"
        return f"🌟「{w[:40]}」\n{r}"

    # --- 幸运物 ---
    if name == "get_lucky_item":
        today = datetime.now().strftime("%Y%m%d")
        seed = int(hashlib.md5(f"{uid}{today}".encode()).hexdigest()[:8], 16)
        c = LUCKY_COLORS[seed % len(LUCKY_COLORS)]
        item = LUCKY_ITEMS[(seed * 7) % len(LUCKY_ITEMS)]
        num = 1 + (seed % 99)
        return f"🎨 幸运色：{c} | 🔑 幸运物：{item} | 🔢 数字：{num}"

    # --- 天气 ---
    if name == "get_weather":
        city = args.get("city", "北京")
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                resp = await client.get(
                    f"https://wttr.in/{city}?format=j1",
                    headers={"User-Agent": "QQBot/1.0"},
                )
                data = resp.json()
                c = data.get("current_condition", [{}])[0]
                if not c:
                    return f"🌤️ 没找到「{city}」"
                temp = c.get("temp_C", "?")
                desc = c.get("weatherDesc", [{}])[0].get("value", "?")
                return f"🌤️ {city}：{temp}°C，{desc}"
        except Exception:
            return f"🌤️ 查「{city}」失败"

    # --- 好感度 ---
    if name == "check_favorability":
        from src.core import favorability
        s = favorability.get_stats(uid)
        lv = s["level"]
        replies = {
            "陌生": f"🌑 好感 {s['score']}。想问什么快说。",
            "认识": f"🌒 好感 {s['score']}。老客户了。",
            "朋友": f"🌓 好感 {s['score']}。算你半个朋友。",
            "好友": f"🌔 好感 {s['score']}。别告诉别人我给你打折！",
            "特别的人": f"🌕 好感 {s['score']}。你和其他人不一样…(。-ω-)",
            "心动": f"💫 好感 {s['score']}。…别问了，你知道的。",
            "灵魂共鸣": f"✨ 好感 {s['score']}。你是我的星星。",
        }
        return replies.get(lv["name"], f"好感 {s['score']}")

    # --- 工作台 ---
    if name == "get_dashboard":
        from src.core import favorability as _fav, permission as _perm
        fav = _fav.get_stats(uid)
        lv = fav["level"]
        role = _perm.get_user_role(uid)
        sf = (await _read_json(DATA_DIR / "star_fragments.json")).get(uid, 0)
        sc = (await _read_json(DATA_DIR / "scores.json")).get(uid, 0)
        events = fav.get("events", {})
        total = sum(events.values())
        tops = sorted(events.items(), key=lambda x: x[1], reverse=True)[:4]
        bar = " | ".join(f"{e}×{c}" for e, c in tops) if tops else "暂无"
        first = ""
        if fav.get("first_met"):
            dt = datetime.fromtimestamp(fav["first_met"])
            days = (datetime.now() - dt).days
            first = f"📅 初见 {dt.strftime('%Y-%m-%d')}（{days}天前）\n"
        return (
            f"👤 {nickname} | {role}\n{first}"
            f"💫 {lv['emoji']}{lv['name']} {fav['score']}分\n"
            f"✨ 星星{sf}颗 | 🎮 积分{sc}分\n"
            f"📊 互动{total}次：{bar}"
        )

    # --- 星星碎片 ---
    if name == "check_stars":
        sf = (await _read_json(DATA_DIR / "star_fragments.json")).get(uid, 0)
        return f"✨ 星星碎片：{sf} 颗"

    # --- 秘密交换 ---
    if name == "secret_exchange":
        sf = await _read_json(DATA_DIR / "star_fragments.json")
        sf[uid] = sf.get(uid, 0) + random.randint(3, 8)
        await _write_json(DATA_DIR / "star_fragments.json", sf)
        buff = random.choice([
            "明天下午3点前，会有好事。",
            "有人默默关注着你的努力。",
            "接下来一周适合新计划。",
            "你比自己以为的更厉害。",
        ])
        return f"（星尘罐咕噜噜🌌）+{sf[uid]}颗（共{sf.get(uid,0)}颗）\n🔮 {buff}"

    # --- 签到 ---
    if name == "sign_in":
        sc = await _read_json(DATA_DIR / "scores.json")
        last = sc.get(f"{uid}_last_signin", 0)
        if time.time() - last < 86400:
            remain = int(86400 - (time.time() - last))
            h, m = remain // 3600, (remain % 3600) // 60
            return f"⏰ 签过了，{h}时{m}分后再来"
        pts = random.randint(10, 30)
        sc[uid] = sc.get(uid, 0) + pts
        sc[f"{uid}_last_signin"] = time.time()
        await _write_json(DATA_DIR / "scores.json", sc)
        return f"📅 +{pts}分（共{sc[uid]}分）✨"

    # --- 骰子 ---
    if name == "roll_dice":
        expr = args.get("expr", "1d6")
        m = re.search(r"(\d+)?d(\d+)", expr.lower())
        count = int(m.group(1)) if m and m.group(1) else 1
        sides = int(m.group(2)) if m else 6
        count, sides = min(count, 20), min(sides, 1000)
        rolls = [random.randint(1, sides) for _ in range(count)]
        total = sum(rolls)
        if count == 1:
            return f"🎲 **{total}**"
        return f"🎲 {'+'.join(str(r) for r in rolls)} = **{total}**"

    # --- 猜数字 ---
    if name == "guess_number":
        return "🎯 猜数字！说「猜数字」开始，然后直接发数字 1-100 猜。"

    # --- 笑话 ---
    if name == "tell_joke":
        return f"😂 {random.choice(JOKES)}"

    # --- 一言 ---
    if name == "get_hitokoto":
        try:
            async with httpx.AsyncClient(timeout=4) as client:
                r = await client.get("https://v1.hitokoto.cn/")
                return f"💬 {r.json()['hitokoto']}"
        except Exception:
            return "💬 人生苦短，快用 Python!"

    return "🤔 这个功能暂时不可用"


# ============================================================
# Agent 主循环
# ============================================================
async def agent_reply(user_msg: str, uid: str, nickname: str, persona: str,
                      tone_mod: str = "") -> str:
    """
    Agent 智能体回复
    1. 发送消息+工具定义给 LLM
    2. LLM 决定是否调用工具
    3. 是 → 执行工具 → 结果回传 → LLM 总结
    4. 否 → LLM 直接回复
    """
    system_prompt = persona
    if tone_mod:
        system_prompt += f"\n\n## 对当前用户的态度\n{tone_mod}"

    system_prompt += (
        "\n\n## 工具使用规则（最高优先级）\n"
        "你有工具可以调用。当用户的问题涉及以下任意一项时，**必须调用工具而不是直接回复**：\n"
        "- 占卜、塔罗、运势、星座 → draw_tarot / get_horoscope / daily_fortune\n"
        "- 配对、缘分 → check_compatibility\n"
        "- 天气 → get_weather\n"
        "- 许愿 → make_wish\n"
        "- 梦境 → interpret_dream\n"
        "- 水晶球预测 → crystal_ball\n"
        "- 幸运物 → get_lucky_item\n"
        "- 签到 → sign_in\n"
        "- 星星碎片 → check_stars\n"
        "- 好感/关系 → check_favorability\n"
        "- 面板/数据 → get_dashboard\n"
        "- 秘密/心事 → secret_exchange\n"
        "- 骰子 → roll_dice\n"
        "- 笑话/段子 → tell_joke\n"
        "- 一言/语录 → get_hitokoto\n\n"
        "**规则**：\n"
        "1. 匹配到以上任何意图 → 必须调用对应工具，不要自己编造结果\n"
        "2. 调用工具后，把结果用夜卜的口吻（毒舌、短句）自然地告诉用户\n"
        "3. 工具返回的结果就是真实数据，不要质疑或修改\n"
        "4. 只有纯闲聊（如'你好''在吗'）时才直接回复，不调用工具"
    )

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"用户{nickname}说：{user_msg}"},
    ]

    try:
        # 第一次调用：LLM 决定是否用工具
        response = await _client.chat.completions.create(
            model=_MODEL,
            messages=messages,
            tools=TOOLS,
            tool_choice="auto",
            max_tokens=500,
        )

        msg = response.choices[0].message

        # 如果 LLM 要调用工具
        if msg.tool_calls:
            tool_call = msg.tool_calls[0]
            func_name = tool_call.function.name
            func_args = json.loads(tool_call.function.arguments)

            # 执行工具
            tool_result = await execute_tool(func_name, func_args, uid, nickname)

            # 把工具结果回传给 LLM 让它总结
            messages.append({"role": "assistant", "content": None, "tool_calls": [
                {"id": tool_call.id, "type": "function",
                 "function": {"name": func_name, "arguments": tool_call.function.arguments}}
            ]})
            messages.append({"role": "tool", "tool_call_id": tool_call.id,
                             "content": f"工具执行结果：{tool_result}\n请用夜卜占辰的口吻（傲娇、毒舌、短句、80字内）自然地告诉用户这个结果。"})

            final = await _client.chat.completions.create(
                model=_MODEL,
                messages=messages,
                max_tokens=300,
            )
            return final.choices[0].message.content.strip()

        # LLM 直接回复
        content = msg.content or "…星星信号不好，再说一遍？"
        return content.strip()

    except Exception as e:
        return f"（水晶球暗了一下）…滋滋——信号不太好，过会儿再试？"
