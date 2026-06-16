"""TTS 语音合成 — Edge TTS (免费/微软神经网络)"""
import base64
import os

VOICE = os.getenv("TTS_VOICE", "zh-CN-XiaoyiNeural")
RATE = os.getenv("TTS_RATE", "+10%")


async def text_to_speech(text: str) -> str:
    """文字→语音，返回 base64 MP3。失败返回空。"""
    if not text or len(text) > 300:
        text = text[:300]
    try:
        import edge_tts
        data = bytearray()
        async for chunk in edge_tts.Communicate(text=text, voice=VOICE, rate=RATE).stream():
            if chunk["type"] == "audio":
                data.extend(chunk["data"])
        return base64.b64encode(bytes(data)).decode() if data else ""
    except ImportError:
        return ""
    except Exception as e:
        print(f"[TTS] {e}")
        return ""
