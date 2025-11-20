from typing import List, Dict, Any

# 导入模块二的接口和模型
from podcast_audio_producer.providers.base import BaseTTSProvider
from podcast_audio_producer.models import TTSConfig


class AudioGenerator:
    """
    主音频生成器控制器 (策略模式的上下文)。
    这是 UI (webui.py) 在“步骤2”标签页中唯一需要交互的类。
    """

    def __init__(self, providers: Dict[str, BaseTTSProvider], default_provider_key: str):
        """
        初始化时，传入一个包含所有可用 TTS provider 的字典。

        参数:
            providers (Dict[str, BaseTTSProvider]):
                e.g. {"IndexTTS-2": IndexTTSProvider()}
            default_provider_key (str):
                e.g. "IndexTTS-2"
        """
        if not providers:
            raise ValueError("必须至少提供一个 TTS Provider")
        if default_provider_key not in providers:
            raise ValueError(f"默认 key '{default_provider_key}' 在 providers 字典中不存在")

        self.providers = providers
        self.active_provider_key = default_provider_key
        self.active_provider = self.providers[default_provider_key]

        print(f"[AudioGenerator]: 初始化完毕。可用 Providers: {list(self.providers.keys())}")
        print(f"[AudioGenerator]: 默认 Provider: {self.active_provider_key}")

    def switch_provider(self, provider_key: str) -> bool:
        """
        允许在运行时根据键名动态切换 TTS Provider。
        """
        if provider_key not in self.providers:
            print(f"[AudioGenerator]: 切换失败。未知的 Provider key: {provider_key}")
            return False

        self.active_provider_key = provider_key
        self.active_provider = self.providers[provider_key]
        print(f"[AudioGenerator]: Provider 已切换为 {self.active_provider_key}")
        return True

    def get_available_providers(self) -> List[str]:
        """返回所有可用 provider 的名称列表 (用于 UI 下拉框)"""
        return list(self.providers.keys())

    def create_podcast_audio(self, config: TTSConfig) -> str:
        """
        运行音频生成。
        它将任务委托给当前激活的 provider。

        返回:
            str: 最终生成的音频文件的路径。
        """
        print(f"[AudioGenerator]: 正在使用 '{self.active_provider_key}' 生成音频...")

        # 将配置对象传递给 provider
        return self.active_provider.generate_audio(config)