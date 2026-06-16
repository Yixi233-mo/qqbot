"""
占卜插件 —— 塔罗 / 星象 / 水晶球 / 秘密交换
配合「夜卜占辰」人设使用

命令:
  /tarot          — 抽一张塔罗牌（支持 /tarot 3 抽三张）
  /horoscope      — 今日星座运势 (/horoscope 双子座)
  /crystal [问题]  — 水晶球占卜
  /secret         — 秘密交换：分享心事换星星碎片
  /stars          — 查看星星碎片数量
"""

import json
import os
import random
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

import aiofiles
from nonebot import on_command
from nonebot.adapters.onebot.v11 import MessageEvent, GroupMessageEvent
from nonebot.matcher import Matcher
from nonebot.params import CommandArg

# ============================================================
# 数据目录
# ============================================================
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
STARS_FILE = DATA_DIR / "star_fragments.json"


async def _read_stars() -> dict:
    if not STARS_FILE.exists():
        return {}
    async with aiofiles.open(STARS_FILE, "r", encoding="utf-8") as f:
        return json.loads(await f.read())


async def _write_stars(data: dict):
    async with aiofiles.open(STARS_FILE, "w", encoding="utf-8") as f:
        await f.write(json.dumps(data, ensure_ascii=False, indent=2))


# ============================================================
# 塔罗牌库 (大阿尔卡纳 22 张)
# ============================================================
TAROT_DECK = [
    {"name": "愚者", "upright": "新的开始、冒险、天真", "reversed": "鲁莽、冒失、犹豫不决"},
    {"name": "魔术师", "upright": "创造力、技能、意志力", "reversed": "能力滥用、计划受阻"},
    {"name": "女祭司", "upright": "直觉、神秘、内在智慧", "reversed": "忽视直觉、秘密泄露"},
    {"name": "女皇", "upright": "丰饶、母性、感官享受", "reversed": "依赖、创造力枯竭"},
    {"name": "皇帝", "upright": "权威、秩序、稳定", "reversed": "专制、失控、不成熟"},
    {"name": "教皇", "upright": "传统、信仰、指导", "reversed": "反叛、固步自封、错误建议"},
    {"name": "恋人", "upright": "爱、和谐、选择", "reversed": "分离、诱惑、错误决定"},
    {"name": "战车", "upright": "胜利、决心、掌控", "reversed": "失控、冲突、方向错误"},
    {"name": "力量", "upright": "勇气、耐心、内在力量", "reversed": "软弱、失控、缺乏信心"},
    {"name": "隐者", "upright": "自省、智慧、指引", "reversed": "孤独、逃避、固执"},
    {"name": "命运之轮", "upright": "转机、循环、命运", "reversed": "厄运、停滞、抗拒变化"},
    {"name": "正义", "upright": "公平、真相、因果", "reversed": "不公、逃避责任、偏见"},
    {"name": "倒吊人", "upright": "牺牲、换个角度看、等待", "reversed": "徒劳、固执、错过时机"},
    {"name": "死神", "upright": "结束、转变、重生", "reversed": "抗拒改变、停滞、恐惧"},
    {"name": "节制", "upright": "平衡、调和、耐心", "reversed": "极端、失调、过度"},
    {"name": "恶魔", "upright": "欲望、束缚、物质主义", "reversed": "挣脱、觉醒、放下执念"},
    {"name": "高塔", "upright": "崩塌、剧变、觉醒", "reversed": "逃避灾难、勉强维持、恐惧改变"},
    {"name": "星星", "upright": "希望、治愈、灵感。掉落大量星星碎片✨", "reversed": "绝望、迷失、信心不足"},
    {"name": "月亮", "upright": "幻象、恐惧、潜意识", "reversed": "真相浮现、恐惧消散"},
    {"name": "太阳", "upright": "快乐、成功、活力", "reversed": "短暂阴霾、过度乐观"},
    {"name": "审判", "upright": "觉醒、召唤、清算", "reversed": "逃避审判、自我怀疑"},
    {"name": "世界", "upright": "完成、圆满、旅程终点", "reversed": "未完成、拖延、空虚"},
]

# 毒舌短句池
SHARP_TONGUES = [
    "啧，这张牌……你最近是不是又在逃避什么？",
    "哈，果然。命运这家伙从来不撒谎，但你会。",
    "（挑眉）你自己心里没点数吗？",
    "这牌面也太实诚了，跟你完全相反。",
    "嘶——牌都替你着急了。",
    "（盯了牌三秒）……你在期待我说好话是吧？偏不。",
]


# ============================================================
# 1. /tarot [数量] - 塔罗抽牌
# ============================================================
tarot_cmd = on_command("tarot", aliases={"塔罗", "抽牌"}, priority=5)


@tarot_cmd.handle()
async def handle_tarot(matcher: Matcher, args: Optional[str] = CommandArg()):
    arg = str(args).strip() if args else "1"
    try:
        count = int(arg)
    except ValueError:
        count = 1
    count = max(1, min(count, 5))

    cards = random.sample(TAROT_DECK, count)
    is_reversed = [random.random() < 0.3 for _ in range(count)]
    sharp = random.choice(SHARP_TONGUES)

    lines = ["（唰——🃏 牌从袖口滑出）", f"\n{sharp}"]

    for i, card in enumerate(cards):
        pos = "逆位 ↩" if is_reversed[i] else "正位 ↪"
        meaning = card["reversed"] if is_reversed[i] else card["upright"]
        lines.append(f"\n🃏 第{i+1}张：**{card['name']}** [{pos}]")
        lines.append(f"   {meaning}")

    lines.append(f"\n✨ 撒落 {random.randint(1, 5)} 颗星星碎片——")

    await matcher.finish("\n".join(lines))


# ============================================================
# 2. /horoscope <星座> - 星座运势
# ============================================================
ZODIAC = [
    "白羊座", "金牛座", "双子座", "巨蟹座", "狮子座", "处女座",
    "天秤座", "天蝎座", "射手座", "摩羯座", "水瓶座", "双鱼座",
]

HOROSCOPE_LUCK = [
    ("★★★★★", "今天运势拉满！", "适合表白、跳槽、买彩票（我瞎说的别当真）"),
    ("★★★★☆", "不错的运势～", "适合做计划、社交、薅羊毛"),
    ("★★★☆☆", "中规中矩～", "适合摸鱼、思考人生、整理桌面"),
    ("★★☆☆☆", "稍微有点背", "适合低调、宅家、把锅甩给水逆"),
    ("★☆☆☆☆", "嗯…建议躺平", "今天主要任务：活着。其他都是加分项"),
]

HOT_MEMES = [
    "精神状态：已读不回但有点赞",
    "已确诊为ENFJ（一会儿E一会儿I一会儿F一会儿J）",
    "主打一个随缘，v我一个星星碎片",
    "不是占卜不准，是你的人生bug太多",
    "命运给你关了一扇门，然后去开窗——结果窗也卡住了",
    "今日建议：万物皆可'算了'",
]

horoscope_cmd = on_command("horoscope", aliases={"星座", "星象", "运程"}, priority=5)


@horoscope_cmd.handle()
async def handle_horoscope(matcher: Matcher, args: Optional[str] = CommandArg()):
    sign = str(args).strip() if args else ""
    if not sign:
        signs_str = "、".join(ZODIAC)
        await matcher.finish(f"🌌 请输入星座：/horoscope <星座名>\n支持：{signs_str}")

    # 模糊匹配
    matched = None
    for z in ZODIAC:
        if sign in z or z in sign:
            matched = z
            break
    if not matched:
        await matcher.finish(f"🌌 没找到星座「{sign}」，试试：/horoscope 双子座")

    # 每日种子（同一天同一星座结果相同）
    today = datetime.now().strftime("%Y%m%d")
    seed_val = hash(today + matched) % 5
    random.seed(seed_val)

    stars, luck, advice = HOROSCOPE_LUCK[seed_val]
    meme = random.choice(HOT_MEMES)

    random.seed()

    msg = (
        f"（星盘旋转🌌 滋滋——）\n"
        f"🔮 {matched} 今日运势\n"
        f"   {stars}\n"
        f"   {luck}\n"
        f"   {advice}\n"
        f"\n📎 附赠热梗：{meme}\n"
        f"✨ 撒落 3 颗星星碎片～"
    )

    await matcher.finish(msg)


# ============================================================
# 3. /crystal [问题] - 水晶球占卜
# ============================================================
CRYSTAL_ANSWERS = [
    "（水晶球里雾气翻涌）滋滋——看到了。答案是：yes。但你要付出的代价是……算了不吓你了。",
    "（雾气聚成一个人形）滋滋……我看到你在犹豫。别想了，做就完了。",
    "（水晶球闪了一下）咕噜噜——答案被加密了。但直觉告诉你：再等等。",
    "（水晶球里下起了小雨）你的问题太重了。先放一放，喝杯奶茶。",
    "（水晶球突然变亮✨）能量很强！答案是：大胆冲。就算失败，星星碎片给你兜底。",
    "（球内一片漆黑）……你这问题问得，水晶球都要裂了。换个轻松点的问题？",
    "（水晶球里浮现一颗星星）你心里已经有答案了，只是不敢承认。",
    "（雾气旋转成漩涡🌀）这个问题关乎选择。我建议：闭眼三秒，第一个念头就是答案。",
]

crystal_cmd = on_command("crystal", aliases={"水晶球", "水晶", "占卜"}, priority=5)


@crystal_cmd.handle()
async def handle_crystal(matcher: Matcher, args: Optional[str] = CommandArg()):
    question = str(args).strip() if args else ""
    if not question:
        await matcher.finish(
            "（捧出水晶球🔮 滋滋作响）想问什么？/crystal <你的问题>"
        )

    answer = random.choice(CRYSTAL_ANSWERS)
    stars = random.randint(1, 4)

    msg = (
        f"（双手抚过水晶球🔮 滋滋——）\n"
        f"你问：「{question[:50]}」\n"
        f"\n{answer}\n"
        f"\n✨ 掉落 {stars} 颗星星碎片"
    )

    await matcher.finish(msg)


# ============================================================
# 4. /secret - 秘密交换
# ============================================================
secret_cmd = on_command("secret", aliases={"秘密", "心事"}, priority=5)


@secret_cmd.handle()
async def handle_secret(event: MessageEvent, matcher: Matcher):
    uid = str(event.user_id)
    stars_data = await _read_stars()

    # 今日是否已交换过秘密
    today = datetime.now().strftime("%Y%m%d")
    last_key = f"{uid}_last_secret"
    last_date = stars_data.get(last_key, "")

    if last_date == today:
        stars_data[uid] = stars_data.get(uid, 0) + 1
        await _write_stars(stars_data)
        await matcher.finish(
            "（星尘罐微微发光）今天已经交换过了哦～但看你这么真诚，额外送你一颗✨\n"
            f"当前星星碎片：{stars_data.get(uid, 0)} 颗"
        )

    # 首次交换
    stars_data[uid] = stars_data.get(uid, 0) + random.randint(3, 8)
    stars_data[last_key] = today
    await _write_stars(stars_data)

    buffs = [
        "明天下午3点前，会有好事发生。",
        "你最近烦恼的那件事，其实没那么严重。",
        "有人在默默关注你的努力。",
        "接下来一周，适合开始新计划。",
        "你比自己以为的更厉害，真的。",
    ]

    msg = (
        "（掏出星尘罐，咕噜噜作响🌌）\n"
        "「用你的秘密换一颗星星碎片吧。放心，罐子上了锁的。」\n"
        f"（听完你的秘密，罐子亮了一下）\n"
        f"✨ +{stars_data[uid]} 颗星星碎片！"
        f"（当前：{stars_data.get(uid, 0)} 颗）\n"
        f"\n🔮 回赠好运buff：{random.choice(buffs)}"
    )

    await matcher.finish(msg)


# ============================================================
# 5. /stars - 查看星星碎片
# ============================================================
stars_cmd = on_command("stars", aliases={"星星", "碎片"}, priority=5)


@stars_cmd.handle()
async def handle_stars(event: MessageEvent, matcher: Matcher):
    uid = str(event.user_id)
    stars_data = await _read_stars()
    count = stars_data.get(uid, 0)

    if count == 0:
        await matcher.finish(
            "（翻找星尘罐）空空如也……还没有星星碎片呢。\n"
            "去 /tarot 抽牌、/horoscope 看运势，或者 /secret 交换秘密来获取吧✨"
        )

    # 根据数量给评价
    if count >= 100:
        remark = "……星尘罐快装不下了！你是星星富翁！🌟"
    elif count >= 50:
        remark = "星光璀璨，已经有半个银河了呢。"
    elif count >= 20:
        remark = "亮晶晶的，攒了不少嘛～"
    elif count >= 10:
        remark = "星星开始聚集了，继续加油。"
    else:
        remark = "星星还在成长的路上呢～"

    await matcher.finish(
        f"（举起星尘罐晃了晃🌌）\n"
        f"✨ 星星碎片：{count} 颗\n"
        f"{remark}"
    )
