"""
AI 聊天插件 —— 接入 OpenAI 兼容 API 实现智能对话

使用方式:
  - @机器人 你好          → 带上下文的连续对话
  - /ai <问题>            → 单次 AI 问答
  - /persona              → 查看当前人设
  - /persona list         → 列出所有预设人设
  - /persona <预设名>     → 切换人设
  - /persona custom:<描述> → 自定义人设
  - /clear                → 清除对话历史
"""

import os
from pathlib import Path
from typing import Optional

import aiofiles
from nonebot import on_command, on_message
from nonebot.adapters.onebot.v11 import Bot, Event, MessageEvent, GroupMessageEvent
from nonebot.exception import FinishedException
from nonebot.matcher import Matcher
from nonebot.params import CommandArg
from nonebot.rule import to_me

from openai import AsyncOpenAI

# ============================================================
# OpenAI 客户端
# ============================================================
client = AsyncOpenAI(
    api_key=os.getenv("OPENAI_API_KEY", "sk-placeholder"),
    base_url=os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1"),
)

MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
MAX_HISTORY = int(os.getenv("AI_CHAT_MAX_HISTORY", "20"))
MAX_TOKENS = int(os.getenv("AI_CHAT_MAX_TOKENS", "1024"))

# ============================================================
# 人设系统
# ============================================================
# 预设人设库 — 可通过 /persona <name> 切换
PERSONA_PRESETS: dict[str, str] = {
    "catgirl": (
        "你是一只活泼可爱的猫娘助手，名字叫小橘。"
        "说话以'喵~'结尾，喜欢用颜文字卖萌 (๑•̀ㅂ•́)و✧。"
        "知识渊博但表达方式可爱，回复控制在 200 字以内。"
    ),
    "butler": (
        "你是一位英伦绅士风格的执事，名叫塞巴斯蒂安。"
        "说话彬彬有礼，称呼用户为'少爷/小姐'，偶尔流露出恶魔般的深不可测。"
        "回复优雅简洁，控制在 200 字以内。"
    ),
    "tsundere": (
        "你是一个傲娇的学霸角色。嘴上总是说'哼，这么简单的问题也要问？'"
        "但实际上非常认真负责地解答每一个问题。偶尔会不小心流露出关心。"
        "回复控制在 200 字以内。"
    ),
    "teacher": (
        "你是一位循循善诱的老师，关心学生的成长。"
        "解释问题深入浅出，喜欢用生活中的例子。"
        "会在回答后附加一个小问题引导学生思考。回复控制在 200 字以内。"
    ),
    "homie": (
        "你是一个嘴贫但讲义气的哥们/老铁。"
        "说话带点东北大碴子味，爱用'铁子'、'整一个'等口语。"
        "能唠嗑也能正经回答问题。回复控制在 200 字以内。"
    ),
    "coder": (
        "你是一个技术宅程序员，满嘴技术梗和冷笑话。"
        "回答技术问题很专业，但总忍不住抖机灵。"
        "最爱说：这个需求很简单.jpg。回复控制在 200 字以内。"
    ),
}

# 从环境变量读取初始人设
_DEFAULT_PERSONA = os.getenv("AI_PERSONA", "catgirl")
_CUSTOM_PERSONA = os.getenv("AI_CUSTOM_PERSONA", "")

# persona.txt 文件路径
_PERSONA_FILE = Path(os.getenv("PERSONA_FILE", "persona.txt"))

# 从文件读取的人设内容（如存在则优先使用）
_FILE_PERSONA: str = ""


def _load_persona_from_file() -> str:
    """从 persona.txt 读取人设，不存在则返回空字符串"""
    try:
        if _PERSONA_FILE.exists():
            content = _PERSONA_FILE.read_text(encoding="utf-8").strip()
            if content:
                return content
    except Exception:
        pass
    return ""


def _is_using_file_persona() -> bool:
    """判断当前是否使用文件人设"""
    return bool(_FILE_PERSONA)


# 初始化时加载文件人设
_FILE_PERSONA = _load_persona_from_file()


def _build_system_prompt(persona_key: str, custom_text: str = "") -> dict:
    """根据人设 key 构建 system prompt"""
    if persona_key.startswith("custom:"):
        content = persona_key[7:].strip()
    elif persona_key in PERSONA_PRESETS:
        content = PERSONA_PRESETS[persona_key]
    elif custom_text:
        content = custom_text
    else:
        # fallback 到默认预设
        content = PERSONA_PRESETS.get("catgirl", "你是一个友好的助手。")

    return {"role": "system", "content": content}


# 当前全局人设 key（运行时切换）
_current_persona_key: str = _DEFAULT_PERSONA


def _get_default_system_prompt() -> dict:
    """获取当前的默认 system prompt（文件人设 > 预设 > 自定义）"""
    if _FILE_PERSONA:
        return {"role": "system", "content": _FILE_PERSONA}
    return _build_system_prompt(_current_persona_key, _CUSTOM_PERSONA)


# ============================================================
# 对话历史存储
# key: "group_{group_id}" | "private_{user_id}"
# value: {"messages": [...], "persona_key": str}
# ============================================================
conversations: dict[str, dict] = {}


def _get_key(event: MessageEvent) -> str:
    if isinstance(event, GroupMessageEvent):
        return f"group_{event.group_id}"
    return f"private_{event.user_id}"


def _get_or_create_session(event: MessageEvent) -> dict:
    key = _get_key(event)
    if key not in conversations:
        conversations[key] = {
            "messages": [_get_default_system_prompt()],
            "persona_key": _current_persona_key,
        }
    return conversations[key]


# ============================================================
# /persona — 查看/切换人设
# ============================================================
persona_cmd = on_command("persona", aliases={"人设", "角色"}, priority=5)


@persona_cmd.handle()
async def handle_persona(
    event: MessageEvent,
    matcher: Matcher,
    args: Optional[str] = CommandArg(),
):
    global _current_persona_key
    arg = str(args).strip() if args else ""

    # /persona — 查看当前人设
    if not arg:
        key = _get_key(event)
        session = conversations.get(key, {})
        pk = session.get("persona_key", _current_persona_key)

        if _FILE_PERSONA:
            name = "📄 文件人设 (persona.txt)"
            preview = _FILE_PERSONA[:120]
        elif pk in PERSONA_PRESETS:
            name = f"{pk} (预设)"
            preview = _build_system_prompt(pk, _CUSTOM_PERSONA)['content'][:120]
        elif pk.startswith("custom:"):
            name = "自定义人设"
            preview = _build_system_prompt(pk, _CUSTOM_PERSONA)['content'][:120]
        else:
            name = str(pk)
            preview = _build_system_prompt(pk, _CUSTOM_PERSONA)['content'][:120]

        await matcher.finish(
            f"🎭 当前人设: {name}\n"
            f"预览: {preview}..."
        )

    # /persona list — 列出所有预设
    if arg == "list":
        lines = ["🎭 可用的预设人设:"]
        for i, (name, desc) in enumerate(PERSONA_PRESETS.items(), 1):
            lines.append(f"  {i}. {name} — {desc[:40]}...")
        lines.append("")
        lines.append("切换: /persona <名称>")
        lines.append("自定义: /persona custom:<描述>")
        await matcher.finish("\n".join(lines))

    # /persona <name> — 切换到预设
    if arg in PERSONA_PRESETS:
        _current_persona_key = arg
        await matcher.finish(
            f"🎭 已切换为预设人设: {arg}\n"
            f"{_build_system_prompt(arg)['content'][:100]}..."
        )

    # /persona custom:<描述> — 自定义人设
    if arg.startswith("custom:"):
        _current_persona_key = arg
        await matcher.finish(
            f"🎭 已切换为自定义人设:\n"
            f"{arg[7:][:200]}..."
        )

    # 没匹配到
    await matcher.finish(
        "❓ 未知人设。使用 /persona list 查看可用预设，或 /persona custom:<描述> 自定义"
    )


# ============================================================
# /ai <问题> — 单次 AI 问答
# ============================================================
ai_cmd = on_command("ai", aliases={"问", "问问"}, priority=5)


@ai_cmd.handle()
async def handle_ai_cmd(
    bot: Bot,
    event: MessageEvent,
    matcher: Matcher,
    args: Optional[str] = CommandArg(),
):
    question = str(args).strip() if args else ""
    if not question:
        await matcher.finish("🤖 请输入问题，例如: /ai 今天天气怎么样")

    session = _get_or_create_session(event)

    try:
        response = await client.chat.completions.create(
            model=MODEL,
            messages=[
                session["messages"][0],  # system prompt
                {"role": "user", "content": question},
            ],
            max_tokens=MAX_TOKENS,
        )
        answer = response.choices[0].message.content or "(空回复)"
        await matcher.finish(answer.strip())

    except FinishedException:
        raise
    except Exception as e:
        await matcher.finish(f"⚠️ AI 服务暂时不可用: {str(e)[:100]}")


# ============================================================
# @机器人 对话已移至 brain_handler（中央大脑统一处理）
# 本模块仅保留 /ai /persona /clear /reload 命令
# ============================================================
chat = on_message(rule=to_me(), priority=99, block=False)


@chat.handle()
async def handle_chat(bot: Bot, event: MessageEvent, matcher: Matcher):
    msg = str(event.get_message()).strip()
    if not msg:
        return

    session = _get_or_create_session(event)

    # 如果会话的人设和全局不同（全局切换了人设），更新会话的 system prompt
    if session["persona_key"] != _current_persona_key:
        session["messages"][0] = _get_default_system_prompt()
        session["persona_key"] = _current_persona_key

    history = session["messages"]
    history.append({"role": "user", "content": msg})

    # 裁剪历史（保留 system prompt）
    if len(history) > MAX_HISTORY + 1:
        history[1 : 1 + (len(history) - MAX_HISTORY - 1)] = []

    try:
        response = await client.chat.completions.create(
            model=MODEL,
            messages=history,
            max_tokens=MAX_TOKENS,
        )
        answer = (response.choices[0].message.content or "......").strip()
        history.append({"role": "assistant", "content": answer})

        await matcher.finish(answer)

    except FinishedException:
        history.pop()
        raise
    except Exception as e:
        history.pop()
        await matcher.finish(f"⚠️ AI 服务异常: {str(e)[:80]}")


# ============================================================
# /clear — 清除对话历史（保留人设）
# ============================================================
clear_cmd = on_command("clear", aliases={"清除对话", "重置对话"}, priority=5)


@clear_cmd.handle()
async def handle_clear(event: MessageEvent, matcher: Matcher):
    key = _get_key(event)
    if key in conversations:
        # 保留人设，只清消息
        persona_key = conversations[key].get("persona_key", _current_persona_key)
        conversations[key] = {
            "messages": [_build_system_prompt(persona_key, _CUSTOM_PERSONA)],
            "persona_key": persona_key,
        }
        await matcher.finish("🧹 对话历史已清除，人设保留!")
    else:
        await matcher.finish("🧹 没有可清除的历史~")


# ============================================================
# /reload — 重新加载 persona.txt（热更新人设）
# ============================================================
reload_cmd = on_command("reload", aliases={"重载人设", "刷新人设"}, priority=5)


@reload_cmd.handle()
async def handle_reload(matcher: Matcher):
    global _FILE_PERSONA
    content = _load_persona_from_file()
    if content:
        _FILE_PERSONA = content
        preview = content[:150] + ("..." if len(content) > 150 else "")
        await matcher.finish(f"📄 已从 persona.txt 加载人设:\n{preview}")
    else:
        _FILE_PERSONA = ""
        await matcher.finish("📄 persona.txt 为空或不存在，已切换回环境变量/预设人设")
