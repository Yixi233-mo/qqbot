"""
数据查询插件 —— 天气、翻译、随机图片、随机一言

使用方式:
  - /weather <城市>      → 查询天气 (wttr.in, 免费免 Key)
  - /translate <文本>    → 中英翻译
  - /hitokoto            → 一言
  - /joke                → 随机笑话
  - /cat                 → 随机猫图
"""

from typing import Optional

import httpx
from nonebot import on_command
from nonebot.adapters.onebot.v11 import MessageEvent, MessageSegment
from nonebot.matcher import Matcher
from nonebot.params import CommandArg

# ============================================================
# 天气图标映射
# ============================================================
WEATHER_ICONS = {
    "sunny": "☀️", "clear": "🌙", "partly_cloudy": "⛅",
    "cloudy": "☁️", "overcast": "☁️", "mist": "🌫️", "fog": "🌫️",
    "rain": "🌧️", "light_rain": "🌦️", "heavy_rain": "⛈️",
    "snow": "❄️", "light_snow": "🌨️", "heavy_snow": "❄️",
    "thunder": "⚡", "drizzle": "🌦️",
}


def _weather_icon(desc: str) -> str:
    """根据天气描述返回 emoji"""
    desc_lower = desc.lower().replace(" ", "_")
    for key, icon in WEATHER_ICONS.items():
        if key in desc_lower:
            return icon
    return "🌤️"


# ============================================================
# 1. 天气查询 /weather <城市>  (wttr.in, 免费免 Key)
# ============================================================
weather_cmd = on_command("weather", aliases={"天气", "tq"}, priority=5)


@weather_cmd.handle()
async def handle_weather(matcher: Matcher, args: Optional[str] = CommandArg()):
    city = str(args).strip() if args else ""
    if not city:
        await matcher.finish("🌤️ 请输入: /weather <城市名>  例如: /weather 北京  支持中英文")

    try:
        async with httpx.AsyncClient(timeout=15) as client:
            # wttr.in JSON API — 返回实时天气 + 3天预报
            resp = await client.get(
                f"https://wttr.in/{city}",
                params={"format": "j1"},
                headers={"User-Agent": "QQBot/1.0"},
            )
            data = resp.json()

            # --- 实时天气 ---
            current = data.get("current_condition", [{}])[0]
            if not current:
                await matcher.finish(f"❌ 找不到城市: {city}")

            temp = current.get("temp_C", "?")
            feels_like = current.get("FeelsLikeC", temp)
            humidity = current.get("humidity", "?")
            wind_dir = current.get("winddir16Point", "?")
            wind_speed = current.get("windspeedKmph", "?")
            visibility = current.get("visibility", "?")
            weather_desc = current.get("weatherDesc", [{}])[0].get("value", "未知")
            icon = _weather_icon(weather_desc)

            msg = (
                f"{icon} 实时天气\n"
                f"🌡️ 温度: {temp}°C (体感 {feels_like}°C)\n"
                f"☁️ 天气: {weather_desc}\n"
                f"💨 风力: {wind_dir} {wind_speed} km/h\n"
                f"💧 湿度: {humidity}%\n"
                f"👁️ 能见度: {visibility} km\n"
            )

            # --- 未来 3 天预报 ---
            forecast = data.get("weather", [])
            if forecast:
                msg += "\n📅 未来三天:\n"
                for day in forecast[:3]:
                    date = day.get("date", "?")
                    maxt = day.get("maxtempC", "?")
                    mint = day.get("mintempC", "?")
                    hourly = day.get("hourly", [])
                    # 取中午时段的天气描述
                    desc = "未知"
                    if len(hourly) > 4:
                        desc = hourly[4].get("weatherDesc", [{}])[0].get("value", "未知")
                    elif hourly:
                        desc = hourly[0].get("weatherDesc", [{}])[0].get("value", "未知")
                    icon_d = _weather_icon(desc)
                    msg += f"  {icon_d} {date}: {desc}  {mint}~{maxt}°C\n"

            await matcher.finish(msg.strip())

    except httpx.RequestError:
        await matcher.finish("⚠️ 网络请求失败，请稍后重试")
    except (KeyError, TypeError, ValueError):
        await matcher.finish(f"❌ 查询 '{city}' 失败，请检查城市名是否正确")


# ============================================================
# 2. 翻译 /translate <文本>  (使用免费 API)
# ============================================================
translate_cmd = on_command("translate", aliases={"翻译", "fy"}, priority=5)


@translate_cmd.handle()
async def handle_translate(matcher: Matcher, args: Optional[str] = CommandArg()):
    text = str(args).strip() if args else ""
    if not text:
        await matcher.finish("📝 请输入: /translate <要翻译的文本>")

    # 自动检测语言方向
    has_chinese = any("一" <= ch <= "鿿" for ch in text)
    from_lang = "zh" if has_chinese else "en"
    to_lang = "en" if has_chinese else "zh"

    try:
        # 使用 MyMemory 免费翻译 API
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get(
                "https://api.mymemory.translated.net/get",
                params={"q": text, "langpair": f"{from_lang}|{to_lang}"},
            )
            data = resp.json()
            translated = (
                data.get("responseData", {}).get("translatedText", "")
                or "(翻译失败)"
            )
            await matcher.finish(f"🔤 翻译结果 ({from_lang} → {to_lang}):\n{translated}")

    except httpx.RequestError:
        await matcher.finish("⚠️ 翻译服务不可用，请稍后重试")


# ============================================================
# 3. 一言 /hitokoto
# ============================================================
hitokoto_cmd = on_command("hitokoto", aliases={"一言", "语录"}, priority=5)


@hitokoto_cmd.handle()
async def handle_hitokoto(matcher: Matcher):
    try:
        async with httpx.AsyncClient(timeout=8) as client:
            resp = await client.get("https://v1.hitokoto.cn/")
            data = resp.json()
            msg = f"💬 {data['hitokoto']}"
            if data.get("from"):
                msg += f"\n    —— {data['from']}"
            await matcher.finish(msg)
    except httpx.RequestError:
        await matcher.finish("💬 人生苦短，快用 Python!")


# ============================================================
# 4. 随机猫图 /cat
# ============================================================
cat_cmd = on_command("cat", aliases={"猫", "猫猫"}, priority=5)


@cat_cmd.handle()
async def handle_cat(matcher: Matcher):
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.get("https://api.thecatapi.com/v1/images/search")
            data = resp.json()
            if data and data[0].get("url"):
                # 发送图片
                await matcher.finish(
                    MessageSegment.image(data[0]["url"])
                    + "\n🐱 喵~"
                )
            else:
                await matcher.finish("🐱 没找到猫猫图~")
    except httpx.RequestError:
        await matcher.finish("🐱 https://http.cat/404")


# ============================================================
# 5. 随机笑话 /joke
# ============================================================
JOKES = [
    "为什么程序员总是分不清万圣节和圣诞节？因为 Oct 31 == Dec 25!",
    "一个 SQL 语句走进酒吧，看到两张表，它问: 我可以 JOIN 你们吗?",
    "程序员最讨厌康熙的哪个儿子？胤禩，因为他是八阿哥(bug)。",
    "0 和 8 在街上遇到，0 不屑地说: 胖就胖呗，还系什么腰带!",
    "产品经理: 这个需求很简单。程序员: ......(卒)",
    "为什么鱼不说话? 因为它在水里，你试试在水里说话看看。",
    "面试官: 你有什么缺点? 我: 太诚实。面试官: 我不觉得这是缺点。我: I don't give a shit what you think.",
    "世界上有 10 种人，一种懂二进制，一种不懂。",
    "bug 不改会自己消失吗? 会，变成 feature。",
    "程序员: 代码写完了，在我电脑上能跑。老板: 那把你的电脑给客户。",
    "你见过最厉害的武功是什么? Ctrl+C Ctrl+V。",
    "前端: 我这边没问题。后端: 我这边也没问题。运维: 那问题在哪呢?",
]

joke_cmd = on_command("joke", aliases={"笑话", "段子"}, priority=5)


@joke_cmd.handle()
async def handle_joke(matcher: Matcher):
    import random

    await matcher.finish(f"😂 {random.choice(JOKES)}")
