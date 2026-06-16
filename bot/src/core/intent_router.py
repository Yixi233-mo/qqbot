"""
意图识别路由 —— 自然语言 → 功能匹配

策略:
  1. 关键词匹配 (快速, 免费)
  2. 规则匹配 (模式识别)
  3. 未匹配 → 回退 AI 对话

返回: { "intent": str, "args": dict, "confidence": float }
"""

import re
from typing import Optional

# ============================================================
# 意图定义
# ============================================================
# 每个意图: { keywords: [触发词], patterns: [正则], extract: 提取参数的函数 }

INTENTS = [
    # --- 占卜类 ---
    {
        "intent": "tarot",
        "feature": "tarot",
        "keywords": ["塔罗", "抽牌", "占卜", "算一卦", "算卦", "帮我算算",
                      "算一下", "算算", "帮我占卜", "测测", "算个命", "算命"],
        "patterns": [r"(抽|来)(一?|几|个?)(张|次)(塔罗|牌)"],
        "priority": 10,
    },
    {
        "intent": "horoscope",
        "feature": "horoscope",
        "keywords": ["运势", "星座", "星象", "运程", "今日运势", "今天运势", "本周运势"],
        "patterns": [r"(白羊|金牛|双子|巨蟹|狮子|处女|天秤|天蝎|射手|摩羯|水瓶|双鱼)座?.*(运势|运程|今天|今日)"],
        "priority": 10,
    },
    {
        "intent": "crystal",
        "feature": "crystal",
        "keywords": ["水晶球", "水晶", "预测", "预言", "帮我看看", "将来", "未来",
                      "会怎样", "会不会", "能不能", "可以吗", "行不行"],
        "patterns": [r"(明天|以后|未来|接下来|将来).{0,10}(会|能|可以|怎样|怎么样|如何)"],
        "priority": 8,
    },
    {
        "intent": "secret",
        "feature": "secret",
        "keywords": ["秘密", "心事", "倾诉", "交换", "跟你说", "聊聊"],
        "patterns": [r"(告诉你|跟你说|分享)(一个|个|我的)(秘密|心事)"],
        "priority": 8,
    },
    {
        "intent": "stars",
        "feature": "game",
        "keywords": ["星星碎片", "星尘", "碎片数量", "我的星星", "攒了多少"],
        "patterns": [r"(看看|查|我的).*(星星|碎片|星尘)"],
        "priority": 10,
    },
    # --- 夜卜专属 ---
    {
        "intent": "draw",
        "feature": "tarot",
        "keywords": ["求签", "抽签", "抽个签", "每日一签", "来一签", "抽一支", "摇签", "签文"],
        "patterns": [r"(抽|摇|求)(个?|一?)(签)"],
        "priority": 10,
    },
    {
        "intent": "dream",
        "feature": "tarot",
        "keywords": ["解梦", "梦境", "做了个梦", "梦到", "梦见", "帮我解梦", "昨晚做梦"],
        "patterns": [r"(梦到|梦见|做了个梦|昨晚.*梦).+"],
        "priority": 10,
    },
    {
        "intent": "compat",
        "feature": "tarot",
        "keywords": ["缘分", "配对", "合不合适", "缘分测试", "我们配吗", "测缘分",
                      "契合度", "八字合不合", "星座配对", "匹配度"],
        "patterns": [r"(.+)和(.+)(配不配|配吗|缘分|合适|契合|搭)"],
        "priority": 10,
    },
    {
        "intent": "wish",
        "feature": "tarot",
        "keywords": ["许愿", "许个愿", "许愿星", "愿望", "希望", "想许愿"],
        "patterns": [r"(想|要|帮我|替我).*(许愿|许个愿)"],
        "priority": 9,
    },
    {
        "intent": "lucky_item",
        "feature": "tarot",
        "keywords": ["幸运物", "幸运色", "幸运数字", "今天穿什么颜色", "开运",
                      "转运", "招财", "幸运日"],
        "patterns": [r"(今日|今天|我的).*(幸运|开运|转运)"],
        "priority": 10,
    },
    {
        "intent": "gift_stars",
        "feature": "secret",
        "keywords": ["送星星", "转送星星", "给星星", "分享星星", "赠予星星"],
        "patterns": [r"(送|给|转|分享).*(星星|碎片|星尘)"],
        "priority": 9,
    },
    # --- 查询类 ---
    {
        "intent": "weather",
        "feature": "weather",
        "keywords": ["天气", "下雨", "温度", "冷不冷", "热不热", "穿什么",
                      "会下雨吗", "要带伞", "多少度"],
        "patterns": [r"(.{1,10})的?(天气|温度|冷不冷|热不热|怎么样)",
                     r"(今天|明天|后天).*(天气|温度|冷|热)"],
        "priority": 10,
    },
    {
        "intent": "translate",
        "feature": "translate",
        "keywords": ["翻译", "翻译一下", "怎么说", "英文", "日文", "韩文"],
        "patterns": [r"(翻译|用(英文|日文|韩文|中文)说|帮我翻)\s*[:：]?\s*(.+)"],
        "priority": 9,
    },
    # --- 游戏类 ---
    {
        "intent": "dice",
        "feature": "game",
        "keywords": ["骰子", "掷骰子", "扔骰子", "roll", "掷个", "丢个骰子", "摇骰子"],
        "patterns": [r"(\d+d\d+|掷|扔|丢|摇)(骰子|个骰)?"],
        "priority": 10,
    },
    {
        "intent": "rps",
        "feature": "game",
        "keywords": ["猜拳", "石头剪刀布"],
        "patterns": [r"(石头|剪刀|布)\s*[vsVS对]\s*(石头|剪刀|布)?"],
        "priority": 9,
    },
    {
        "intent": "signin",
        "feature": "game",
        "keywords": ["签到", "打卡", "签到一下", "打个卡", "今日打卡"],
        "patterns": [],
        "priority": 10,
    },
    {
        "intent": "rank",
        "feature": "game",
        "keywords": ["排行", "排行榜", "积分榜", "排名", "谁最多", "积分排行"],
        "patterns": [],
        "priority": 10,
    },
    {
        "intent": "luck",
        "feature": "game",
        "keywords": ["人品", "运气", "运势测试", "人品测试"],
        "patterns": [],
        "priority": 9,
    },
    {
        "intent": "riddle",
        "feature": "game",
        "keywords": ["谜语", "猜谜", "脑筋急转弯", "猜一个", "出个谜"],
        "patterns": [],
        "priority": 9,
    },
    # --- 语音 ---
    {
        "intent": "speak",
        "feature": "ai_chat",
        "keywords": ["用语音说", "语音说", "用语音讲", "用语音"],
        "patterns": [r"用语音(说|讲).+"],
        "priority": 10,
    },
    # --- 帮助/介绍 ---
    {
        "intent": "help",
        "feature": "ai_chat",
        "keywords": ["你能干什么", "你有什么功能", "你会什么", "你有哪些功能",
                      "你能做什么", "帮助", "菜单", "功能列表", "help", "介绍",
                      "你会干嘛", "怎么用", "使用说明", "你能帮我做什么"],
        "patterns": [r"(你|bot).*(会|能|可以).*(什么|干嘛|做|功能)"],
        "priority": 10,
    },
    # --- 关系类 ---
    {
        "intent": "favor",
        "feature": "ai_chat",
        "keywords": ["好感", "关系", "我们什么关系", "我们的关系", "你对我什么感觉",
                      "好感度", "认识多久", "你觉得我怎么样"],
        "patterns": [r"(看看|查|我的).*(好感|关系)"],
        "priority": 10,
    },
    # --- 专属工作台 ---
    {
        "intent": "dashboard",
        "feature": "ai_chat",
        "keywords": ["我的面板", "工作台", "数据面板", "个人面板", "我的数据",
                      "我的档案", "查看面板", "我的统计", "专属面板"],
        "patterns": [r"(我的|个人|专属).*(面板|工作台|数据|档案|统计)"],
        "priority": 10,
    },
    # --- 新功能 ---
    {
        "intent": "guess",
        "feature": "game",
        "keywords": ["猜数字", "猜个数", "我猜", "猜猜看"],
        "patterns": [r"猜\s*\d+"],
        "priority": 10,
    },
    {
        "intent": "status",
        "feature": "ai_chat",
        "keywords": ["bot状态", "机器人状态", "运行状态", "活了多久", "在线时间"],
        "patterns": [],
        "priority": 9,
    },
    {
        "intent": "teach",
        "feature": "ai_chat",
        "keywords": ["教你", "学一句", "记住", "学会了吗"],
        "patterns": [r"(教你|学一句|记住)\s*[:：]?\s*(.+)"],
        "priority": 8,
    },
    # --- 娱乐类 ---
    {
        "intent": "hitokoto",
        "feature": "ai_chat",
        "keywords": ["一言", "语录", "一句话", "名言", "来句", "来一句"],
        "patterns": [],
        "priority": 8,
    },
    {
        "intent": "joke",
        "feature": "ai_chat",
        "keywords": ["笑话", "段子", "搞笑", "讲个笑话", "来段", "逗我笑"],
        "patterns": [],
        "priority": 8,
    },
]


# ============================================================
# 匹配
# ============================================================
def recognize(text: str) -> Optional[dict]:
    """
    识别用户意图
    返回: { intent, feature, confidence, args } 或 None（回退AI对话）
    """
    if not text or len(text) < 1:
        return None

    text_lower = text.lower().strip()
    matches = []

    for intent_def in INTENTS:
        score = 0

        # 关键词匹配
        for kw in intent_def.get("keywords", []):
            if kw in text_lower:
                score += len(kw) * 2  # 越长关键词权重越高

        # 正则匹配
        for pattern in intent_def.get("patterns", []):
            m = re.search(pattern, text)
            if m:
                score += 15  # 正则命中权重高

        if score > 0:
            matches.append({
                "intent": intent_def["intent"],
                "feature": intent_def.get("feature", "ai_chat"),
                "confidence": min(score / 30, 0.95),
                "priority": intent_def.get("priority", 5),
            })

    if not matches:
        return None

    # 按 priority 排序，priority 高的意图优先
    matches.sort(key=lambda x: (x["priority"], x["confidence"]), reverse=True)
    best = matches[0]

    # 置信度太低就回退 AI
    if best["confidence"] < 0.3:
        return None

    return best


# ============================================================
# 判断是否是直接命令（仍保留 / 前缀作为管理员和快速通道）
# ============================================================
def is_admin_command(text: str) -> bool:
    """判断是否是管理员命令"""
    return text.startswith(("/admin", "/ban", "/op", "/deop"))


def is_direct_command(text: str) -> Optional[str]:
    """
    检测 / 前缀的直接命令（兼容老用户习惯）
    返回命令名，或 None
    """
    if text.startswith("/"):
        parts = text[1:].split()
        return parts[0] if parts else None
    return None
