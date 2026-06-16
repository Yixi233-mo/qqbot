"""
微信桥接 API —— 接受 HTTP → 走大脑逻辑 → 返回回复
不依赖 brain_handler 内部函数，完全独立
"""

from nonebot import get_driver
from fastapi import Request
from fastapi.responses import JSONResponse

from src.core import permission, content_filter, favorability, agent
from src.core.intent_router import recognize
from src.core.shared_data import TAROT_DECK, SHARP_TONGUES, JOKES, ZODIAC

import os
from pathlib import Path

_PERSONA_FILE = Path(os.getenv("PERSONA_FILE", "persona.txt"))

driver = get_driver()


@driver.on_startup
async def init_wechat_api():
    app = driver.server_app

    @app.post("/wechat/chat")
    async def wechat_chat(request: Request):
        try:
            data = await request.json()
            uid = str(data.get("user_id", "wx"))
            msg = str(data.get("message", "")).strip()
            nick = data.get("nickname", "微信")
            if not msg:
                return JSONResponse({"reply": ""})

            reply = await _process(uid, nick, msg)
            return JSONResponse({"reply": reply})
        except Exception as e:
            return JSONResponse({"reply": f"出错: {str(e)[:50]}"})

    @app.get("/wechat/ping")
    async def ping():
        return JSONResponse({"status": "ok"})


def _load_persona() -> str:
    try:
        if _PERSONA_FILE.exists():
            return _PERSONA_FILE.read_text("utf-8").strip()
    except Exception:
        pass
    return "你是元气少女向日葵阳菜，回复简短活泼。"


async def _process(uid: str, nickname: str, text: str) -> str:
    # 过滤
    blocked, r = content_filter.check(text)
    if blocked:
        return r

    favorability.daily_bonus(uid)

    # 意图识别
    result = recognize(text)

    if result:
        intent = result["intent"]
        feature = result.get("feature", "ai_chat")

        allowed, deny = permission.can_use(uid, feature)
        if not allowed:
            return deny

        permission.record_usage(uid, feature)
        favorability.add(uid, intent)

        # 快速处理
        if intent == "weather":
            return await _weather(text)
        if intent == "tarot":
            return _tarot()
        if intent == "horoscope":
            return _horoscope(text)
        if intent == "joke":
            import random as _r; return f"😂 {_r.choice(JOKES)}"
        if intent == "hitokoto":
            return await _hitokoto()
        if intent == "dice":
            return _dice(text)
        if intent == "favor":
            return _favor(uid)

    # AI fallback
    favorability.add(uid, "chat")
    persona = _load_persona()
    tone = favorability.get_tone_modifier(uid)
    try:
        return await agent.agent_reply(text, uid, nickname, persona, tone)
    except Exception:
        return f"收到！但AI不在线～「{text[:40]}」"


# === 快速处理函数 ===
import httpx, random as _r, re, hashlib, datetime


async def _weather(text: str) -> str:
    for kw in ["天气", "温度", "冷不冷", "热不热", "下雨"]:
        text = text.replace(kw, " ")
    parts = [p.strip() for p in text.split() if len(p.strip()) <= 8]
    city = parts[-1] if parts else "北京"
    try:
        async with httpx.AsyncClient(timeout=8) as c:
            r = await c.get(f"https://wttr.in/{city}?format=j1", headers={"User-Agent": "Bot"})
            cur = r.json().get("current_condition", [{}])[0]
            if not cur: return f"没找到{city}"
            return f"🌤️ {city}: {cur.get('temp_C','?')}°C {cur.get('weatherDesc',[{}])[0].get('value','?')}"
    except Exception:
        return f"查{city}失败"


def _tarot() -> str:
    c = _r.choice(TAROT_DECK)
    rev = _r.random() < 0.3
    return f"🃏 {c['name']} [{'逆位' if rev else '正位'}]\n{c['reversed'] if rev else c['upright']}\n{_r.choice(SHARP_TONGUES)}"


def _horoscope(text: str) -> str:
    for z in ZODIAC:
        if z[:2] in text or z in text:
            today = datetime.datetime.now().strftime("%Y%m%d")
            idx = hash(today+z) % 5
            stars = ["★★★★★","★★★★☆","★★★☆☆","★★☆☆☆","★☆☆☆☆"][idx]
            luck = ["运势拉满","不错","中规中矩","有点背","躺平"][idx]
            return f"🌌 {z}: {stars} {luck}"
    return "哪个星座？比如「双子座运势」"


def _dice(text: str) -> str:
    m = re.search(r"(\d+)?d(\d+)", text.lower())
    count = int(m.group(1)) if m and m.group(1) else 1
    sides = int(m.group(2)) if m else 6
    count, sides = min(count, 20), min(sides, 1000)
    rolls = [_r.randint(1, sides) for _ in range(count)]
    return f"🎲 {sum(rolls)}" if count == 1 else f"🎲 {'+'.join(str(r) for r in rolls)}={sum(rolls)}"


def _favor(uid: str) -> str:
    s = favorability.get_stats(uid)
    lv = s["level"]
    replies = {
        "陌生": f"🌑 好感{s['score']}。想问什么？",
        "认识": f"🌒 好感{s['score']}。老客户了。",
        "朋友": f"🌓 好感{s['score']}。算半个朋友。",
        "好友": f"🌔 好感{s['score']}。别告诉别人！",
        "特别的人": f"🌕 好感{s['score']}。你不一样…(。-ω-)",
        "心动": f"💫 好感{s['score']}。…你知道的。",
        "灵魂共鸣": f"✨ 好感{s['score']}。你是我的星星。",
    }
    return replies.get(lv["name"], f"好感{s['score']}")


async def _hitokoto() -> str:
    try:
        async with httpx.AsyncClient(timeout=4) as c:
            return f"💬 {(await c.get('https://v1.hitokoto.cn/')).json()['hitokoto']}"
    except Exception:
        return "💬 人生苦短，快用Python!"
