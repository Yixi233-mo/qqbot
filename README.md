<div align="center">

# 🤖 QQBot — 智能 QQ 机器人

基于 **NoneBot2** + **NapCatQQ** 的多功能 AI 机器人

[![Python](https://img.shields.io/badge/Python-3.12-blue.svg)](https://www.python.org/)
[![License](https://img.shields.io/badge/License-MIT-green.svg)](LICENSE)
[![Status](https://img.shields.io/badge/Status-Active-brightgreen.svg)]()
[![Docker](https://img.shields.io/badge/Docker-Supported-2496ED.svg)](https://www.docker.com/)

*自然语言交互 · 20+ 功能 · 好感度系统 · Agent 模式 · 语音回复 · 人设热加载*

</div>

---

## 📖 目录

- [✨ 特性](#-特性)
- [🚀 快速开始](#-快速开始)
- [📂 项目结构](#-项目结构)
- [🎯 功能列表](#-功能列表)
- [🧠 架构设计](#-架构设计)
- [🔧 配置说明](#-配置说明)
- [📝 自定义人设](#-自定义人设)
- [🐳 Docker 部署](#-docker-部署)
- [❓ FAQ](#-faq)
- [⚠️ 免责声明](#️-免责声明)

---

## ✨ 特性

<table>
<tr>
<td width="50%">

### 🤖 智能对话
- 接入 DeepSeek / OpenAI / 通义千问
- 多轮对话记忆（可配置轮数）
- **Agent 模式** — LLM 自主决策工具调用
- 人设热加载，编辑即生效

### 🔮 占卜系统
- 塔罗牌（22 张大阿尔卡纳）
- 星座运势 · 水晶球预测
- 每日一签 · 梦境解读
- 缘分测试 · 星星许愿 · 幸运物

</td>
<td width="50%">

### 📊 用户系统
- **7 级好感度** — 陌生→认识→朋友→好友→特别→心动→灵魂共鸣
- 签到积分 + 排行
- 星星碎片收集与赠送
- 专属工作台面板

### 🎮 更多
- 骰子 · 猜拳 · 猜数字 · 笑话
- 天气查询（wttr.in 免费）
- 语音回复（Edge TTS 免费）
- 戳一戳互动 · 语录教学
- 权限管理 · 内容过滤

</td>
</tr>
</table>

---

## 🚀 快速开始

### 环境要求

- **Docker** & **Docker Compose**
- QQ 账号（建议小号）
- DeepSeek API Key（[免费获取](https://platform.deepseek.com)）

### 三步启动

```bash
# 1. 克隆
git clone https://github.com/你的用户名/qqbot.git
cd qqbot

# 2. 配置（填入你的 QQ 号和 API Key）
cp .env.example .env
nano .env

# 3. 启动
docker compose up -d
```

### 登录 QQ

打开浏览器访问 `http://localhost:6098`，使用 NapCat 日志中的 WebUI Token 登录，扫码即可。

> 首次启动会自动生成 napcat 配置目录，无需手动创建。

---

## 📂 项目结构

```
qqbot/
├── docker-compose.yml          # Docker 编排（NapCat + NoneBot2）
├── .env.example                # 环境变量模板（复制为 .env）
├── Dockerfile                  # 主容器构建文件
├── LICENSE
├── README.md
├── bot/
│   ├── Dockerfile
│   ├── bot.py                  # 入口文件
│   └── src/
│       ├── core/               # 核心模块
│       │   ├── agent.py            # Agent 智能体（LLM 工具调用）
│       │   ├── favorability.py     # 好感度系统（7 级）
│       │   ├── permission.py       # 权限管理（角色/频率限制）
│       │   ├── content_filter.py   # 内容过滤（敏感词/话题）
│       │   ├── intent_router.py    # 意图识别（自然语言路由）
│       │   ├── shared_data.py      # 共享数据（塔罗/星座/笑话）
│       │   └── tts.py              # 语音合成（Edge TTS）
│       └── plugins/            # 功能插件
│           ├── brain/              # 🧠 中央大脑（统一消息处理）
│           ├── ai_chat/            # 💬 AI 对话
│           ├── games/              # 🎮 游戏娱乐
│           ├── data_query/         # 🌤️ 数据查询
│           ├── fortune/            # 🔮 占卜插件
│           └── speak/              # 🎤 语音插件
└── knowledge_base/             # 知识库（可选扩展）
```

---

## 🎯 功能列表

### 🔮 占卜运势

| 功能 | 触发方式 |
|------|---------|
| 塔罗牌 | "算一卦" "帮我占卜" "抽牌" |
| 星座运势 | "双子座运势" "今天运势怎么样" |
| 水晶球 | "明天会怎样" "我能不能xxx" |
| 每日一签 | "抽个签" "每日一签" |
| 梦境解读 | "我梦到xxx" "昨晚做了个梦" |
| 缘分测试 | "我和xxx配不配" "测缘分" |
| 星星许愿 | "许个愿" "希望xxx" |
| 幸运物 | "今天幸运物" "幸运色是什么" |

### 🌤️ 实用工具

| 功能 | 触发方式 | 说明 |
|------|---------|------|
| 天气查询 | "北京天气" "明天冷不冷" | wttr.in 免费 API |
| 翻译 | "翻译 hello" | 中英互译 |

### 🎮 娱乐游戏

| 功能 | 触发方式 |
|------|---------|
| 掷骰子 | "掷个骰子" "2d6" "3d20" |
| 猜拳 | "石头剪刀布" |
| 猜数字 | "猜数字"（1-100） |
| 讲笑话 | "讲个笑话" "来段段子" |
| 一言 | "来一句" "每日一言" |

### 📊 个人数据

| 功能 | 触发方式 |
|------|---------|
| 签到 | "签到" "打卡" |
| 积分排行 | "排行榜" "积分排行" |
| 星星碎片 | "我的星星" "有多少碎片" |
| 好感度 | "我们什么关系" "好感度" |
| 工作台 | "我的面板" "个人数据" |

### 💫 社交互动

| 功能 | 触发方式 |
|------|---------|
| 秘密交换 | "跟你聊聊心事" |
| 送星星 | @对方 "送你5颗星星" |
| 语录教学 | "教你 晚安=好梦✨" |
| 戳一戳 | QQ 戳 bot 头像 |
| 人品测试 | "人品测试" "今日运气" |

### 🎤 语音功能

| 功能 | 触发方式 |
|------|---------|
| 语音回复 | "用语音说 你好呀" |
| 语音开关 | `/voice on` / `/voice off` |

---

## 🧠 架构设计

```
┌──────────────────────────────────────────────────┐
│                    用户消息                        │
└─────────────────┬────────────────────────────────┘
                  ▼
┌──────────────────────────────────────────────────┐
│         🧠 中央大脑 (brain_handler)                │
│  priority=1  block=True  统一入口                  │
│                                                    │
│  ① 内容过滤 → ② 意图识别 → ③ 权限检查 → ④ 分发   │
│                                                    │
│  未匹配 → 知识库搜索 → AI 对话 fallback            │
└───┬──────────┬──────────┬──────────┬──────────────┘
    ▼          ▼          ▼          ▼
┌────────┐ ┌──────┐ ┌────────┐ ┌──────────┐
│ 占卜   │ │ 游戏 │ │ 工具   │ │ 社交     │
│ 塔罗   │ │ 骰子 │ │ 天气   │ │ 秘密交换 │
│ 星座   │ │ 猜拳 │ │ 翻译   │ │ 好感度   │
│ 水晶球 │ │ 猜数 │ │        │ │ 星星碎片 │
│ 签文   │ │ 笑话 │ │        │ │ 工作台   │
│ 梦境   │ │ 一言 │ │        │ │ 戳一戳   │
│ 缘分   │ │      │ │        │ │          │
│ 许愿   │ │      │ │        │ │          │
│ 幸运物 │ │      │ │        │ │          │
└────────┘ └──────┘ └────────┘ └──────────┘
```

### 核心模块说明

| 模块 | 文件 | 功能 |
|------|------|------|
| 意图路由 | `intent_router.py` | 自然语言关键词+正则匹配，80+ 触发词 |
| 好感度 | `favorability.py` | 7 级好感 + 每日奖励 + 语气适配 |
| 权限 | `permission.py` | 角色系统 + 频率限制 + 每日上限 |
| 过滤 | `content_filter.py` | 敏感词 + 话题拦截 |
| Agent | `agent.py` | OpenAI function calling 工具调用 |
| TTS | `tts.py` | Edge TTS 微软免费语音合成 |

---

## 🔧 配置说明

### 环境变量

| 变量 | 必填 | 默认值 | 说明 |
|------|:--:|------|------|
| `QQ_ACCOUNT` | ✅ | - | QQ 账号 |
| `OPENAI_API_KEY` | ✅ | - | API Key |
| `OPENAI_BASE_URL` | - | `https://api.openai.com/v1` | API 地址 |
| `OPENAI_MODEL` | - | `gpt-4o-mini` | 模型名 |
| `AI_PERSONA` | - | `catgirl` | 人设预设 |
| `AI_CHAT_MAX_HISTORY` | - | `10` | 对话记忆轮数 |
| `AI_CHAT_MAX_TOKENS` | - | `256` | 回复最大 token |

### 权限配置

编辑 `bot/config/access.json`（首次运行自动生成）：

```json
{
  "users": {
    "你的QQ号": "owner",
    "好友QQ号": "admin"
  }
}
```

管理员命令：

```
/admin reload    重载配置
/admin op @xxx   提升管理员
/admin ban @xxx  封禁用户
/admin list      查看用户列表
```

---

## 📝 自定义人设

编辑 `bot/persona.txt`，**即时生效无需重启**：

```txt
你是傲娇猫娘「小橘」，银发紫瞳。
说话以喵结尾，80字以内，毒舌但心软。
被夸时用 (。-ω-) 掩饰脸红。
```

内置预设：`catgirl` / `butler` / `tsundere` / `teacher` / `homie` / `coder`

---

## 🐳 Docker 部署

```bash
# 启动
docker compose up -d

# 查看日志
docker compose logs -f nonebot

# 重启
docker compose restart

# 停止
docker compose down
```

---

## ❓ FAQ

<details>
<summary><b>Q: 机器人没反应？</b></summary>

检查 NapCat 和 NoneBot2 容器是否都正常运行：
```bash
docker ps --filter name=qqbot
docker logs qqbot-nonebot --tail 20
```
确认 WebSocket 连接状态：日志应有 `Bot xxx connected`
</details>

<details>
<summary><b>Q: AI 回复太慢？</b></summary>

减少 `AI_CHAT_MAX_HISTORY` 和 `AI_CHAT_MAX_TOKENS`，降低单次 token 消耗。
</details>

<details>
<summary><b>Q: 怎么换 AI 模型？</b></summary>

修改 `.env` 中的 `OPENAI_BASE_URL` 和 `OPENAI_MODEL`：
```bash
# DeepSeek
OPENAI_BASE_URL=https://api.deepseek.com
OPENAI_MODEL=deepseek-chat

# 通义千问
OPENAI_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
OPENAI_MODEL=qwen-plus
```
</details>

<details>
<summary><b>Q: 怎么关闭 Agent 模式？</b></summary>

在 `brain_handler.py` 中将管理员 Agent 通道注释掉。Agent 模式会额外消耗一次 API 调用。
</details>

---

## ⚠️ 免责声明

- 本项目仅供**学习研究**使用
- 使用第三方 QQ 协议（NapCat）存在**账号风险**，请使用小号
- 请勿用于违法犯罪、骚扰、 spam 等行为
- 使用者需自行承担所有责任

---

## 📄 License

MIT © 2025

---

<div align="center">
⭐ 如果对你有帮助，欢迎 Star！
</div>
