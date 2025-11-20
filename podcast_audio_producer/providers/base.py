from abc import ABC, abstractmethod

# 导入模块二的数据模型
from podcast_audio_producer.models import TTSConfig

class BaseTTSProvider(ABC):
    """
    所有 TTS Provider 必须继承的抽象基类。
    它定义了一个必须被实现的“合同”。
    """

    @abstractmethod
    def generate_audio(self, config: TTSConfig) -> str:
        """
        根据传入的 TTSConfig，生成一个完整的音频文件。

        参数:
            config (TTSConfig): 包含稿件、音色、情感和输出路径的配置。

        返回:
            str: 最终生成的音频文件的绝对路径。
        """
        pass