from dataclasses import dataclass, field
from typing import Dict, List


@dataclass
class PersonaCard:
    """
    定义一个“酒馆角色卡” (Persona)。
    适配 Index-TTS 架构：分离音色 (Timbre) 与 情感 (Emotion)。
    """

    # 唯一 ID，用于脚本标签 (例如: "主持人", "嘉宾A")
    name: str

    # 详细的个性描述 (用于 模块一: LLM)
    description: str



    # --- (新增) 基准声线 / 音色参考 ---
    # 这是 Index-TTS 用来提取说话人声纹(Speaker Embedding)的基础文件。
    # 建议使用一段音质清晰、语气平稳的干音（10-30秒）。
    voice_base: str

    # --- (重命名) 情感/风格预设 ---
    # 映射: (情绪名称 -> 参考音频文件路径)
    # Index-TTS 将使用这里的音频来提取韵律/风格 (Style/Prosody)，并迁移到 voice_base 的声线上。
    # e.g., {"激动": "path/to/ref_excited.wav", "悲伤": "path/to/ref_sad.wav"}
    emotion_presets: Dict[str, str] = field(default_factory=dict)

    # 头像路径 (UI展示用，可选)
    avatar: str = ""
    # 人物姓名，用于在播客中更真实地称呼角色 (可选)
    real_name: str = ""                # 真名 (例如: "王建国")
    nicknames: List[str] = field(default_factory=list) # 昵称/互称 (例如: ["老王", "建国"])