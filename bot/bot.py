"""
QQ Bot — 基于 NoneBot2 + NapCat (OneBot v11)
启动命令: python bot.py
"""

import nonebot
from nonebot.adapters.onebot.v11 import Adapter as OneBotV11Adapter

# ============================================================
# NoneBot2 初始化
# ============================================================
nonebot.init(
    # 从 .env.prod 读取配置（NapCat WebSocket 地址等）
    _env_file=".env.prod",
)

# 注册 OneBot V11 适配器（与 NapCat 通信）
driver = nonebot.get_driver()
driver.register_adapter(OneBotV11Adapter)

# ============================================================
# 加载插件（按模块路径显式引用，避免同名冲突）
# ============================================================
nonebot.load_plugin("src.plugins.brain.brain_handler")
nonebot.load_plugin("src.plugins.ai_chat.chat_handler")
nonebot.load_plugin("src.plugins.games.game_handler")
nonebot.load_plugin("src.plugins.data_query.query_handler")
nonebot.load_plugin("src.plugins.fortune.fortune_handler")
nonebot.load_plugin("src.plugins.brain.wechat_api")

# ============================================================
# 启动事件
# ============================================================
@driver.on_startup
async def on_startup():
    """机器人启动时触发"""
    print("=" * 50)
    print("🤖 QQ Bot 启动成功!")
    print("   框架: NoneBot2")
    print("   适配: NapCat (OneBot v11)")
    print("   插件: AI聊天 / 小游戏 / 数据查询 / 占卜")
    print("=" * 50)


@driver.on_shutdown
async def on_shutdown():
    """机器人关闭时触发"""
    print("👋 QQ Bot 已关闭")


# ============================================================
# 入口
# ============================================================
if __name__ == "__main__":
    nonebot.run()
