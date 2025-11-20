from abc import ABC, abstractmethod
from typing import List, Dict, Any

from podcast_script_generator.models import PodcastScript
from personas.models import PersonaCard


class BaseLLMProvider(ABC):
    """
    (文档字符串保持不变)
    """

    @abstractmethod
    def generate_script(self,
                        topic: str,
                        user_prompt: str,
                        tools: Dict[str, Any],
                        personas: List[PersonaCard],
                        emotions: List[str],
                        reference_text: str = ""  # <-- (新增)
                        ) -> PodcastScript:
        """
        (文档字符串已更新)
        参数:
            topic (str): 播客的主题。
            user_prompt (str): 用户在 UI 中输入的自定义提示词。
            tools (Dict[str, Any]): 一个包含【已激活】工具实例的字典。
            personas (List[PersonaCard]): (新增) 本次播客使用的【角色卡】列表。
            emotions (List[str]): (新增) LLM 被【允许使用】的情绪列表。
        """
        pass

    @abstractmethod
    def generate_monologue(self, system_prompt: str, user_prompt: str) -> str:
        """
        生成单段独白 (用于 Intro/Outro)。
        """
        pass
