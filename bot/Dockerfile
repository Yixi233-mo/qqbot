# ============================================================
# NoneBot2 QQ Bot Dockerfile
# ============================================================

FROM python:3.11-slim

# 设置工作目录
WORKDIR /app

# 安装系统依赖
RUN apt-get update && apt-get install -y --no-install-recommends \
    curl \
    && rm -rf /var/lib/apt/lists/*

# 复制依赖文件
COPY pyproject.toml ./
COPY .env.prod ./

# 安装 Python 依赖
RUN pip install --no-cache-dir nonebot2[all] nonebot-adapter-onebot \
    openai httpx aiohttp aiofiles python-dotenv edge-tts

# 复制源代码
COPY bot.py ./
COPY src/ ./src/
COPY config/ ./config/

# 创建数据目录
RUN mkdir -p /app/data

# 暴露端口 (NoneBot2 HTTP/Ws 服务)
EXPOSE 8080

# 启动命令
CMD ["python", "bot.py"]
