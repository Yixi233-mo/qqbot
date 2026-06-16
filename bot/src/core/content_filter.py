"""
内容过滤器 —— 敏感词/话题拦截
配置: config/access.json → blocked_keywords / blocked_topics
"""

import json
import os
from pathlib import Path

# ============================================================
# 配置加载
# ============================================================
CONFIG_PATH = Path(os.getenv("ACCESS_CONFIG", "config/access.json"))

_blocked_keywords: list[str] = []
_blocked_topics: list[str] = []
_reply: str = "（水晶球变黑🔮）这个话题超出我的能力范围了。换一个吧？"


def load_config():
    """重新加载过滤规则"""
    global _blocked_keywords, _blocked_topics, _reply
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            config = json.load(f)
        _blocked_keywords = [k.lower() for k in config.get("blocked_keywords", [])]
        _blocked_topics = [t.lower() for t in config.get("blocked_topics", [])]
        _reply = config.get("reply_templates", {}).get("blocked", _reply)
    except Exception as e:
        print(f"[ContentFilter] 配置加载失败: {e}")


load_config()


# ============================================================
# 检查
# ============================================================
def check(text: str) -> tuple[bool, str]:
    """
    检查文本是否违规
    返回: (违规?, 拦截回复)
    """
    if not text:
        return False, ""

    text_lower = text.lower()

    # 关键词匹配
    for kw in _blocked_keywords:
        if kw in text_lower:
            return True, _reply

    # 话题匹配（简单子串匹配）
    for topic in _blocked_topics:
        # 话题可含 / 分隔多关键词，任一命中即拦截
        parts = [p.strip() for p in topic.replace("/", " ").split()]
        if any(p in text_lower for p in parts):
            return True, _reply

    return False, ""


def add_keyword(word: str):
    """动态添加关键词（不持久化）"""
    _blocked_keywords.append(word.lower())
