"""
语音插件 — TTS 文字转语音 + 语音回复模式
命令:
  用语音说 <文本>  → 生成语音消息
  /voice on        → 开启语音模式（所有回复变语音）
  /voice off       → 关闭语音模式
"""

from nonebot import on_command, on_message
from nonebot.adapters.onebot.v11 import MessageEvent, MessageSegment
from nonebot.matcher import Matcher
from nonebot.params import CommandArg
from nonebot.rule import to_me

from src.core import tts
from src.core import permission

# 语音模式开关 { user_id: True/False }
_voice_mode: dict[str, bool] = {}


# ============================================================
# 自然语言: "用语音说xxx"
# ============================================================
speak_nl = on_message(priority=5, block=False)


@speak_nl.handle()
async def handle_speak_nl(event: MessageEvent, matcher: Matcher):
    text = str(event.get_message()).strip()
    for kw in ["用语音说", "语音说", "用语音讲"]:
        if text.startswith(kw):
            speak_content = text[len(kw):].strip().lstrip("：:。，,").strip()
            if speak_content:
                await _send_voice(matcher, speak_content)
            else:
                await matcher.finish("🎤 你想让我说什么？比如「用语音说 你好呀」")
            return


# ============================================================
# /voice on/off — 语音模式开关
# ============================================================
voice_cmd = on_command("voice", aliases={"语音"}, priority=5)


@voice_cmd.handle()
async def handle_voice(event: MessageEvent, matcher: Matcher, args=CommandArg()):
    uid = str(event.user_id)
    arg = str(args).strip().lower()

    if arg in ("on", "开", "开启", "打开"):
        _voice_mode[uid] = True
        await matcher.finish("🎤 语音模式已开启！接下来我会用语音回复你～")
    elif arg in ("off", "关", "关闭"):
        _voice_mode[uid] = False
        await matcher.finish("📝 语音模式已关闭，恢复文字回复～")
    else:
        status = "开" if _voice_mode.get(uid) else "关"
        await matcher.finish(f"🎤 语音模式：{status}\n/voice on 开启 | /voice off 关闭")


# ============================================================
# 语音合成发送
# ============================================================
async def _send_voice(matcher: Matcher, text: str):
    """合成并发送语音"""
    await matcher.send("🎤…")
    b64 = await tts.text_to_speech(text)
    if b64:
        await matcher.finish(MessageSegment.record(f"base64://{b64}"))
    else:
        await matcher.finish(f"🎤 TTS暂不可用，文字回复：{text}")


def is_voice_mode(uid: str) -> bool:
    return _voice_mode.get(uid, False)
