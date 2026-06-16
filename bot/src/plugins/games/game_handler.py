"""
游戏娱乐插件 —— 骰子、猜谜、签到积分

使用方式:
  - /dice 或 。骰子    → 掷骰子
  - /riddle            → 获取一个谜语
  - /answer <答案>     → 猜谜
  - /signin            → 每日签到
  - /rank              → 积分排行榜
  - /rps 石头          → 石头剪刀布
"""

import json
import os
import random
import time
from datetime import datetime, timedelta
from pathlib import Path
from typing import Optional

import aiofiles
from nonebot import on_command, on_keyword, on_regex
from nonebot.adapters.onebot.v11 import Bot, Event, MessageEvent, GroupMessageEvent
from nonebot.matcher import Matcher
from nonebot.params import CommandArg

# ============================================================
# 数据目录 & 文件
# ============================================================
DATA_DIR = Path(os.getenv("DATA_DIR", "./data"))
DATA_DIR.mkdir(parents=True, exist_ok=True)
SCORE_FILE = DATA_DIR / "scores.json"
RIDDLE_FILE = DATA_DIR / "riddle_state.json"


# ============================================================
# 数据读写工具
# ============================================================
async def _read_json(path: Path) -> dict:
    if not path.exists():
        return {}
    async with aiofiles.open(path, "r", encoding="utf-8") as f:
        return json.loads(await f.read())


async def _write_json(path: Path, data: dict):
    async with aiofiles.open(path, "w", encoding="utf-8") as f:
        await f.write(json.dumps(data, ensure_ascii=False, indent=2))


# ============================================================
# 1. 掷骰子 /dice 或 。骰子
# ============================================================
dice = on_command("dice", aliases={"骰子", "roll"}, priority=5)


@dice.handle()
async def handle_dice(matcher: Matcher, args: Optional[str] = CommandArg()):
    """掷骰子，支持 1d6 / 2d20 / d100 格式"""
    arg = str(args).strip().lower() if args else "1d6"

    # 解析骰子格式
    import re

    match = re.match(r"^(\d+)?d(\d+)$", arg)
    if not match:
        await matcher.finish("🎲 格式: /dice [数量]d[面数]  例如: /dice 2d6 或 /dice d100")

    count = int(match.group(1)) if match.group(1) else 1
    sides = int(match.group(2))

    if count > 20 or sides > 1000:
        await matcher.finish("⚠️ 骰子太多啦! 数量≤20, 面数≤1000")

    rolls = [random.randint(1, sides) for _ in range(count)]
    total = sum(rolls)

    if count == 1:
        await matcher.finish(f"🎲 掷出了: **{total}**")
    else:
        roll_str = " + ".join(str(r) for r in rolls)
        await matcher.finish(f"🎲 {roll_str} = **{total}**")


# ============================================================
# 2. 石头剪刀布 /rps
# ============================================================
rps = on_command("rps", aliases={"猜拳", "石头剪刀布"}, priority=5)

CHOICES = {"石头": "🪨", "剪刀": "✂️", "布": "🧻"}
RULES = {"石头": "剪刀", "剪刀": "布", "布": "石头"}


@rps.handle()
async def handle_rps(matcher: Matcher, args: Optional[str] = CommandArg()):
    user_choice = str(args).strip() if args else ""
    if user_choice not in CHOICES:
        await matcher.finish("✊ 请输入: /rps 石头 | 剪刀 | 布")

    bot_choice = random.choice(list(CHOICES.keys()))
    user_emoji = CHOICES[user_choice]
    bot_emoji = CHOICES[bot_choice]

    if user_choice == bot_choice:
        result = "🤝 平局!"
    elif RULES[user_choice] == bot_choice:
        result = "🎉 你赢了!"
    else:
        result = "😭 你输了!"

    await matcher.finish(f"你: {user_emoji}{user_choice}  vs  {bot_choice}{bot_emoji}:我\n{result}")


# ============================================================
# 3. 谜语 /riddle + /answer
# ============================================================
RIDDLES = [
    {"q": "什么东西越洗越脏?", "a": "水"},
    {"q": "什么东西你越是给它, 它就越少?", "a": "时间"},
    {"q": "什么东西打破了反而被奖励?", "a": "记录"},
    {"q": "什么东西你每说一次它的名字它就少一点?", "a": "秘密"},
    {"q": "什么东西有头无脚, 有眼无眉?", "a": "针"},
    {"q": "什么茶不能喝?", "a": "警察"},
    {"q": "什么东西有钥匙却打不开门?", "a": "键盘"},
    {"q": "什么东西越晒越湿?", "a": "冰"},
    {"q": "一口井深7米, 一只蜗牛白天爬3米晚上掉2米, 几天能爬出来?", "a": "5"},
    {"q": "小明从10楼跳下去却没受伤, 为什么?", "a": "他从一楼跳"},
    {"q": "什么东西属于你, 但别人比你用的更多?", "a": "名字"},
    {"q": "什么门永远关不上?", "a": "球门"},
]

riddle_cmd = on_command("riddle", aliases={"谜语", "猜谜"}, priority=5)
answer_cmd = on_command("answer", aliases={"猜", "谜底"}, priority=5)


@riddle_cmd.handle()
async def handle_riddle(event: MessageEvent, matcher: Matcher):
    riddle = random.choice(RIDDLES)
    state = await _read_json(RIDDLE_FILE)
    uid = str(event.user_id)
    state[uid] = riddle["a"]
    await _write_json(RIDDLE_FILE, state)
    await matcher.finish(f"🤔 谜语: {riddle['q']}\n\n回复 /answer <你的答案> 来猜!")


@answer_cmd.handle()
async def handle_answer(event: MessageEvent, matcher: Matcher, args: Optional[str] = CommandArg()):
    user_answer = str(args).strip() if args else ""
    if not user_answer:
        await matcher.finish("请输入: /answer <你的答案>")

    state = await _read_json(RIDDLE_FILE)
    uid = str(event.user_id)
    correct = state.get(uid, "")

    if not correct:
        await matcher.finish("🤔 请先 /riddle 获取一个谜语!")

    if user_answer.strip().lower() == correct.strip().lower():
        del state[uid]
        await _write_json(RIDDLE_FILE, state)
        # 答对加分
        scores = await _read_json(SCORE_FILE)
        scores[uid] = scores.get(uid, 0) + 10
        await _write_json(SCORE_FILE, scores)
        await matcher.finish(f"✅ 答对了! +10 积分 (当前: {scores[uid]} 分)")
    else:
        await matcher.finish("❌ 不对哦，再试试! /answer <答案>")


# ============================================================
# 4. 每日签到 /signin
# ============================================================
signin = on_command("signin", aliases={"签到", "打卡"}, priority=5)


@signin.handle()
async def handle_signin(event: MessageEvent, matcher: Matcher):
    uid = str(event.user_id)
    scores = await _read_json(SCORE_FILE)

    # 签到冷却检查
    signin_key = f"{uid}_last_signin"
    last = scores.get(signin_key, 0)
    now = time.time()

    if now - last < 86400:  # 24 小时
        remaining = timedelta(seconds=int(86400 - (now - last)))
        hours, minutes = remaining.seconds // 3600, (remaining.seconds // 60) % 60
        await matcher.finish(f"⏰ 你已经签到过了! {hours}时{minutes}分后再来~")

    # 随机积分
    base = random.randint(10, 30)
    bonus = random.randint(0, 20) if random.random() < 0.1 else 0  # 10% 概率额外奖励
    total = base + bonus

    scores[uid] = scores.get(uid, 0) + total
    scores[signin_key] = now
    await _write_json(SCORE_FILE, scores)

    msg = f"📅 签到成功! +{total} 分 (当前: {scores[uid]} 分)"
    if bonus:
        msg += f"\n🎰 幸运暴击! 额外 +{bonus} 分!"
    await matcher.finish(msg)


# ============================================================
# 5. 积分排行榜 /rank
# ============================================================
rank = on_command("rank", aliases={"排行", "积分"}, priority=5)


@rank.handle()
async def handle_rank(bot: Bot, event: MessageEvent, matcher: Matcher):
    scores = await _read_json(SCORE_FILE)
    # 过滤掉签到时间 key，只保留用户积分
    pure = {k: v for k, v in scores.items() if not k.endswith("_last_signin")}
    sorted_scores = sorted(pure.items(), key=lambda x: x[1], reverse=True)[:10]

    if not sorted_scores:
        await matcher.finish("📊 还没有人获得积分，快来签到或猜谜吧!")

    lines = ["🏆 积分排行榜 TOP 10"]
    medals = ["🥇", "🥈", "🥉"]
    for i, (uid, score) in enumerate(sorted_scores):
        medal = medals[i] if i < 3 else f"{i + 1}."
        # 尝试获取 QQ 昵称
        try:
            info = await bot.get_stranger_info(user_id=int(uid))
            name = info.get("nickname", uid)
        except Exception:
            name = uid
        lines.append(f"{medal} {name}: {score} 分")

    await matcher.finish("\n".join(lines))


# ============================================================
# 6. 人品测试 /luck
# ============================================================
luck = on_command("luck", aliases={"人品", "运势"}, priority=5)


@luck.handle()
async def handle_luck(event: MessageEvent, matcher: Matcher):
    uid = str(event.user_id)
    # 用日期 + uid 做种子，同一天同一人结果相同
    today = datetime.now().strftime("%Y%m%d")
    seed = hash(today + uid) % 101
    random.seed(seed)

    if seed >= 90:
        emoji, desc = "🌟🌟🌟🌟🌟", "大吉大利，今天适合写代码!"
    elif seed >= 70:
        emoji, desc = "🌟🌟🌟🌟", "运势不错，可能会有惊喜!"
    elif seed >= 50:
        emoji, desc = "🌟🌟🌟", "中规中矩，平淡是福~"
    elif seed >= 30:
        emoji, desc = "🌟🌟", "稍微有点背，不过没关系!"
    else:
        emoji, desc = "🌟", "今天不太顺，建议早点睡!"

    random.seed()  # 重置随机种子
    await matcher.finish(
        f"🔮 {event.sender.nickname} 今日运势: {seed}%\n{emoji}\n{desc}"
    )
