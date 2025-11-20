from dataclasses import dataclass
from typing import List, Optional, Union

# -----------------------------------------------------------
#  使用绝对路径导入模块一的数据结构
# -----------------------------------------------------------
from podcast_script_generator.models import PodcastScript

#
# 定义情感控制的类型：
# - str: 指向 `emo_audio_prompt` 的文件路径
# - List[float]: 长度为 8 的 `emo_vector`
#
EmotionControl = Union[str, List[float]]


@dataclass
class TTSConfig:
    """
    这是传递给音频生成模块 (模块二) 的标准配置对象。
    它包含了生成一段完整播客音频所需的所有信息。
    """
    # 1. 稿件 (来自模块一)
    script: PodcastScript

    # 2. 音色参考 (来自 UI 文件上传)
    #    对应 IndexTTS2 的 `spk_audio_prompt`
    timbre_prompt_path: str

    # 3. 输出路径 (来自 UI)
    output_path: str

    # --- 可选项 (情感控制) ---

    # 4. 情感控制 (来自 UI)
    #    - str: 情感参考音频 (`emo_audio_prompt`)
    #    - List[float]: 8 维情感向量 (`emo_vector`)
    emotion_control: Optional[EmotionControl] = None

    # 5. 情感强度 (来自 UI)
    #    对应 IndexTTS2 的 `emo_alpha`
    emotion_alpha: float = 1.0
