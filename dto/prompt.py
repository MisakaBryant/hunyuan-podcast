from enum import Enum

from pydantic import BaseModel


class EmoControlMethod(str, Enum):
    SAME = "与音色参考音频相同",
    ANOTHER = "使用情感参考音频",
    VECTOR = "使用情感向量控制"

class Voice(BaseModel):
    emo_control_method: EmoControlMethod = EmoControlMethod.SAME  # 情感控制方法
    emo: list = [0] * 8     # 情绪向量
    voice_path: str = ""  # 音色音频path

class Prompt(BaseModel):
    theme: str = "播客"      # 主题
    length: int = 1000      # 长度
    style: str = "严肃"      # 风格
    num: int = 1            # 播客数量
    podcast_list: list = [] # 播客音色


"""
{
    "theme": "播客",
    "length": 1000,
    "style": "严肃",
    "num": 1,
    "podcast_list": [
        {
            "emo_control_method": "与音色参考音频相同",
            "emo": [0, 0, 0, 0, 0, 0, 0, 0],
            "voice_path": "voice/saki.wav"
        }
    ]
}
"""